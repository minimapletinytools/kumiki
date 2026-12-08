/**
 * The core's side of the app shell (webview/shell/): panels, center tabs and
 * the quick pick, kept in step with the shell page over a transport. Each panel
 * is a surface (see ../host.js). Host-neutral: a host supplies the transport.
 *
 * Core → shell: shell:state, panel:message, quickpick:show
 * Shell → core: shell:ready, shell:command, tab:activate, tab:close, layout:toggle,
 *               panel:message, panel:state, panel:loaded, quickpick:result
 */

const { TabList } = require('./tab-list');
const { panelType } = require('./panel-registry');

class PanelSurface {
    constructor(connection, { id, type, title, filePath }) {
        this.connection = connection;
        this.id = id;
        this.type = type;
        this.slot = panelType(type).slot;
        this.filePath = filePath || null;
        this.url = null;
        this.state = undefined;
        this.loads = 0;
        this._title = title || '';
        this._messageListeners = new Set();
        this._disposeListeners = new Set();
        this._disposed = false;
    }

    // `kind` is what hosts and tests used before panels had types.
    get kind() { return this.type; }

    get title() { return this._title; }

    set title(value) {
        this._title = value;
        if (this.slot === 'center') {
            this.connection.tabs.update(this.id, { title: value });
        }
        this.connection.pushState();
    }

    get visible() { return this.connection.isShowing(this); }
    get active() { return this.visible && this.connection.isFocused(); }
    get cspSource() { return this.connection.pages.cspSource; }

    resourceUri(absPath) {
        return this.connection.pages.resourceUri(absPath);
    }

    setHtml(html) {
        this.connection.pages.release(this.url);
        this.loadUrl(this.connection.pages.serve(html));
    }

    loadUrl(url) {
        this.url = url;
        this.loads = 0;
        this.connection.pushState();
    }

    postMessage(message) {
        if (this._disposed) {
            return Promise.resolve(false);
        }
        this.connection.send({ type: 'panel:message', id: this.id, message });
        return Promise.resolve(true);
    }

    onMessage(callback) {
        this._messageListeners.add(callback);
        return { dispose: () => this._messageListeners.delete(callback) };
    }

    onDispose(callback) {
        this._disposeListeners.add(callback);
        return { dispose: () => this._disposeListeners.delete(callback) };
    }

    deliver(message) {
        for (const listener of [...this._messageListeners]) {
            listener(message);
        }
    }

    reveal() {
        this.connection.activate(this.id);
    }

    dispose() {
        this.connection.closePanel(this.id);
    }

    // The shell finished loading this panel's page.
    _loaded() {
        this.loads += 1;
        // A page loaded again (the shell reloaded) starts empty; have its owner redraw it.
        if (this.loads > 1 && panelType(this.type).redrawAfterReload) {
            this.deliver({ type: 'requestRefresh' });
        }
    }

    _destroyed() {
        if (this._disposed) {
            return;
        }
        this._disposed = true;
        this.connection.pages.release(this.url);
        for (const listener of [...this._disposeListeners]) {
            listener();
        }
    }
}

class ShellConnection {
    /**
     * @param {object} options
     * @param {{send: (message: object) => void, onMessage: (callback: (message: object) => void) => void}} options.transport
     * @param {import('./page-store').PageStore} options.pages
     * @param {() => object} [options.status]  extra state for the shell page
     * @param {(command: string, ...args: any[]) => void} [options.onCommand]
     * @param {() => boolean} [options.isFocused]
     * @param {(line: string) => void} [options.log]
     */
    constructor({ transport, pages, status = () => ({}), onCommand = () => {}, isFocused = () => true, log = () => {}, closeRequest = null }) {
        this.transport = transport;
        this.pages = pages;
        this.status = status;
        this.onCommand = onCommand;
        this.isFocused = isFocused;
        this.log = log;
        this.closeRequest = closeRequest;
        this.panels = new Map();
        this.tabs = new TabList();
        this.sides = { left: null, bottom: null, right: null };
        // The layout, as data: whether each side slot is shown. A hidden side keeps its panel,
        // and what that panel holds (the agent's conversation, the explorer's state).
        this.layout = { left: true, bottom: true, right: true };
        // What the shell is laid out for, from its shell:ready: 'desktop', or 'phone', which shows one
        // file at a time.
        this.formFactor = 'desktop';
        this._changeListeners = new Set();
        this.nextPanel = 1;
        this.pendingPicks = new Map();
        this.nextPick = 1;
        transport.onMessage((message) => this.receive(message));
    }

    send(message) {
        this.transport.send(message);
    }

    createPanel(type, { title, filePath } = {}) {
        const id = `${type}-${this.nextPanel++}`;
        const panel = new PanelSurface(this, { id, type, title, filePath });
        this.panels.set(id, panel);
        if (panel.slot === 'center') {
            if (this.formFactor === 'phone') {
                for (const tab of [...this.tabs.tabs]) this.closePanel(tab.id);
            }
            this.tabs.add(id, { title: panel.title, kind: type });
        } else {
            const previous = this.sides[panel.slot];
            this.sides[panel.slot] = id;
            if (previous) this.closePanel(previous);
        }
        this.pushState();
        return panel;
    }

    findPanel(predicate) {
        for (const panel of this.panels.values()) {
            if (predicate(panel)) return panel;
        }
        return null;
    }

    get activePanel() {
        return this.tabs.activeId ? this.panels.get(this.tabs.activeId) : null;
    }

    isShowing(panel) {
        return panel.slot === 'center' ? this.tabs.activeId === panel.id : this.layout[panel.slot];
    }

    /** Called after any change to what is open or showing. */
    onDidChange(callback) {
        this._changeListeners.add(callback);
        return { dispose: () => this._changeListeners.delete(callback) };
    }

    /** Show or hide a side slot, keeping its panel. */
    setSideShown(side, shown) {
        if (!(side in this.layout) || this.layout[side] === Boolean(shown)) {
            return;
        }
        this.layout[side] = Boolean(shown);
        this.pushState();
    }

    activate(id) {
        const panel = this.panels.get(id);
        if (!panel) {
            return;
        }
        if (panel.slot === 'center') {
            this.tabs.activate(id);
        } else {
            this.layout[panel.slot] = true;
        }
        this.pushState();
    }

    closePanel(id) {
        const panel = this.panels.get(id);
        if (!panel) {
            return;
        }
        this.panels.delete(id);
        this.tabs.remove(id);
        if (this.sides[panel.slot] === id) this.sides[panel.slot] = null;
        panel._destroyed();
        this.pushState();
    }

    pushState() {
        const ordered = [
            this.sides.left,
            ...this.tabs.tabs.map((tab) => tab.id),
            this.sides.bottom,
            this.sides.right,
        ].filter(Boolean).map((id) => this.panels.get(id)).filter(Boolean);
        this.send({
            type: 'shell:state',
            activeId: this.tabs.activeId,
            layout: { ...this.layout },
            panels: ordered.map((panel) => ({
                id: panel.id,
                type: panel.type,
                slot: panel.slot,
                icon: panelType(panel.type).icon,
                title: panel.title,
                filePath: panel.filePath,
                url: panel.url,
                state: panel.state,
            })),
            ...this.status(),
        });
        for (const listener of [...this._changeListeners]) {
            listener();
        }
    }

    // Shows the quick pick; resolves with the chosen item, or undefined.
    pick(items, placeholder) {
        const requestId = this.nextPick++;
        return new Promise((resolve) => {
            this.pendingPicks.set(requestId, { items, resolve });
            this.send({
                type: 'quickpick:show',
                requestId,
                placeholder: placeholder || '',
                items: items.map(({ label, description, detail, separator }) => ({ label, description, detail, separator: !!separator })),
            });
        });
    }

    // Asks a yes/no question in the shell, with an optional warning in red; resolves true for yes.
    // `copy` ({label, text, done, write}): a button that hands `text` to `write` (the host's clipboard).
    confirm({ message, detail, warning, action, cancel, copy } = {}) {
        const requestId = this.nextPick++;
        const copies = copy && copy.text && typeof copy.write === 'function' ? copy : null;
        return new Promise((resolve) => {
            this.pendingPicks.set(requestId, { confirm: true, resolve, copy: copies });
            this.send({ type: 'confirm:show', requestId, message: message || '', detail: detail || '', warning: warning || '',
                action: action || 'OK', cancel: cancel || 'Cancel',
                ...(copies ? { copy: { label: copies.label, done: copies.done || copies.label } } : {}) });
        });
    }

    // Shows the quick pick as a text box; resolves with what was typed, or undefined.
    ask({ prompt, value } = {}) {
        const requestId = this.nextPick++;
        return new Promise((resolve) => {
            this.pendingPicks.set(requestId, { ask: true, resolve });
            this.send({ type: 'quickpick:show', requestId, input: true, prompt: prompt || '', value: value || '', items: [] });
        });
    }

    receive(message) {
        if (!message || typeof message.type !== 'string') {
            return;
        }
        const panel = message.id ? this.panels.get(message.id) : null;
        switch (message.type) {
            case 'shell:ready':
                this.formFactor = message.layout === 'phone' ? 'phone' : 'desktop';
                this.pushState();
                break;
            case 'shell:command':
                this.onCommand(message.command, ...(message.args || []));
                break;
            case 'tab:activate':
                this.activate(message.id);
                break;
            case 'layout:toggle':
                this.setSideShown(message.side, !this.layout[message.side]);
                break;
            case 'tab:close':
                if (this.closeRequest) {
                    Promise.resolve(this.closeRequest(message.id)).then((shouldClose) => {
                        if (shouldClose !== false) this.closePanel(message.id);
                    });
                } else {
                    this.closePanel(message.id);
                }
                break;
            case 'panel:message':
                if (panel) panel.deliver(message.message);
                break;
            case 'panel:state':
                if (panel) panel.state = message.state;
                break;
            case 'panel:loaded':
                if (panel) panel._loaded();
                break;
            case 'confirm:copy': {
                const pending = this.pendingPicks.get(message.requestId);
                if (pending && pending.copy) Promise.resolve(pending.copy.write(pending.copy.text)).catch(() => {});
                break;
            }
            case 'confirm:result': {
                const pending = this.pendingPicks.get(message.requestId);
                if (pending) {
                    this.pendingPicks.delete(message.requestId);
                    pending.resolve(message.ok === true);
                }
                break;
            }
            case 'quickpick:result': {
                const pending = this.pendingPicks.get(message.requestId);
                if (pending) {
                    this.pendingPicks.delete(message.requestId);
                    if (pending.ask) pending.resolve(typeof message.text === 'string' ? message.text : undefined);
                    else pending.resolve(Number.isInteger(message.index) ? pending.items[message.index] : undefined);
                }
                break;
            }
            default:
                this.log(`[shell] ignored message ${message.type}`);
        }
    }

    dispose() {
        for (const panel of [...this.panels.values()]) {
            panel._destroyed();
        }
        this.panels.clear();
        this._changeListeners.clear();
        for (const pending of this.pendingPicks.values()) {
            pending.resolve(undefined);
        }
        this.pendingPicks.clear();
    }
}

module.exports = { ShellConnection, PanelSurface };
