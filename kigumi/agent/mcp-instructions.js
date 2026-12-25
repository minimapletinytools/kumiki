/** Introduce Kigumi and its authoring tools to external MCP agents. */

const MCP_INSTRUCTIONS = [
    'Kigumi shows timber frames written in Python with the kumiki library.',
    'Before writing or changing a frame, read kumiki_source "docs/agent_usage_instructions.md" (the rules) and "docs/api_cheat_sheet.md".',
    'Check a function\'s exact signature with kumiki_api rather than guessing.',
    'kumiki_source also reads and searches kumiki\'s source, its example frames (examples/...) and, where the kumiki-designs package is installed, more example designs (designs/...).',
    'kumiki_source with no arguments also lists kumiki\'s skills (docs/skills/<name>/SKILL.md, kigumi-skills/<name>/SKILL.md), each with what it is for: when one fits the task, read it and follow it.',
    'After an edit, build the frame with check_frame and see where its timbers ended up with describe; describe with a timber lists the feature names to measure in a drawing.',
    'With no project open in Kigumi, when the request needs one, open the user\'s default project (open_project with default: true). A shared frame is read-only: to change or fix one, copy it into the project (copy_shared_to_project) and work on the copy.',
    'When the user asks you to listen to Kigumi, call wait_for_prompt, where there is one, do what it returns, and call it again until they say to stop.',
].join(' ');

module.exports = { MCP_INSTRUCTIONS };
