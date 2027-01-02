/** Kigumi's tools as MCP lists them. */
const { z } = require('zod');

/** Return `tool` (agent/tools.js) as an entry of MCP's tools/list. */
function listedTool(tool) {
    return {
        name: tool.name, title: tool.title, description: tool.description,
        inputSchema: z.toJSONSchema(z.object(tool.shape)),
        annotations: { readOnlyHint: tool.effect === 'read', destructiveHint: tool.effect === 'edit' },
    };
}

module.exports = { listedTool };
