const crypto = require('crypto');
const fs = require('fs');
const os = require('os');
const path = require('path');

const {
  AGENTS_BLOCK, LEGACY_AGENTS_TEXTS, SKILL_DIRS, SKILL_MARKER, installProjectSkills, projectDocsVersion, removeLegacyDocs,
  syncProjectDocsIfStale, updateAgentsFile, writeProjectDocs,
} = require('../project-docs');

const sha256 = (text) => crypto.createHash('sha256').update(text).digest('hex');

describe('project docs', () => {
  let root;
  let source;

  beforeEach(() => {
    root = fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-docs-test-'));
    source = path.join(root, 'kumiki-docs');
    fs.mkdirSync(path.join(source, 'internal'), { recursive: true });
    fs.mkdirSync(path.join(source, 'assets'), { recursive: true });
    fs.writeFileSync(path.join(source, 'agent_usage_instructions.md'), 'usage');
    fs.writeFileSync(path.join(source, 'concepts.md'), 'concepts');
    fs.writeFileSync(path.join(source, 'index.md'), 'website');
    fs.writeFileSync(path.join(source, 'internal', 'notes.md'), 'ours');
    fs.writeFileSync(path.join(source, 'assets', 'logo.png'), 'png');
  });

  afterEach(() => fs.rmSync(root, { recursive: true, force: true }));

  test('writes the agent docs, a README and the version, and nothing for the website', () => {
    const files = writeProjectDocs(root, source, '0.8.1');

    expect(files).toEqual(expect.arrayContaining([
      'agent_usage_instructions.md', 'concepts.md', 'README.md', 'kumiki-version.txt',
    ]));
    expect(files.some((file) => /^(internal|assets)\/|^index\.md$/.test(file))).toBe(false);
    expect(projectDocsVersion(root)).toBe('0.8.1');
  });

  test('replaces the folder whole', () => {
    writeProjectDocs(root, source, '0.8.0');
    fs.writeFileSync(path.join(root, '.kigumi', 'docs', 'concepts.md'), 'edited');
    fs.writeFileSync(path.join(root, '.kigumi', 'docs', 'extra.md'), 'added');

    writeProjectDocs(root, source, '0.8.1');

    expect(fs.readFileSync(path.join(root, '.kigumi', 'docs', 'concepts.md'), 'utf8')).toBe('concepts');
    expect(fs.existsSync(path.join(root, '.kigumi', 'docs', 'extra.md'))).toBe(false);
  });

  test('re-syncs only when the installed kumiki is a different version', async () => {
    writeProjectDocs(root, source, '0.8.0');
    fs.writeFileSync(path.join(root, '.kigumi', 'docs', 'extra.md'), 'added');

    expect(await syncProjectDocsIfStale(root, null, '0.8.0')).toBeNull();
    expect(await syncProjectDocsIfStale(root, null, 'unknown')).toBeNull();
    expect(fs.existsSync(path.join(root, '.kigumi', 'docs', 'extra.md'))).toBe(true);

    // No python to ask, so it falls back to the extension's own copy.
    const synced = await syncProjectDocsIfStale(root, null, '0.8.1');

    expect(synced.files).toContain('agent_usage_instructions.md');
    expect(projectDocsVersion(root)).toBe('0.8.1');
    expect(fs.existsSync(path.join(root, '.kigumi', 'docs', 'extra.md'))).toBe(false);
  });

  describe('skills', () => {
    const SKILL = '---\nname: kumiki-cut-list\ndescription: Make a cut list.\n---\n# Cut list\n';
    const putSkill = (name, content = SKILL) => {
      fs.mkdirSync(path.join(source, 'skills', name), { recursive: true });
      fs.writeFileSync(path.join(source, 'skills', name, 'SKILL.md'), content);
      fs.writeFileSync(path.join(source, 'skills', name, 'helper.py'), 'print(1)');
    };
    const installed = (dir, name, file = 'SKILL.md') => path.join(root, dir, name, file);
    // Kigumi's own skills: none, unless a test puts one here.
    const own = () => path.join(root, 'kigumi-skills');

    test('are copied to each agent skill folder, marked as Kigumi\'s after the front matter', () => {
      putSkill('kumiki-cut-list');
      writeProjectDocs(root, source, '0.9.9');

      const result = installProjectSkills(root, own());

      expect(result.installed).toEqual(['.claude/skills/kumiki-cut-list', '.agents/skills/kumiki-cut-list']);
      for (const dir of SKILL_DIRS) {
        const text = fs.readFileSync(installed(dir, 'kumiki-cut-list'), 'utf8');
        expect(text.startsWith(`---\nname: kumiki-cut-list\ndescription: Make a cut list.\n---\n${SKILL_MARKER}: copied from kumiki 0.9.9`)).toBe(true);
        expect(text.endsWith('-->\n# Cut list\n')).toBe(true);
        expect(fs.readFileSync(installed(dir, 'kumiki-cut-list', 'helper.py'), 'utf8')).toBe('print(1)');
      }
      expect(fs.readFileSync(path.join(root, '.kigumi', 'docs', 'skills', 'kumiki-cut-list', 'SKILL.md'), 'utf8')).toBe(SKILL);
    });

    test('a skill kumiki no longer ships is removed, and an edit to a managed one is replaced', () => {
      putSkill('kumiki-cut-list');
      putSkill('kumiki-old');
      writeProjectDocs(root, source, '0.9.8');
      installProjectSkills(root, own());
      fs.appendFileSync(installed('.claude/skills', 'kumiki-cut-list'), 'edited');
      fs.rmSync(path.join(source, 'skills', 'kumiki-old'), { recursive: true });

      writeProjectDocs(root, source, '0.9.9');
      const result = installProjectSkills(root, own());

      expect(result.removed).toEqual(['.claude/skills/kumiki-old', '.agents/skills/kumiki-old']);
      expect(fs.existsSync(path.join(root, '.claude', 'skills', 'kumiki-old'))).toBe(false);
      expect(fs.readFileSync(installed('.claude/skills', 'kumiki-cut-list'), 'utf8')).not.toContain('edited');
    });

    test('the user\'s own skills are left alone, even one named kumiki-*', () => {
      putSkill('kumiki-cut-list');
      putSkill('unprefixed');
      for (const name of ['mine', 'kumiki-cut-list']) {
        fs.mkdirSync(path.join(root, '.claude', 'skills', name), { recursive: true });
        fs.writeFileSync(installed('.claude/skills', name), 'the user\'s own');
      }
      writeProjectDocs(root, source, '0.9.9');

      const result = installProjectSkills(root, own());

      expect(result.kept).toEqual(['.claude/skills/kumiki-cut-list']);
      expect(result.installed).toEqual(['.agents/skills/kumiki-cut-list']);
      expect(fs.readFileSync(installed('.claude/skills', 'mine'), 'utf8')).toBe('the user\'s own');
      expect(fs.readFileSync(installed('.claude/skills', 'kumiki-cut-list'), 'utf8')).toBe('the user\'s own');
      expect(fs.existsSync(path.join(root, '.agents', 'skills', 'unprefixed'))).toBe(false);
    });

    test('with none shipped, no skill folder is made; a doc sync installs them', async () => {
      writeProjectDocs(root, source, '0.9.8');
      expect(installProjectSkills(root, own())).toEqual({ installed: [], removed: [], kept: [] });
      expect(fs.existsSync(path.join(root, '.claude'))).toBe(false);

      // No python to ask, so the sync falls back to the repo's own docs.
      const synced = await syncProjectDocsIfStale(root, null, '0.9.9');
      expect(synced.skills.kept).toEqual([]);
    });

    test('Kigumi\'s own skills are installed beside kumiki\'s, and one already as shipped is not rewritten', () => {
      putSkill('kumiki-cut-list');
      fs.mkdirSync(path.join(own(), 'kigumi-share'), { recursive: true });
      fs.writeFileSync(path.join(own(), 'kigumi-share', 'SKILL.md'), '# Share a frame\n');
      writeProjectDocs(root, source, '0.9.9');

      expect(installProjectSkills(root, own()).installed).toEqual([
        '.claude/skills/kumiki-cut-list', '.claude/skills/kigumi-share', '.agents/skills/kumiki-cut-list', '.agents/skills/kigumi-share']);
      expect(fs.readFileSync(installed('.claude/skills', 'kigumi-share'), 'utf8'))
        .toBe(`${SKILL_MARKER}: installed by Kigumi and replaced when Kigumi is updated. To change it, copy this folder under another name. -->\n# Share a frame\n`);

      const before = fs.statSync(installed('.claude/skills', 'kumiki-cut-list')).mtimeMs;
      fs.writeFileSync(path.join(own(), 'kigumi-share', 'SKILL.md'), '# Share a frame, better\n');
      expect(installProjectSkills(root, own()).installed).toEqual(['.claude/skills/kigumi-share', '.agents/skills/kigumi-share']);
      expect(installProjectSkills(root, own())).toEqual({ installed: [], removed: [], kept: [] });
      expect(fs.statSync(installed('.claude/skills', 'kumiki-cut-list')).mtimeMs).toBe(before);
    });

    test('every skill in the repo is named for where it is from, its front matter naming it the same', () => {
      const repo = path.join(__dirname, '..', '..');
      for (const [skills, prefix] of [[path.join(repo, 'docs', 'skills'), 'kumiki-'], [path.join(repo, 'kigumi', 'skills'), 'kigumi-']]) {
        for (const name of fs.existsSync(skills) ? fs.readdirSync(skills) : []) {
          expect(name).toMatch(new RegExp(`^${prefix}[a-z0-9-]+$`));
          const text = fs.readFileSync(path.join(skills, name, 'SKILL.md'), 'utf8');
          expect(text).toMatch(new RegExp(`^---\\n(?:.*\\n)*?name: ${name}\\n`));
          expect(text).toMatch(/\ndescription: \S/);
        }
      }
    });
  });

  test('removes only old docs/ copies exactly as Kigumi wrote them', () => {
    fs.mkdirSync(path.join(root, 'docs', 'skills', 'init-kumiki-project'), { recursive: true });
    fs.writeFileSync(path.join(root, 'docs', 'concepts.md'), 'as shipped');
    fs.writeFileSync(path.join(root, 'docs', 'skills', 'init-kumiki-project', 'SKILL.md'), 'as shipped too');
    fs.writeFileSync(path.join(root, 'docs', 'agent_usage_instructions.md'), 'edited by the user');
    fs.writeFileSync(path.join(root, 'docs', 'mine.md'), 'the user\'s own');
    const known = {
      'concepts.md': [sha256('as shipped')],
      'skills/init-kumiki-project/SKILL.md': [sha256('as shipped too')],
      'agent_usage_instructions.md': [sha256('as shipped')],
    };

    const result = removeLegacyDocs(root, known);

    expect(result.removed.sort()).toEqual(['docs/concepts.md', 'docs/skills/init-kumiki-project/SKILL.md']);
    expect(result.kept).toEqual(['docs/agent_usage_instructions.md']);
    expect(fs.existsSync(path.join(root, 'docs', 'skills'))).toBe(false);
    expect(fs.readFileSync(path.join(root, 'docs', 'mine.md'), 'utf8')).toBe('the user\'s own');
  });

  test('every released copy is known', () => {
    const known = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'legacy-doc-hashes.json'), 'utf8'));
    expect(Object.keys(known)).toEqual(expect.arrayContaining([
      'agent_usage_instructions.md', 'concepts.md', 'skills/init-kumiki-project/SKILL.md']));
  });

  describe('AGENTS.md', () => {
    const agents = () => fs.readFileSync(path.join(root, 'AGENTS.md'), 'utf8');

    test('a new file is just the block', () => {
      expect(updateAgentsFile(root)).toEqual({ created: true, changed: true });
      expect(agents()).toBe(`# Agent Instructions\n\n${AGENTS_BLOCK}\n`);
    });

    test.each(LEGACY_AGENTS_TEXTS.map((text, i) => [i, text]))('an earlier Kigumi\'s whole file %i becomes the block', (_i, text) => {
      fs.writeFileSync(path.join(root, 'AGENTS.md'), text);

      updateAgentsFile(root);

      expect(agents()).toBe(`# Agent Instructions\n\n${AGENTS_BLOCK}\n`);
    });

    test('an earlier Kigumi\'s text appended to the user\'s is replaced in place', () => {
      fs.writeFileSync(path.join(root, 'AGENTS.md'), `# Mine\n\nKeep me.\n\n\n${LEGACY_AGENTS_TEXTS[0]}`);

      updateAgentsFile(root);

      expect(agents()).toBe(`# Mine\n\nKeep me.\n\n\n${AGENTS_BLOCK}\n`);
    });

    test('the block is refreshed in place and the rest left alone', () => {
      fs.writeFileSync(path.join(root, 'AGENTS.md'),
        '# Mine\n\n<!-- kigumi:begin -->\nold pointer\n<!-- kigumi:end -->\n\nAfter.\n');

      updateAgentsFile(root);

      expect(agents()).toBe(`# Mine\n\n${AGENTS_BLOCK}\n\nAfter.\n`);
    });

    test('a file of the user\'s own gets the block at the end, once', () => {
      fs.writeFileSync(path.join(root, 'AGENTS.md'), '# Mine');

      expect(updateAgentsFile(root).changed).toBe(true);
      expect(updateAgentsFile(root).changed).toBe(false);
      expect(agents()).toBe(`# Mine\n\n${AGENTS_BLOCK}\n`);
    });
  });
});
