const fs = require('fs');
const os = require('os');
const path = require('path');

const { createPanelDirectory } = require('../agent/panel-directory');
const { createKigumiTools } = require('../agent/tools');
const { viewFrames, checkFrameTool, describeTool, describeFrameTool, drawingsTool, measureTool } = require('../agent/frames');
const { sharedTools, agentTools, viewHost } = require('../agent/agent');
const { startMcpHttpServer } = require('../agent/mcp-http');
const { MCP_CLIENTS, mcpSetupText, sharedSetupText } = require('../agent/mcp-setup');

function view(filePath, { active = false, visible = true, description = {}, patternName = null } = {}) {
    return {
        filePath,
        slotName: patternName ? `pattern-${patternName}` : 'main',
        patternName,
        isDisposed: false,
        panel: { title: path.basename(filePath), active, visible },
        describePanel: async () => ({ kind: 'viewer', ...description }),
    };
}

function directory({ views = [], hostPanels = [], describeHost = async () => null, root = null } = {}) {
    return createPanelDirectory({
        views: () => views,
        host: {
            listPanels: () => hostPanels,
            describePanel: describeHost,
            workspaceRootFor: (filePath) => (root && filePath.startsWith(root) ? root : null),
        },
    });
}

describe('the panel directory', () => {
    test('lists the views, then the host\'s own panels', () => {
        const panels = directory({
            views: [{ id: 'viewer:/a.py', session: view('/a.py') }],
            hostPanels: [{ id: 'tab:2', kind: 'editor', title: 'a.py', central: true }],
        });

        expect(panels.list().map((panel) => [panel.id, panel.kind])).toEqual([
            ['viewer:/a.py', 'viewer'], ['tab:2', 'editor'],
        ]);
    });

    test('the active panel is the main one with focus, else the main one showing, never a side one', () => {
        const unfocused = directory({
            views: [{ id: 'viewer:/a.py', session: view('/a.py', { visible: false }) }],
            hostPanels: [
                { id: 'tab:1', kind: 'explorer', active: true, visible: true, central: false },
                { id: 'tab:2', kind: 'editor', active: false, visible: true, central: true },
            ],
        });
        expect(unfocused.active().id).toBe('tab:2');

        const focused = directory({
            views: [{ id: 'viewer:/a.py', session: view('/a.py', { active: true }) }],
        });
        expect(focused.active().id).toBe('viewer:/a.py');
    });

    test('describes a view through its session, and anything else through the host', async () => {
        const panels = directory({
            views: [{ id: 'viewer:/a.py', session: view('/a.py', { active: true, description: { view: '3d' } }) }],
            hostPanels: [{ id: 'tab:2', kind: 'editor', central: true }],
            describeHost: async (id) => (id === 'tab:2' ? { kind: 'editor', filePath: '/a.py' } : null),
        });

        expect(await panels.describe()).toEqual({ id: 'viewer:/a.py', kind: 'viewer', view: '3d' });
        expect(await panels.describe('tab:2')).toEqual({ id: 'tab:2', kind: 'editor', filePath: '/a.py' });
        expect(await panels.describe('tab:9')).toBeNull();
    });
});

describe('the tools', () => {
    const textOf = (content) => JSON.parse(content[0].text);

    test('every agent gets the view tools, check_frame, kumiki_api and kumiki_source; the built-in one also files and a to-do list', () => {
        const host = viewHost({ panels: directory(), run: async () => ({}), files: { root: () => '/p' }, kumikiApi: async () => '{}' });
        const shared = sharedTools(host).map((tool) => tool.name);
        const own = agentTools(host, { checkpoints: () => null }).map((tool) => tool.name);

        expect(shared).toEqual(expect.arrayContaining(['describe_panel', 'screenshot', 'check_frame', 'kumiki_api', 'kumiki_source']));
        expect(shared).not.toContain('edit_file');
        expect(own).toEqual([...shared, 'list_files', 'search_files', 'read_file', 'write_file', 'edit_file', 'update_todos']);
        // Headless: no views, so no view tools; a host whose frames can be described still has describe (and its old name).
        expect(sharedTools({ ...host, view: null, kumikiApi: null }).map((tool) => tool.name)).toEqual(['check_frame', 'describe', 'describe_frame']);
        const noDescribe = { ...host.frames, describe: undefined };
        expect(sharedTools({ ...host, frames: noDescribe, view: null, kumikiApi: null }).map((tool) => tool.name)).toEqual(['check_frame']);
    });

    test('check_frame opens the file in a view and reports that build', async () => {
        const ran = [];
        const check = checkFrameTool(viewFrames({ panels: directory(), files: { resolve: (file) => file }, run: async (id, args) => {
            ran.push([id, args.filePath]);
            return id === 'kigumi.automationOpenFileInViewer' ? { ok: true, filePath: '/p/a.py' } : { ok: true, entries: [] };
        } }));

        expect(check.effect).toBe('run');
        expect(textOf(await check.run({ file_path: '/p/a.py' }))).toEqual({ ok: true, entries: [] });
        expect(ran).toEqual([['kigumi.automationOpenFileInViewer', '/p/a.py'], ['kigumi.automationBuildReport', '/p/a.py']]);
    });

    test('describe_frame opens the file in a view and gives its timbers as YAML, or why it has none', async () => {
        const described = { ok: true, name: 'F', extent: null, groups: [['post']], note: 'Every timber touches the rest of the frame.', joints: [],
            timbers: [{ name: 'post', size: { length: 1, width: 0.1, height: 0.1 }, bottom: [0, 0, 0], top: [0, 0, 1],
                faces: { TOP: '+Z', BOTTOM: '-Z', RIGHT: '+X', LEFT: '-X', FRONT: '+Y', BACK: '-Y' }, min: [0, 0, 0], max: [1, 1, 1], touches: [], joints: [] }] };
        let answer = described;
        const ran = [];
        const describe = describeFrameTool(viewFrames({ panels: directory(), files: { resolve: (file) => file }, run: async (id, args) => {
            ran.push(id);
            return id === 'kigumi.automationOpenFileInViewer' ? { ok: true, filePath: args.filePath } : answer;
        } }));

        const yaml = (await describe.run({ file_path: '/p/a.py' }))[0].text;
        expect(ran).toEqual(['kigumi.automationOpenFileInViewer', 'kigumi.automationDescribeFrame']);
        expect(yaml).toContain('frame: F');
        expect(yaml).toContain('faces: {TOP: +Z');
        answer = { ok: false, reason: 'not-built', filePath: '/p/a.py' };
        expect(textOf(await describe.run({ file_path: '/p/a.py' }))).toEqual(answer);
    });

    test('describe with a timber asks the view for that timber\'s features; describe_frame takes no timber', async () => {
        const ran = [];
        const frames = viewFrames({ panels: directory(), files: { resolve: (file) => file }, run: async (id, args) => {
            ran.push([id, args.timber]);
            return id === 'kigumi.automationOpenFileInViewer' ? { ok: true, filePath: args.filePath }
                : { ok: true, timber: args.timber, faces: { front: 'rptw.front' }, joints: [] };
        } });

        expect(textOf(await describeTool(frames).run({ file_path: '/p/a.py', timber: 'post' }))).toMatchObject({ timber: 'post' });
        expect(ran.at(-1)).toEqual(['kigumi.automationDescribeTimber', 'post']);
        expect(Object.keys(describeFrameTool(frames).shape)).toEqual(['file_path']);
    });

    test('drawings opens a frame no view shows before listing its drawings, and goes to the one asked for', async () => {
        const ran = [];
        let shown = [];
        const panels = { list: () => shown.map((filePath) => ({ kind: 'viewer', filePath })) };
        const tool = drawingsTool(viewFrames({ panels, files: { resolve: (file) => (file.startsWith('/p/') ? file : null) }, run: async (id, args) => {
            ran.push([id, args]);
            if (id === 'kigumi.automationOpenFileInViewer') return { ok: true, filePath: args.filePath };
            if (id === 'kigumi.automationDrawings') return { ok: true, open: args.open || '3d', drawings: [{ id: 'd1', name: 'West Foot' }] };
            return { ok: true, entries: [] };
        } }));

        expect(tool.effect).toBe('run');
        expect(textOf(await tool.run({ file_path: '/p/a.py' })).drawings).toEqual([{ id: 'd1', name: 'West Foot' }]);
        expect(ran.map(([id]) => id)).toEqual(['kigumi.automationOpenFileInViewer', 'kigumi.automationBuildReport', 'kigumi.automationDrawings']);

        ran.length = 0;
        shown = ['/p/a.py'];
        expect(textOf(await tool.run({ file_path: '/p/a.py', open: 'West Foot' })).open).toBe('West Foot');
        expect(ran).toEqual([['kigumi.automationDrawings', { filePath: '/p/a.py', open: 'West Foot' }]]);

        expect(textOf(await tool.run({ file_path: '/etc/evil.py' }))).toMatchObject({ ok: false, reason: 'outside-project' });
    });

    test('measure passes the two ends and the rest to the view showing the frame, opening one first if none does', async () => {
        const ran = [];
        let shown = [];
        const panels = { list: () => shown.map((filePath) => ({ kind: 'viewer', filePath })) };
        const tool = measureTool(viewFrames({ panels, files: { resolve: (file) => (file.startsWith('/p/') ? file : null) }, run: async (id, args) => {
            ran.push([id, args]);
            if (id === 'kigumi.automationOpenFileInViewer') return { ok: true, filePath: args.filePath };
            if (id === 'kigumi.automationMeasure') return { ok: true, value: { unit: 'length', value: 2.4 } };
            return { ok: true, entries: [] };
        } }));
        const ends = { a: { timber: 'Left Post', feature: 'left' }, b: { timber: 'Right Post', feature: 'right' } };

        expect(tool.effect).toBe('run');
        expect(textOf(await tool.run({ file_path: '/p/a.py', ...ends })).value).toEqual({ unit: 'length', value: 2.4 });
        expect(ran.map(([id]) => id)).toEqual(['kigumi.automationOpenFileInViewer', 'kigumi.automationBuildReport', 'kigumi.automationMeasure']);

        ran.length = 0;
        shown = ['/p/a.py'];
        await tool.run({ ...ends, drawing: 'Plan', viewport: 'Plan', label: 'span {value}', placement: { offset: 0.05 } });
        expect(ran).toEqual([['kigumi.automationMeasure',
            { ...ends, drawing: 'Plan', viewport: 'Plan', label: 'span {value}', placement: { offset: 0.05 }, filePath: undefined }]]);

        expect(textOf(await tool.run({ file_path: '/etc/evil.py', ...ends }))).toMatchObject({ ok: false, reason: 'outside-project' });
    });

    test('check_frame takes a file in the project, relative or absolute, and refuses one outside', async () => {
        const { createProjectFiles } = require('../agent/project-files');
        const root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-sandbox-')));
        fs.writeFileSync(path.join(root, 'frame.py'), 'x = 1\n');
        const opened = [];
        const host = viewHost({ panels: directory(), files: createProjectFiles({ root: () => root }), run: async (id, args) => {
            if (id === 'kigumi.automationOpenFileInViewer') opened.push(args.filePath);
            return { ok: true, entries: [] };
        } });
        const tools = Object.fromEntries(sharedTools(host).map((tool) => [tool.name, tool]));

        await tools.check_frame.run({ file_path: 'frame.py' });
        await tools.check_frame.run({ file_path: path.join(root, 'frame.py') });
        expect(opened).toEqual([path.join(root, 'frame.py'), path.join(root, 'frame.py')]);

        expect(textOf(await tools.check_frame.run({ file_path: '/etc/evil.py' }))).toMatchObject({ ok: false, reason: 'outside-project' });
        expect(textOf(await tools.check_frame.run({ file_path: '../evil.py' }))).toMatchObject({ ok: false, reason: 'outside-project' });
        expect(opened).toHaveLength(2);
        fs.rmSync(root, { recursive: true, force: true });
    });

    test('describe_panel only looks, and lists every panel with the one it describes', async () => {
        const panels = directory({ views: [{ id: 'viewer:/a.py', session: view('/a.py', { active: true }) }] });
        const tools = createKigumiTools({ panels, run: async () => { throw new Error('no commands here'); } });
        const byName = Object.fromEntries(tools.map((tool) => [tool.name, tool]));

        expect(byName.list_panels).toBeUndefined();
        expect(byName.describe_panel.effect).toBe('read');
        const described = textOf(await byName.describe_panel.run({}));
        expect(described.active).toBe('viewer:/a.py');
        expect(described.panels).toHaveLength(1);
        expect(described.panel.kind).toBe('viewer');
    });

    test('a view tool runs its command on the view asked for, by file, or by slot for a pattern', async () => {
        const calls = [];
        const panels = directory({
            views: [
                { id: 'viewer:/a.py', session: view('/a.py', { active: true }) },
                { id: 'pattern:pattern-p', session: view('/b.py', { patternName: 'p' }) },
            ],
        });
        const tools = createKigumiTools({ panels, run: async (id, args) => { calls.push([id, args]); return { ok: true }; } });
        const camera = tools.find((tool) => tool.name === 'camera');

        await camera.run({});
        await camera.run({ panel_id: 'pattern:pattern-p', set: { position: [1, 2, 3] } });

        expect(calls).toEqual([
            ['kigumi.automationGetCameraState', { filePath: '/a.py' }],
            ['kigumi.automationSetCameraState', { slotName: 'pattern-p', filePath: '/b.py', cameraState: { position: [1, 2, 3] } }],
            ['kigumi.automationGetCameraState', { slotName: 'pattern-p', filePath: '/b.py' }],
        ]);
    });

    test('export asks the app for an STL of the whole frame unless told otherwise, with the clearance in metres', async () => {
        const calls = [];
        const panels = directory({ views: [{ id: 'viewer:/a.py', session: view('/a.py', { active: true }) }] });
        const tools = createKigumiTools({ panels, run: async (id, args) => { calls.push([id, args]); return { ok: true, downloaded: 'a.stl' }; } });
        const exportTool = tools.find((tool) => tool.name === 'export');

        expect(textOf(await exportTool.run({}))).toEqual({ ok: true, downloaded: 'a.stl' });
        await exportTool.run({ format: 'step', timber: 'post', clearance_mm: 0.2, scale: 0.5, individual: true, accessories: false });

        expect(calls).toEqual([
            ['kigumi.automationExport', { filePath: '/a.py', format: 'stl', timber: undefined, individual: false, accessories: true, clearance: 0, scale: 1 }],
            ['kigumi.automationExport', { filePath: '/a.py', format: 'step', timber: 'post', individual: true, accessories: false, clearance: 0.0002, scale: 0.5 }],
        ]);
    });

    test('with no view open, a view tool says how to open one', async () => {
        const tools = createKigumiTools({ panels: directory(), run: async () => ({}) });
        const camera = tools.find((tool) => tool.name === 'camera');

        await expect(camera.run({})).rejects.toThrow(/check_frame/);
    });

    test('a screenshot comes back as an image', async () => {
        const png = path.join(os.tmpdir(), `kigumi-agent-test-${process.pid}.png`);
        fs.writeFileSync(png, Buffer.from([0x89, 0x50, 0x4e, 0x47]));
        try {
            const panels = directory({ views: [{ id: 'viewer:/a.py', session: view('/a.py', { active: true }) }] });
            const asked = [];
            const tools = createKigumiTools({ panels, run: async (id, args) => {
                asked.push(args.includeData);
                return { screenshotPath: png, filePath: '/a.py', data: fs.readFileSync(png).toString('base64') };
            } });
            const content = await tools.find((tool) => tool.name === 'screenshot').run({});

            expect(content[0]).toEqual({ type: 'image', data: Buffer.from([0x89, 0x50, 0x4e, 0x47]).toString('base64'), mimeType: 'image/png' });
            // The command gives the picture's data, so the tool reads no file itself.
            expect(asked).toEqual([true]);
        } finally {
            fs.rmSync(png, { force: true });
        }
    });
});

describe('the MCP server', () => {
    const token = 'test-token';
    let server;

    let clientsChanged = 0;

    beforeAll(async () => {
        const panels = directory({ views: [{ id: 'viewer:/w/a.py', session: view('/w/a.py', { active: true }) }], root: '/w' });
        server = await startMcpHttpServer({
            tools: createKigumiTools({ panels, run: async () => ({}), workspaceFolders: () => ['/w'] }),
            token,
            port: 0,
            onClientsChange: () => { clientsChanged += 1; },
        });
    });

    afterAll(async () => {
        await server.close();
    });

    test('serves the tools to an MCP client holding the token', async () => {
        const { Client } = require('@modelcontextprotocol/sdk/client/index.js');
        const { StreamableHTTPClientTransport } = require('@modelcontextprotocol/sdk/client/streamableHttp.js');
        const client = new Client({ name: 'test', version: '0.0.0' });
        await client.connect(new StreamableHTTPClientTransport(new URL(server.url), {
            requestInit: { headers: { Authorization: `Bearer ${token}` } },
        }));
        try {
            const { tools } = await client.listTools();
            expect(tools.map((tool) => tool.name)).toEqual(expect.arrayContaining(['describe_panel', 'screenshot']));

            const result = await client.callTool({ name: 'describe_panel', arguments: {} });
            const listed = JSON.parse(result.content[0].text);
            expect(listed.active).toBe('viewer:/w/a.py');
            expect(listed.panels[0]).toMatchObject({ fileName: 'a.py', relativePath: 'a.py' });

            const workspace = await client.callTool({ name: 'get_workspace_folder', arguments: {} });
            expect(JSON.parse(workspace.content[0].text)).toEqual({ workspaceFolder: '/w', workspaceFolders: ['/w'] });

            // The client named itself when it connected, and its tool calls are counted against it.
            const seen = server.clients().find((one) => one.name === 'test');
            expect(seen).toMatchObject({ version: '0.0.0', calls: 2, lastTool: 'get_workspace_folder' });
            expect(clientsChanged).toBeGreaterThan(0);
        } finally {
            await client.close();
        }
    });

    test('refuses a request without the token', async () => {
        const response = await fetch(server.url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' });

        expect(response.status).toBe(401);
    });

    test('says how to add it to Claude Code, and to each other agent, with its URL and token', () => {
        expect(mcpSetupText('claude-code', server.url, token))
            .toBe(`claude mcp add --transport http kigumi ${server.url} --header "Authorization: Bearer ${token}"`);
        for (const { id } of MCP_CLIENTS) {
            const text = mcpSetupText(id, server.url, token);
            expect(text).toContain(server.url);
            expect(text).toContain(token);
        }
        expect(JSON.parse(mcpSetupText('vscode', server.url, token)).servers.kigumi.type).toBe('http');
        expect(mcpSetupText('antigravity', server.url, token))
            .toBe(`agy mcp add --header "Authorization: Bearer ${token}" kigumi ${server.url}`);
        expect(mcpSetupText('codex', server.url, token)).toContain(`http_headers = { Authorization = "Bearer ${token}" }`);
        expect(mcpSetupText('nobody', server.url, token)).toBeNull();
        for (const id of ['all', ...MCP_CLIENTS.map((client) => client.id)]) {
            const text = sharedSetupText(id, 'https://mcp.test/mcp');
            expect(text).toContain('https://mcp.test/mcp');
            expect(text).not.toMatch(/Bearer|Authorization/);
        }
        expect(sharedSetupText('nobody', 'https://mcp.test/mcp')).toBeNull();
        const prompt = mcpSetupText('all', server.url, token);
        expect(prompt).toContain(server.url);
        expect(prompt).toContain(`Authorization: Bearer ${token}`);
        expect(prompt).toContain('list_projects');
        expect(prompt).not.toMatch(/claude mcp add|agy mcp add|mcpServers|config\.toml/);
    });
});
