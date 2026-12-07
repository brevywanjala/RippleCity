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
    setTimeout(()=>{if(pending.has(id)){pending.delete(id);reject(Error('CDP timeout: '+method));}},20000).unref();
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
      if (result) {console.log('PASS '+label);return result;}
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
    throw new Error(`Timed out waiting for ${label}: ${await evaluate("document.querySelector('.judge-narrative')?.innerText.slice(0,1200)")}`);
  };
  const clickButton = async (label) => {
    const clicked = await evaluate(`(() => { const button=[...document.querySelectorAll('button')].find(item=>item.innerText.includes(${JSON.stringify(label)})); if(!button)return false;button.click();return true; })()`);
    if (!clicked) throw new Error(`Button not found: ${label}`);
  };


  await cdp('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
  await waitFor("document.body.innerText.includes('Start guided judge demo')",'guided demo entry');
  await clickButton('Start guided judge demo');
  await waitFor("document.querySelector('.judge-demo')?.innerText.includes('Start six-hour outage') && !document.querySelector('.judge-demo')?.innerText.includes('Loading city')",'city intro');
  await clickButton('Start six-hour outage');
  await waitFor("document.querySelector('.judge-narrative h2')?.innerText==='Follow the failure'",'failure');
  await clickButton('Next consequence');
  await waitFor("document.querySelector('.judge-events li')!==null",'causal event');
  await clickButton('Investigate why this happens');
  await waitFor("document.querySelector('.judge-narrative h2')?.innerText==='Inspect evidence'",'investigation');
  await evaluate("[...document.querySelectorAll('.judge-narrative summary')].find(s=>s.innerText.includes('saved investigation')).click()");
  await waitFor("document.querySelector('.judge-narrative pre')?.innerText.includes('target_id')",'stored investigation');
  await clickButton('Test this response');
  await waitFor("document.querySelector('.judge-narrative h2')?.innerText==='Compare responses'",'comparison');
  if(!await evaluate("document.querySelector('.judge-narrative table')?.innerText.includes('population-minutes')"))throw Error('Missing readable outcome metrics');
  await clickButton('Verify and retrieve the stored outcome');
  await waitFor("document.querySelector('.judge-proof')?.innerText.includes('Retrieved from Relate')",'persisted verification');
  if(!await evaluate("![...document.querySelectorAll('button')].find(b=>b.innerText==='Download evidence JSON').disabled"))throw Error('Evidence export unavailable');
  console.log('PASS guided introduction, failure, investigation, live comparison and stored verification');
  const shot=await cdp('Page.captureScreenshot',{format:'png'});const {writeFile}=await import('node:fs/promises');await writeFile('docs/judge-demo.png',Buffer.from(shot.data,'base64'));
  await clickButton('3. Inspect evidence');
  await evaluate("(()=>{const s=[...document.querySelectorAll('.judge-demo select')].find(s=>[...s.options].some(o=>o.value==='DO_NOTHING'));s.value='DO_NOTHING';s.dispatchEvent(new Event('change',{bubbles:true}));})()");
  await clickButton('Test this response');
  await waitFor("document.querySelector('.judge-narrative h2')?.innerText==='Compare responses'",'no action control');
  if(!await evaluate("document.querySelector('.judge-narrative').innerText.includes('0.0% less modeled disruption')"))throw Error('No action control does not match baseline');
  console.log('PASS no-action control matches baseline; comparisons use current runs');
  await clickButton('Restart guided demo');
  await waitFor("document.querySelector('.judge-narrative h2')?.innerText==='Meet the city'",'reset');
  if(await evaluate("!!document.querySelector('.judge-clock')"))throw Error('Reset retained stale simulation');
  console.log('PASS reset clears prior scenario');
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
