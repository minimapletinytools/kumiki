const fs = require('fs');
const os = require('os');
const path = require('path');
const { failureKind, failurePrompt, MAX_TRACEBACK_CHARS } = require('../frame-failure');
const { frameVersion, setFrameVersion } = require('../frame-versions');
const { isAgentsEdit, noteAgentEdit, notingEdits } = require('../agent/agent-edits');
const { kumikiFit } = require('../python-env');
const { createProjectFiles } = require('../agent/project-files');
const { createFileTools } = require('../agent/file-tools');

let root;
beforeEach(() => { root = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-failure-'))); });
afterEach(() => fs.rmSync(root, { recursive: true, force: true }));

const kind = (more) => failureKind({ mismatch: null, agentEdited: false, builtWithFit: 'fits', ...more });

test('what a failure is put down to', () => {
    expect(kind({})).toBe('broken');
    expect(kind({ agentEdited: true, builtWithFit: 'older' })).toBe('agent');
    expect(kind({ builtWithFit: 'older' })).toBe('outdated');
    expect(kind({ builtWithFit: 'newer' })).toBe('broken');
    // Never run, so an agent's edit is not to blame; and kumiki ahead of Kigumi is nothing to fix in the frame.
    expect(kind({ mismatch: { newer: false }, agentEdited: true })).toBe('outdated');
    expect(kind({ mismatch: { newer: true } })).toBeNull();
});

test('how a kumiki version compares with those this Kigumi works with', () => {
    const fit = (version) => kumikiFit(version, '0.9.14', '0.9.11');
    expect(['0.8.30', '0.9.10', '0.9.11', '0.9.40', '0.10.0', '1.0.0'].map(fit)).toEqual(['older', 'older', 'fits', 'fits', 'newer', 'newer']);
    expect(kumikiFit('0.1.0', '999.0.0', '0.9.11')).toBe('fits');
});

test('the prompt says what failed, and for an outdated frame that it is, with the end of the traceback', () => {
    const details = { type: 'NameError', message: 'brace', traceback: `${'x'.repeat(MAX_TRACEBACK_CHARS)}the end` };
    const broken = failurePrompt({ kind: 'broken', file: 'a.py', details });
    expect(broken.text).toBe('a.py fails to load. Please debug it.');
    expect(broken.full).toContain('NameError: brace');
    expect(broken.full.endsWith('the end')).toBe(true);
    expect(broken.full.length).toBeLessThan(MAX_TRACEBACK_CHARS + 200);
    const outdated = failurePrompt({ kind: 'outdated', file: 'a.py', details, builtWith: '0.8.1', installed: '0.9.11' });
    expect(outdated.text).toMatch(/older version of kumiki \(0\.8\.1\).*update it to kumiki 0\.9\.11/);
});

test('for a shared frame, the prompt says to fix a copy, and to open the default project for it when none is open', () => {
    const details = { type: 'NameError', message: 'brace', traceback: null };
    const of = (projectOpen) => failurePrompt({ kind: 'broken', file: 'shed.py', details, shared: { id: 'abc', title: 'Little shed' }, projectOpen });
    expect(of(true).text).toBe('The shared frame "Little shed" fails to load. Please debug it.');
    expect(of(true).full).toMatch(/id abc.*read-only[^]*open project with copy_shared_to_project/);
    expect(of(true).full).not.toContain('default');
    expect(of(false).full).toMatch(/No project is open: open the default project \(open_project with default: true\), then copy it in with copy_shared_to_project/);
});

test("a frame's version is kept by its path in the project; one outside it has none", () => {
    const frame = path.join(root, 'sheds', 'a.py');
    expect(frameVersion(root, frame)).toBeNull();
    setFrameVersion(root, frame, '0.9.11');
    setFrameVersion(root, path.join(root, '..', 'b.py'), '0.9.11');
    expect(frameVersion(root, frame)).toBe('0.9.11');
    expect(JSON.parse(fs.readFileSync(path.join(root, '.kigumi', 'frame-versions.json'), 'utf8'))).toEqual({ 'sheds/a.py': '0.9.11' });
    fs.writeFileSync(path.join(root, '.kigumi', 'frame-versions.json'), 'not json');
    expect(frameVersion(root, frame)).toBeNull();
});

test("an edit is the agent's until the file is changed by someone else", async () => {
    const files = createProjectFiles({ root: () => root });
    const tools = createFileTools({ files }).map((tool) => notingEdits(tool, files));
    const frame = path.join(root, 'a.py');
    const run = (name, args) => tools.find((tool) => tool.name === name).run(args);
    await run('write_file', { file_path: 'a.py', content: 'legs = 4\n' });
    expect(isAgentsEdit(frame)).toBe(true);
    await run('edit_file', { file_path: 'a.py', old_string: '4', new_string: '3' });
    expect(isAgentsEdit(frame)).toBe(true);
    fs.writeFileSync(frame, 'legs = 5\n');
    expect(isAgentsEdit(frame)).toBe(false);
    await run('read_file', { file_path: 'a.py' });
    expect(isAgentsEdit(frame)).toBe(false);
    noteAgentEdit(path.join(root, 'gone.py'));
    expect(isAgentsEdit(path.join(root, 'gone.py'))).toBe(false);
});
