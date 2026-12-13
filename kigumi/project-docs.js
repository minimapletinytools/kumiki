/**
 * The agent docs Kigumi keeps in a project, in .kigumi/docs/.
 *
 * They come from the kumiki installed in the project's .venv (the wheel ships its docs as
 * kumiki/docs), so they always match the library the project builds with. The folder is
 * Kigumi's: it is replaced whole on every sync, and committed so an agent in a fresh clone
 * still finds it. AGENTS.md stays the user's -- Kigumi only rewrites its own marked block.
 *
 * The docs' skills/ folder is also copied to where coding agents look for skills
 * (.claude/skills/, .agents/skills/). Those folders are the user's: Kigumi only writes and
 * removes skill folders named kumiki-* whose SKILL.md carries its marker.
 */
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');

const { runCommand } = require('./python-env');

const PROJECT_DOCS_DIR = path.join('.kigumi', 'docs');
const VERSION_FILE = 'kumiki-version.txt';
const AGENT_USAGE_DOC = '.kigumi/docs/agent_usage_instructions.md';

// Where coding agents look for a project's skills.
const SKILL_DIRS = [path.join('.claude', 'skills'), path.join('.agents', 'skills')];
const SKILL_PREFIX = 'kumiki-';
const SKILL_MARKER = '<!-- kigumi:managed-skill';

// The extension's own copy of the repo's docs/, and the repo's docs/ for a dev checkout.
const EXTENSION_DOCS_PATHS = [
    path.resolve(__dirname, '.kigumi', 'docs'),
    path.resolve(__dirname, '..', 'docs'),
];
// Website files and our own notes: not for an agent working in someone's project.
const NOT_FOR_AGENTS = new Set(['internal', 'assets', 'stylesheets', 'index.md']);

const README = [
    '# Kumiki docs, managed by Kigumi',
    '',
    'Kigumi copies these from the kumiki installed in `.venv` and replaces this whole folder',
    'whenever kumiki is updated, so do not edit them here: changes will be lost. Put notes',
    'for your project in AGENTS.md instead, outside the block Kigumi manages there.',
    '',
    'The skills in `skills/` are also copied to `.claude/skills/` and `.agents/skills/`, where',
    'coding agents find them. Kigumi replaces those copies too: they are named `kumiki-*` and',
    'marked as managed. A skill of your own under any other name is never touched.',
    '',
].join('\n');

const BLOCK_BEGIN = '<!-- kigumi:begin -->';
const BLOCK_END = '<!-- kigumi:end -->';
const AGENTS_BLOCK = [
    BLOCK_BEGIN,
    `Always read and follow \`${AGENT_USAGE_DOC}\`.`,
    '',
    'Kigumi keeps `.kigumi/docs/` in step with the kumiki installed in `.venv` and replaces it',
    'on update; this block is Kigumi\'s too. Put your own notes elsewhere in this file.',
    BLOCK_END,
].join('\n');

// Texts earlier Kigumi versions wrote into AGENTS.md, whole or appended to the user's.
const LEGACY_AGENTS_TEXTS = [
    [
        '# Agent Instructions', '', 'Always read and follow:', '', '- docs/agent_usage_instructions.md', '',
        'Note: the `docs/` folder was copied from the bundled Kigumi docs at project initialization',
        'time and may be out of date. The kumiki library installed in `.venv` ships its own docs.',
        'To check for a more recent version, resolve the library path:', '',
        '  .venv/bin/python3 -c "import kumiki, pathlib; print(pathlib.Path(kumiki.__file__).resolve().parent)"',
        '  (Windows: .venv\\Scripts\\python.exe)', '',
        'Then read `<that_path>/docs/agent_usage_instructions.md` for the most up-to-date instructions.', '',
    ].join('\n'),
    [
        '# Agent Instructions', '', 'Always read and follow:', '', '- docs/agent_usage_instructions.md', '',
        'Note: the `docs/` folder was copied from the bundled Kigumi docs at project initialization',
        'time and may be out of date. Run the "Kigumi: Update Kumiki" command (or reinitialize the',
        'project) to refresh it to the latest version.', '',
    ].join('\n'),
    ['# Agent Instructions', '', 'Always read and follow:', '', '- docs/agent_usage_instructions.md', ''].join('\n'),
    ['# Agent Instructions', '', 'Always read and follow:', '', '- .kigumi/docs/authoring.instructions.md', ''].join('\n'),
];

function sha256(buffer) {
    return crypto.createHash('sha256').update(buffer).digest('hex');
}

/** Every file under `root`, as paths relative to it with forward slashes. */
function listFiles(root, relative = '') {
    const here = path.join(root, relative);
    if (!fs.existsSync(here)) {
        return [];
    }
    return fs.readdirSync(here, { withFileTypes: true }).flatMap((entry) => {
        const child = relative ? `${relative}/${entry.name}` : entry.name;
        return entry.isDirectory() ? listFiles(root, child) : [child];
    });
}

/** The docs folder inside the kumiki installed for `pythonPath`, or null. Finds it without importing kumiki. */
async function installedKumikiDocsPath(projectRoot, pythonPath) {
    const snippet = [
        'import importlib.util, pathlib',
        'spec = importlib.util.find_spec("kumiki")',
        'print(pathlib.Path(spec.origin).parent / "docs" if spec and spec.origin else "")',
    ].join('\n');
    try {
        const { stdout } = await runCommand(pythonPath, ['-c', snippet], { cwd: projectRoot });
        const docs = (stdout || '').trim();
        return docs && fs.existsSync(path.join(docs, 'agent_usage_instructions.md')) ? docs : null;
    } catch (_error) {
        return null;
    }
}

/** Where to copy docs from: the installed kumiki's, else the extension's own copy. */
async function resolveDocsSource(projectRoot, pythonPath) {
    const installed = pythonPath ? await installedKumikiDocsPath(projectRoot, pythonPath) : null;
    if (installed) {
        return installed;
    }
    return EXTENSION_DOCS_PATHS.find((candidate) => fs.existsSync(candidate)) || null;
}

/** The files from `sourceDir` an agent should have, relative to it. */
function agentDocFiles(sourceDir) {
    return listFiles(sourceDir).filter((file) => !NOT_FOR_AGENTS.has(file.split('/')[0]));
}

/** Replace .kigumi/docs/ with the docs in `sourceDir` and a README. */
function writeProjectDocs(projectRoot, sourceDir, kumikiVersion) {
    const target = path.join(projectRoot, PROJECT_DOCS_DIR);
    fs.rmSync(target, { recursive: true, force: true });
    fs.mkdirSync(target, { recursive: true });
    for (const file of sourceDir ? agentDocFiles(sourceDir) : []) {
        fs.mkdirSync(path.dirname(path.join(target, file)), { recursive: true });
        fs.copyFileSync(path.join(sourceDir, file), path.join(target, file));
    }
    fs.writeFileSync(path.join(target, 'README.md'), README, 'utf8');
    fs.writeFileSync(path.join(target, VERSION_FILE), `${kumikiVersion || 'unknown'}\n`, 'utf8');
    return listFiles(target);
}

/** The kumiki version .kigumi/docs/ was copied from, or null if it has not been. */
function projectDocsVersion(projectRoot) {
    const file = path.join(projectRoot, PROJECT_DOCS_DIR, VERSION_FILE);
    return fs.existsSync(file) ? fs.readFileSync(file, 'utf8').trim() : null;
}

/** The skills in `docsDir`: the names of its skills/kumiki-* folders that hold a SKILL.md. */
function shippedSkills(docsDir) {
    const skills = path.join(docsDir, 'skills');
    if (!fs.existsSync(skills)) {
        return [];
    }
    return fs.readdirSync(skills).sort().filter((name) => name.startsWith(SKILL_PREFIX)
        && fs.existsSync(path.join(skills, name, 'SKILL.md')));
}

/** `content` (a SKILL.md) with the comment that marks it as Kigumi's, after its front matter. */
function markSkill(content, kumikiVersion) {
    const note = `${SKILL_MARKER}: copied from kumiki ${kumikiVersion || 'unknown'} by Kigumi and replaced when kumiki `
        + 'is updated. To change it, copy this folder under a name that does not start with kumiki-. -->';
    const frontMatter = /^---\r?\n[\s\S]*?\r?\n---\r?\n/.exec(content);
    const head = frontMatter ? frontMatter[0] : '';
    return `${head}${note}\n${content.slice(head.length)}`;
}

/** True if `folder` is a skill Kigumi installed: named kumiki-*, its SKILL.md marked. */
function isManagedSkill(folder) {
    const file = path.join(folder, 'SKILL.md');
    return path.basename(folder).startsWith(SKILL_PREFIX) && fs.existsSync(file)
        && fs.readFileSync(file, 'utf8').includes(SKILL_MARKER);
}

/**
 * Make the kumiki-* skills in each of SKILL_DIRS those of .kigumi/docs/skills/: Kigumi's earlier
 * ones are removed, the current ones written. A kumiki-* folder without the marker is the user's
 * and is left as it is. Returns { installed, removed, kept }, paths relative to the project.
 */
function installProjectSkills(projectRoot, kumikiVersion) {
    const docsDir = path.join(projectRoot, PROJECT_DOCS_DIR);
    const names = shippedSkills(docsDir);
    const result = { installed: [], removed: [], kept: [] };
    const shown = (dir, name) => `${dir.split(path.sep).join('/')}/${name}`;
    for (const dir of SKILL_DIRS) {
        const target = path.join(projectRoot, dir);
        for (const name of fs.existsSync(target) ? fs.readdirSync(target) : []) {
            if (isManagedSkill(path.join(target, name))) {
                fs.rmSync(path.join(target, name), { recursive: true, force: true });
                if (!names.includes(name)) {
                    result.removed.push(shown(dir, name));
                }
            }
        }
        for (const name of names) {
            const to = path.join(target, name);
            if (fs.existsSync(to)) {
                result.kept.push(shown(dir, name));
                continue;
            }
            fs.cpSync(path.join(docsDir, 'skills', name), to, { recursive: true });
            const file = path.join(to, 'SKILL.md');
            fs.writeFileSync(file, markSkill(fs.readFileSync(file, 'utf8'), kumikiVersion), 'utf8');
            result.installed.push(shown(dir, name));
        }
        if (fs.existsSync(target) && fs.readdirSync(target).length === 0) {
            fs.rmdirSync(target);
        }
    }
    return result;
}

/**
 * Copy the installed kumiki's docs into .kigumi/docs/ and its skills into the agents' skill folders.
 * Returns where they came from, the docs written, and installProjectSkills' result as `skills`.
 */
async function syncProjectDocs(projectRoot, pythonPath, kumikiVersion) {
    const source = await resolveDocsSource(projectRoot, pythonPath);
    const files = writeProjectDocs(projectRoot, source, kumikiVersion);
    return { source, files, skills: installProjectSkills(projectRoot, kumikiVersion) };
}

/** syncProjectDocs, only if .kigumi/docs/ is missing or was copied from another kumiki version. */
async function syncProjectDocsIfStale(projectRoot, pythonPath, kumikiVersion) {
    if (!kumikiVersion || kumikiVersion === 'unknown' || projectDocsVersion(projectRoot) === kumikiVersion) {
        return null;
    }
    return syncProjectDocs(projectRoot, pythonPath, kumikiVersion);
}

let legacyHashes = null;
function knownLegacyHashes() {
    if (legacyHashes === null) {
        const file = path.join(__dirname, 'legacy-doc-hashes.json');
        legacyHashes = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : {};
    }
    return legacyHashes;
}

/**
 * Remove the copies earlier Kigumi versions wrote into docs/: only files byte-for-byte as
 * Kigumi wrote them. The user's edits and their own files stay. Returns what was removed and kept.
 */
function removeLegacyDocs(projectRoot, known = knownLegacyHashes()) {
    const docs = path.join(projectRoot, 'docs');
    const removed = [];
    const kept = [];
    for (const file of listFiles(docs)) {
        if (!(file in known)) {
            continue; // never Kigumi's
        }
        if (known[file].includes(sha256(fs.readFileSync(path.join(docs, file))))) {
            fs.rmSync(path.join(docs, file));
            removed.push(`docs/${file}`);
        } else {
            kept.push(`docs/${file}`);
        }
    }
    removeEmptyDirectories(docs);
    return { removed, kept };
}

function removeEmptyDirectories(dir) {
    if (!fs.existsSync(dir) || !fs.statSync(dir).isDirectory()) {
        return;
    }
    for (const entry of fs.readdirSync(dir)) {
        removeEmptyDirectories(path.join(dir, entry));
    }
    if (fs.readdirSync(dir).length === 0) {
        fs.rmdirSync(dir);
    }
}

/**
 * Point AGENTS.md at .kigumi/docs/ through Kigumi's marked block, leaving the rest alone.
 * An earlier Kigumi's text is replaced by the block; otherwise the block is added at the end.
 */
function updateAgentsFile(projectRoot) {
    const agentsPath = path.join(projectRoot, 'AGENTS.md');
    if (!fs.existsSync(agentsPath)) {
        fs.writeFileSync(agentsPath, `# Agent Instructions\n\n${AGENTS_BLOCK}\n`, 'utf8');
        return { created: true, changed: true };
    }
    const current = fs.readFileSync(agentsPath, 'utf8');
    let next;
    const begin = current.indexOf(BLOCK_BEGIN);
    const end = current.indexOf(BLOCK_END, begin);
    if (begin !== -1 && end !== -1) {
        next = current.slice(0, begin) + AGENTS_BLOCK + current.slice(end + BLOCK_END.length);
    } else {
        const legacy = LEGACY_AGENTS_TEXTS.find((text) => current.includes(text));
        if (legacy) {
            const replacement = current.trim() === legacy.trim() ? `# Agent Instructions\n\n${AGENTS_BLOCK}\n` : `${AGENTS_BLOCK}\n`;
            next = current.replace(legacy, replacement);
        } else {
            next = `${current}${current.endsWith('\n') ? '' : '\n'}\n${AGENTS_BLOCK}\n`;
        }
    }
    if (next === current) {
        return { created: false, changed: false };
    }
    fs.writeFileSync(agentsPath, next, 'utf8');
    return { created: false, changed: true };
}

module.exports = {
    AGENTS_BLOCK,
    LEGACY_AGENTS_TEXTS,
    PROJECT_DOCS_DIR,
    SKILL_DIRS,
    SKILL_MARKER,
    installProjectSkills,
    projectDocsVersion,
    removeLegacyDocs,
    resolveDocsSource,
    syncProjectDocs,
    syncProjectDocsIfStale,
    updateAgentsFile,
    writeProjectDocs,
};
