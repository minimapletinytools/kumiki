const { createProjectTools } = require('../agent/project-tools');
const { sharedTools, viewHost } = require('../agent/agent');

const textOf = (content) => content[0].text;

function projects() {
    const calls = [];
    return {
        calls,
        current: () => '/p/shed',
        recent: () => ['/p/barn'],
        open: (folder) => calls.push(['open', folder]),
        create: (folder) => calls.push(['create', folder]),
        openDefault: async () => { calls.push(['default']); return '/data/Default Project'; },
        close: () => calls.push(['close']),
    };
}

test('list_projects says what is open and what was lately', async () => {
    const tool = createProjectTools(projects()).find((one) => one.name === 'list_projects');
    expect(tool.effect).toBe('read');
    expect(JSON.parse(textOf(await tool.run({})))).toEqual({ open: '/p/shed', recent: ['/p/barn'] });
});

test('opening, making and closing a project ask first, and wait for the switch', async () => {
    const host = projects();
    const tools = Object.fromEntries(createProjectTools(host).map((tool) => [tool.name, tool]));

    for (const name of ['open_project', 'new_project', 'close_project']) {
        expect(tools[name].effect).toBe('edit');
    }
    expect(textOf(await tools.open_project.run({ folder: '/p/barn' }))).toContain('Opened /p/barn');
    await tools.new_project.run({ folder: '/p/coop' });
    await tools.close_project.run({});
    expect(host.calls).toEqual([['open', '/p/barn'], ['create', '/p/coop'], ['close']]);
});

test('with none open, the default project opens by itself; with one open, it is refused', async () => {
    const open = (host) => createProjectTools(host).find((one) => one.name === 'open_project');
    const none = { ...projects(), current: () => null };
    expect(textOf(await open(none).run({ default: true }))).toContain('/data/Default Project');
    expect(none.calls).toEqual([['default']]);
    const one = projects();
    await expect(open(one).run({ default: true })).rejects.toThrow('/p/shed is open already');
    await expect(open(none).run({ default: true, folder: '/p/barn' })).rejects.toThrow('not both');
    await expect(open(none).run({})).rejects.toThrow('Give the folder');
    expect(one.calls).toEqual([]);
});

test('a refused folder is the tool\'s error', async () => {
    const tool = createProjectTools({ ...projects(), open: () => { throw new Error('/x is not a folder.'); } })
        .find((one) => one.name === 'open_project');
    await expect(tool.run({ folder: '/x' })).rejects.toThrow('not a folder');
});

test('only a host that can switch projects offers the tools', () => {
    const base = { panels: { list: () => [], active: () => null }, run: async () => ({}), files: { root: () => '/p' } };
    const names = (host) => sharedTools(host).map((tool) => tool.name);
    expect(names(viewHost(base))).not.toContain('open_project');
    expect(names(viewHost({ ...base, projects: projects() }))).toEqual(
        expect.arrayContaining(['list_projects', 'open_project', 'new_project', 'close_project']));
});
