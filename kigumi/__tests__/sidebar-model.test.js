jest.mock('../frame-scanner', () => ({
  scanWorkspaceForFrames: jest.fn(),
}));
jest.mock('../discovery-adapter', () => ({
  discoverDependencyContent: jest.fn(),
}));
jest.mock('../project-initializer', () => ({
  getInitializationStatus: jest.fn(),
  isInitializationInProgress: jest.fn(),
}));

const { scanWorkspaceForFrames } = require('../frame-scanner');
const { discoverDependencyContent } = require('../discovery-adapter');
const { getInitializationStatus, isInitializationInProgress } = require('../project-initializer');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { getHost, setHost } = require('../host');
const { SidebarModel, ROW_ACTIONS } = require('../sidebar-model');

let workspaceRoots;

function findNode(nodes, predicate) {
  for (const node of nodes) {
    if (predicate(node)) return node;
    const found = node.children && findNode(node.children, predicate);
    if (found) return found;
  }
  return null;
}

function rootOf(model, type) {
  return model.getTree().find((node) => node.type === type);
}

beforeEach(() => {
  jest.clearAllMocks();
  workspaceRoots = ['/test/workspace'];
  setHost({
    locale: 'en',
    workspaceRoots: () => workspaceRoots,
    getConfig: (_key, fallback) => fallback,
  });
  getInitializationStatus.mockReturnValue({ projectStatus: 'existing-project', isInitialized: true, hasExistingProject: true });
  isInitializationInProgress.mockReturnValue(false);
  scanWorkspaceForFrames.mockResolvedValue({ frameFiles: [], patternbookFiles: [], scanErrors: [] });
  discoverDependencyContent.mockResolvedValue({
    kumikiPatterns: [], kumikiExamples: [], dependencyPatterns: [], dependencyExamples: [],
  });
});

describe('scanning', () => {
  test('local development lists the designs of a kumiki-designs checkout beside the workspace', async () => {
    const parent = fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-sibling-'));
    const examples = path.join(parent, 'kumiki-designs', 'kumiki_designs', 'examples');
    fs.mkdirSync(path.join(examples, 'furniture', 'tests'), { recursive: true });
    fs.writeFileSync(path.join(examples, 'furniture', 'stool.py'), '@frame\ndef stool():\n    pass\n');
    fs.writeFileSync(path.join(examples, 'furniture', 'helpers.py'), 'x = 1\n');
    fs.writeFileSync(path.join(examples, 'furniture', 'tests', 'test_stool.py'), '@frame\ndef t():\n    pass\n');
    workspaceRoots = [path.join(parent, 'kumiki')];
    getInitializationStatus.mockReturnValue({ projectStatus: 'local-dev', isInitialized: false });
    const model = new SidebarModel({});

    await model.refresh(true);

    expect(discoverDependencyContent).not.toHaveBeenCalled();
    expect(model._state.dependencyExamples.map((item) => item.sourceFile)).toEqual([path.join(examples, 'furniture', 'stool.py')]);
    const group = findNode(model.getTree(), (node) => node.key === 'library-frames:dep:kumiki-designs');
    expect(group).toBeTruthy();
    fs.rmSync(parent, { recursive: true, force: true });
  });

  test('with no project open, a library without kumiki-designs is updated once, then scanned', async () => {
    workspaceRoots = [];
    setHost({ ...getHost(), projects: {} });
    const library = { root: '/storage/library', ready: () => true, preparing: false, hasDesigns: () => false };
    const updateLibrary = jest.fn();
    const model = new SidebarModel({ library, updateLibrary });

    await model.refresh(true);
    expect(updateLibrary).toHaveBeenCalledTimes(1);
    expect(discoverDependencyContent).not.toHaveBeenCalled();

    await model.refresh(true);
    expect(updateLibrary).toHaveBeenCalledTimes(1);
    expect(discoverDependencyContent).toHaveBeenCalled();
  });

  test('with no workspace it says to open one and lists nothing', async () => {
    workspaceRoots = [];
    const model = new SidebarModel();
    await model.refresh(true);

    expect(model.state.workspaceRoot).toBeNull();
    expect(model.state.discoveryErrors).toContain('Open a workspace folder to use Kigumi Explorer.');
    expect(rootOf(model, 'errorsRoot')).toBeDefined();
  });

  test('isScanning is set while the scan runs and cleared after', async () => {
    const model = new SidebarModel();
    const scan = model.refresh(true);
    expect(model.state.isScanning).toBe(true);
    await scan;
    expect(model.state.isScanning).toBe(false);
  });

  test('listeners hear about the scan starting and finishing', async () => {
    const model = new SidebarModel();
    const listener = jest.fn();
    model.onDidChange(listener);
    await model.refresh(true);
    expect(listener).toHaveBeenCalledTimes(2);
  });

  test('ensureLoaded scans once', () => {
    const model = new SidebarModel();
    model.ensureLoaded();
    model.ensureLoaded();
    expect(scanWorkspaceForFrames).toHaveBeenCalledTimes(1);
  });

  test("refreshWorkspace rescans the workspace's files only, keeping the shipped patterns", async () => {
    discoverDependencyContent.mockResolvedValue({
      kumikiPatterns: [{ name: 'shipped one' }], kumikiExamples: [], dependencyPatterns: [], dependencyExamples: [],
    });
    const model = new SidebarModel();
    await model.refresh(true);
    const shipped = model.state.shippedPatterns;
    expect(discoverDependencyContent).toHaveBeenCalledTimes(1);

    scanWorkspaceForFrames.mockResolvedValue({ scanErrors: [], patternbookFiles: [],
      frameFiles: [{ filePath: '/ws/box.py', relativePath: 'box.py', chosenFrameName: 'box', allFrameNames: ['box'] }] });
    await model.refreshWorkspace();

    expect(scanWorkspaceForFrames).toHaveBeenCalledTimes(2);
    expect(discoverDependencyContent).toHaveBeenCalledTimes(1);
    expect(model.state.shippedPatterns).toBe(shipped);
    expect(model.listsFile('/ws/box.py')).toBe(true);
    expect(model.listsFile('/ws/other.py')).toBe(false);
    expect(model.state.isScanning).toBe(false);
  });

  test('refreshWorkspace before any scan does a full one', async () => {
    const model = new SidebarModel();
    await model.refreshWorkspace();
    expect(scanWorkspaceForFrames).toHaveBeenCalledTimes(1);
    expect(discoverDependencyContent).toHaveBeenCalledTimes(1);
  });

  test('an uninitialized project is not scanned', async () => {
    getInitializationStatus.mockReturnValue({ projectStatus: 'no-project', isInitialized: false, hasExistingProject: false });
    const model = new SidebarModel();
    await model.refresh(true);

    expect(scanWorkspaceForFrames).not.toHaveBeenCalled();
    expect(discoverDependencyContent).not.toHaveBeenCalled();
    expect(model.getTree().some((node) => node.type === 'kumikiVersionAction')).toBe(false);
  });

  test('discovered patternbooks expand into one item per pattern name', async () => {
    discoverDependencyContent.mockResolvedValue({
      kumikiPatternbooks: [{
        sourceFile: '/deps/kumiki/patterns/basic.py',
        patternbookName: 'basic',
        patternNames: ['half_lap', 'bridle_joint'],
        groupNames: [],
      }],
      kumikiExamples: [],
      dependencyPatternbooks: [],
      dependencyExamples: [],
    });
    const model = new SidebarModel();
    await model.refresh(true);

    expect(model.state.shippedPatterns.map((p) => p.name)).toEqual(['bridle_joint', 'half_lap']);
  });

  test('shipped patterns and examples are shown by their names in the host language, by full path', async () => {
    setHost({ locale: 'ja', workspaceRoots: () => workspaceRoots, getConfig: (_key, fallback) => fallback });
    discoverDependencyContent.mockResolvedValue({
      kumikiPatternbooks: [{
        sourceFile: '/deps/kumiki/patterns/basic.py',
        patternbookName: 'basic',
        patternNames: ['face_aligned'],
        patterns: [
          { path: 'basic/miter/face_aligned', names: { en: 'Face-aligned miter', ja: '面を揃えた留め' } },
          { path: 'basic/butt/face_aligned' },
        ],
        title: { en: 'Basic joints', ja: '基本の継手・仕口' },
      }],
      kumikiExamples: ['/deps/kumiki/patterns/structures/shed.py'],
      exampleTitles: { '/deps/kumiki/patterns/structures/shed.py': { en: 'Shed', ja: '小屋' } },
      dependencyPatternbooks: [],
      dependencyExamples: [],
    });
    const model = new SidebarModel();
    await model.refresh(true);
    const group = findNode(model.getTree(), (node) => node.type === 'patternbookGroup');
    const example = findNode(model.getTree(), (node) => node.key === 'frame-file:library:/deps/kumiki/patterns/structures/shed.py');

    expect(group.label).toBe('基本の継手・仕口');
    expect(group.children.map((child) => [child.label, child.data.patternName])).toEqual([
      ['face_aligned', 'basic/butt/face_aligned'], ['面を揃えた留め', 'basic/miter/face_aligned']]);
    expect(example.label).toBe('小屋');
  });

  const exampleGroups = async (examples) => {
    discoverDependencyContent.mockResolvedValue({ kumikiPatternbooks: [], dependencyPatternbooks: [], kumikiExamples: [], dependencyExamples: [], ...examples });
    const model = new SidebarModel();
    await model.refresh(true);
    return findNode(model.getTree(), (node) => node.key === 'example-frames-root').children;
  };
  const shape = (nodes) => nodes.map((one) => (one.type === 'frameFile' ? one.label : [one.label, shape(one.children)]));

  test('a dependency\'s example frames are one group, named for its package, with its folders first', async () => {
    const groups = await exampleGroups({ dependencyExamples: [
      '/deps/kumiki_designs/examples/shed/oscarshed.py', '/deps/kumiki_designs/examples/gate/torii.py',
      '/deps/kumiki_designs/examples/shed/big/barn.py', '/deps/kumiki_designs/examples/arch.py'] });

    expect(groups.map((group) => group.key)).toEqual(['library-frames:dep:kumiki-designs']);
    expect(shape(groups)).toEqual([['kumiki-designs', [['gate', ['torii']], ['shed', [['big', ['barn']], 'oscarshed']], 'arch']]]);
    const shed = groups[0].children[1];
    expect(shed).toMatchObject({ key: 'library-frame-folder:library-frames:dep:kumiki-designs:shed', type: 'libraryFrameFolder', icon: 'folder', expanded: false });
    expect(shed.children[0].key).toBe('library-frame-folder:library-frames:dep:kumiki-designs:shed/big');
    expect(shed.children[1]).toMatchObject({
      key: 'frame-file:library:/deps/kumiki_designs/examples/shed/oscarshed.py', rowActions: ['viewSource', 'duplicate', 'openInViewer'] });
  });

  test('a lone folder holding all of a group\'s example frames is left out', async () => {
    const groups = await exampleGroups({
      kumikiExamples: ['/deps/kumiki/patterns/structures/shed.py', '/deps/kumiki/patterns/structures/bench.py'],
      dependencyExamples: ['/deps/other_lib/examples/a/b/one.py', '/deps/other_lib/examples/a/c/two.py'],
    });

    expect(shape(groups)).toEqual([['Kumiki', ['bench', 'shed']], ['other-lib', [['b', ['one']], ['c', ['two']]]]]);
  });

  test('the same folder name in two packages, and the same file name in two folders, have their own keys', async () => {
    const groups = await exampleGroups({
      kumikiExamples: ['/deps/kumiki/examples/shed/a.py', '/deps/kumiki/examples/gate/a.py'],
      dependencyExamples: ['/deps/other_lib/examples/shed/a.py', '/deps/other_lib/examples/gate/a.py'],
    });
    const keys = [];
    findNode(groups, (node) => { keys.push(node.key); return false; });

    expect(keys).toHaveLength(10);
    expect(new Set(keys).size).toBe(keys.length);
  });
});

describe('status rows', () => {
  test('when the newest kumiki can\'t be looked up, it says what is installed, with no update to offer', async () => {
    const model = new SidebarModel();
    await model.refresh(true);
    model._state.kumikiInstalledVersion = '0.9.0';
    model._state.kumikiLatestVersion = 'unknown';
    const row = model.getTree().find((node) => node.type === 'kumikiVersionAction');
    expect(row.key).toBe('kumiki-version-installed');
    expect(row.label).toBe('Kumiki v0.9.0');
    expect(row.description).toBe("couldn't check for a newer one");
    expect(row.action).toBeUndefined();
  });

  test('where kumiki comes with the host, the row says so rather than that the check failed', async () => {
    const model = new SidebarModel();
    await model.refresh(true);
    model._state.kumikiInstalledVersion = '0.9.0';
    getHost().bundlesKumiki = true;
    try {
      const row = model.getTree().find((node) => node.type === 'kumikiVersionAction');
      expect(row.description).toBe('comes with Kigumi in the browser');
      expect(row.action).toBeUndefined();
    } finally {
      delete getHost().bundlesKumiki;
    }
  });

  test('Close Project shows only where the host can close a project (not VS Code), and one is open', async () => {
    const closeRow = async () => {
      const model = new SidebarModel();
      await model.refresh(true);
      return model.getTree().find((node) => node.type === 'closeProjectAction');
    };
    expect(await closeRow()).toBeUndefined();

    setHost({ locale: 'en', workspaceRoots: () => workspaceRoots, getConfig: (_key, fallback) => fallback, closeProject: async () => {} });
    expect((await closeRow()).action).toEqual({ command: 'kigumi.closeProject', arguments: [] });
    workspaceRoots = [];
    expect(await closeRow()).toBeUndefined();
  });

  test('with no project open, Open Project and the recent ones take the place of Initialize Project', async () => {
    workspaceRoots = [];
    setHost({
      locale: 'en', workspaceRoots: () => workspaceRoots, getConfig: (_key, fallback) => fallback,
      projects: { open: async () => {}, recent: () => [1, 2, 3, 4, 5, 6].map((n) => ({ id: `p${n}`, label: `Project ${n}` })) },
    });
    const model = new SidebarModel();
    await model.refresh(true);
    const tree = model.getTree();
    // Only the hint that a project is needed to edit frames, in place of Initialize Project.
    expect(tree.filter((row) => row.type === 'projectStatusAction').map((row) => row.key)).toEqual(['no-project-hint']);
    const rows = tree.filter((row) => row.type === 'openProjectAction');
    expect(rows[0].action).toEqual({ command: 'kigumi.openProject', arguments: [] });
    expect(rows.slice(1).map((row) => row.label)).toEqual(['Project 1', 'Project 2', 'Project 3', 'Project 4', 'Project 5']);
    expect(rows.map((row) => Boolean(row.nested))).toEqual([false, true, true, true, true, true]);
    expect(rows[1].action).toEqual({ command: 'kigumi.openRecentProject', arguments: ['p1'] });
    expect(tree.some((row) => row.type === 'kumikiWebsiteAction')).toBe(true);
  });

  test('a host whose own About links to the website has no Go to Kumiki Website row', async () => {
    for (const roots of [[], ['/ws']]) {
      workspaceRoots = roots;
      setHost({ locale: 'en', workspaceRoots: () => workspaceRoots, getConfig: (_key, fallback) => fallback,
        aboutLinksWebsite: true, projects: { open: async () => {} } });
      const model = new SidebarModel();
      await model.refresh(true);
      expect(model.getTree().some((row) => row.type === 'kumikiWebsiteAction')).toBe(false);
    }
  });

  test('a library example frame is known by its file, and a project frame is not', () => {
    const model = new SidebarModel();
    model._state.shippedExamples = [{ sourceFile: '/lib/kumiki/patterns/structures/bench.py', name: 'bench' }];
    model._state.frames = [{ filePath: '/ws/frame.py', relativePath: 'frame.py' }];
    expect(model.isLibraryExample('/lib/kumiki/patterns/structures/bench.py')).toBe(true);
    expect(model.isLibraryExample('/ws/frame.py')).toBe(false);
    expect(model.isLibraryExample(null)).toBe(false);
  });

  test('with a project open, there is no Open Project row', async () => {
    setHost({ locale: 'en', workspaceRoots: () => workspaceRoots, getConfig: (_key, fallback) => fallback, projects: { open: async () => {} } });
    const model = new SidebarModel();
    await model.refresh(true);
    expect(model.getTree().find((row) => row.type === 'openProjectAction')).toBeUndefined();
  });

  test('an initialized project shows its status and runs the project action', async () => {
    const model = new SidebarModel();
    await model.refresh(true);
    const status = model.getTree().filter((node) => node.type === 'projectStatusAction');

    expect(status).toHaveLength(1);
    expect(status[0].key).toBe('project-status-initialized');
    expect(status[0].action).toEqual({ command: 'kigumi.initializeProjectInWorkspace', arguments: [] });
  });

  test('initializing replaces the initialize action', async () => {
    getInitializationStatus.mockReturnValue({ projectStatus: 'no-project', isInitialized: false, hasExistingProject: false });
    isInitializationInProgress.mockReturnValue(true);
    const model = new SidebarModel();
    await model.refresh(true);
    const labels = model.getTree().map((node) => node.label);

    expect(labels).toContain('Initializing project...');
    expect(labels).not.toContain('Initialize Project');
  });

  test('an out-of-date kumiki offers the update', async () => {
    const model = new SidebarModel({
      getKumikiVersionInfo: async () => ({ installedVersion: '0.8.0', latestVersion: '0.8.1' }),
    });
    await model.refresh(true);
    const version = rootOf(model, 'kumikiVersionAction');

    expect(version.key).toBe('kumiki-version-update');
    expect(version.action.command).toBe('kigumi.updateKumiki');
  });
});

describe('tree', () => {
  function withWorkspacePatterns(model, patterns) {
    model._state.workspacePatternbooks = [{ filePath: '/ws/book.py', patternbookName: 'book', patterns }];
  }

  test('workspace patterns nest by path, and a main-tagged folder opens its pattern', () => {
    const model = new SidebarModel();
    withWorkspacePatterns(model, [
      { path: 'shed', tags: ['main'] },
      { path: 'shed/wall', tags: [] },
      { path: 'stool', tags: [] },
    ]);
    const workspace = findNode(model.getTree(), (node) => node.key === 'pattern-section:workspace-patternbooks');
    const [shed, stool] = workspace.children;

    expect(shed.type).toBe('workspacePatternFolder');
    expect(shed.action).toEqual({ command: 'kigumi.openPatternFromSidebar', arguments: [{ sourceFile: '/ws/book.py', patternName: 'shed' }] });
    expect(shed.children.map((child) => child.label)).toEqual(['wall']);
    expect(stool.action.arguments).toEqual([{ sourceFile: '/ws/book.py', patternName: 'stool' }]);
  });

  test('workspace patterns and folders show their names; the first book to name a folder wins', () => {
    const model = new SidebarModel();
    model._state.workspacePatternbooks = [
      { filePath: '/ws/a.py', patternbookName: 'a', folderNames: { corner: { en: 'Corner joints' } },
        patterns: [{ path: 'corner/miter', tags: [], names: { en: 'Miter' } }] },
      { filePath: '/ws/b.py', patternbookName: 'b', folderNames: { corner: { en: 'Corners' } },
        patterns: [{ path: 'corner/lap', tags: [] }] },
    ];
    const workspace = findNode(model.getTree(), (node) => node.key === 'pattern-section:workspace-patternbooks');
    const [corner] = workspace.children;

    expect(corner.label).toBe('Corner joints');
    expect(corner.children.map((child) => child.label)).toEqual(['lap', 'Miter']);
  });

  test('the filter finds a row by its path, its file, its tags and its names in every language', () => {
    const model = new SidebarModel();
    model._state.workspacePatternbooks = [{ filePath: '/ws/scarf_patterns.py', patternbookName: 'scarf_patterns',
      folderNames: { splice: { en: 'Splices', ja: '継手' } },
      patterns: [{ path: 'splice/blind_scarf', tags: ['main'], names: { en: 'Blind scarf', ja: '隠し金輪継ぎ' } }] }];
    model._state.frames = [{ filePath: '/ws/sheds/shed.py', relativePath: 'sheds/shed.py', title: { en: 'Shed', ja: '小屋' } }];
    const tree = model.getTree();
    const folder = findNode(tree, (node) => node.key === 'workspace-pattern-folder:splice');

    expect(folder.search).toBe('splice Splices 継手');
    expect(folder.children[0].search).toBe('splice/blind_scarf Blind scarf 隠し金輪継ぎ main scarf_patterns');
    expect(findNode(tree, (node) => node.key === 'frame-file:workspace:/ws/sheds/shed.py').search).toBe('shed sheds/shed.py Shed 小屋');
  });

  test('a workspace frame with a title shows it, with its path on hover', () => {
    const model = new SidebarModel();
    model._state.frames = [{ filePath: '/ws/shed.py', relativePath: 'shed.py', title: { en: 'Shed' } }];
    const row = findNode(model.getTree(), (node) => node.key === 'frame-file:workspace:/ws/shed.py');

    expect([row.label, row.tooltip]).toEqual(['Shed', 'shed.py']);
  });

  test('ungrouped, workspace patterns are a flat sorted list', () => {
    const model = new SidebarModel();
    withWorkspacePatterns(model, [{ path: 'b/z', tags: [] }, { path: 'a', tags: [] }]);
    model.toggleGroupByPatternbook();
    const workspace = findNode(model.getTree(), (node) => node.key === 'pattern-section:workspace-patternbooks');

    expect(workspace.children.map((child) => child.label)).toEqual(['a', 'z']);
  });

  test('a library patternbook group only opens and closes: it does not open every pattern in it', () => {
    const model = new SidebarModel();
    model._state.shippedPatterns = [{ sourceFile: '/deps/book.py', name: 'a', patternbookName: 'book' }];
    const group = findNode(model.getTree(), (node) => node.type === 'patternbookGroup');

    expect(group.action).toBeUndefined();
    expect(group.children.map((child) => child.label)).toEqual(['a']);
  });

  test('keys are unique across the tree', async () => {
    const model = new SidebarModel();
    withWorkspacePatterns(model, [{ path: 'a', tags: [] }]);
    model._state.frames = [{ filePath: '/ws/frame.py', relativePath: 'frame.py' }];
    model._state.shippedPatterns = [{ sourceFile: '/deps/book.py', name: 'a', patternbookName: 'book' }];
    const keys = [];
    (function walk(nodes) {
      for (const node of nodes) {
        keys.push(node.key);
        if (node.children) walk(node.children);
      }
    })(model.getTree());

    expect(new Set(keys).size).toBe(keys.length);
  });
});

describe('row actions', () => {
  test('only library rows can be duplicated to the workspace', () => {
    const model = new SidebarModel();
    model._state.workspacePatternbooks = [{ filePath: '/ws/book.py', patterns: [{ path: 'mine', tags: [] }] }];
    model._state.shippedPatterns = [{ sourceFile: '/deps/book.py', name: 'theirs', patternbookName: 'book' }];
    const tree = model.getTree();
    const mine = findNode(tree, (node) => node.label === 'mine');
    const theirs = findNode(tree, (node) => node.label === 'theirs');
    const group = findNode(tree, (node) => node.type === 'patternbookGroup');

    expect(mine.rowActions).toEqual(['viewSource', 'openInViewer', 'openInNewWindow']);
    expect(theirs.rowActions).toEqual(['viewSource', 'duplicate', 'openInViewer', 'openInNewWindow']);
    expect(group.rowActions).toEqual(['viewSource', 'duplicate']);
  });

  test('a project frame can be deleted; a library frame can be duplicated instead', () => {
    const model = new SidebarModel();
    model._state.frames = [{ filePath: '/ws/frame.py', relativePath: 'frame.py' }];
    model._state.shippedExamples = [{ sourceFile: '/deps/example.py', name: 'example' }];
    const tree = model.getTree();

    expect(findNode(tree, (node) => node.label === 'frame.py').rowActions).toEqual(['viewSource', 'openInViewer', 'deleteFile']);
    expect(findNode(tree, (node) => node.label === 'example').rowActions).toEqual(['viewSource', 'duplicate', 'openInViewer']);
  });

  test('a project frame can be copied to another project where the host can do that', () => {
    const model = new SidebarModel({ copyToProject: true });
    model._state.frames = [{ filePath: '/ws/frame.py', relativePath: 'frame.py' }];
    expect(findNode(model.getTree(), (node) => node.label === 'frame.py').rowActions)
      .toEqual(['viewSource', 'openInViewer', 'copyToOtherProject', 'deleteFile']);
  });

  test('every row action names a known action', () => {
    const model = new SidebarModel();
    model._state.frames = [{ filePath: '/ws/frame.py', relativePath: 'frame.py' }];
    model._state.shippedPatterns = [{ sourceFile: '/deps/book.py', name: 'a', patternbookName: 'book' }];
    const used = new Set();
    (function walk(nodes) {
      for (const node of nodes) {
        (node.rowActions || []).forEach((id) => used.add(id));
        if (node.children) walk(node.children);
      }
    })(model.getTree());

    expect(used.size).toBeGreaterThan(0);
    for (const id of used) {
      expect(ROW_ACTIONS[id]).toBeDefined();
    }
  });
});

describe('test snapshot', () => {
  test('lists roots with their child counts', async () => {
    const model = new SidebarModel();
    scanWorkspaceForFrames.mockResolvedValue({
      frameFiles: [{ filePath: '/ws/frame.py', relativePath: 'frame.py' }],
      patternbookFiles: [],
      scanErrors: [],
    });
    const snapshot = await model.getTestSnapshot();
    const frames = snapshot.roots.find((root) => root.key === 'frames-root');

    expect(snapshot.state.frameCount).toBe(1);
    expect(frames.childLabels).toEqual(['frame.py', 'New Frame…']);
    expect(snapshot.groupByPatternbook).toBe(true);
  });
});

describe('all files', () => {
  let root;

  function filesHost(extra = {}) {
    setHost({
      locale: 'en',
      workspaceRoots: () => [root],
      getConfig: (_key, fallback) => fallback,
      showsFileBrowser: true,
      ...extra,
    });
  }

  beforeEach(() => {
    root = fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-files-'));
    for (const dir of ['patterns', 'docs', '.venv', '__pycache__']) {
      fs.mkdirSync(path.join(root, dir));
    }
    fs.writeFileSync(path.join(root, 'b_frame.py'), '');
    fs.writeFileSync(path.join(root, 'a_notes.txt'), '');
    fs.writeFileSync(path.join(root, 'patterns', 'book.py'), '');
  });

  afterEach(() => fs.rmSync(root, { recursive: true, force: true }));

  test('a host without a file browser shows none', () => {
    expect(rootOf(new SidebarModel(), 'filesRoot')).toBeUndefined();
  });

  test('the root comes first, collapsed and not listed until opened', () => {
    filesHost();
    const model = new SidebarModel();
    const tree = model.getTree().filter((one) => !one.type.startsWith('project') && !one.type.startsWith('kumiki'));

    expect(tree[0]).toMatchObject({ type: 'filesRoot', expanded: false, lazyDir: root, children: [] });
  });

  test('an opened folder lists folders first, then files, leaving out the excluded', async () => {
    filesHost();
    const model = new SidebarModel();
    await model.openFolder(root);
    const files = rootOf(model, 'filesRoot');

    expect(files.lazyDir).toBeUndefined();
    expect(files.children.map((child) => child.label)).toEqual(['docs', 'patterns', 'a_notes.txt', 'b_frame.py']);
    expect(findNode(files.children, (one) => one.label === 'patterns').lazyDir).toBe(path.join(root, 'patterns'));
  });

  test('of .kigumi only its saved drawings show, and .kigumi without them not at all', async () => {
    filesHost();
    const kigumi = path.join(root, '.kigumi');
    fs.mkdirSync(path.join(kigumi, 'logs'), { recursive: true });
    const model = new SidebarModel();
    await model.openFolder(root);
    expect(rootOf(model, 'filesRoot').children.map((child) => child.label)).not.toContain('.kigumi');

    fs.mkdirSync(path.join(kigumi, 'drawings'));
    fs.writeFileSync(path.join(kigumi, 'drawings', 'b_frame.json'), '{}');
    fs.writeFileSync(path.join(kigumi, 'kigumi.yaml'), '');
    await model.openFolder(kigumi);
    await model.openFolder(path.join(kigumi, 'drawings'));
    await model.refreshFiles();
    const folder = findNode(rootOf(model, 'filesRoot').children, (one) => one.label === '.kigumi');
    expect(folder.children.map((child) => child.label)).toEqual(['drawings']);
    expect(folder.children[0].children.map((child) => child.label)).toEqual(['b_frame.json']);
  });

  test('the exclude setting replaces the default', async () => {
    filesHost({ getConfig: (key, fallback) => (key === 'app.filesExclude' ? ['*.txt'] : fallback) });
    const model = new SidebarModel();
    await model.openFolder(root);

    const labels = rootOf(model, 'filesRoot').children.map((child) => child.label);
    expect(labels).toEqual(expect.arrayContaining(['.venv', '__pycache__', 'b_frame.py']));
    expect(labels).not.toContain('a_notes.txt');
  });

  test('frames and patternbooks keep their icons; a click opens the source; Python files open in the viewer; any file or folder reveals', async () => {
    filesHost();
    const frame = path.join(root, 'b_frame.py');
    const book = path.join(root, 'patterns', 'book.py');
    scanWorkspaceForFrames.mockResolvedValue({
      frameFiles: [{ filePath: frame, relativePath: 'b_frame.py' }],
      patternbookFiles: [{ filePath: book, relativePath: 'patterns/book.py', patterns: [] }],
      scanErrors: [],
    });
    const model = new SidebarModel();
    await model.refresh(true);
    await model.openFolder(root);
    await model.openFolder(path.join(root, 'patterns'));
    const byLabel = (label) => findNode(rootOf(model, 'filesRoot').children, (one) => one.label === label);

    expect(byLabel('b_frame.py')).toMatchObject({
      icon: 'fish2-very-sad', rowActions: ['openInViewer', 'newFile', 'revealInFileManager', 'deleteFile'],
      action: { command: 'kigumi.openFileSource', arguments: [frame] },
    });
    expect(byLabel('book.py').icon).toBe('library');
    expect(byLabel('a_notes.txt')).toMatchObject({ icon: 'file', rowActions: ['newFile', 'revealInFileManager', 'deleteFile'] });
    expect(byLabel('patterns').rowActions).toEqual(['newFile', 'revealInFileManager']);
    expect(rootOf(model, 'filesRoot').rowActions).toEqual(['newFile', 'revealInFileManager']);
  });

  test('a folder outside the workspace is not listed', async () => {
    filesHost();
    const model = new SidebarModel();
    await model.openFolder(os.tmpdir());

    expect(model.isFolderListed(os.tmpdir())).toBe(false);
  });

  test('refreshing lists opened folders again', async () => {
    filesHost();
    const model = new SidebarModel();
    await model.openFolder(root);
    fs.writeFileSync(path.join(root, 'c_new.py'), '');
    await model.refreshFiles();

    expect(rootOf(model, 'filesRoot').children.map((child) => child.label)).toContain('c_new.py');
  });
});
