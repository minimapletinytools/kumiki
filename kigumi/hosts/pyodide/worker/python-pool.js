/**
 * The browser's Python: a few workers (python-worker.js), each its own Pyodide, so a frame busy in a
 * long routine holds up only the worker it's in. A runner stays in the worker it started in; a new
 * one starts in the first worker that isn't busy, and a spare is started when all are. A one-shot
 * command waits behind other commands rather than start a spare: those are quick, and a spare's
 * start-up can outlast the command's timeout.
 *
 * The core's files (Pyodide's, in this worker) are the master copy. Every change to them is noted
 * (`noteChange`, from the fs shim) and sent to each worker before its next request; what a worker's
 * Python writes comes back and is written here, then on to the other workers.
 */

const path = require('path');

// A spare with nothing to do for this long is ended; the first worker is kept.
const IDLE_MS = 60 * 1000;

class PythonPool {
    /**
     * @param {object} options
     * @param {() => Worker} options.createWorker - a new python-worker.js
     * @param {object} options.fs - the core's files
     * @param {number} [options.max] - workers at most
     * @param {(root: string) => boolean} [options.synced] - whether a changed path goes to the workers
     * @param {(text, step, detail) => void} [options.onStatus] - the first worker's start-up
     * @param {(line: string) => void} [options.log]
     */
    constructor({ createWorker, fs, max = 2, synced = () => true, onStatus = () => {}, log = () => {} }) {
        Object.assign(this, { createWorker, fs, max, synced, onStatus, log });
        this.workers = [];
        this.children = new Map();
        this.nextId = 1;
        this.nextWorker = 1;
        // Changed path -> { gen, from: the worker it came from, or null for the core }.
        this.journal = new Map();
        this.gen = 0;
        this.applying = null;
        let ready;
        this.firstReady = new Promise((resolve, reject) => { ready = { resolve, reject }; });
        this._ready = ready;
        this._add();
    }

    /** Resolves when the first worker has Python loaded. */
    ready() { return this.firstReady; }

    /** A path the core changed (written, removed or renamed). */
    noteChange(target) {
        if (!this.synced(target)) return;
        this.journal.set(target, { gen: ++this.gen, from: this.applying });
    }

    /** Start a runner for `child` (python-runtime's process stand-in); return its id. */
    runner(args, child) {
        return this._start(child, { type: 'runner', args }, true);
    }

    /** Run a one-shot command for `child`; return its id. */
    command(args, cwd, child) {
        return this._start(child, { type: 'command', args, cwd }, false);
    }

    /** A line of a runner's stdin. */
    send(id, line) {
        const entry = this.children.get(id);
        if (entry) this._post(entry.worker, { type: 'line', id, line }, true);
    }

    /** End a runner or command. A worker busy with nothing else alive in it is ended too. */
    kill(id) {
        const entry = this.children.get(id);
        if (!entry) return;
        this.children.delete(id);
        const worker = entry.worker;
        worker.children.delete(id);
        if (worker.children.size === 0 && worker.pending > 0) {
            this.log(`[python] Ending Python worker ${worker.name}: busy with work no longer wanted`);
            this._remove(worker);
            return;
        }
        worker.handle.postMessage({ type: 'kill', id });
        this._idleLater(worker);
    }

    _start(child, message, isRunner) {
        const id = this.nextId++;
        const worker = this._pick(isRunner);
        this.children.set(id, { child, worker, isRunner });
        worker.children.add(id);
        clearTimeout(worker.idleTimer);
        this._post(worker, { ...message, id }, true);
        return id;
    }

    _pick(isRunner) {
        const free = this.workers.find((worker) => worker.pending === 0);
        if (free) return free;
        const quick = !isRunner && this.workers.find((worker) => worker.ready && worker.queue.every((kind) => kind === 'command'));
        if (quick) return quick;
        if (this.workers.length < this.max) return this._add();
        return this.workers.reduce((best, worker) => (worker.pending < best.pending ? worker : best));
    }

    _add() {
        const worker = { name: this.nextWorker++, pending: 0, queue: [], ready: false, sent: 0, children: new Set(), idleTimer: null, started: Date.now() };
        worker.handle = this.createWorker();
        worker.handle.onmessage = (event) => this._receive(worker, event.data);
        worker.handle.onerror = (event) => this._failed(worker, (event && event.message) || 'Python worker failed to load');
        // The first worker's start-up is the app's; any later one's is only logged.
        worker.first = this.nextWorker === 2;
        this.workers.push(worker);
        if (!worker.first) this.log(`[python] Starting Python worker ${worker.name}`);
        return worker;
    }

    _remove(worker) {
        clearTimeout(worker.idleTimer);
        worker.handle.terminate();
        this.workers = this.workers.filter((one) => one !== worker);
        for (const id of worker.children) this._exit(id, null);
        // One kept ready for what comes next.
        if (this.workers.length === 0) this._add();
    }

    /** Drop a spare that stays idle, keeping the first worker. */
    _idleLater(worker) {
        clearTimeout(worker.idleTimer);
        if (worker.children.size > 0 || worker.pending > 0) return;
        worker.idleTimer = setTimeout(() => {
            if (this.workers[0] !== worker && worker.children.size === 0 && worker.pending === 0) {
                this.log(`[python] Ending Python worker ${worker.name}: idle`);
                this._remove(worker);
            }
        }, IDLE_MS);
    }

    /** Send `message`, after the core's file changes the worker hasn't had. */
    _post(worker, message, counts) {
        const changes = this._changesFor(worker);
        if (changes.length) worker.handle.postMessage({ type: 'files', changes });
        if (counts) {
            worker.pending += 1;
            worker.queue.push(message.type);
        }
        worker.handle.postMessage(message);
    }

    _changesFor(worker) {
        const entries = [...this.journal].filter(([, { gen, from }]) => gen > worker.sent && from !== worker.name)
            .sort((a, b) => a[1].gen - b[1].gen);
        worker.sent = this.gen;
        const changes = [];
        const add = (target) => {
            const stats = this.fs.statSync(target, { throwIfNoEntry: false });
            if (!stats) {
                changes.push({ path: target, data: null });
            } else if (stats.isDirectory()) {
                for (const name of this.fs.readdirSync(target)) add(path.join(target, name));
            } else {
                changes.push({ path: target, data: new Uint8Array(this.fs.readFileSync(target)) });
            }
        };
        for (const [target] of entries) add(target);
        return changes;
    }

    _receive(worker, message) {
        switch (message.type) {
            case 'status':
                if (worker.first) this.onStatus(message.text, message.step, message.detail);
                return;
            case 'ready':
                worker.ready = true;
                if (worker.first) this._ready.resolve();
                else this.log(`[python] Python worker ${worker.name} ready in ${((Date.now() - worker.started) / 1000).toFixed(1)} s`);
                this._idleLater(worker);
                return;
            case 'failed':
                this._failed(worker, message.message);
                return;
            case 'files':
                this._applyFiles(worker, message.changes);
                return;
            case 'out': {
                const entry = this.children.get(message.id);
                if (entry) entry.child[message.stream].emit('data', message.text);
                return;
            }
            case 'exit':
                this._exit(message.id, message.code);
                return;
            case 'done':
                worker.pending = Math.max(0, worker.pending - 1);
                worker.queue.shift();
                this._idleLater(worker);
                return;
            default:
        }
    }

    _applyFiles(worker, changes) {
        this.applying = worker.name;
        try {
            for (const { path: target, data } of changes) {
                if (data === null) {
                    this.fs.rmSync(target, { recursive: true, force: true });
                } else {
                    this.fs.mkdirSync(path.dirname(target), { recursive: true });
                    this.fs.writeFileSync(target, data);
                }
            }
        } finally {
            this.applying = null;
        }
    }

    _exit(id, code) {
        const entry = this.children.get(id);
        if (!entry) return;
        this.children.delete(id);
        entry.worker.children.delete(id);
        entry.child.finish(code);
    }

    _failed(worker, message) {
        this.log(`[python] Python worker ${worker.name} failed: ${message}`);
        for (const id of worker.children) {
            const entry = this.children.get(id);
            if (entry) entry.child.fail(new Error(`Python failed to start: ${message}`));
        }
        worker.children.clear();
        if (worker.first) this._ready.reject(new Error(message));
        clearTimeout(worker.idleTimer);
        worker.handle.terminate();
        this.workers = this.workers.filter((one) => one !== worker);
    }
}

module.exports = { PythonPool, IDLE_MS };
