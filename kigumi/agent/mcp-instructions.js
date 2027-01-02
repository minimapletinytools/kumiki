/** Introduce Kigumi and its authoring tools to external MCP agents. */

const MCP_INSTRUCTIONS = [
    'Kigumi shows timber frames written in Python with the kumiki library.',
    'kumiki_source has the documentation for writing or changing a frame: docs/agent_usage_instructions.md is the guide and docs/api_cheat_sheet.md the common functions.',
    'kumiki_api gives a function\'s exact signature.',
    'kumiki_source also reads and searches kumiki\'s source, its example frames (examples/...) and, where the kumiki-designs package is installed, more example designs (designs/...).',
    'With no arguments it lists all of these, with guides to particular tasks (docs/skills/<name>/SKILL.md, kigumi-skills/<name>/SKILL.md) and what each is for.',
    'check_frame builds a frame after an edit, and describe gives where its timbers ended up; describe with a timber lists the feature names to measure in a drawing.',
    'Files are read and written in the open project. With none open, open_project with default: true opens the user\'s default one. A shared frame is read-only; copy_shared_to_project makes a copy that can be changed.',
].join(' ');

/** For servers that have wait_for_prompt. */
const LISTENING_INSTRUCTIONS = 'When the user asks you to listen to Kigumi, call wait_for_prompt, do what it returns, and call it again until they say to stop.';

module.exports = { MCP_INSTRUCTIONS, LISTENING_INSTRUCTIONS };
