const { createPromptQueue, waitForPromptTool } = require('../agent/prompt-queue');
const { startMcpHttpServer } = require('../agent/mcp-http');

const words = (content) => content[0].text;

test('prompts wait, in order, until the agent asks, and are given once', async () => {
    const queue = createPromptQueue();
    queue.push({ text: 'taller', full: 'taller: post A' });
    queue.push({ text: 'wider', full: 'wider: post B' });
    expect(queue.state()).toEqual({ waiting: 2, listening: false });
    expect((await queue.take(0)).map(({ text }) => text)).toEqual(['taller', 'wider']);
    expect(await queue.take(0)).toEqual([]);
    expect(queue.state()).toEqual({ waiting: 0, listening: true });
});

test('a call waiting is answered by the next prompt; only one of several takes it', async () => {
    const queue = createPromptQueue();
    const [first, second] = [queue.take(5000), queue.take(60)];
    queue.push({ text: 'taller', full: 'taller: post A' });
    expect(await first).toHaveLength(1);
    expect(await second).toEqual([]);
});

test('a client that went away takes nothing: the prompt waits for the next call', async () => {
    const queue = createPromptQueue();
    const gone = new AbortController();
    const waiting = queue.take(5000, gone.signal);
    gone.abort();
    expect(await waiting).toEqual([]);
    queue.push({ text: 'taller', full: 'taller: post A' });
    expect(queue.state().waiting).toBe(1);
});

test('the tool gives the prompt with what was selected, says when there is none, and when it is off', async () => {
    const queue = createPromptQueue();
    let on = true;
    const tool = waitForPromptTool(queue, { enabled: () => on });
    expect(words(await tool.run({ wait_seconds: 0 }))).toMatch(/No prompt yet/);
    queue.push({ text: 'taller', full: 'taller: Timber "post A"' });
    const said = words(await tool.run({}));
    expect(said).toContain('taller');
    expect(said).toContain('Timber "post A"');
    on = false;
    expect(words(await tool.run({}))).toMatch(/not sending prompts/);
});

test('over HTTP: a hung-up wait loses no prompt, and a waiting call does not hold the server open', async () => {
    const queue = createPromptQueue();
    const server = await startMcpHttpServer({ tools: [waitForPromptTool(queue, { enabled: () => true })], token: 'secret' });
    const call = (signal) => fetch(server.url, { method: 'POST', signal, headers: {
        authorization: 'Bearer secret', 'content-type': 'application/json', accept: 'application/json, text/event-stream' },
    body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'tools/call', params: { name: 'wait_for_prompt', arguments: {} } }) });
    const until = async (check) => { while (!check()) await new Promise((resolve) => setTimeout(resolve, 5)); };

    const hangUp = new AbortController();
    const dropped = call(hangUp.signal).catch(() => 'dropped');
    await until(() => queue.state().listening);
    hangUp.abort();
    expect(await dropped).toBe('dropped');
    await new Promise((resolve) => setTimeout(resolve, 50));
    queue.push({ text: 'taller', full: 'taller: post A' });
    expect(queue.state().waiting).toBe(1);
    expect(await (await call()).text()).toContain('taller');

    const waiting = call().then((response) => response.text()).catch(() => 'closed');
    await new Promise((resolve) => setTimeout(resolve, 50));
    await server.close();
    expect(await waiting).toBe('closed');
});

test('only a server with the tool tells agents how to listen', async () => {
    const initialize = async (tools) => {
        const server = await startMcpHttpServer({ tools, token: 'secret' });
        const response = await fetch(server.url, { method: 'POST', headers: {
            authorization: 'Bearer secret', 'content-type': 'application/json', accept: 'application/json, text/event-stream' },
        body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize', params: { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'test', version: '1' } } }) });
        const said = await response.text();
        await server.close();
        return said;
    };
    expect(await initialize([waitForPromptTool(createPromptQueue(), { enabled: () => true })])).toContain('call wait_for_prompt');
    expect(await initialize([])).not.toContain('wait_for_prompt');
});
