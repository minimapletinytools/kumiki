// The browser's Python workers (worker/python-pool.js): a frame busy in a long finishing routine
// holds up neither another frame opened meanwhile nor a switch to another project.
//
//   npm run build && env -u ELECTRON_RUN_AS_NODE ../../node_modules/.bin/electron test/pool-smoke.cjs
const { app, BrowserWindow, session } = require('electron');
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const HERE = path.join(__dirname, '..');
const PORT = '8126';
// The slow frame's finishing routine spins this long; each check must be well inside it.
const SPIN_S = 240;
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const results = [];
function check(name, ok, detail = '') {
    results.push(Boolean(ok));
    console.log(`${ok ? 'PASS' : 'FAIL'} [pool] ${name}${detail ? ` -- ${detail}` : ''}`);
}

// The starter frame, renamed, with a finishing routine that keeps its Python busy.
const SLOW_FRAME = `${fs.readFileSync(path.join(HERE, '../../../patterns/structures/my_cute_frame.py'), 'utf8')
    .replace('@frame\ndef my_cute_frame(', 'def my_cute_frame(').replace(/my_cute_frame\(/g, '_base_frame(').replace(/"My Cute Frame"/g, '"Slow Frame"')}

def _spin(finishing):
    import time
    end = time.time() + ${SPIN_S}
    while time.time() < end:
        pass


@frame
def slow_frame(k: Optional[Kiwari] = None) -> Frame:
    return _base_frame(k).with_finishing(_spin)
`;

app.whenReady().then(async () => {
    const server = spawn('node', [path.join(HERE, 'serve.mjs')], { env: { ...process.env, PORT }, stdio: 'ignore' });
    await sleep(800);
    const window = new BrowserWindow({ width: 1440, height: 950, show: false, webPreferences: { backgroundThrottling: false } });
    const js = (code) => window.webContents.executeJavaScript(code);
    async function wait(code, timeoutMs = 60000) {
        const deadline = Date.now() + timeoutMs;
        for (;;) {
            const result = await js(code).catch(() => null);
            if (result) return result;
            if (Date.now() > deadline) return null;
            await sleep(300);
        }
    }
    const explorer = 'document.querySelector("#slot-left iframe")?.contentDocument';
    const shown = 'document.querySelector("#slot-center iframe:not([hidden])")';
    const rowKey = (file) => wait(`(() => {
        const row = [...(${explorer}?.querySelectorAll('.ks-row') || [])].find((one) => (one.dataset.key || '').endsWith(${JSON.stringify(file)}));
        return row ? row.dataset.key : null;
    })()`, 120000);
    const click = (key) => js(`[...${explorer}.querySelectorAll('.ks-row')].find((one) => one.dataset.key === ${JSON.stringify(key)}).click()`);
    // The view of the frame named `name` shows the frame's timbers.
    const drawn = (name, timeoutMs) => wait(`(() => {
        const frame = ${shown};
        if (!frame || !(frame.title || '').includes(${JSON.stringify(name)})) return null;
        return frame.contentDocument?.querySelectorAll('.lp-row-timber').length || null;
    })()`, timeoutMs);
    // New Project, as the projects page's button sends it (there's no page while a project is open).
    const newProject = async (name) => {
        await js(`window.__kigumiWorker.postMessage({ type: 'shell:command', command: 'web:newProject',
            args: [{ id: crypto.randomUUID(), name: ${JSON.stringify(name)} }] })`);
        return wait(`document.querySelector('#status-workspace')?.textContent === ${JSON.stringify(name)}`, 60000);
    };
    try {
        await session.defaultSession.clearStorageData();
        await window.loadURL(`http://127.0.0.1:${PORT}/`);
        check('Kigumi starts', await wait("document.body.classList.contains('kigumi-ready')", 240000) === true);
        check('a project opens', await newProject('Busy') === true);

        const starter = await rowKey('my_cute_frame.py');
        const dir = path.posix.dirname(starter.replace(/^frame-file:workspace:/, ''));
        await js(`window.__kigumiWorker.postMessage({ type: 'test:appendToFile', file: ${JSON.stringify(`${dir}/slow_frame.py`)}, text: ${JSON.stringify(SLOW_FRAME)} })`);
        const slow = await rowKey('slow_frame.py');
        await click(slow);
        const slowTimbers = await drawn('Slow Frame', 240000);
        check('the slow frame shows, then starts its finishing routine', Boolean(slowTimbers), `${slowTimbers} timbers`);
        const busySince = Date.now();
        await sleep(2000);

        await click(starter);
        // A spare starts its own Python first, slower on a small machine kept busy by the slow frame.
        const timbers = await drawn('My Cute Frame', 180000);
        const took = (Date.now() - busySince) / 1000;
        check('another frame opens while it finishes, in a spare Python worker', Boolean(timbers) && took < SPIN_S / 2,
            `${timbers} timbers, ${Math.round(took)} s`);

        const switched = Date.now();
        const opened = await newProject('Next');
        const starterNext = opened && await rowKey('my_cute_frame.py');
        if (starterNext) await click(starterNext);
        const nextTimbers = starterNext && await drawn('My Cute Frame', 60000);
        const switchTook = (Date.now() - switched) / 1000;
        check('switching project doesn\'t wait for the routine either', Boolean(nextTimbers) && (Date.now() - busySince) / 1000 < SPIN_S,
            `${nextTimbers} timbers, ${Math.round(switchTook)} s`);
    } catch (error) {
        check('the run finished', false, String((error && error.stack) || error));
    } finally {
        server.kill();
        const passed = results.filter(Boolean).length;
        console.log(`${passed} passed, ${results.length - passed} failed`);
        app.exit(results.every(Boolean) ? 0 : 1);
    }
});
