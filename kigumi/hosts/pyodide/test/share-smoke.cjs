/**
 * A share link in the browser version, with a stand-in for the backend: it opens the frame read-only,
 * and "Open in desktop" beside the tabs hands it to the app, offers the app's download, and is dismissed.
 *
 *   npm run build && env -u ELECTRON_RUN_AS_NODE ../../node_modules/.bin/electron test/share-smoke.cjs
 */
const { app, BrowserWindow, session } = require('electron');
const { spawn } = require('child_process');
const fs = require('fs');
const http = require('http');
const path = require('path');

const HERE = path.join(__dirname, '..');
const ARTIFACTS = path.join(HERE, 'test-artifacts', 'share');
const PORT = '8129';
const ID = 'TestSharedFrameAbcdef1';
const SHA = 'f'.repeat(64);
const FRAME = fs.readFileSync(path.join(HERE, '..', '..', '..', 'patterns', 'structures', 'my_cute_frame.py'), 'utf8');
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const results = [];
function check(name, ok, detail = '') {
    results.push(Boolean(ok));
    console.log(`${ok ? 'PASS' : 'FAIL'} [share] ${name}${detail ? ` -- ${detail}` : ''}`);
}

app.whenReady().then(async () => {
    const server = spawn('node', [path.join(HERE, 'serve.mjs')], { env: { ...process.env, PORT }, stdio: 'ignore' });
    const manifest = { id: ID, title: 'Little shared frame', entry: 'little_shared_frame.py', kumikiVersion: '0.9.6',
        kigumiVersion: '0.9.6', createdAt: '2026-11-15T00:00:00.000Z', role: 'view',
        files: [{ path: 'little_shared_frame.py', sha256: SHA, size: FRAME.length }] };
    const backend = http.createServer((request, response) => {
        response.setHeader('Access-Control-Allow-Origin', '*');
        if (request.url === `/publishes/${ID}`) response.end(JSON.stringify(manifest));
        else if (request.url === `/publishes/${ID}/files/${SHA}`) response.end(FRAME);
        else { response.statusCode = 404; response.end('{}'); }
    });
    await new Promise((resolve) => backend.listen(0, '127.0.0.1', resolve));
    await sleep(800);
    fs.mkdirSync(ARTIFACTS, { recursive: true });
    await session.defaultSession.clearStorageData();
    session.defaultSession.webRequest.onBeforeRequest({ urls: ['https://*.workers.dev/publishes/*'] }, (details, callback) => {
        callback({ redirectURL: `http://127.0.0.1:${backend.address().port}${new URL(details.url).pathname}` });
    });
    const window = new BrowserWindow({ width: 1400, height: 900, show: false, useContentSize: true,
        webPreferences: { backgroundThrottling: false } });
    const launched = [];
    window.webContents.on('will-frame-navigate', (event) => {
        if (event.url.startsWith('kigumi:')) { event.preventDefault(); launched.push(event.url); }
    });
    const js = (code) => window.webContents.executeJavaScript(code);
    async function wait(code, timeoutMs = 60000) {
        const deadline = Date.now() + timeoutMs;
        for (;;) {
            const result = await js(code).catch(() => null);
            if (result) return result;
            if (Date.now() > deadline) return null;
            await sleep(200);
        }
    }
    const shot = async (name) => fs.writeFileSync(path.join(ARTIFACTS, `${name}.png`), (await window.webContents.capturePage()).toPNG());
    const shown = (selector) => `(() => { const e = document.querySelector('${selector}'); return Boolean(e && e.offsetParent); })()`;
    try {
        await window.loadURL(`http://127.0.0.1:${PORT}/#publish=${ID}`);
        window.showInactive();
        const canvas = await wait(`(() => { const c = [...document.querySelectorAll('#slot-center iframe')]
            .map((frame) => frame.contentDocument?.querySelector('canvas')).find((one) => one && one.width > 100); return c ? c.width : null; })()`, 240000);
        check('a share link opens the frame', Boolean(canvas) && await js('location.hash') === '', `canvas ${canvas}`);
        const button = await wait(shown('.web-open-desktop-button'), 10000);
        check('"Open in desktop" shows beside the tabs', button === true && await js(`document.querySelector('.web-open-desktop-button').textContent`) === 'Open in desktop');
        await sleep(1500);
        await shot('button');
        await js(`document.querySelector('.web-open-desktop-button').click()`);
        const offered = await wait(shown('.web-open-desktop-install'), 6000);
        check('it opens the frame in the app, then offers the download', launched.join() === `kigumi://publish/${ID}` && offered === true, launched.join());
        check('and Kigumi is still open', Boolean(await js(shown('#tabs .tab'))));
        await shot('offered');

        // Beside another kind of tab (the log) it is gone; back on the frame, it returns.
        await js(`document.getElementById('status-log').click()`);
        const hidden = await wait(`document.querySelector('.web-open-desktop').hidden && document.querySelectorAll('#tabs .tab').length > 1`, 10000);
        await js(`document.querySelector('#tabs .tab').click()`);
        const back = await wait(shown('.web-open-desktop-button'), 10000);
        check('it shows only while a shared frame is the active tab', hidden === true && back === true, `hidden ${hidden}, back ${back}`);

        await js(`document.querySelector('.web-open-desktop-dismiss').click()`);
        await js(`document.getElementById('status-log').click()`);
        await sleep(500);
        await js(`document.querySelector('#tabs .tab').click()`);
        await sleep(500);
        check('its x dismisses it', !(await js(shown('.web-open-desktop'))));
        await shot('dismissed');
    } catch (error) {
        check('the test ran', false, error.stack);
    }
    server.kill();
    backend.close();
    const failed = results.filter((ok) => !ok).length;
    console.log(`${results.length - failed} passed, ${failed} failed`);
    app.exit(failed ? 1 : 0);
});
