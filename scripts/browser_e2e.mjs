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

  await waitFor("document.body.innerText.includes('Infrastructure overview')", 'dashboard');
  await waitFor("document.body.innerText.includes('153')", 'seed graph');
  console.log('PASS dashboard loaded the seeded city');

  await clickButton('Start incident story');
  await waitFor("document.body.innerText.includes('The city, as the failure unfolds')", 'incident story');
  await clickButton('Next event');
  await waitFor("document.body.innerText.match(/PLAY THE INCIDENT[\\s\\S]{0,80}\\+\\d+ min/)", 'event seek');
  console.log('PASS incident playback and event seeking');

  await clickButton('Try this fix');
  await waitFor("document.body.innerText.includes('Graph-Aware Targeted Interventions')", 'recovery trial', 90000);
  console.log('PASS graph-aware recovery trial');
  await clickButton('Independently verify this plan');
  await waitFor("document.body.innerText.includes('Independent verification accepted') || document.body.innerText.includes('Independent verification rejected')", 'independent verification', 90000);
  if (!await evaluate("document.body.innerText.includes('Independent verification accepted')")) {
    throw new Error('The seeded graph-aware recovery plan was rejected.');
  }
  if (!await evaluate("document.body.innerText.includes('Relate record persisted')")) {
    throw new Error('The backend returned a verification without its persisted Relate ID. Restart the backend with the current project code and rerun this test.');
  }
  await waitFor("document.body.innerText.includes('Inspect persisted plan, actions, and outcome')", 'persisted Relate trace');
  await evaluate("[...document.querySelectorAll('summary')].find(item=>item.innerText.includes('Inspect persisted plan'))?.click()");
  await waitFor("document.body.innerText.includes('SWITCH_TIE_LINE')", 'stored recovery action');
  console.log('PASS verification and stored Relate trace');

  const selectedLink = await evaluate(`(() => { const menu=[...document.querySelectorAll('select')].find(item=>[...item.options].some(option=>option.value==='SUB-07|CONNECTED_TO|SUB-04')); if(!menu)return false;menu.value='SUB-07|CONNECTED_TO|SUB-04';menu.dispatchEvent(new Event('change',{bubbles:true}));return true; })()`);
  if (!selectedLink) throw new Error('Seeded standby tie-line option was not present.');
  await new Promise((resolve) => setTimeout(resolve, 100));
  const disconnected = await evaluate(`(() => { const menu=[...document.querySelectorAll('select')].find(item=>[...item.options].some(option=>option.value==='false')); if(!menu)return false;menu.value='false';menu.dispatchEvent(new Event('change',{bubbles:true}));return true; })()`);
  if (!disconnected) throw new Error('Connection state selector was not rendered after choosing a link.');
  await clickButton('Branch here & replay');
  await waitFor("document.body.innerText.includes('Branch ') && document.body.innerText.includes('Same-minute recovery comparison')", 'what-if branch comparison', 90000);
  console.log('PASS graph branch replay and synchronized full-network maps');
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
