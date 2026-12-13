/**
 * kumiki's docs, which kumiki_source lists first (agent/kumiki-source-tool.js), and the instructions
 * Kigumi's MCP servers send: how to write frames.
 */

const fs = require('fs');
const path = require('path');

// What each doc is for, in the order to read them. Any other doc is listed by its first heading.
const ABOUT = {
    agent_usage_instructions: 'How to write kumiki frames: the rules to follow. Read it first.',
    api_cheat_sheet: 'The common functions\' signatures, which joint for the job, which way each face looks, and a small complete frame.',
    concepts: 'Coordinates, timbers, faces and joints, explained.',
    patternbook: 'How pattern files and @frame/@pattern work.',
};

// Website pages: not for agents.
const SKIP = new Set(['index']);

const { MCP_INSTRUCTIONS } = require('./mcp-instructions');

/** The docs in `folder`: [{ name, about }], the known ones first. */
function listDocs(folder) {
    const names = fs.readdirSync(folder)
        .filter((file) => file.endsWith('.md'))
        .map((file) => file.slice(0, -3))
        .filter((name) => !SKIP.has(name));
    const known = Object.keys(ABOUT).filter((name) => names.includes(name));
    const rest = names.filter((name) => !ABOUT[name]).sort();
    return [...known, ...rest].map((name) => ({ name, about: ABOUT[name] || firstHeading(path.join(folder, `${name}.md`)) }));
}

/**
 * The skills in `folder`/skills: [{ name, about }], `about` the description in the SKILL.md's
 * front matter. A skill is a folder holding a SKILL.md.
 */
function listSkills(folder) {
    const skills = path.join(folder, 'skills');
    if (!fs.existsSync(skills)) return [];
    return fs.readdirSync(skills).sort()
        .filter((name) => fs.existsSync(path.join(skills, name, 'SKILL.md')))
        .map((name) => ({ name, about: frontMatterValue(path.join(skills, name, 'SKILL.md'), 'description') }));
}

/** The one-line value of `key` in the YAML front matter of `file`, or ''. */
function frontMatterValue(file, key) {
    const frontMatter = /^---\r?\n([\s\S]*?)\r?\n---/.exec(fs.readFileSync(file, 'utf8'));
    const line = frontMatter && frontMatter[1].split(/\r?\n/).find((one) => one.startsWith(`${key}:`));
    return line ? line.slice(key.length + 1).trim().replace(/^(["'])(.*)\1$/, '$2') : '';
}

function firstHeading(file) {
    const line = fs.readFileSync(file, 'utf8').split('\n').find((one) => one.startsWith('#'));
    return line ? line.replace(/^#+\s*/, '') : '';
}

/**
 * The docs folder for kumiki at `source`: the wheel's kumiki/docs, a checkout's docs/, or else the
 * project's .kigumi/docs/. Null if none has them.
 */
function kumikiDocsFolder(source, projectRoot) {
    return [source && path.join(source, 'docs'), source && path.join(source, '..', 'docs'),
        projectRoot && path.join(projectRoot, '.kigumi', 'docs')]
        .filter(Boolean)
        .map((folder) => path.resolve(folder))
        .find((folder) => fs.existsSync(path.join(folder, 'agent_usage_instructions.md'))) || null;
}

module.exports = { listDocs, listSkills, kumikiDocsFolder, MCP_INSTRUCTIONS };
