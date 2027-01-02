/** Connect browser tools to the Cloudflare MCP relay. */
const { z } = require('zod');
const { MCP_INSTRUCTIONS } = require('./mcp-instructions');
const { MCP_CLIENTS, mcpSetupText, sharedSetupText } = require('./mcp-setup');
const { listedTool } = require('./mcp-tool-list');

const SESSION_KEY = 'kigumi.mcp.session';
const FIRST_RETRY_MS = 3000;
const LAST_RETRY_MS = 60000;

/**
 * Connect the shared tools to the relay while `mcp.enabled` is on.
 * `tabStorage` keeps the relay session across reloads of one tab. `claimSession(id)` resolves to
 * whether this tab may use that session, false when another tab holds it.
 */
function createMcpRelay({ settings, account, backendUrl, tools, copyText, setStatus, WebSocketClass = WebSocket, fetch: fetcher = (...args) => fetch(...args), storage = null,
    tabStorage = null, claimSession = async () => true }) {
    let session = null;
    let owner = null;
    let socket = null;
    let error = null;
    let generation = 0;
    let reconnect = null;
    let retryMs = FIRST_RETRY_MS;
    let connecting = null;
    let controller = null;
    let cleanup = null;
    let retryCleanup = null;
    const pendingRevocations = new Map();
    const saveRevocations = () => storage?.setItem('kigumi.mcp.revocations', JSON.stringify([...pendingRevocations]));
    let calls = Promise.resolve();
    let tab = { focused: false, project: null };
    // The address every tab of the account shares ({ url, agents: [{ id, name }] }), or null where the backend has none.
    let shared = null;
    /** Tell the relay which project is open, and whether the user is in this tab now. */
    function reportTab() {
        if (socket?.readyState === 1) socket.send(JSON.stringify({ v: 1, method: 'tab/state', params: tab }));
    }
    const listeners = new Set();
    const state = () => ({ enabled: settings.get('mcp.enabled', false) === true, running: socket?.readyState === 1,
        url: session?.url || null, error, clients: [], setups: MCP_CLIENTS, shared });
    const notify = () => { for (const listener of listeners) listener(state()); };
    async function request(path, signal, body, method = 'POST') {
        const response = await account().fetchWithToken(`${backendUrl}${path}`, {
            method, ...(body ? { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) } : {}),
            signal: AbortSignal.any([AbortSignal.timeout(10000), ...(signal ? [signal] : [])]),
        });
        if (!response.ok) {
            throw Object.assign(new Error(`MCP relay: HTTP ${response.status}. Sign in to Kigumi to connect.`), { status: response.status });
        }
        return response.json();
    }
    /** Learn the shared address and the agents allowed to use it, keeping what is known when that fails. */
    async function loadShared() {
        const epoch = generation;
        const answer = await request('/mcp-agents', controller?.signal, null, 'GET').catch(() => null);
        if (!answer || epoch !== generation) return;
        const next = answer.url ? { url: answer.url, agents: answer.agents.map(({ id, name }) => ({ id, name })) } : null;
        if (JSON.stringify(next) === JSON.stringify(shared)) return;
        shared = next;
        if (state().running) notify();
    }
    /** Return the session kept from before a reload, with its owner, or null. */
    function savedSession() {
        try { return JSON.parse(tabStorage?.getItem(SESSION_KEY) || 'null'); } catch { return null; }
    }
    function forgetSession() {
        session = null;
        tabStorage?.removeItem(SESSION_KEY);
    }
    /** Take up the session kept from before a reload, unless another tab holds it. */
    async function restoreSession(epoch) {
        const saved = savedSession();
        const claimed = await claimSession(saved.id);
        if (epoch !== generation) return;
        if (claimed) session = saved;
        else forgetSession();
    }
    /** Return a ticket to connect to the session, or null when the relay no longer has it. */
    async function requestTicket(signal) {
        try {
            return (await request(`/mcp-sessions/${session.id}/ticket`, signal, { instructions: MCP_INSTRUCTIONS })).ticket;
        } catch (failure) {
            if ([403, 404, 410].includes(failure.status)) return null;
            throw failure;
        }
    }
    function retryLater() {
        clearTimeout(reconnect);
        reconnect = setTimeout(() => sync(), retryMs);
        retryMs = Math.min(retryMs * 2, LAST_RETRY_MS);
    }
    function rememberRevocation(old) {
        pendingRevocations.set(old.id, old.revokeToken);
        saveRevocations();
    }
    function revokePending() {
        if (cleanup) return cleanup;
        for (const [id, token] of JSON.parse(storage?.getItem('kigumi.mcp.revocations') || '[]')) pendingRevocations.set(id, token);
        clearTimeout(retryCleanup);
        cleanup = (async () => {
            for (const [id, token] of pendingRevocations) {
                try {
                    const response = await fetcher(`${backendUrl}/mcp/${id}/revoke`, {
                        method: 'POST', headers: { Authorization: `Bearer ${token}` }, signal: AbortSignal.timeout(10000),
                    });
                    if (!response.ok && response.status !== 410) throw new Error(`HTTP ${response.status}`);
                    pendingRevocations.delete(id);
                    saveRevocations();
                } catch (failure) {
                    error = `MCP stopped locally; server revocation will retry: ${failure.message}`;
                }
            }
        })().finally(() => {
            cleanup = null;
            if (pendingRevocations.size) retryCleanup = setTimeout(() => void revokePending(), 5000);
            notify();
        });
        return cleanup;
    }
    function stop() {
        generation++;
        controller?.abort();
        controller = null;
        connecting = null;
        shared = null;
        clearTimeout(reconnect);
        retryMs = FIRST_RETRY_MS;
        // While MCP is on, a kept session waits for its account to finish signing in.
        const user = account().userId();
        const saved = savedSession();
        const unwanted = saved && (!state().enabled || (user && saved.owner !== user));
        const old = session || (unwanted ? saved : null);
        if (old) {
            rememberRevocation(old);
            forgetSession();
        }
        const oldSocket = socket;
        socket = null;
        oldSocket?.close();
        error = null;
        notify();
        return revokePending();
    }
    async function connect(epoch, signal) {
        const learned = loadShared();
        if (!session && savedSession()) await restoreSession(epoch);
        if (epoch !== generation) return;
        let ticket = session && await requestTicket(signal);
        if (epoch !== generation) return;
        if (!ticket) {
            if (session) setStatus('warning', 'This tab has a new MCP address. Agents set up with its old one need the new setup.');
            forgetSession();
            const created = await request('/mcp-sessions', signal);
            if (epoch !== generation) {
                rememberRevocation(created);
                void revokePending();
                return;
            }
            session = { ...created, owner };
            tabStorage?.setItem(SESSION_KEY, JSON.stringify(session));
            void claimSession(session.id);
            ticket = await requestTicket(signal);
            if (epoch !== generation) return;
            if (!ticket) throw new Error('MCP relay: the new session was refused');
        }
        await learned;
        if (epoch !== generation) return;
        const url = new URL(`${session.url}/connect`);
        url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
        url.searchParams.set('ticket', ticket);
        const ws = socket = new WebSocketClass(url.href);
        ws.onopen = () => { error = null; retryMs = FIRST_RETRY_MS; reportTab(); notify(); };
        ws.onmessage = ({ data }) => {
            calls = calls.then(async () => {
                const message = JSON.parse(data);
                if (message.v !== 1 || typeof message.id !== 'string') throw new Error('Invalid relay message');
                let reply;
                try {
                    if (owner !== account().userId() || epoch !== generation || ws !== socket || Date.now() > message.deadline) throw new Error('Call expired');
                    const available = tools();
                    if (message.method === 'tools/list') {
                        reply = { tools: available.map(listedTool) };
                    } else if (message.method === 'tools/call') {
                        const tool = available.find(tool => tool.name === message.params?.name);
                        if (!tool) throw new Error('Unknown tool');
                        const args = z.object(tool.shape).parse(message.params.arguments || {});
                        try { reply = { content: await tool.run(args) }; }
                        catch (failure) { reply = { isError: true, content: [{ type: 'text', text: failure.message || String(failure) }] }; }
                    } else throw new Error('Unknown relay method');
                    if (ws.readyState === 1) ws.send(JSON.stringify({ v: 1, id: message.id, result: reply }));
                } catch (failure) {
                    if (ws.readyState === 1) ws.send(JSON.stringify({ v: 1, id: message.id, error: failure.message }));
                }
            }).catch(() => ws.close());
        };
        ws.onerror = () => { error = 'MCP connection failed'; notify(); };
        ws.onclose = () => {
            if (epoch !== generation || socket !== ws) return;
            socket = null;
            error = 'MCP disconnected; reconnecting';
            notify();
            retryLater();
        };
    }
    function sync() {
        const currentOwner = account().userId();
        if (owner !== currentOwner) {
            void stop();
            owner = currentOwner;
        }
        if (!currentOwner || !state().enabled) return stop();
        void revokePending();
        if (socket || connecting) return connecting || Promise.resolve();
        clearTimeout(reconnect);
        const epoch = generation;
        controller = new AbortController();
        const work = connect(epoch, controller.signal).catch(failure => {
            if (epoch !== generation) return;
            error = failure.message;
            retryLater();
        }).finally(() => {
            if (connecting === work) connecting = null;
            notify();
        });
        connecting = work;
        return work;
    }
    return {
        sync,
        /** Note a change to `focused` (whether the user is in this tab) or `project` (the open project's name, or null). */
        setTab(change) {
            // Back from another page, perhaps the one that allows an agent.
            if (change.focused && !tab.focused && state().running) void loadShared();
            tab = { ...tab, ...change };
            reportTab();
        },
        controls: {
            state,
            onChange(listener) { listeners.add(listener); return { dispose: () => listeners.delete(listener) }; },
            /** Copy the setup for `clientId`: with the shared address, or this tab's own when `ownAddress` or there is no other. */
            copySetup(clientId, { ownAddress = false } = {}) {
                if (!session || !state().running) { setStatus('warning', 'Connect MCP first.'); return; }
                const text = shared && !ownAddress ? sharedSetupText(clientId, shared.url) : mcpSetupText(clientId, session.url, session.token);
                if (text) copyText(text);
            },
            /** End the access of the agent `id`, one of `shared.agents`. */
            async disconnectAgent(id) {
                try {
                    await request(`/mcp-agents/${encodeURIComponent(id)}`, null, null, 'DELETE');
                } catch (failure) {
                    setStatus('warning', `The agent is still connected: ${failure.message}`);
                    notify();
                }
                await loadShared();
            },
        },
    };
}
module.exports = { createMcpRelay };
