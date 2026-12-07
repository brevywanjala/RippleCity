import { spawn } from 'node:child_process';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { delimiter, join } from 'node:path';
import { createServer } from 'node:net';

const execFileAsync = promisify(execFile);
const baseUrl = process.env.RIPPLECITY_E2E_URL ?? 'http://127.0.0.1:5173';
const browserCandidates = [
  process.env.RIPPLECITY_BROWSER,
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  ...String(process.env.PATH ?? '').split(delimiter).flatMap((directory) => [
    join(directory, 'msedge.exe'), join(directory, 'chrome.exe'),
  ]),
].filter(Boolean);

let browserPath;
for (const candidate of browserCandidates) {
  try {
    const { access } = await import('node:fs/promises');
    await access(candidate);
    browserPath = candidate;
    break;
  } catch { /* Try the next known browser location. */ }
}
if (!browserPath) {
  throw new Error('Install Microsoft Edge or Chrome, or set RIPPLECITY_BROWSER to its executable path.');
}

const portServer = createServer();
await new Promise((resolve, reject) => {
  portServer.once('error', reject);
  portServer.listen(0, '127.0.0.1', resolve);
});
const debugPort = portServer.address().port;
await new Promise((resolve) => portServer.close(resolve));

const profile = await mkdtemp(join(tmpdir(), 'ripplecity-browser-e2e-'));
const browser = spawn(browserPath, [
  '--headless=new', '--disable-gpu', '--no-sandbox', '--no-first-run', '--no-default-browser-check',
  '--remote-allow-origins=*', `--remote-debugging-port=${debugPort}`,
  `--user-data-dir=${profile}`, baseUrl,
], { stdio: 'ignore', windowsHide: true });

let socket;
let closeBrowser;
try {
  const untilBrowser = Date.now() + 20000;
  let targets;
  while (Date.now() < untilBrowser) {
    try {
      targets = await (await fetch(`http://127.0.0.1:${debugPort}/json/list`)).json();
      break;
    } catch { await new Promise((resolve) => setTimeout(resolve, 200)); }
  }
  const page = targets?.find((target) => target.type === 'page' && target.url.startsWith(baseUrl));
  if (!page) throw new Error(`Browser did not open ${baseUrl}; confirm the frontend and backend are running.`);

  socket = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((resolve, reject) => {
    socket.addEventListener('open', resolve, { once: true });
    socket.addEventListener('error', reject, { once: true });
  });
  let nextId = 0;
  const pending = new Map();
  socket.addEventListener('message', (event) => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) {
      const request = pending.get(message.id);
      pending.delete(message.id);
      message.error ? request.reject(new Error(message.error.message)) : request.resolve(message.result);
    }
  });
  socket.addEventListener('close', () => {
    for (const request of pending.values()) request.reject(new Error('Browser debugging connection closed.'));
    pending.clear();
  });
  const cdp = (method, params = {}) => new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, { resolve, reject });
    socket.send(JSON.stringify({ id, method, params }));
  });
  closeBrowser = () => cdp('Browser.close');
  await cdp('Page.enable');
  await cdp('Runtime.enable');
  const evaluate = async (expression) => {
    const response = await cdp('Runtime.evaluate', {
      expression, returnByValue: true, awaitPromise: true,
    });
    if (response.exceptionDetails) throw new Error(response.exceptionDetails.text);
    return response.result.value;
  };
  const waitFor = async (expression, label, timeout = 60000) => {
    const until = Date.now() + timeout;
    while (Date.now() < until) {
      const result = await evaluate(expression);
      if (result) return result;
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    throw new Error(`Timed out waiting for ${label}`);
  };
  const clickButton = async (label) => {
    const clicked = await evaluate(`(() => { const button=[...document.querySelectorAll('button')].find(item=>item.innerText.includes(${JSON.stringify(label)})); if(!button)return false;button.click();return true; })()`);
    if (!clicked) throw new Error(`Button not found: ${label}`);
  };


  await cdp('Emulation.setDeviceMetricsOverride',{width:1280,height:900,deviceScaleFactor:1,mobile:false});
  await waitFor("!!document.querySelector('[data-asset]')", 'map assets');
  await clickButton('Expand map');
  await clickButton('Find asset');
  await new Promise(r=>setTimeout(r,350));
  const snapshot=()=>evaluate(`(() => {const n=document.querySelector('[data-asset="SUB-04"]'),b=document.querySelector('[data-building="SUB-04"]'),p=document.querySelector('[data-connection^="SUB-04|"]')||document.querySelector('[data-connection$="|SUB-04"]');const a=new DOMPoint(0,0).matrixTransform(n.getScreenCTM()),bb=new DOMPoint(0,0).matrixTransform(b.getScreenCTM());const nums=p.getAttribute('d').match(/-?\\d+(?:\\.\\d+)?/g).map(Number),source=p.dataset.connection.startsWith('SUB-04|'),v=new DOMPoint(nums[source?0:2],nums[source?1:3]).matrixTransform(p.getScreenCTM());return {a:{x:a.x,y:a.y},error:Math.max(Math.hypot(a.x-bb.x,a.y-bb.y),Math.hypot(a.x-v.x,a.y-v.y)),transform:document.querySelector('[data-world-transform]').getAttribute('transform')};})()`);
  let before=await snapshot();if(before.error>.01)throw Error('Initial endpoint misalignment');
  const rect=await evaluate("(()=>{const r=document.querySelector('.city-map-svg').getBoundingClientRect();return {x:r.left+150,y:r.top+150}})()");
  await cdp('Input.dispatchMouseEvent',{type:'mousePressed',x:rect.x,y:rect.y,button:'left',clickCount:1});
  await cdp('Input.dispatchMouseEvent',{type:'mouseMoved',x:rect.x+70,y:rect.y+40,button:'left',buttons:1});
  await cdp('Input.dispatchMouseEvent',{type:'mouseReleased',x:rect.x+70,y:rect.y+40,button:'left',clickCount:1});
  await new Promise(r=>setTimeout(r,100));
  let after=await snapshot();if(after.error>.01||Math.abs(after.a.x-before.a.x-70)>2)throw Error('Drag did not preserve anchors');
  console.log('PASS mouse drag: buildings, markers and link endpoints remain anchored');
  await cdp('Input.dispatchMouseEvent',{type:'mouseWheel',x:after.a.x,y:after.a.y,deltaX:0,deltaY:-100});
  await new Promise(r=>setTimeout(r,150));
  const wheel=await snapshot();if(wheel.error>.01||Math.hypot(wheel.a.x-after.a.x,wheel.a.y-after.a.y)>2||wheel.transform===after.transform)throw Error('Cursor anchored zoom failed');
  console.log('PASS wheel zoom stays centered on pointer');
  await cdp('Emulation.setTouchEmulationEnabled',{enabled:true,maxTouchPoints:2});
  const x=wheel.a.x,y=wheel.a.y;
  await cdp('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x:x-40,y,id:0},{x:x+40,y,id:1}]});
  await cdp('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:x-65,y,id:0},{x:x+65,y,id:1}]});
  await cdp('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
  await new Promise(r=>setTimeout(r,150));
  after=await snapshot();if(after.error>.01||after.transform===wheel.transform)throw Error('Pinch zoom failed');
  console.log('PASS two-finger pinch preserves anchors');
  await clickButton('Fit city');await new Promise(r=>setTimeout(r,150));
  const counts=await evaluate("({shown:document.querySelectorAll('[data-connection]').length,total:153,labels:document.querySelectorAll('.city-asset-label').length})");
  if(counts.shown>30||counts.labels>30)throw Error('Overview clutter regression');
  console.log('PASS city overview limits connections and labels',counts);
  const {writeFile}=await import('node:fs/promises');
  const overview=await cdp('Page.captureScreenshot',{format:'png'});await writeFile('docs/map-overview.png',Buffer.from(overview.data,'base64'));
  await clickButton('Find asset');await new Promise(r=>setTimeout(r,150));
  const shot=await cdp('Page.captureScreenshot',{format:'png'});
  await writeFile('docs/map-detail.png',Buffer.from(shot.data,'base64'));
  console.log('Saved docs/map-detail.png');
} finally {
  if (closeBrowser) {
    await Promise.race([
      closeBrowser().catch(() => {}),
      new Promise((resolve) => setTimeout(resolve, 1500)),
    ]);
  }
  socket?.close();
  if (browser.pid) {
    try { await execFileAsync('taskkill', ['/PID', String(browser.pid), '/T', '/F']); } catch { /* Browser may already have exited. */ }
  }
  if (profile.startsWith(tmpdir())) {
    for (let attempt = 0; attempt < 10; attempt += 1) {
      try { await rm(profile, { recursive: true, force: true }); break; }
      catch { await new Promise((resolve) => setTimeout(resolve, 300)); }
    }
  }
}
