/**
 * The files Kigumi's own agent tools last wrote, so that a view can tell an agent's edit from the user's:
 * an edit is the agent's while the file still holds what the agent left in it. Kept in memory.
 */

const fs = require('fs');
const path = require('path');

/** Absolute path -> the content an agent left there. */
const left = new Map();

function contentOf(file) {
    try {
        return fs.readFileSync(file, 'utf8');
    } catch (_error) {
        return null;
    }
}

/** An agent has just written `file`. */
function noteAgentEdit(file) {
    const resolved = path.resolve(file);
    const content = contentOf(resolved);
    if (content === null) left.delete(resolved);
    else left.set(resolved, content);
}

/** Whether the last edit of `file` was an agent's. */
function isAgentsEdit(file) {
    const resolved = path.resolve(file);
    return left.has(resolved) && left.get(resolved) === contentOf(resolved);
}

const EDITS = { write_file: ['file_path'], edit_file: ['file_path'], rename_file: ['new_path'] };

/** `tool`, noting what it writes; `files` is the project's (agent/project-files.js). */
function notingEdits(tool, files) {
    const written = EDITS[tool.name];
    if (!written) return tool;
    return {
        ...tool,
        run: async (args, context) => {
            const result = await tool.run(args, context);
            for (const key of written) noteAgentEdit(files.resolve(args[key] || ''));
            return result;
        },
    };
}

module.exports = { noteAgentEdit, isAgentsEdit, notingEdits };
