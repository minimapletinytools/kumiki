jest.mock('../agent/kumiki-source', () => ({
  findKumikiSource: jest.fn(), findKumikiDesigns: jest.fn(async () => null), kumikiExamples: (source) => source && `${source}/patterns`, projectPython: () => 'python',
}));
jest.mock('../agent/kumiki-api', () => ({ pythonKumikiApi: () => () => {} }));
jest.mock('../agent/system-prompt', () => ({ loadSystemPrompt: () => () => '' }));
jest.mock('../agent/agent', () => ({ viewHost: (options) => options }));
const { findKumikiSource, findKumikiDesigns } = require('../agent/kumiki-source');
const { createProjectContext } = require('../agent/project-context');

test('an existing agent context follows project panels and ignores an old source lookup', async () => {
  let root = '/first';
  let panels = { value: 'first', list() { return this.value; } };
  let firstResult;
  findKumikiSource.mockImplementationOnce(() => new Promise((resolve) => { firstResult = resolve; }))
    .mockResolvedValueOnce('/second/library');
  const makeHost = createProjectContext({ root: () => root, panels: () => panels, run: () => {}, projects: () => ({}) });
  const host = makeHost();
  expect(host.panels.list()).toBe('first');
  root = '/second';
  panels = { value: 'second', list() { return this.value; } };
  makeHost();
  // The open project's lookup, not the old one's, which is still running.
  await host.kumikiLooked();
  expect(host.kumikiSource()).toBe('/second/library');
  firstResult('/first/library');
  await Promise.resolve();
  expect(host.kumikiSource()).toBe('/second/library');
  expect(host.workspaceFolders()).toEqual(['/second']);
  expect(host.panels.list()).toBe('second');
  panels = null;
  expect(host.panels.then).toBeUndefined();
  expect(() => host.panels.list()).toThrow('No project is open');
});

test("kumiki-designs' designs are found with kumiki, and may be read but not written", async () => {
  const fs = require('fs');
  const os = require('os');
  const path = require('path');
  const site = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-designs-')));
  const designs = path.join(site, 'kumiki_designs', 'examples');
  fs.mkdirSync(path.join(designs, 'shed'), { recursive: true });
  fs.mkdirSync(path.join(site, 'project'));
  fs.writeFileSync(path.join(designs, 'shed', 'oscarshed.py'), '# a shed\n');
  findKumikiSource.mockResolvedValueOnce(null);
  findKumikiDesigns.mockResolvedValueOnce(designs);
  const host = createProjectContext({ root: () => path.join(site, 'project'), panels: () => null, run: () => {}, projects: () => ({}) })();
  expect(host.kumikiDesigns()).toBeNull();
  await host.kumikiLooked();
  expect(host.kumikiDesigns()).toBe(designs);
  const file = path.join(designs, 'shed', 'oscarshed.py');
  expect(await host.files.read(file)).toBe('# a shed\n');
  await expect(host.files.write(file, 'changed')).rejects.toThrow();
  expect(fs.readFileSync(file, 'utf8')).toBe('# a shed\n');
  fs.rmSync(site, { recursive: true, force: true });
});
