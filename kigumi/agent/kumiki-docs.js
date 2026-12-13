/**
 * kumiki's docs, which kumiki_source lists first (agent/kumiki-source-tool.js), the skills among them
 * and Kigumi's own, and the instructions Kigumi's MCP servers send: how to write frames.
 *
 * A skill is a folder holding a SKILL.md: the steps for one kind of task. kumiki's are in its docs'
 * skills/ (named kumiki-*), Kigumi's own in kigumi/skills/ (named kigumi-*).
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

// Kigumi's own skills, and the docs it carries: a packaged build's copy, or a checkout's docs/.
const KIGUMI_SKILLS = path.resolve(__dirname, '..', 'skills');
const BUNDLED_DOCS = [path.resolve(__dirname, '..', '.kigumi', 'docs'), path.resolve(__dirname, '..', '..', 'docs')];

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
 * The skills in `folder`: [{ name, about, file, path }]. `about` is the description in the SKILL.md's
 * front matter, `file` the SKILL.md, `path` what kumiki_source reads it by, under `shown`.
 */
function listSkills(folder, shown) {
    if (!folder || !fs.existsSync(folder)) return [];
    return fs.readdirSync(folder).sort()
        .filter((name) => fs.existsSync(path.join(folder, name, 'SKILL.md')))
        .map((name) => ({ name, file: path.join(folder, name, 'SKILL.md'), path: `${shown}/${name}/SKILL.md`,
            about: frontMatterValue(path.join(folder, name, 'SKILL.md'), 'description') }));
}

/** kumiki's skills, from its docs folder (or null), then Kigumi's own from `own`. */
function allSkills(docsFolder, own = KIGUMI_SKILLS) {
    return [...listSkills(docsFolder && path.join(docsFolder, 'skills'), 'docs/skills'), ...listSkills(own, 'kigumi-skills')];
}

/** What following `skill` (from listSkills) asks of an agent: its SKILL.md without the front matter, and where its other files are. */
function skillPromptText(skill) {
    const body = fs.readFileSync(skill.file, 'utf8').replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/, '').trim();
    const others = fs.readdirSync(path.dirname(skill.file)).length > 1;
    return others ? `${body}\n\nThis skill's other files are beside ${skill.path}: read them with kumiki_source.` : body;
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
 * The docs folder for kumiki at `source`: the wheel's kumiki/docs, a checkout's docs/, the project's
 * .kigumi/docs/, or else one of `bundled`, the docs Kigumi carries, so there are docs with no
 * project open. Null if none has them.
 */
function kumikiDocsFolder(source, projectRoot, bundled = BUNDLED_DOCS) {
    return [source && path.join(source, 'docs'), source && path.join(source, '..', 'docs'),
        projectRoot && path.join(projectRoot, '.kigumi', 'docs'), ...bundled]
        .filter(Boolean)
        .map((folder) => path.resolve(folder))
        .find((folder) => fs.existsSync(path.join(folder, 'agent_usage_instructions.md'))) || null;
}

module.exports = { KIGUMI_SKILLS, listDocs, listSkills, allSkills, skillPromptText, kumikiDocsFolder, MCP_INSTRUCTIONS };
