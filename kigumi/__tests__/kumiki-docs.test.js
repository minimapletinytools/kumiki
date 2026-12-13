const fs = require('fs');
const os = require('os');
const path = require('path');

const { allSkills, kumikiDocsFolder, MCP_INSTRUCTIONS } = require('../agent/kumiki-docs');
const { kumikiSourceTool } = require('../agent/kumiki-source-tool');
const { mcpTools, agentTools } = require('../agent/agent');
const { startMcpHttpServer } = require('../agent/mcp-http');

const REPO = path.resolve(__dirname, '..', '..');
const DOCS = path.join(REPO, 'docs');
const text = async (tool, args) => (await tool.run(args))[0].text;

describe('kumiki\'s docs, through kumiki_source', () => {
    const tool = kumikiSourceTool({ docs: () => DOCS, source: () => null, examples: () => null });

    test('lists the docs, the usage instructions first and each with what it is for, without the website index', async () => {
        const lines = (await text(tool, {})).split('\n');
        expect(lines[0]).toMatch(/^docs\/agent_usage_instructions\.md: How to write kumiki frames/);
        expect(lines.map((line) => line.split(':')[0])).toEqual(expect.arrayContaining(['docs/api_cheat_sheet.md', 'docs/concepts.md', 'docs/patternbook.md']));
        expect(lines.some((line) => line.startsWith('docs/index.md'))).toBe(false);
    });

    test('lists the skills after the docs, each with its description, and reads one', async () => {
        const docs = fs.mkdtempSync(path.join(os.tmpdir(), 'kumiki-skills-'));
        fs.writeFileSync(path.join(docs, 'agent_usage_instructions.md'), '# Rules\n');
        fs.mkdirSync(path.join(docs, 'skills', 'kumiki-cut-list'), { recursive: true });
        fs.mkdirSync(path.join(docs, 'skills', 'not-a-skill'));
        fs.writeFileSync(path.join(docs, 'skills', 'kumiki-cut-list', 'SKILL.md'),
            '---\nname: kumiki-cut-list\ndescription: "Make a cut list: use when asked for one."\n---\n# Cut list\n');
        const own = path.join(docs, 'own');
        fs.mkdirSync(path.join(own, 'kigumi-share'), { recursive: true });
        fs.writeFileSync(path.join(own, 'kigumi-share', 'SKILL.md'), '---\nname: kigumi-share\ndescription: Share a frame.\n---\n# Share\n');
        fs.writeFileSync(path.join(own, 'kigumi-share', 'notes.md'), 'more');
        const withSkills = kumikiSourceTool({ docs: () => docs, source: () => null, examples: () => null, skills: () => own });

        expect((await text(withSkills, {})).split('\n')).toEqual([
            'docs/agent_usage_instructions.md: How to write kumiki frames: the rules to follow. Read it first.',
            'docs/skills/kumiki-cut-list/SKILL.md: skill. Make a cut list: use when asked for one.',
            'kigumi-skills/kigumi-share/SKILL.md: skill. Share a frame.',
        ]);
        expect(await text(withSkills, { path: 'docs/skills/kumiki-cut-list/SKILL.md' })).toContain('5\t# Cut list');
        expect(await text(withSkills, { path: 'kigumi-skills/kigumi-share/SKILL.md' })).toContain('5\t# Share');
        expect(MCP_INSTRUCTIONS).toContain('docs/skills/<name>/SKILL.md');

        // Over MCP each skill is also a prompt: its SKILL.md without the front matter.
        const server = await startMcpHttpServer({ tools: [], skills: () => allSkills(docs, own), token: 't' });
        const ask = async (method, params) => {
            const response = await fetch(server.url, {
                method: 'POST',
                headers: { Authorization: 'Bearer t', 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
                body: JSON.stringify({ jsonrpc: '2.0', id: 1, method, params }),
            });
            return JSON.parse((await response.text()).split('\n').find((line) => line.startsWith('data: ')).slice(6)).result;
        };
        try {
            expect((await ask('prompts/list', {})).prompts.map((one) => [one.name, one.description])).toEqual([
                ['kumiki-cut-list', 'Make a cut list: use when asked for one.'], ['kigumi-share', 'Share a frame.']]);
            expect((await ask('prompts/get', { name: 'kumiki-cut-list' })).messages[0].content.text).toBe('# Cut list');
            expect((await ask('prompts/get', { name: 'kigumi-share' })).messages[0].content.text)
                .toBe('# Share\n\nThis skill\'s other files are beside kigumi-skills/kigumi-share/SKILL.md: read them with kumiki_source.');
        } finally {
            await server.close();
        }
    });

    test('reads a doc by path, or by its name alone, with or without .md', async () => {
        const first = fs.readFileSync(path.join(DOCS, 'api_cheat_sheet.md'), 'utf8').split('\n')[0];
        for (const wanted of ['docs/api_cheat_sheet.md', 'docs/api_cheat_sheet', 'api_cheat_sheet', 'api_cheat_sheet.md']) {
            expect((await text(tool, { path: wanted })).startsWith(`docs/api_cheat_sheet.md\n1\t${first}\n`)).toBe(true);
        }
    });

    test('searches the docs, and reads nothing outside them', async () => {
        expect(await text(tool, { search: '^# API cheat sheet' })).toMatch(/^docs\/api_cheat_sheet.md:\d+: # API cheat sheet$/);
        await expect(tool.run({ path: 'nope' })).rejects.toThrow(/isn't in kumiki's docs/);
        await expect(tool.run({ path: 'docs/../README.md' })).rejects.toThrow(/outside kumiki's docs/);
        await expect(kumikiSourceTool({ source: () => null, examples: () => null }).run({})).rejects.toThrow(/isn't found yet/);
    });

    test('finds the docs in the wheel, a checkout, the project, or Kigumi itself', () => {
        const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'kumiki-docs-'));
        const put = (folder) => {
            fs.mkdirSync(folder, { recursive: true });
            fs.writeFileSync(path.join(folder, 'agent_usage_instructions.md'), '# x\n');
            return folder;
        };
        expect(kumikiDocsFolder(path.join(REPO, 'kumiki'), null)).toBe(DOCS);
        expect(kumikiDocsFolder(path.join(tmp, 'site', 'kumiki'), null, [])).toBe(null);
        // With no project open, the docs Kigumi carries: a packaged build's copy, or the checkout's.
        expect([path.join(REPO, 'kigumi', '.kigumi', 'docs'), DOCS]).toContain(kumikiDocsFolder(null, null));
        const project = put(path.join(tmp, 'project', '.kigumi', 'docs'));
        expect(kumikiDocsFolder(null, path.join(tmp, 'project'))).toBe(project);
        const wheel = put(path.join(tmp, 'site', 'kumiki', 'docs'));
        expect(kumikiDocsFolder(path.join(tmp, 'site', 'kumiki'), path.join(tmp, 'project'))).toBe(wheel);
    });

    test('every agent gets the docs through kumiki_source; there is no kumiki_docs', () => {
        const host = { frames: { check: async () => ({}) }, files: null, kumikiApi: async () => '{}', kumikiDocs: () => DOCS };
        expect(mcpTools(host).map((one) => one.name)).toContain('kumiki_source');
        expect(mcpTools(host).map((one) => one.name)).not.toContain('kumiki_docs');
        const built = agentTools({ ...host, files: { root: () => '/p' } }, { checkpoints: () => ({}) });
        expect(built.map((one) => one.name)).toContain('kumiki_source');
    });
});

test('the MCP server tells clients to read the docs', async () => {
    const server = await startMcpHttpServer({ tools: [], token: 't' });
    try {
        const response = await fetch(server.url, {
            method: 'POST',
            headers: { Authorization: 'Bearer t', 'Content-Type': 'application/json', Accept: 'application/json, text/event-stream' },
            body: JSON.stringify({ jsonrpc: '2.0', id: 1, method: 'initialize',
                params: { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'test', version: '1' } } }),
        });
        const body = await response.text();
        expect(body).toContain(JSON.stringify(MCP_INSTRUCTIONS).slice(1, -1));
    } finally {
        await server.close();
    }
});
