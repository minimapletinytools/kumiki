/** Python "processes" for the browser: runners and one-shot commands in the pool's workers (python-pool.js). */
const runtime = require('./shims/runtime');

class Emitter {
    constructor() { this._listeners = {}; }
    on(event, handler) { (this._listeners[event] = this._listeners[event] || []).push(handler); return this; }
    once(event, handler) {
        const wrapped = (...args) => { this.off(event, wrapped); handler(...args); };
        return this.on(event, wrapped);
    }
    off(event, handler) {
        this._listeners[event] = (this._listeners[event] || []).filter((one) => one !== handler);
        return this;
    }
    removeListener(event, handler) { return this.off(event, handler); }
    removeAllListeners() { this._listeners = {}; return this; }
    emit(event, ...args) {
        for (const handler of [...(this._listeners[event] || [])]) handler(...args);
        return true;
    }
}

let nextPid = 100;

/** Start an operation in a Python worker. */
function startProcess(command, args = [], options = {}, runner = false) {
    const child = new Emitter();
    child.pid = nextPid++;
    child.exitCode = null;
    child.killed = false;
    child.stdout = new Emitter();
    child.stderr = new Emitter();
    let ended = false;
    // Exited with `code`, or ended by a signal when it is null.
    child.finish = (code) => {
        if (ended) return;
        ended = true;
        child.exitCode = code;
        const signal = code === null ? 'SIGTERM' : null;
        child.emit('exit', code, signal);
        child.emit('close', code, signal);
    };
    child.fail = (error) => {
        if (ended) return;
        child.emit('error', error);
        child.finish(1);
    };
    child.stdin = { write() { return false; }, end() {}, on() { return this; } };
    child.kill = () => {
        if (ended) return false;
        child.killed = true;
        child.finish(null);
        return true;
    };
    const pool = runtime.pool;
    if (command !== 'pyodide' || !pool) {
        setTimeout(() => child.fail(new Error(command !== 'pyodide' ? `Unsupported interpreter: ${command}` : 'Python is not loaded yet')), 0);
        return child;
    }
    // Started after the caller has its listeners on, as a process would be.
    let id = null;
    let buffer = '';
    const lines = [];
    setTimeout(() => {
        if (ended) return;
        id = runner ? pool.runner(args, child) : pool.command(args, options.cwd, child);
        for (const line of lines.splice(0)) pool.send(id, line);
    }, 0);
    if (runner) {
        child.stdin = {
            write(data) {
                if (ended) return false;
                buffer += String(data);
                let at;
                while ((at = buffer.indexOf('\n')) >= 0) {
                    const line = buffer.slice(0, at);
                    buffer = buffer.slice(at + 1);
                    if (id === null) lines.push(line);
                    else pool.send(id, line);
                }
                return true;
            },
            end() {},
            on() { return this; },
        };
    }
    child.kill = () => {
        if (ended) return false;
        child.killed = true;
        if (id !== null) pool.kill(id);
        child.finish(null);
        return true;
    };
    return child;
}

function spawn(command, args, options) { return startProcess(command, args, options); }
function spawnRunner(command, args, options) { return startProcess(command, args, options, true); }

/** A one-shot Python command, its output given to `callback(error, stdout, stderr)` at the end. */
function execFile(command, args = [], options = {}, callback = undefined) {
    if (typeof options === 'function') {
        callback = options;
        options = {};
    }
    const child = spawn(command, args, options);
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (text) => { stdout += text; });
    child.stderr.on('data', (text) => { stderr += text; });
    let done = false;
    const finish = (error) => {
        if (done) return;
        done = true;
        if (callback) callback(error, stdout, stderr);
    };
    child.once('error', (error) => finish(error));
    child.once('close', (code) => finish(code !== 0 ? Object.assign(new Error(`${command} exited with ${code}`), { code }) : null));
    return child;
}

module.exports = { spawn, spawnRunner, execFile,
    getVenvPythonCandidates: () => ['pyodide'],
    isPythonAvailable: (command) => command === 'pyodide',
    managedEnvironment: true, canInstallPackages: false, canInterrupt: false };
