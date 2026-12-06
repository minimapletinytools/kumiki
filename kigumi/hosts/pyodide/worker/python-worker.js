/**
 * A Python worker: Pyodide with kumiki, running runners and one-shot commands for the core's worker
 * (python-pool.js), so a long one blocks only this worker.
 *
 * Its files are a copy of the core's: the core sends its changes before each request, and this
 * worker sends back what Python changed under the synced folders before each line of output.
 */

const { bootPython, DATA, PROJECTS } = require('./boot-python');

const BASE = new URL('.', self.location.href).href.replace(/\/$/, '');
// Where Python's writes go back to the core: the projects, and the app's tool storage.
const SYNCED = [PROJECTS, `${DATA}/tools`];

const post = (message) => self.postMessage(message);
let py = null;
let bridge = null;
const sessions = new Map();
// Each synced file's "mtime:size" as the core last had it.
let known = new Map();

const dirname = (file) => file.replace(/\/[^/]*$/, '') || '/';

function stamp(file) {
    try {
        const stats = py.FS.stat(file);
        return py.FS.isFile(stats.mode) ? `${new Date(stats.mtime).getTime()}:${stats.size}` : null;
    } catch {
        return null;
    }
}

/** Every file under the synced folders, with its stamp. */
function snapshot() {
    const files = new Map();
    const walk = (dir) => {
        let names;
        try {
            names = py.FS.readdir(dir);
        } catch {
            return;
        }
        for (const name of names) {
            if (name === '.' || name === '..' || name === '__pycache__') continue;
            const full = `${dir}/${name}`;
            const stats = py.FS.stat(full);
            if (py.FS.isDir(stats.mode)) walk(full);
            else if (py.FS.isFile(stats.mode)) files.set(full, `${new Date(stats.mtime).getTime()}:${stats.size}`);
        }
    };
    for (const root of SYNCED) walk(root);
    return files;
}

/** Send the core what Python wrote or deleted since the last time. */
function flushFiles() {
    const now = snapshot();
    const changes = [];
    for (const [file, value] of now) {
        if (known.get(file) !== value) changes.push({ path: file, data: py.FS.readFile(file) });
    }
    for (const file of known.keys()) {
        if (!now.has(file)) changes.push({ path: file, data: null });
    }
    known = now;
    if (changes.length) post({ type: 'files', changes });
}

function removeTree(target) {
    let stats;
    try {
        stats = py.FS.stat(target);
    } catch {
        return;
    }
    if (py.FS.isDir(stats.mode)) {
        for (const name of py.FS.readdir(target)) {
            if (name !== '.' && name !== '..') removeTree(`${target}/${name}`);
        }
        py.FS.rmdir(target);
    } else {
        py.FS.unlink(target);
    }
    for (const file of [...known.keys()]) {
        if (file === target || file.startsWith(`${target}/`)) known.delete(file);
    }
}

/** The core's changes: { path, data } written, or removed when data is null. */
function applyFiles(changes) {
    for (const { path, data } of changes) {
        if (data === null) {
            removeTree(path);
        } else {
            removeTree(path);
            py.FS.mkdirTree(dirname(path));
            py.FS.writeFile(path, data);
            const value = stamp(path);
            if (value && SYNCED.some((root) => path.startsWith(`${root}/`))) known.set(path, value);
        }
    }
}

function startRunner(id, args) {
    const out = (text) => {
        flushFiles();
        post({ type: 'out', id, stream: 'stdout', text });
    };
    const err = (text) => post({ type: 'out', id, stream: 'stderr', text });
    try {
        const session = bridge.RunnerSession(args[0], JSON.stringify(args.slice(1)), out, err);
        if (!session.start()) {
            session.destroy();
            post({ type: 'exit', id, code: 1 });
            return;
        }
        sessions.set(id, session);
    } catch (error) {
        err(`${error.message || error}\n`);
        post({ type: 'exit', id, code: 1 });
    }
}

function feedRunner(id, line) {
    const session = sessions.get(id);
    if (!session) return;
    try {
        if (!session.handle(line)) endRunner(id, 0);
    } catch (error) {
        post({ type: 'out', id, stream: 'stderr', text: `${error.message || error}\n` });
        endRunner(id, 1);
    }
}

function endRunner(id, code) {
    const session = sessions.get(id);
    if (!session) return;
    sessions.delete(id);
    session.alive = false;
    session.destroy();
    if (code !== null) post({ type: 'exit', id, code });
}

function runCommand(id, args, cwd) {
    let result;
    try {
        result = JSON.parse(bridge.run_command(JSON.stringify(args), cwd || ''));
    } catch (error) {
        result = { code: 1, stdout: '', stderr: `${error.message || error}\n` };
    }
    flushFiles();
    if (result.stdout) post({ type: 'out', id, stream: 'stdout', text: result.stdout });
    if (result.stderr) post({ type: 'out', id, stream: 'stderr', text: result.stderr });
    post({ type: 'exit', id, code: result.code });
}

function handle(message) {
    switch (message.type) {
        case 'files': applyFiles(message.changes); return;
        case 'kill': endRunner(message.id, null); return;
        case 'runner': startRunner(message.id, message.args); break;
        case 'line': feedRunner(message.id, message.line); break;
        case 'command': runCommand(message.id, message.args, message.cwd); break;
        default: return;
    }
    flushFiles();
    post({ type: 'done', id: message.id });
}

const queued = [];
self.onmessage = (event) => {
    if (bridge) handle(event.data);
    else queued.push(event.data);
};

bootPython(BASE, (text, step, detail) => post({ type: 'status', text, step, detail }))
    .then((loaded) => {
        py = loaded;
        bridge = py.pyimport('kigumi_pyodide');
        known = snapshot();
        post({ type: 'ready' });
        for (const message of queued.splice(0)) handle(message);
    })
    .catch((error) => post({ type: 'failed', message: String((error && error.stack) || error) }));
