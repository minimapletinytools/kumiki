/**
 * The Kigumi explorer's state and tree, as plain data. Host-neutral: the VS
 * Code webview view and the standalone app both render getTree().
 *
 * A node is { key, type, label, description?, tooltip?, icon, spin?,
 * expanded? (containers only), children?, action?, rowActions?, data?, search? }.
 * `search` is what else the filter finds the row by: its file, its path, its names in other languages.
 * `action` is the command run on click; `rowActions` lists the row's extra
 * actions from ROW_ACTIONS. A container with `lazyDir` set has not been
 * listed yet: the page asks for it (sidebarExpand) once it is opened.
 */

const fs = require('fs');
const path = require('path');
const { scanWorkspaceForFrames } = require('./frame-scanner');
const { discoverDependencyContent } = require('./discovery-adapter');
const { getInitializationStatus, isInitializationInProgress } = require('./project-initializer');
const { groupPatternsByPatternbook } = require('./pattern-source-utils');
const { createTranslator, localName } = require('./i18n');
const { FileTree, DEFAULT_FILES_EXCLUDE } = require('./sidebar-files');
const { getHost } = require('./host');

const t = (key, params) => createTranslator(getHost().locale)(key, params);
// A name from kumiki (i18n localName) in the host's language, else `fallback`.
const nameOr = (names, fallback) => localName(names, getHost().locale) || fallback;

/** The filter's other text for a row: each string, and every language of each names object. */
function searchText(...values) {
    return values.flatMap((value) => (value && typeof value === 'object' ? Object.values(value) : [value]))
        .filter((value) => typeof value === 'string' && value).join(' ');
}

// What the system's file manager is called, for "reveal in …".
const REVEAL_LABEL_KEY = { darwin: 'sidebar.action.revealInFinder', win32: 'sidebar.action.revealInExplorer' }[process.platform]
    || 'sidebar.action.revealInFolder';

// Extra row actions: `inline` ones also show as buttons on the row.
const ROW_ACTIONS = Object.freeze({
    viewSource: { command: 'kigumi.viewPatternSource', icon: 'go-to-file', labelKey: 'sidebar.action.viewSource', inline: true },
    duplicate: { command: 'kigumi.duplicatePatternToWorkspace', icon: 'copy', labelKey: 'sidebar.action.duplicate', inline: true },
    openInNewWindow: { command: 'kigumi.openPatternInNewWindow', icon: 'link-external', labelKey: 'sidebar.action.openInNewWindow', inline: false },
    openInViewer: { command: 'kigumi.openInViewer', icon: 'eye', labelKey: 'sidebar.action.openInViewer', inline: false },
    revealInFileManager: { command: 'kigumi.revealInFileManager', icon: 'folder-opened', labelKey: REVEAL_LABEL_KEY, inline: false },
    newFile: { command: 'kigumi.newFile', icon: 'new-file', labelKey: 'sidebar.action.newFile', inline: false },
    deleteFile: { command: 'kigumi.deleteFile', icon: 'trash', labelKey: 'sidebar.action.deleteFile', inline: false },
    sharePublicly: { command: 'kigumi.publishFrame', icon: 'link', labelKey: 'sidebar.action.sharePublicly', inline: false },
    viewSharedSource: { command: 'kigumi.viewSharedSource', icon: 'go-to-file', labelKey: 'sidebar.action.viewSource', inline: true },
    copyToProject: { command: 'kigumi.copyPublishToProject', icon: 'copy', labelKey: 'sidebar.action.copyToProject', inline: true },
    copyToOtherProject: { command: 'kigumi.copyFrameToProject', icon: 'copy', labelKey: 'sidebar.action.copyToOtherProject', inline: false },
    copyShareLink: { command: 'kigumi.copyPublishLink', icon: 'link', labelKey: 'sidebar.action.copyShareLink', inline: false },
    removeShared: { command: 'kigumi.removePublish', icon: 'close', labelKey: 'sidebar.action.removeShared', inline: false },
});

const LIBRARY_SECTIONS = new Set(['shipped-patterns', 'dependency-patterns']);

function emptyState(overrides = {}) {
    return {
        workspaceRoot: null,
        initStatus: null,
        kumikiInstalledVersion: 'unknown',
        kumikiLatestVersion: 'unknown',
        frames: [],
        workspacePatternbooks: [],
        shippedPatterns: [],
        dependencyPatterns: [],
        shippedExamples: [],
        dependencyExamples: [],
        scanErrors: [],
        discoveryErrors: [],
        isScanning: false,
        ...overrides,
    };
}

/** How many recent projects Project status lists when none is open. */
const MAX_RECENT_PROJECTS = 5;

function node(fields) {
    return { data: {}, ...fields };
}

function open(command, ...args) {
    return { command, arguments: args };
}

function patternRowActions(sectionKey) {
    return LIBRARY_SECTIONS.has(sectionKey)
        ? ['viewSource', 'duplicate', 'openInViewer', 'openInNewWindow']
        : ['viewSource', 'openInViewer', 'openInNewWindow'];
}

function byLabelThenDescription(a, b) {
    return `${a.label}:${a.description}`.localeCompare(`${b.label}:${b.description}`);
}

const emptyShipped = () => ({ shippedPatterns: [], dependencyPatterns: [], shippedExamples: [], dependencyExamples: [] });

/** In local development, the designs of a kumiki-designs checkout beside the workspace. */
function siblingDesigns(workspaceRoot) {
    const items = [];
    const walk = (folder) => {
        let entries = [];
        try {
            entries = fs.readdirSync(folder, { withFileTypes: true });
        } catch (_error) {
            return;
        }
        for (const entry of entries) {
            const filePath = path.join(folder, entry.name);
            if (entry.isDirectory()) {
                if (entry.name !== 'tests' && entry.name !== '__pycache__') walk(filePath);
            } else if (entry.name.endsWith('.py') && /^\s*@frame\b/m.test(fs.readFileSync(filePath, 'utf8'))) {
                const name = path.basename(filePath, '.py');
                items.push({ sourceFile: filePath, name, label: name, groups: [] });
            }
        }
    };
    walk(path.resolve(workspaceRoot, '..', 'kumiki-designs', 'kumiki_designs', 'examples'));
    return items;
}

class SidebarModel {
    /**
     * @param {object} [options]
     * @param {() => string|undefined} [options.getPythonCommand]
     * @param {(workspaceRoot: string) => Promise<{installedVersion, latestVersion}>} [options.getKumikiVersionInfo]
     * @param {(line: string) => void} [options.logLine]
     */
    constructor(options = {}) {
        this.options = options;
        this._listeners = new Set();
        this._didLoadOnce = false;
        this._scanPromise = null;
        this._groupByPatternbook = true;
        this._state = emptyState();
        this._files = new FileTree({
            getExclude: () => getHost().getConfig('app.filesExclude', DEFAULT_FILES_EXCLUDE),
            onChange: () => this._fire(),
        });
    }

    onDidChange(listener) {
        this._listeners.add(listener);
        return { dispose: () => this._listeners.delete(listener) };
    }

    _fire() {
        for (const listener of [...this._listeners]) {
            listener();
        }
    }

    /** Draw the tree again, for a change outside the scan (the Shared list, the library). */
    changed() {
        this._fire();
    }

    dispose() {
        this._listeners.clear();
    }

    get state() {
        return this._state;
    }

    getGroupByPatternbook() {
        return this._groupByPatternbook;
    }

    toggleGroupByPatternbook() {
        this._groupByPatternbook = !this._groupByPatternbook;
        this._fire();
    }

    /** Lists a folder of the "All files" tree, if it is in the workspace. */
    async openFolder(dirPath) {
        const root = this._filesRoot();
        const relative = root && typeof dirPath === 'string' ? path.relative(root, dirPath) : '..';
        if (relative.startsWith('..') || path.isAbsolute(relative)) {
            return;
        }
        await this._files.open(dirPath);
    }

    isFolderListed(dirPath) {
        return this._files.entries(dirPath) !== null;
    }

    /** Lists the opened folders of the "All files" tree again. */
    refreshFiles() {
        return this._files.refresh();
    }

    ensureLoaded() {
        if (this._didLoadOnce) {
            return;
        }
        this._didLoadOnce = true;
        void this.refresh(false);
    }

    async refresh(forceRescan = true) {
        if (this._scanPromise && !forceRescan) {
            return this._scanPromise;
        }
        this._scanPromise = this._runFullScan()
            .finally(() => {
                this._scanPromise = null;
            });
        return this._scanPromise;
    }

    /**
     * Rescan only the workspace's own files, keeping the shipped patterns and kumiki versions from the
     * last full scan (they change only with kumiki). A full scan instead when there has been none.
     */
    async refreshWorkspace() {
        if (this._scanPromise) {
            await this._scanPromise.catch(() => {});
        }
        if (!this._state.workspaceRoot) {
            return this.refresh(true);
        }
        this._scanPromise = this._runFullScan({ workspaceOnly: true })
            .finally(() => {
                this._scanPromise = null;
            });
        return this._scanPromise;
    }

    /** Whether the sidebar lists `filePath` as a frame file or a pattern book. */
    listsFile(filePath) {
        const listed = (entries) => (entries || []).some((entry) => entry.filePath === filePath);
        return listed(this._state.frames) || listed(this._state.workspacePatternbooks);
    }

    async getTestSnapshot(options = {}) {
        if (options.forceRefresh !== false) {
            await this.refresh(true);
        }
        const roots = this.getTree();
        return {
            groupByPatternbook: this._groupByPatternbook,
            state: {
                workspaceRoot: this._state.workspaceRoot,
                frameCount: this._state.frames.length,
                workspacePatternbookCount: this._state.workspacePatternbooks.length,
                shippedPatternCount: this._state.shippedPatterns.length,
                dependencyPatternCount: this._state.dependencyPatterns.length,
                isScanning: this._state.isScanning,
                scanErrorCount: this._state.scanErrors.length,
                discoveryErrorCount: this._state.discoveryErrors.length,
            },
            roots: roots.map((root) => {
                const children = root.children || [];
                return {
                    key: root.key,
                    type: root.type,
                    label: root.label,
                    description: root.description || '',
                    childCount: children.length,
                    childLabels: children.slice(0, 20).map((child) => child.label),
                };
            }),
        };
    }

    async _runFullScan({ workspaceOnly = false } = {}) {
        const workspaceRoot = getHost().workspaceRoots()[0] || null;
        const library = this.options.library;
        if (!workspaceRoot && getHost().projects && library && library.ready()) {
            // No project open: kumiki's examples and patterns, from the library.
            // A library set up before kumiki-designs is brought up to date, once.
            if (!this._libraryUpdated && this.options.updateLibrary && library.hasDesigns && !library.hasDesigns()) {
                this._libraryUpdated = true;
                this.options.updateLibrary();
                return;
            }
            this._state = emptyState({ isScanning: true });
            this._fire();
            const timeoutMs = Math.max(1000, Number(getHost().getConfig('explorer.scanTimeoutSeconds', 15)) * 1000);
            const shipped = await this._scanShipped(library.root, timeoutMs).catch((error) => {
                this._state = emptyState({ discoveryErrors: [`Dependency discovery failed: ${error?.message || error}`] });
                return null;
            });
            this._state = { ...emptyState(), ...(shipped || {}), discoveryErrors: this._state.discoveryErrors || [], isScanning: false };
            this._fire();
            return;
        }
        if (!workspaceRoot) {
            this._state = emptyState({
                discoveryErrors: ['Open a workspace folder to use Kigumi Explorer.'],
            });
            this._fire();
            return;
        }

        const initStatus = getInitializationStatus(workspaceRoot);
        const isLocalDev = initStatus.projectStatus === 'local-dev';
        if (!isLocalDev && !initStatus.isInitialized) {
            this._state = emptyState({ workspaceRoot, initStatus });
            this._fire();
            return;
        }

        const timeoutSeconds = getHost().getConfig('explorer.scanTimeoutSeconds', 15);
        const timeoutMs = Math.max(1000, Number(timeoutSeconds) * 1000);
        if (workspaceOnly) {
            const result = await this._scanWorkspace(workspaceRoot, timeoutMs).catch(
                (error) => ({ frames: this._state.frames, patternbooks: this._state.workspacePatternbooks,
                    scanErrors: [{ filePath: workspaceRoot, reason: `Workspace scan failed: ${error?.message || error}` }] }),
            );
            this._state = { ...this._state, workspaceRoot, initStatus, frames: result.frames,
                workspacePatternbooks: result.patternbooks, scanErrors: result.scanErrors, isScanning: false };
            this._logScanIssues();
            this._fire();
            return;
        }

        const versionInfoPromise = this.options.getKumikiVersionInfo
            ? this.options.getKumikiVersionInfo(workspaceRoot)
            : Promise.resolve({ installedVersion: 'unknown', latestVersion: 'unknown' });

        this._state = { ...this._state, workspaceRoot, initStatus, isScanning: true };
        this._fire();

        const [workspaceResult, shippedResult] = await Promise.allSettled([
            this._scanWorkspace(workspaceRoot, timeoutMs),
            isLocalDev ? Promise.resolve({ ...emptyShipped(), dependencyExamples: siblingDesigns(workspaceRoot) }) : this._scanShipped(workspaceRoot, timeoutMs),
        ]);

        const scanErrors = [];
        let frames = [];
        let workspacePatternbooks = [];
        if (workspaceResult.status === 'fulfilled') {
            frames = workspaceResult.value.frames;
            workspacePatternbooks = workspaceResult.value.patternbooks;
            scanErrors.push(...workspaceResult.value.scanErrors);
        } else {
            scanErrors.push({ filePath: workspaceRoot, reason: `Workspace scan failed: ${workspaceResult.reason?.message || workspaceResult.reason}` });
        }

        const discoveryErrors = [];
        let shipped = emptyShipped();
        if (shippedResult && shippedResult.status === 'fulfilled' && shippedResult.value) {
            shipped = shippedResult.value;
        } else if (shippedResult && shippedResult.status === 'rejected') {
            discoveryErrors.push(`Dependency discovery failed: ${shippedResult.reason?.message || shippedResult.reason}`);
        }

        let kumikiInstalledVersion = 'unknown';
        let kumikiLatestVersion = 'unknown';
        try {
            const payload = await versionInfoPromise;
            kumikiInstalledVersion = (payload && payload.installedVersion) || 'unknown';
            kumikiLatestVersion = (payload && payload.latestVersion) || 'unknown';
        } catch (_error) {
            // Stays 'unknown'.
        }

        this._state = {
            workspaceRoot,
            initStatus,
            kumikiInstalledVersion,
            kumikiLatestVersion,
            frames,
            workspacePatternbooks,
            ...shipped,
            scanErrors,
            discoveryErrors,
            isScanning: false,
        };
        this._logScanIssues();
        this._fire();
    }

    _logScanIssues() {
        const logLine = this.options.logLine;
        const { discoveryErrors, scanErrors } = this._state;
        if (typeof logLine !== 'function' || (discoveryErrors.length === 0 && scanErrors.length === 0)) {
            return;
        }
        logLine('[explorer] Scan issues detected:');
        for (const message of discoveryErrors) {
            logLine(`[explorer] discovery error: ${message}`);
        }
        for (const err of scanErrors) {
            logLine(`[explorer] scan error: ${err && err.reason ? err.reason : String(err)}`);
            logLine(`[explorer] scan error file: ${err && err.filePath ? err.filePath : '<unknown>'}`);
        }
    }

    async _scanWorkspace(workspaceRoot, timeoutMs) {
        const result = await scanWorkspaceForFrames(workspaceRoot, {
            timeoutMs,
            pythonCommand: this.options.getPythonCommand?.(),
            logLine: this.options.logLine,
            showPoopTaggedJoints: getHost().getConfig('viewer.showPoopTaggedJoints', false),
        });
        return {
            frames: result.frameFiles || [],
            patternbooks: result.patternbookFiles || [],
            scanErrors: result.scanErrors || [],
        };
    }

    async _scanShipped(workspaceRoot, timeoutMs) {
        const dep = await discoverDependencyContent(workspaceRoot, {
            timeoutMs,
            pythonCommand: this.options.getPythonCommand?.(),
        });

        const titles = dep.exampleTitles || {};
        const toItem = (filePath) => ({
            sourceFile: filePath,
            name: path.basename(filePath, '.py'),
            label: nameOr(titles[filePath], path.basename(filePath, '.py')),
            groups: [],
        });

        const expandPatternbookRecords = (records, fallbackPaths) => {
            const normalizedRecords = Array.isArray(records)
                ? records
                : (fallbackPaths || []).map((filePath) => ({
                    sourceFile: filePath,
                    patternbookName: path.basename(filePath, '.py'),
                    patternNames: [path.basename(filePath, '.py')],
                    groupNames: [],
                }));

            const items = [];
            for (const rec of normalizedRecords) {
                const sourceFile = rec && rec.sourceFile;
                if (!sourceFile) {
                    continue;
                }
                const patternbookName = rec.patternbookName || path.basename(sourceFile, '.py');
                const patternbookLabel = nameOr(rec.title, patternbookName);
                if (Array.isArray(rec.patterns) && rec.patterns.length > 0) {
                    // By full path: two patterns in one book can share a last segment.
                    const paths = rec.patterns.map((p) => p.path);
                    for (const p of rec.patterns) {
                        items.push({ sourceFile, name: p.path, label: nameOr(p.names, p.path.split('/').pop()), names: p.names,
                            tags: p.tags, patternbookName, patternbookLabel, groups: [], patternNames: paths });
                    }
                    continue;
                }
                const names = Array.isArray(rec.patternNames) && rec.patternNames.length > 0
                    ? rec.patternNames
                    : [patternbookName];
                const uniqueNames = Array.from(new Set(names)).sort((a, b) => a.localeCompare(b));
                for (const name of uniqueNames) {
                    items.push({
                        sourceFile,
                        name,
                        patternbookName,
                        patternbookLabel,
                        groups: Array.isArray(rec.groupNames) ? rec.groupNames : [],
                        patternNames: uniqueNames,
                    });
                }
            }
            items.sort((a, b) => `${a.patternbookLabel}:${a.label || a.name}`.localeCompare(`${b.patternbookLabel}:${b.label || b.name}`));
            return items;
        };

        return {
            shippedPatterns: expandPatternbookRecords(dep.kumikiPatternbooks, dep.kumikiPatterns),
            shippedExamples: (dep.kumikiExamples || []).map(toItem),
            dependencyPatterns: expandPatternbookRecords(dep.dependencyPatternbooks, dep.dependencyPatterns),
            dependencyExamples: (dep.dependencyExamples || []).map(toItem),
        };
    }

    // -------------------------------------------------------------------------
    // Tree
    // -------------------------------------------------------------------------

    getTree() {
        const nodes = [...this._statusNodes()];
        const state = this._state;
        // No project open, where the host can open one (the app and the browser; VS Code has its own).
        if (!getHost().workspaceRoots()[0] && getHost().projects) {
            return [...nodes, ...this._noProjectNodes()];
        }

        const filesRoot = this._filesRoot();
        if (filesRoot) {
            nodes.push(this._folderNode(filesRoot, {
                key: 'files-root', type: 'filesRoot', label: t('sidebar.allFiles'), icon: 'files',
            }));
        }

        nodes.push(node({
            key: 'frames-root',
            type: 'framesRoot',
            label: state.isScanning ? t('sidebar.framesScanning') : t('sidebar.frames', { count: state.frames.length }),
            icon: state.isScanning ? 'loading' : 'home',
            spin: state.isScanning,
            expanded: true,
            children: this._workspaceFrameNodes(),
        }));

        // Under the project's own frames: frames opened from share links.
        const shared = this._sharedNode();
        if (shared) nodes.push(shared);

        if (state.shippedExamples.length + state.dependencyExamples.length > 0) {
            nodes.push(node({
                key: 'example-frames-root',
                type: 'exampleFramesRoot',
                label: t('sidebar.exampleFrames'),
                icon: 'symbol-folder',
                expanded: false,
                children: this._libraryFrameNodes(),
            }));
        }

        nodes.push(node({
            key: 'patterns-root',
            type: 'patternsRoot',
            label: state.isScanning ? t('sidebar.patternsScanning') : t('sidebar.patterns'),
            icon: state.isScanning ? 'loading' : 'book',
            spin: state.isScanning,
            expanded: true,
            children: this._patternSectionNodes(),
        }));

        const totalErrors = state.discoveryErrors.length + state.scanErrors.length;
        if (totalErrors > 0) {
            nodes.push(node({
                key: 'errors-root',
                type: 'errorsRoot',
                label: t('sidebar.scanIssues', { count: totalErrors }),
                icon: 'warning',
                expanded: false,
                children: this._errorNodes(),
            }));
        }

        return nodes;
    }

    // With no project open: what is shared, and kumiki's examples and patterns from the library.
    _noProjectNodes() {
        const nodes = [];
        const shared = this._sharedNode();
        if (shared) nodes.push(shared);
        const library = this.options.library;
        const state = this._state;
        if (!library) return nodes;
        if (!library.ready() || library.preparing) {
            nodes.push(node({
                key: 'library-prepare',
                type: 'libraryPrepareAction',
                label: library.preparing ? t('sidebar.libraryPreparing') : t('sidebar.libraryPrepare'),
                description: library.preparing ? '' : t('sidebar.libraryPrepare.desc'),
                icon: library.preparing ? 'loading' : 'package',
                spin: library.preparing,
                action: library.preparing ? undefined : open('kigumi.prepareLibrary'),
            }));
            return nodes;
        }
        if (state.isScanning || state.shippedExamples.length + state.dependencyExamples.length > 0) {
            nodes.push(node({
                key: 'example-frames-root',
                type: 'exampleFramesRoot',
                label: t('sidebar.exampleFrames'),
                icon: state.isScanning ? 'loading' : 'symbol-folder',
                spin: state.isScanning,
                expanded: true,
                children: this._libraryFrameNodes(),
            }));
        }
        nodes.push(node({
            key: 'patterns-root',
            type: 'patternsRoot',
            label: state.isScanning ? t('sidebar.patternsScanning') : t('sidebar.patterns'),
            icon: state.isScanning ? 'loading' : 'book',
            spin: state.isScanning,
            expanded: true,
            children: this._patternSectionNodes().filter((section) => section.key !== 'pattern-section:workspace-patternbooks'),
        }));
        return nodes;
    }

    // Frames opened from share links, and a row to add one.
    _sharedNode() {
        const list = this.options.publishes ? this.options.publishes() : null;
        if (!list) return null;
        return node({
            key: 'shared-root',
            type: 'sharedRoot',
            label: t('sidebar.shared', { count: list.length }),
            icon: 'link',
            expanded: list.length > 0,
            children: [
                ...list.map((entry) => node({
                    key: `shared:${entry.id}`,
                    type: 'sharedFrame',
                    label: entry.title,
                    description: t('sidebar.shared.kumikiVersion', { version: entry.kumikiVersion }),
                    tooltip: t('sidebar.shared.tooltip', { date: String(entry.createdAt || '').slice(0, 10), version: entry.kumikiVersion }),
                    icon: 'eye',
                    action: open('kigumi.openPublish', entry.id),
                    rowActions: ['viewSharedSource', 'copyToProject', 'copyShareLink', 'removeShared'],
                    data: { publishId: entry.id },
                })),
                node({
                    key: 'shared-add',
                    type: 'sharedAddAction',
                    label: t('sidebar.shared.add'),
                    icon: 'add',
                    action: open('kigumi.addPublishFromLink'),
                }),
            ],
        });
    }

    // With no project open: Open Project and, nested under it, the recent ones, where the host has them.
    _openProjectNodes() {
        const { projects } = getHost();
        if (!projects || typeof projects.open !== 'function') return [];
        const recent = typeof projects.recent === 'function' ? projects.recent().slice(0, MAX_RECENT_PROJECTS) : [];
        return [
            node({
                key: 'open-project-action',
                type: 'openProjectAction',
                label: t('sidebar.openProject'),
                description: t('sidebar.openProject.desc'),
                icon: 'folder-opened',
                action: open('kigumi.openProject'),
            }),
            ...recent.map((project) => node({
                key: `recent-project:${project.id}`,
                type: 'openProjectAction',
                label: project.label,
                description: project.description || t('sidebar.recentProject.desc'),
                icon: 'history',
                nested: true,
                action: open('kigumi.openRecentProject', project.id),
            })),
        ];
    }

    // The project status, kumiki version and website rows.
    _statusNodes() {
        const nodes = [];
        const { initStatus } = this._state;
        if (getHost().workspaceRoots().length === 0 && getHost().projects) {
            const hint = node({
                key: 'no-project-hint',
                type: 'projectStatusAction',
                label: t('sidebar.noProject'),
                description: t('sidebar.noProject.desc'),
                icon: 'info',
            });
            return [hint, ...this._openProjectNodes(), ...this._websiteNodes()];
        }
        const isLocalDev = !!(initStatus && initStatus.projectStatus === 'local-dev');
        const hasProject = !!(initStatus && (initStatus.hasExistingProject || initStatus.isInitialized));

        if (isLocalDev) {
            nodes.push(node({
                key: 'project-status-local-dev',
                type: 'projectStatusAction',
                label: t('sidebar.kumikiDevMode'),
                description: t('sidebar.kumikiDevMode.desc'),
                icon: 'beaker',
                action: open('kigumi.initializeProjectInWorkspace'),
            }));
        } else if (isInitializationInProgress()) {
            nodes.push(node({
                key: 'project-status-initializing',
                type: 'projectStatusAction',
                label: t('sidebar.initializingProject'),
                description: t('sidebar.initializingProject.desc'),
                icon: 'loading',
                spin: true,
            }));
        } else if (!hasProject) {
            nodes.push(node({
                key: 'project-status-initialize',
                type: 'projectStatusAction',
                label: t('sidebar.initializeProjectAction'),
                description: t('sidebar.initializeProjectAction.desc'),
                icon: 'rocket',
                action: open('kigumi.initializeProjectInWorkspace'),
            }));
        } else {
            nodes.push(node({
                key: 'project-status-initialized',
                type: 'projectStatusAction',
                label: t('sidebar.projectInitialized'),
                description: initStatus.projectRoot ? path.basename(initStatus.projectRoot) : t('sidebar.currentWorkspace'),
                icon: 'pass',
                action: open('kigumi.initializeProjectInWorkspace'),
            }));
        }

        if (initStatus && initStatus.isInitialized) {
            const installed = this._state.kumikiInstalledVersion || 'unknown';
            const latest = this._state.kumikiLatestVersion || 'unknown';
            if (installed !== 'unknown' && latest === 'unknown') {
                // The newest couldn't be looked up, or the host's kumiki comes with it: say what is installed.
                nodes.push(node({
                    key: 'kumiki-version-installed',
                    type: 'kumikiVersionAction',
                    label: t('sidebar.kumikiInstalled', { version: installed }),
                    description: t(getHost().bundlesKumiki ? 'sidebar.kumikiInstalled.bundled' : 'sidebar.kumikiInstalled.desc'),
                    icon: 'package',
                }));
            } else if (installed !== 'unknown' && installed === latest) {
                nodes.push(node({
                    key: 'kumiki-version-up-to-date',
                    type: 'kumikiVersionAction',
                    label: t('sidebar.kumikiUpToDate', { version: installed }),
                    description: t('sidebar.kumikiUpToDate.desc'),
                    icon: 'verified-filled',
                }));
            } else {
                nodes.push(node({
                    key: 'kumiki-version-update',
                    type: 'kumikiVersionAction',
                    label: t('sidebar.updateKumikiAction', { installed, latest }),
                    description: t('sidebar.updateKumikiAction.desc'),
                    icon: 'cloud-download',
                    action: open('kigumi.updateKumiki'),
                }));
            }
        }

        nodes.push(...this._websiteNodes());

        // Back to no project open, where the host can do that (the standalone app, not VS Code).
        const host = getHost();
        if (typeof host.closeProject === 'function' && host.workspaceRoots().length > 0) {
            nodes.push(node({
                key: 'close-project-action',
                type: 'closeProjectAction',
                label: t('sidebar.closeProject'),
                description: t('sidebar.closeProject.desc'),
                icon: 'close',
                action: open('kigumi.closeProject'),
            }));
        }

        return nodes;
    }

    /** Whether `filePath` is one of the library's example frames (kumiki's or a dependency's). */
    isLibraryExample(filePath) {
        if (typeof filePath !== 'string' || !filePath) return false;
        const target = path.resolve(filePath);
        return [...this._state.shippedExamples, ...this._state.dependencyExamples]
            .some((item) => item && typeof item.sourceFile === 'string' && path.resolve(item.sourceFile) === target);
    }

    // Where the host's own About links to the website (the app and the browser), not here as well.
    _websiteNodes() {
        return getHost().aboutLinksWebsite ? [] : [this._websiteNode()];
    }

    _websiteNode() {
        return node({
            key: 'kumiki-website-action',
            type: 'kumikiWebsiteAction',
            label: t('sidebar.goToWebsiteAction'),
            description: 'github.com/minimapletinytools/kumiki',
            icon: 'link-external',
            action: open('kigumi.openWebsite'),
        });
    }

    // The workspace folder, when the host shows a file browser (VS Code has its own).
    _filesRoot() {
        return getHost().showsFileBrowser ? (getHost().workspaceRoots()[0] || null) : null;
    }

    _folderNode(dirPath, fields) {
        const entries = this._files.entries(dirPath);
        return node({
            expanded: false,
            rowActions: ['newFile', 'revealInFileManager'],
            ...fields,
            lazyDir: entries === null ? dirPath : undefined,
            children: entries === null ? [] : entries.map((entry) => (entry.isDirectory
                ? this._folderNode(entry.filePath, {
                    key: `file-folder:${entry.filePath}`, type: 'fileFolder', label: entry.name, icon: 'folder',
                })
                : this._fileNode(entry))),
            data: { dirPath },
        });
    }

    // A file opens its source; a frame or patternbook keeps its explorer icon.
    _fileNode(entry) {
        const { frames, workspacePatternbooks } = this._state;
        const icon = frames.some((frame) => frame.filePath === entry.filePath) ? 'fish2-very-sad'
            : workspacePatternbooks.some((book) => book.filePath === entry.filePath) ? 'library'
                : 'file';
        return node({
            key: `file:${entry.filePath}`,
            type: 'fileItem',
            label: entry.name,
            icon,
            action: open('kigumi.openFileSource', entry.filePath),
            rowActions: [...(entry.name.endsWith('.py') ? ['openInViewer'] : []), 'newFile', 'revealInFileManager', 'deleteFile'],
            data: { filePath: entry.filePath },
        });
    }

    _placeholder(key, label, description) {
        return node({ key, type: 'placeholder', label, description, icon: 'circle-slash' });
    }

    _frameNode(key, label, filePath, data, rowActions = ['viewSource', 'openInViewer'], tooltip = undefined) {
        return node({
            key,
            type: 'frameFile',
            label,
            tooltip,
            icon: 'fish2-very-sad',
            action: open('kigumi.openFrameFromSidebar', filePath),
            rowActions,
            data,
            search: searchText(path.basename(filePath, '.py'), data && data.relativePath, data && data.title),
        });
    }

    _workspaceFrameNodes() {
        const nodes = [];
        if (this._state.isScanning) {
            nodes.push(node({ key: 'frames-scanning', type: 'loading', label: t('sidebar.scanningWorkspace'), icon: 'loading', spin: true }));
        }
        const frames = this._state.frames;
        if (frames.length === 0) {
            nodes.push(this._placeholder(
                'frames-empty',
                t('sidebar.noFrameDefinitionsFound'),
                this._state.workspaceRoot ? '' : t('sidebar.openAWorkspace'),
            ));
        }
        nodes.push(...frames.map((frameFile) => this._frameNode(
            `frame-file:workspace:${frameFile.filePath}`,
            nameOr(frameFile.title, frameFile.relativePath),
            frameFile.filePath,
            frameFile,
            ['viewSource', 'openInViewer', ...(this.options.publishes ? ['sharePublicly'] : []),
                ...(this.options.copyToProject ? ['copyToOtherProject'] : []), 'deleteFile'],
            frameFile.relativePath,
        )));
        // Last in the list: a row that makes a new frame file.
        if (this._state.workspaceRoot) {
            nodes.push(node({
                key: 'frames-new',
                type: 'newFrameAction',
                label: t('sidebar.newFrame'),
                icon: 'add',
                action: open('kigumi.newFrame'),
            }));
        }
        return nodes;
    }

    _libraryFrameNodes() {
        const nodes = [];
        // The folders of a frame's file below its package's examples/ or patterns/ folder.
        const foldersOf = (sourceFile) => {
            const parts = path.resolve(sourceFile).split(path.sep);
            const at = Math.max(parts.lastIndexOf('examples'), parts.lastIndexOf('patterns'));
            return at > 0 ? parts.slice(at + 1, -1) : [];
        };
        // Folders first, then frames, each by name.
        const folderChildren = (groupKey, items, depth) => {
            const byFolder = {};
            const frames = [];
            for (const item of items) {
                const folder = foldersOf(item.sourceFile)[depth];
                if (folder === undefined) {
                    frames.push(this._frameNode(`frame-file:library:${item.sourceFile}`, item.label || item.name, item.sourceFile, item,
                        ['viewSource', 'duplicate', 'openInViewer']));
                } else {
                    (byFolder[folder] = byFolder[folder] || []).push(item);
                }
            }
            const folders = Object.keys(byFolder).sort().map((folder) => {
                const folderPath = [...foldersOf(byFolder[folder][0].sourceFile).slice(0, depth), folder].join('/');
                return node({
                    key: `library-frame-folder:${groupKey}:${folderPath}`,
                    type: 'libraryFrameFolder',
                    label: folder,
                    icon: 'folder',
                    expanded: false,
                    children: folderChildren(groupKey, byFolder[folder], depth + 1),
                    data: { items: byFolder[folder] },
                });
            });
            return [...folders, ...frames.sort(byLabelThenDescription)];
        };
        const libraryGroup = (key, label, icon, items) => {
            let children = folderChildren(key, items, 0);
            // A lone folder holding every frame is left out.
            while (children.length === 1 && children[0].type === 'libraryFrameFolder') {
                children = children[0].children;
            }
            return node({ key, type: 'libraryFrameGroup', label, icon, expanded: false, children, data: { items } });
        };

        if (this._state.shippedExamples.length > 0) {
            nodes.push(libraryGroup('library-frames:kumiki', t('sidebar.kumiki'), 'package', this._state.shippedExamples));
        }

        // One group per package: the folder holding the examples/ or patterns/ folder.
        const packageOf = (sourceFile) => {
            const parts = path.resolve(sourceFile).split(path.sep);
            const at = Math.max(parts.lastIndexOf('examples'), parts.lastIndexOf('patterns'));
            return at > 0 ? parts[at - 1].replace(/_/g, '-') : path.basename(sourceFile, '.py');
        };
        const depsByLib = {};
        for (const item of this._state.dependencyExamples) {
            const libName = packageOf(item.sourceFile);
            (depsByLib[libName] = depsByLib[libName] || []).push(item);
        }
        for (const libName of Object.keys(depsByLib).sort()) {
            nodes.push(libraryGroup(`library-frames:dep:${libName}`, libName, 'extensions', depsByLib[libName]));
        }
        return nodes;
    }

    _patternSectionNodes() {
        const nodes = [];
        const state = this._state;
        if (state.isScanning) {
            nodes.push(node({
                key: 'patterns-scanning',
                type: 'loading',
                label: t('sidebar.scanning'),
                description: t('sidebar.scanningDesc'),
                icon: 'loading',
                spin: true,
            }));
        }

        const section = (sectionKey, label, icon, expanded) => node({
            key: `pattern-section:${sectionKey}`,
            type: 'patternSection',
            label,
            icon,
            expanded,
            children: this._patternNodesForSection(sectionKey),
            data: { sectionKey },
        });

        nodes.push(section('workspace-patternbooks', t('sidebar.workspace', { count: state.workspacePatternbooks.length }), 'folder-opened', true));
        if (state.shippedPatterns.length > 0 || state.shippedExamples.length > 0) {
            nodes.push(section('shipped-patterns', t('sidebar.kumikiCount', { count: state.shippedPatterns.length }), 'package', false));
        }
        if (state.dependencyPatterns.length > 0 || state.dependencyExamples.length > 0) {
            nodes.push(section('dependency-patterns', t('sidebar.dependencies', { count: state.dependencyPatterns.length }), 'extensions', false));
        }
        return nodes;
    }

    _patternNodesForSection(sectionKey) {
        if (sectionKey === 'workspace-patternbooks') {
            return this._groupByPatternbook ? this._workspacePatternTree() : this._flatWorkspacePatternNodes();
        }
        const items = sectionKey === 'shipped-patterns' ? this._state.shippedPatterns : this._state.dependencyPatterns;
        return this._libraryPatternNodes(sectionKey, items, this._groupByPatternbook);
    }

    _patternNode({ key, label, description, tooltip, sourceFile, patternName, sectionKey, names, tags }) {
        return node({
            key,
            type: 'patternItem',
            label,
            description,
            tooltip,
            icon: 'library',
            action: open('kigumi.openPatternFromSidebar', { sourceFile, patternName }),
            rowActions: patternRowActions(sectionKey),
            data: { sourceFile, patternName, sectionKey },
            search: searchText(patternName, names, ...(Array.isArray(tags) ? tags : []), path.basename(sourceFile || '', '.py')),
        });
    }

    _allWorkspacePatterns() {
        const all = [];
        for (const pb of this._state.workspacePatternbooks) {
            for (const p of (Array.isArray(pb.patterns) ? pb.patterns : [])) {
                all.push({ path: p.path, tags: p.tags, names: p.names, sourceFile: pb.filePath });
            }
        }
        return all;
    }

    // Folder path -> names, from every workspace pattern book's pattern_folders; the first book to name a folder wins.
    _workspaceFolderNames() {
        const named = {};
        for (const pb of this._state.workspacePatternbooks) {
            for (const [folder, names] of Object.entries(pb.folderNames || {})) {
                if (!(folder in named)) named[folder] = names;
            }
        }
        return named;
    }

    _workspacePatternTree() {
        const nodes = this._patternFolderNodes(this._allWorkspacePatterns(), null, this._workspaceFolderNames());
        if (nodes.length === 0) {
            return [this._placeholder('workspace-patternbooks-empty', t('sidebar.noPatternsFound'), t('sidebar.noPatternsFoundHint'))];
        }
        return nodes;
    }

    // Pattern paths ("a/b/c") as nested folders under `parentPath`.
    _patternFolderNodes(allPatterns, parentPath, folderNames = {}) {
        const prefix = parentPath ? `${parentPath}/` : '';
        const childSegments = new Set();
        for (const p of allPatterns) {
            if (!p.path.startsWith(prefix)) continue;
            const firstSeg = p.path.slice(prefix.length).split('/')[0];
            if (firstSeg) childSegments.add(firstSeg);
        }

        const nodes = [];
        for (const seg of [...childSegments].sort()) {
            const childPath = prefix + seg;
            const patternAtPath = allPatterns.find((p) => p.path === childPath);
            const hasChildren = allPatterns.some((p) => p.path.startsWith(`${childPath}/`));

            if (hasChildren) {
                const isMain = !!(patternAtPath && Array.isArray(patternAtPath.tags) && patternAtPath.tags.includes('main'));
                const sourceFile = patternAtPath ? patternAtPath.sourceFile : null;
                nodes.push(node({
                    key: `workspace-pattern-folder:${childPath}`,
                    type: 'workspacePatternFolder',
                    label: nameOr(folderNames[childPath], seg),
                    description: isMain ? t('sidebar.mainBadge') : undefined,
                    tooltip: childPath,
                    icon: isMain ? 'folder-library' : 'folder',
                    expanded: false,
                    action: isMain ? open('kigumi.openPatternFromSidebar', { sourceFile, patternName: childPath }) : undefined,
                    rowActions: isMain ? ['viewSource'] : undefined,
                    children: this._patternFolderNodes(allPatterns, childPath, folderNames),
                    data: { pathPrefix: childPath, sourceFile },
                    search: searchText(childPath, folderNames[childPath]),
                }));
            } else if (patternAtPath) {
                nodes.push(this._patternNode({
                    key: `workspace-pattern:${patternAtPath.sourceFile}:${childPath}`,
                    label: nameOr(patternAtPath.names, seg),
                    tooltip: `${childPath} — ${patternAtPath.sourceFile}`,
                    sourceFile: patternAtPath.sourceFile,
                    patternName: childPath,
                    sectionKey: 'workspace-patternbooks',
                    names: patternAtPath.names,
                    tags: patternAtPath.tags,
                }));
            }
        }
        return nodes.sort((a, b) => a.label.localeCompare(b.label));
    }

    _flatWorkspacePatternNodes() {
        const nodes = [];
        for (const pb of this._state.workspacePatternbooks) {
            for (const p of (Array.isArray(pb.patterns) ? pb.patterns : [])) {
                const segments = (p.path || '').split('/');
                nodes.push(this._patternNode({
                    key: `workspace-pattern-flat:${pb.filePath}:${p.path}`,
                    label: nameOr(p.names, segments[segments.length - 1] || p.path || ''),
                    description: nameOr(pb.title, pb.patternbookName),
                    tooltip: `${p.path} — ${pb.filePath}`,
                    sourceFile: pb.filePath,
                    patternName: p.path,
                    sectionKey: 'workspace-patternbooks',
                    names: p.names,
                    tags: p.tags,
                }));
            }
        }
        if (nodes.length === 0) {
            return [this._placeholder('workspace-patterns-empty', t('sidebar.noPatternsFound'))];
        }
        return nodes.sort(byLabelThenDescription);
    }

    _libraryPatternNodes(sectionKey, patternItems, grouped) {
        if (!patternItems || patternItems.length === 0) {
            return [this._placeholder(`patterns-empty:${sectionKey}`, t('sidebar.noPatternsFound'))];
        }

        const itemNode = (item, key, description) => this._patternNode({
            key,
            label: item.label || item.name || path.basename(item.sourceFile, '.py'),
            description,
            tooltip: item.sourceFile,
            sourceFile: item.sourceFile,
            patternName: item.name || null,
            sectionKey,
            names: item.names,
            tags: item.tags,
        });

        if (!grouped) {
            return patternItems
                .map((item) => itemNode(
                    item,
                    `pattern-item-flat:${sectionKey}:${item.sourceFile}:${item.name || path.basename(item.sourceFile, '.py')}`,
                    item.patternbookLabel || path.basename(item.sourceFile, '.py'),
                ))
                .sort(byLabelThenDescription);
        }

        const nodes = [];
        for (const [patternbookName, items] of groupPatternsByPatternbook(patternItems).entries()) {
            const groupData = { sectionKey, patternbookName, patterns: items };
            nodes.push(node({
                key: `patternbook-group:${sectionKey}:${patternbookName}`,
                type: 'patternbookGroup',
                label: items[0].patternbookLabel || patternbookName,
                description: items.length === 1
                    ? t('sidebar.patternCount.singular', { count: items.length })
                    : t('sidebar.patternCount.plural', { count: items.length }),
                icon: 'folder',
                expanded: false,
                // A click opens or closes the folder; opening every pattern in it
                // (kigumi.openPatternbookGroup) is off for now.
                rowActions: ['viewSource', 'duplicate'],
                children: items.map((item) => itemNode(
                    item,
                    `pattern-item:${sectionKey}:${item.sourceFile}:${item.name || path.basename(item.sourceFile, '.py')}`,
                )),
                data: groupData,
            }));
        }
        return nodes;
    }

    _errorNodes() {
        const rows = this._state.discoveryErrors.map((message) => node({
            key: `discovery-error:${message}`,
            type: 'error',
            label: message,
            icon: 'error',
        }));
        for (const err of this._state.scanErrors) {
            rows.push(node({
                key: `scan-error:${err.filePath || ''}`,
                type: 'error',
                label: err.reason,
                description: path.basename(err.filePath || ''),
                tooltip: `${err.reason}\n${err.filePath}`,
                icon: 'warning',
            }));
        }
        return rows;
    }
}

module.exports = { SidebarModel, ROW_ACTIONS };
