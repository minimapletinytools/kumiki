const { createProjectContext } = require('../agent/project-context');
const { mcpTools, sharedTools } = require('../agent/agent');
const { listedTool } = require('../agent/mcp-tool-list');

const host = () => createProjectContext({ root: () => null, panels: () => null, run: () => {}, projects: () => ({}) })();

test('every MCP tool lists a title, a description and its inputs, with no project open', () => {
    const tools = mcpTools(host(), { fileAccess: true }).map(listedTool);
    expect(tools.length).toBeGreaterThan(20);
    for (const tool of tools) {
        expect(tool.title).toMatch(/^[A-Z]/);
        expect(tool.description).toBeTruthy();
        expect(tool.inputSchema.type).toBe('object');
    }
    expect(new Set(tools.map((tool) => tool.title)).size).toBe(tools.length);
});

test('no tool takes an argument named tab, which the shared MCP address adds', () => {
    for (const tool of sharedTools(host())) expect(tool.shape).not.toHaveProperty('tab');
});
