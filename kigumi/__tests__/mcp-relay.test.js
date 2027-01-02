const { z } = require('zod');
const { MCP_INSTRUCTIONS } = require('../agent/mcp-instructions');
const { createMcpRelay } = require('../agent/mcp-relay');

test('validates calls and revokes access when disabled', async () => {
    let enabled = true;
    let ws;
    class Socket {
        constructor() { this.readyState = 1; this.send = jest.fn(); ws = this; }
        close() { this.readyState = 3; this.onclose?.(); }
    }
    const requests = [];
    const connectionMetadata = [];
    const run = jest.fn(async ({ count }) => [{ type: 'text', text: String(count) }]);
    const relay = createMcpRelay({
        settings: { get: () => enabled },
        account: () => ({ userId: () => 'alice', fetchWithToken: async (url, init) => {
            requests.push(url);
            if (url.endsWith('/ticket')) connectionMetadata.push(JSON.parse(init.body));
            return { ok: true, json: async () => url.endsWith('/mcp-sessions')
                ? { id: 'one', token: 'secret', revokeToken: 'delete-only', url: 'https://relay.test/mcp/one' } : { ticket: 'ticket' } };
        } }),
        fetch: async (url) => { requests.push(url); return { ok: true }; },
        backendUrl: 'https://relay.test', tools: () => [{ name: 'count', description: 'Count', shape: { count: z.number() }, effect: 'read', run }],
        copyText: jest.fn(), setStatus: jest.fn(), WebSocketClass: Socket,
    });
    await relay.sync();
    expect(connectionMetadata).toEqual([{ instructions: MCP_INSTRUCTIONS }]);
    const message = (id, method, params) => ws.onmessage({ data: JSON.stringify({ v: 1, id, method, params, deadline: Date.now() + 10000 }) });
    message('list', 'tools/list', {});
    message('bad', 'tools/call', { name: 'count', arguments: { count: 'wrong' } });
    message('ok', 'tools/call', { name: 'count', arguments: { count: 2 } });
    await new Promise(resolve => setImmediate(resolve));
    const replies = ws.send.mock.calls.map(([value]) => JSON.parse(value));
    expect(replies[0].result.tools[0].inputSchema.properties.count.type).toBe('number');
    expect(replies[1].error).toBeTruthy();
    expect(replies[2].result.content[0].text).toBe('2');
    expect(run).toHaveBeenCalledTimes(1);
    enabled = false;
    await relay.sync();
    expect(ws.readyState).toBe(3);
    expect(requests.at(-1)).toMatch(/revoke$/);
    expect(relay.controls.state().url).toBeNull();
});


test('disabling aborts setup immediately and never opens a late socket', async () => {
    let enabled = true;
    let signal;
    let finish;
    const Socket = jest.fn();
    const revoke = jest.fn(async () => ({ ok: true }));
    const relay = createMcpRelay({
        settings: { get: () => enabled }, account: () => ({ userId: () => 'alice', fetchWithToken: (_url, init) => {
            signal = init.signal;
            return new Promise(resolve => { finish = resolve; });
        } }), backendUrl: 'https://relay.test', tools: () => [], copyText() {}, setStatus() {},
        WebSocketClass: Socket, fetch: revoke,
    });
    const starting = relay.sync();
    enabled = false;
    await relay.sync();
    expect(signal.aborted).toBe(true);
    finish({ ok: true, json: async () => ({ id: 'late', revokeToken: 'delete-only' }) });
    await starting;
    expect(Socket).not.toHaveBeenCalled();
    expect(revoke).toHaveBeenCalledWith('https://relay.test/mcp/late/revoke', expect.anything());
});

test('retains failed revocations across reloads without account access', async () => {
    jest.useFakeTimers();
    const values = { 'kigumi.mcp.revocations': JSON.stringify([['old', 'delete-only']]) };
    const storage = { getItem: key => values[key], setItem: (key, value) => { values[key] = value; } };
    const fetcher = jest.fn().mockRejectedValueOnce(new Error('offline')).mockResolvedValue({ ok: true });
    const relay = createMcpRelay({ settings: { get: () => false }, account: () => ({ userId: () => null, fetchWithToken: () => { throw new Error('signed out'); } }),
        backendUrl: 'https://relay.test', tools: () => [], copyText() {}, setStatus() {}, WebSocketClass: class {},
        storage, fetch: fetcher });
    await relay.sync();
    expect(JSON.parse(values['kigumi.mcp.revocations'])).toEqual([['old', 'delete-only']]);
    await jest.advanceTimersByTimeAsync(5000);
    expect(JSON.parse(values['kigumi.mcp.revocations'])).toEqual([]);
    jest.useRealTimers();
});


test('switching accounts revokes the old relay without an intermediate sign-out', async () => {
    let user = 'alice';
    const sockets = [];
    const revocations = [];
    class Socket {
        constructor() { this.readyState = 1; sockets.push(this); }
        close() { this.readyState = 3; }
    }
    const relay = createMcpRelay({ settings: { get: () => true },
        account: () => ({ userId: () => user, fetchWithToken: async url => ({ ok: true,
            json: async () => url.endsWith('/mcp-sessions') ? { id: user, revokeToken: `delete-${user}`, url: `https://relay.test/mcp/${user}` } : { ticket: 't' } }) }),
        backendUrl: 'https://relay.test', tools: () => [], copyText() {}, setStatus() {}, WebSocketClass: Socket,
        fetch: async (url, init) => { revocations.push([url, init.headers.Authorization]); return { ok: true }; },
    });
    await relay.sync();
    user = 'bob';
    const switched = relay.sync();
    expect(sockets[0].readyState).toBe(3);
    await switched;
    expect(revocations).toContainEqual(['https://relay.test/mcp/alice/revoke', 'Bearer delete-alice']);
    expect(relay.controls.state().url).toBe('https://relay.test/mcp/bob');
});


describe('keeping the session across reloads', () => {
    const settle = () => new Promise(resolve => setImmediate(resolve));
    /** One browser tab and its relay backend; `load()` starts the page's relay again, as a reload does. */
    function tab({ kept = {}, claimSession } = {}) {
        const page = { user: 'alice', enabled: true, kept, created: 0, revoked: [], sockets: [], gone: new Set(), setStatus: jest.fn(), copyText: jest.fn(), ticketStatus: null,
            shared: { url: null, agents: [] }, disconnected: [], disconnectStatus: null };
        class Socket {
            constructor(url) { this.url = url; this.readyState = 1; page.sockets.push(this); }
            send() {}
            close() { this.readyState = 3; }
        }
        const respond = (status, value) => ({ ok: status === 200, status, json: async () => value });
        page.load = () => createMcpRelay({
            settings: { get: () => page.enabled },
            account: () => ({ userId: () => page.user, fetchWithToken: async (url, init) => {
                if (url.endsWith('/mcp-agents')) return respond(200, page.shared);
                if (init.method === 'DELETE') {
                    if (page.disconnectStatus) return respond(page.disconnectStatus);
                    const id = url.split('/').at(-1);
                    page.disconnected.push(id);
                    page.shared = { ...page.shared, agents: page.shared.agents.filter(agent => encodeURIComponent(agent.id) !== id) };
                    return respond(200, { ok: true });
                }
                if (url.endsWith('/mcp-sessions')) {
                    const id = `s${++page.created}`;
                    return respond(200, { id, token: `t-${id}`, revokeToken: `r-${id}`, url: `https://relay.test/mcp/${id}` });
                }
                if (page.ticketStatus) return respond(page.ticketStatus);
                return page.gone.has(url.split('/').at(-2)) ? respond(410) : respond(200, { ticket: 'ticket' });
            } }),
            fetch: async url => { page.revoked.push(url.split('/').at(-2)); return { ok: true }; },
            tabStorage: { getItem: key => kept[key] ?? null, setItem: (key, value) => { kept[key] = value; }, removeItem: key => { delete kept[key]; } },
            backendUrl: 'https://relay.test', tools: () => [], copyText: page.copyText, setStatus: page.setStatus, WebSocketClass: Socket,
            ...(claimSession ? { claimSession } : {}),
        });
        return page;
    }

    test('a reload reconnects to the same session once the account has signed in', async () => {
        const page = tab();
        await page.load().sync();
        page.user = null;
        const reloaded = page.load();
        await reloaded.sync();
        page.user = 'alice';
        await reloaded.sync();
        expect(reloaded.controls.state().url).toBe('https://relay.test/mcp/s1');
        expect(page.sockets).toHaveLength(2);
        expect(page.created).toBe(1);
        expect(page.revoked).toEqual([]);
    });

    test('an expired session is replaced, with a warning', async () => {
        const page = tab();
        await page.load().sync();
        page.gone.add('s1');
        const reloaded = page.load();
        await reloaded.sync();
        expect(reloaded.controls.state().url).toBe('https://relay.test/mcp/s2');
        expect(page.setStatus).toHaveBeenCalledWith('warning', expect.stringContaining('new MCP address'));
    });

    test('the shared address is copied without a token, and the tab\'s own when asked for', async () => {
        const page = tab();
        page.shared = { url: 'https://mcp.test/mcp', agents: [{ id: 'g1', name: 'Claude Code', allowed: 1 }] };
        const relay = page.load();
        await relay.sync();
        page.sockets[0].onopen();
        expect(relay.controls.state().shared).toEqual({ url: 'https://mcp.test/mcp', agents: [{ id: 'g1', name: 'Claude Code' }] });
        relay.controls.copySetup('claude-code');
        expect(page.copyText).toHaveBeenLastCalledWith('claude mcp add --transport http kigumi https://mcp.test/mcp');
        relay.controls.copySetup('claude-code', { ownAddress: true });
        expect(page.copyText).toHaveBeenLastCalledWith(expect.stringContaining('https://relay.test/mcp/s1 --header "Authorization: Bearer t-s1"'));
        page.enabled = false;
        await relay.sync();
        expect(relay.controls.state().shared).toBeNull();
    });

    test('a backend with no shared address leaves the tab its own', async () => {
        const page = tab();
        const relay = page.load();
        await relay.sync();
        expect(relay.controls.state().shared).toBeNull();
        relay.controls.copySetup('claude-code');
        expect(page.copyText).toHaveBeenLastCalledWith(expect.stringContaining('Bearer t-s1'));
    });

    test('the agents are read again on coming back to the tab, and after disconnecting one', async () => {
        const page = tab();
        page.shared = { url: 'https://mcp.test/mcp', agents: [] };
        const relay = page.load();
        await relay.sync();
        const changes = jest.fn();
        relay.controls.onChange(changes);
        page.shared = { ...page.shared, agents: [{ id: 'g/1', name: 'Codex' }] };
        relay.setTab({ focused: true });
        await settle();
        expect(changes).toHaveBeenLastCalledWith(expect.objectContaining({ shared: expect.objectContaining({ agents: [{ id: 'g/1', name: 'Codex' }] }) }));
        changes.mockClear();
        relay.setTab({ focused: false });
        relay.setTab({ focused: true });
        await settle();
        expect(changes).not.toHaveBeenCalled();
        await relay.controls.disconnectAgent('g/1');
        expect(page.disconnected).toEqual(['g%2F1']);
        expect(relay.controls.state().shared.agents).toEqual([]);
    });

    test('a failed disconnect says so and keeps the agent listed', async () => {
        const page = tab();
        page.shared = { url: 'https://mcp.test/mcp', agents: [{ id: 'g1', name: 'Codex' }] };
        const relay = page.load();
        await relay.sync();
        page.disconnectStatus = 503;
        const changes = jest.fn();
        relay.controls.onChange(changes);
        await relay.controls.disconnectAgent('g1');
        expect(page.setStatus).toHaveBeenCalledWith('warning', expect.stringContaining('still connected'));
        expect(changes).toHaveBeenCalled();
        expect(relay.controls.state().shared.agents).toHaveLength(1);
    });

    test('a duplicated tab gets its own session and leaves the original alone', async () => {
        const page = tab();
        await page.load().sync();
        const copy = tab({ kept: { ...page.kept }, claimSession: async () => false });
        copy.created = 1;
        const relay = copy.load();
        await relay.sync();
        expect(relay.controls.state().url).toBe('https://relay.test/mcp/s2');
        expect(copy.revoked).toEqual([]);
    });

    test.each([['another account', { user: 'bob' }], ['MCP off', { enabled: false }]])('a reload with %s revokes the kept session', async (_name, change) => {
        const page = tab();
        await page.load().sync();
        Object.assign(page, change);
        await page.load().sync();
        await settle();
        expect(page.revoked).toEqual(['s1']);
        expect(JSON.stringify(page.kept)).not.toContain('t-s1');
    });

    test("the relay's hourly ping is answered and leaves the tab connected", async () => {
        const page = tab();
        const relay = page.load();
        await relay.sync();
        const [socket] = page.sockets;
        socket.send = jest.fn();
        socket.onmessage({ data: JSON.stringify({ v: 1, id: 'check', method: 'ping', deadline: Date.now() + 1000 }) });
        await settle();
        expect(JSON.parse(socket.send.mock.calls[0][0])).toMatchObject({ v: 1, id: 'check', error: expect.any(String) });
        expect(relay.controls.state().running).toBe(true);
    });

    test('the relay is told the open project and whether the user is in the tab, on connecting and on each change', async () => {
        const page = tab();
        const relay = page.load();
        relay.setTab({ project: 'Table' });
        await relay.sync();
        const [socket] = page.sockets;
        socket.send = jest.fn();
        socket.onopen();
        relay.setTab({ focused: true });
        relay.setTab({ project: null });
        expect(socket.send.mock.calls.map(([sent]) => JSON.parse(sent))).toEqual([
            { focused: false, project: 'Table' }, { focused: true, project: 'Table' }, { focused: true, project: null },
        ].map((params) => ({ v: 1, method: 'tab/state', params })));
    });

    test('a failed reconnect is retried on the same session, waiting longer each time', async () => {
        const page = tab();
        await page.load().sync();
        jest.useFakeTimers();
        try {
            page.ticketStatus = 503;
            const reloaded = page.load();
            await reloaded.sync();
            await jest.advanceTimersByTimeAsync(3000);
            page.ticketStatus = null;
            await jest.advanceTimersByTimeAsync(5000);
            expect(page.sockets).toHaveLength(1);
            await jest.advanceTimersByTimeAsync(1000);
            expect(page.sockets).toHaveLength(2);
            expect(reloaded.controls.state().url).toBe('https://relay.test/mcp/s1');
        } finally { jest.useRealTimers(); }
    });
});
