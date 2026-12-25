/**
 * Kigumi's commands and the viewer sessions they manage, independent of the
 * editor. Every editor service goes through the host (host.js); a host entry
 * point creates the app and binds `commands` to its own command system.
 */

const path = require('path');
const { createPanelDirectory } = require('./agent/panel-directory');
const { createSelectionHistory } = require('./agent/selection-history');
const { describeFrame } = require('./frame-description');
const { buildReport } = require('./build-report');
const fs = require('fs');
const { canInstallPackages } = require('./python-runtime');
const { FrameViewSession } = require('./frame-view-session');
const { exportView } = require('./export-requests');
const { PythonRunnerSession } = require('./runner-session');
const { SidebarModel } = require('./sidebar-model');
const { SidebarController } = require('./sidebar-controller');
const { DEFAULT_FILES_EXCLUDE, listFiles } = require('./sidebar-files');
const { FrameFileWatcher } = require('./frame-file-watcher');
const newFiles = require('./new-files');
const { normalizeRetentionDays, pruneOldLogFiles } = require('./log-retention');
const {
    getInitializationStatus,
    initializeWorkspaceProject,
    updateWorkspaceKumiki,
    isInitializationInProgress,
    getWorkspaceKumikiVersionInfo,
} = require('./project-initializer');
const { configureToolchain, UV_VERSION } = require('./python-toolchain');
const { getHost, promptsOffered } = require('./host');
const { findPatternLine } = require('./pattern-source-utils');
const { createPublishes, parsePublishLink, checkSharing } = require('./publishes');
const { createLibrary } = require('./library');
const { addReadOnlyRoot } = require('./read-only');
const { setFrameVersion } = require('./frame-versions');
const { getKigumiVersion, isOlderVersion } = require('./python-env');
const { createTranslator } = require('./i18n');

const KUMIKI_WEBSITE = 'https://github.com/minimapletinytools/kumiki';

const t = (key, params) => createTranslator(getHost().locale)(key, params);

/** Opens `filePath` at the sidebar pattern's declaration, or at the top for anything else. */
async function showPatternSource(filePath, element) {
    const patternName = element && element.data && element.data.patternName;
    const line = patternName ? await findPatternLine(filePath, patternName) : null;
    if (line) await getHost().openFileAt(filePath, line);
    else await getHost().showFile(filePath);
}

function _extractSourcePathFromSidebarElement(element) {
    if (!element || !element.data) {
        return null;
    }
    const data = element.data;
    if (typeof data.sourceFile === 'string' && data.sourceFile) {
        return data.sourceFile;
    }
    if (typeof data.filePath === 'string' && data.filePath) {
        return data.filePath;
    }
    if (data.patternbook && typeof data.patternbook.filePath === 'string' && data.patternbook.filePath) {
        return data.patternbook.filePath;
    }
    if (Array.isArray(data.patterns) && data.patterns.length > 0) {
        const firstPattern = data.patterns[0];
        if (firstPattern && typeof firstPattern.sourceFile === 'string' && firstPattern.sourceFile) {
            return firstPattern.sourceFile;
        }
    }
    return null;
}

/** Whether `element` is a library's example frame (not one of the workspace's own). */
function _isLibraryFrameElement(element) {
    return Boolean(element && element.type === 'frameFile' && String(element.key || '').startsWith('frame-file:library:'));
}

function _isDuplicableLibraryElement(element) {
    if (_isLibraryFrameElement(element)) {
        return true;
    }
    if (!element || !element.data || (element.type !== 'patternItem' && element.type !== 'patternbookGroup')) {
        return false;
    }
    const sectionKey = element.data.sectionKey;
    return sectionKey === 'shipped-patterns' || sectionKey === 'dependency-patterns';
}

function normalizeSessionFilePath(filePath) {
    if (!filePath || typeof filePath !== 'string') {
        return null;
    }
    try {
        return fs.realpathSync.native(filePath);
    } catch (_error) {
        return path.resolve(filePath);
    }
}

/**
 * @param {object} options
 * @param {string} options.extensionPath  where runner.py and package.json live
 * @param {string} options.storagePath  per-user storage (downloaded tools)
 * @param {{appendLine, append, show}} options.channel  the Kigumi log
 * @param {boolean} [options.enableTestCommands]
 * @param {string|null} [options.bundledUv]  a uv binary shipped with the host
 */
function createKigumiApp({ extensionPath, storagePath, channel, enableTestCommands = false, bundledUv = null }) {
    const host = getHost();
    const context = { extensionPath };
    const outputChannel = channel;
    const frameSessions = new Map();       // filePath → FrameViewSession (main sessions)
    const patternSessions = new Map();     // slotName → FrameViewSession (pattern sessions)
    // Every view session, frames first.
    const allSessions = () => [...frameSessions.values(), ...patternSessions.values()];
    const standaloneRunners = new Set();   // PythonRunnerSession instances not owned by any session
    const disposables = [];
    let patternSlotCounter = 0;
    const selectionHistory = createSelectionHistory();
    // A view's panel id, as the panel directory below names it.
    const panelIdOf = (session) => (session.sessionType === 'pattern' ? `pattern:${session.slotName}` : `viewer:${session.filePath}`);
    const recordSelection = (session, { view, drawing, selection }) => selectionHistory.record({
        panelId: panelIdOf(session), filePath: session.filePath, slotName: session.slotName, view, drawing, selection,
    });

    let openInSplitView = host.getConfig('viewer.openInSplitView', false);
    let autoRefreshOnFileChange = host.getConfig('viewer.autoRefreshOnFileChange', false);
    let logRetentionDays = normalizeRetentionDays(host.getConfig('viewer.logRetentionDays', 15));
    let autoRefreshSidebarOnNewFile = host.getConfig('sidebar.autoRefreshOnNewFile', true);

    const getWorkspaceRoot = () => host.workspaceRoots()[0] || null;

    function getActivePythonFilePath() {
        const active = host.activeFile();
        return active && active.languageId === 'python' ? active.filePath : null;
    }

    pruneWorkspaceLogs();
    configureToolchain({
        toolsDir: storagePath,
        bundledUv,
        log: (line) => outputChannel.appendLine(`[toolchain] ${line}`),
        confirmInstallUv: () => host.confirm({
            message: t('message.installUvPrompt'),
            detail: t('message.installUvDetail', { version: UV_VERSION }),
            action: t('message.installUvAction'),
        }),
        withProgress: (task) => host.withProgress(t('message.installingUvProgress'), task),
    });

    disposables.push(host.onConfigChange((affects) => {
        if (affects('viewer.openInSplitView')) {
            openInSplitView = host.getConfig('viewer.openInSplitView', false);
        }
        if (affects('viewer.autoRefreshOnFileChange')) {
            autoRefreshOnFileChange = host.getConfig('viewer.autoRefreshOnFileChange', false);
            for (const session of allSessions()) {
                session.setWatcherEnabled(autoRefreshOnFileChange);
            }
            outputChannel.appendLine(`[kigumi] Auto refresh on file change: ${autoRefreshOnFileChange ? 'enabled' : 'disabled'}`);
        }
        // Read when a view's page is built, so the open views are built again.
        if (affects('viewer.assemblyPreview') || affects('app.keybindings')) {
            for (const session of allSessions()) {
                session.reloadPage();
            }
        }
        if (affects('agent.enabled') || affects('mcp.enabled') || affects('mcp.prompts')) {
            for (const session of allSessions()) {
                session.postAgentState({ enabled: host.getConfig('agent.enabled', false) === true, prompts: promptsOffered(host) });
            }
        }
        if (affects('viewer.logRetentionDays')) {
            logRetentionDays = normalizeRetentionDays(host.getConfig('viewer.logRetentionDays', 15));
            pruneWorkspaceLogs();
            outputChannel.appendLine(`[kigumi] Log retention days: ${logRetentionDays}`);
        }
        if (affects('sidebar.autoRefreshOnNewFile')) {
            autoRefreshSidebarOnNewFile = host.getConfig('sidebar.autoRefreshOnNewFile', true);
            frameFileWatcher.setEnabled(autoRefreshSidebarOnNewFile);
            outputChannel.appendLine(`[kigumi] Auto refresh sidebar on new file: ${autoRefreshSidebarOnNewFile ? 'enabled' : 'disabled'}`);
        }
    }));

    // Marks viewers of an edited Python file as having pending changes.
    disposables.push(host.onDocumentChange(({ filePath, languageId, isDirty, saved }) => {
        if (languageId !== 'python') {
            return;
        }
        const normalizedDocPath = normalizeSessionFilePath(filePath);
        if (!normalizedDocPath) {
            return;
        }
        const nextState = saved ? true : Boolean(isDirty);

        const mainSession = getFrameSession(normalizedDocPath);
        if (mainSession && !mainSession.isDisposed) {
            mainSession.setSourceHasPendingChanges(nextState);
        }
        for (const session of patternSessions.values()) {
            if (session && !session.isDisposed && normalizeSessionFilePath(session.filePath) === normalizedDocPath) {
                session.setSourceHasPendingChanges(nextState);
            }
        }
    }));

    // With no project open, kumiki's examples and patterns and shared frames run in the library.
    const library = createLibrary({ root: path.join(storagePath, 'library') });
    // Shared frames, where the host has a backend (host.publishing): opened ones are read-only.
    // For the app tests: a stand-in backend (kigumi.testSetPublishBackend).
    let testPublishBackend = null;
    const publishes = host.publishing && host.publishing.backendUrl ? createPublishes({
        backendUrl: () => testPublishBackend || host.publishing.backendUrl,
        libraryRoot: library.root,
        getConfig: (key, fallback) => host.getConfig(key, fallback),
        updateConfig: (key, value) => host.updateConfig(key, value),
    }) : null;
    if (publishes) {
        disposables.push(addReadOnlyRoot(path.join(library.root, 'publishes'), {
            notice: () => ({ text: t('editor.readOnly.shared'), action: t('editor.readOnly.makeCopy') }),
            makeCopy: (filePath) => copyPublishToProject(publishes.idForPath(filePath)),
        }));
    }

    const sidebarModel = new SidebarModel({
        library,
        // If that fails, what the library has is still listed.
        updateLibrary: () => prepareLibrary().then((done) => done || sidebarModel.refresh(true)),
        publishes: publishes ? () => publishes.list() : null,
        // Copying a frame into another project, where the host can list them and find their folders.
        copyToProject: Boolean(host.projects && host.projects.folderOf),
        getPythonCommand: () => {
            const mainSession = _findAnyAliveMainSession();
            if (!mainSession || !mainSession.runnerSession || !mainSession.runnerSession.isAlive()) {
                return undefined;
            }
            return mainSession.runnerSession.getPythonCommand();
        },
        getKumikiVersionInfo: async (workspaceRoot) => getWorkspaceKumikiVersionInfo(workspaceRoot, getActivePythonFilePath()),
        logLine: (message, level) => outputChannel.appendLine(message, level),
    });

    const sidebarController = new SidebarController(sidebarModel, {
        runCommand: (command, ...args) => host.runCommand(command, ...args),
        log: (message, level) => outputChannel.appendLine(`[kigumi] ${message}`, level),
        hasViewer: () => allSessions().some((session) => !session.isDisposed),
        showViewerOptions: () => {
            const session = findSessionFromOptions();
            if (session) session.showOptions();
        },
    });
    disposables.push(sidebarController, sidebarModel);

    // A frame or pattern added to or taken from a workspace file rescans the workspace (frame-file-watcher.js).
    const frameFileWatcher = new FrameFileWatcher(
        getWorkspaceRoot(),
        () => {
            void sidebarModel.refreshWorkspace();
        },
        (message) => outputChannel.appendLine(`[kigumi] [sidebar-watch] ${message}`),
        { isListed: (filePath) => sidebarModel.listsFile(filePath) },
    );
    frameFileWatcher.setEnabled(autoRefreshSidebarOnNewFile);
    frameFileWatcher.start();
    disposables.push(frameFileWatcher);

    // The "All files" tree lists only opened folders; a file created or deleted in one lists it again.
    if (host.showsFileBrowser && getWorkspaceRoot()) {
        let relistTimer = null;
        const relist = (filePath) => {
            if (sidebarModel.isFolderListed(path.dirname(filePath)) && !relistTimer) {
                relistTimer = setTimeout(() => {
                    relistTimer = null;
                    void sidebarModel.refreshFiles();
                }, 200);
            }
        };
        disposables.push(host.watchFiles(getWorkspaceRoot(), '**/*', { onCreate: relist, onDelete: relist }));
    }

    // Runs `fn(session)` for the session identified by automation `options`,
    // or returns the shared not-found result (merged with `notFoundExtra`).
    function withSession(options, fn, notFoundExtra = {}) {
        const session = findSessionFromOptions(options);
        if (!session) {
            return { ok: false, reason: 'session-not-found', ...notFoundExtra };
        }
        return fn(session);
    }

    function showOutputOnError(error, messageKey) {
        outputChannel.show(true);
        if (!error || !error.kigumiErrorNotified) {
            host.showMessage('error', t(messageKey, { error: (error && error.message) || error }));
        }
    }

    // -------------------------------------------------------------------------
    // Commands
    // -------------------------------------------------------------------------

    const commands = {
        'kigumi.render': async () => {
            try {
                await renderActiveEditor();
            } catch (error) {
                showOutputOnError(error, 'message.kigumiError');
            }
        },

        'kigumi.openCurrentFileInViewer': async () => {
            try {
                await renderActiveEditor({ reason: 'open current file in viewer' });
            } catch (error) {
                outputChannel.show(true);
                host.showMessage('error', t('message.openCurrentFileFailed', { error: error.message || error }));
            }
        },

        'kigumi.initializeProjectInWorkspace': () => runProjectHeaderAction(),
        'kigumi.projectHeaderAction': () => runProjectHeaderAction(),
        'kigumi.updateKumiki': () => runProjectHeaderUpdateAction(),
        'kigumi.openWebsite': () => host.openExternal(KUMIKI_WEBSITE),
        // Not awaited: closing the project disposes this app, the one running the command.
        'kigumi.closeProject': () => {
            if (typeof host.closeProject === 'function') void host.closeProject();
        },
        // Not awaited either: opening a project disposes this app too.
        'kigumi.openProject': () => {
            if (host.projects) void host.projects.open();
        },
        'kigumi.openRecentProject': (id) => {
            if (host.projects && typeof host.projects.openRecent === 'function') void host.projects.openRecent(id);
        },
        'kigumi.refreshSidebar': () => sidebarModel.refresh(true),
        'kigumi.refreshPatterns': () => sidebarModel.refresh(true),
        'kigumi.prepareLibrary': () => prepareLibrary(),
        'kigumi.publishFrame': (target) => publishFrame(_extractSourcePathFromSidebarElement(target) || target),
        'kigumi.copyFrameToProject': (target) => copyFrameToOtherProject(_extractSourcePathFromSidebarElement(target) || target),
        'kigumi.openPublish': (idOrLink) => openPublish(idOrLink),
        'kigumi.addPublishFromLink': async () => {
            const text = await host.askText({ prompt: t('message.openPublishPrompt'), value: '' });
            if (text) await openPublish(text);
        },
        'kigumi.copyPublishLink': async (target) => {
            const id = publishIdOf(target);
            if (!publishes || !id) return;
            await host.copyText(publishes.link(id));
            host.showMessage('info', t('message.linkCopied', { link: publishes.link(id) }));
        },
        'kigumi.removePublish': async (target) => {
            const id = publishIdOf(target);
            if (!publishes || !id) return;
            await publishes.remove(id);
            sidebarModel.changed();
        },
        'kigumi.copyPublishToProject': (target) => copyPublishToProject(publishIdOf(target)),
        // A shared frame's code, in a read-only editor.
        'kigumi.viewSharedSource': async (target) => {
            const id = publishIdOf(target);
            if (!publishes || !id) return null;
            let entryPath = publishes.entryPath(id);
            if (!entryPath || !fs.existsSync(entryPath)) entryPath = (await publishes.open(id)).entryPath;
            await host.showFile(entryPath);
            return entryPath;
        },
        // For agents (agent/shared-tools.js): the frames opened from share links; null where there is no sharing.
        // The title bar's Duplicate to Workspace, on an example frame's tab (the app and the browser).
        'kigumi.isExampleFrame': (filePath) => sidebarModel.isLibraryExample(filePath),
        'kigumi.duplicateExampleToWorkspace': (filePath) => (sidebarModel.isLibraryExample(filePath)
            ? commands['kigumi.duplicatePatternToWorkspace']({ type: 'frameFile', key: `frame-file:library:${filePath}`, data: { sourceFile: filePath } })
            : undefined),
        'kigumi.listShared': () => (publishes ? publishes.list().map((entry) => {
            const file = publishes.entryPath(entry.id);
            return { ...entry, link: publishes.link(entry.id), file, downloaded: Boolean(file && fs.existsSync(file)) };
        }) : null),
        'kigumi.toggleGroupByPatternbook': () => sidebarModel.toggleGroupByPatternbook(),

        'kigumi.toggleAutoRefreshOnFileChange': async () => {
            const nextValue = !host.getConfig('viewer.autoRefreshOnFileChange', false);
            await host.updateConfig('viewer.autoRefreshOnFileChange', nextValue);
            host.showMessage('info', t('message.autoRefreshToggled', { state: nextValue ? t('common.enabled') : t('common.disabled') }));
            return { enabled: nextValue };
        },

        'kigumi.automationListSessions': async () => {
            const sessions = allSessions().map((session) => session.getTestSnapshot());
            return { total: sessions.length, sessions };
        },

        'kigumi.automationOpenFileInViewer': async (options = {}) => {
            const targetFilePath = typeof options === 'string'
                ? options
                : (options && typeof options.filePath === 'string' ? options.filePath : null);
            if (!targetFilePath) {
                return { ok: false, reason: 'missing-file-path' };
            }
            const resolvedFilePath = path.resolve(targetFilePath);
            if (!fs.existsSync(resolvedFilePath)) {
                return { ok: false, reason: 'file-not-found', filePath: resolvedFilePath };
            }
            if (path.extname(resolvedFilePath).toLowerCase() !== '.py') {
                return { ok: false, reason: 'not-python-file', filePath: resolvedFilePath };
            }
            await openFileInViewer(resolvedFilePath);
            return { ok: true, filePath: resolvedFilePath };
        },

        'kigumi.automationRefreshSession': async (options = {}) => withSession(options, async (session) => {
            if (options && options.dirtyOnce) {
                const result = await session.refreshOnceIfDirty({
                    saveIfDirty: options.saveIfDirty !== false,
                    reason: options.reason || 'automation dirty refresh once',
                });
                return { ok: true, mode: 'dirtyOnce', result };
            }
            await session.refresh(options.reason || 'automation refresh');
            return {
                ok: true,
                mode: 'refresh',
                refreshSequence: session.refreshSequence,
                lastRefreshReason: session.lastRefreshReason,
            };
        }),

        'kigumi.automationBuildReport': async (options = {}) => withSession(options,
            (session) => buildReport(session, options), { entries: [] }),

        // Where the view's timbers are, which way their faces look, which touch, and their joints (frame-description.js).
        'kigumi.automationDescribeFrame': async (options = {}) => withSession(options, async (session) => (session._lastFrameData
            ? { ok: true, filePath: session.filePath, ...describeFrame(session._lastFrameData, session._lastGeometryData, session._lastLayersData) }
            : { ok: false, reason: 'not-built', filePath: session.filePath })),

        // One timber's faces and joints, and the features they name (runner.py describe_timber).
        'kigumi.automationDescribeTimber': async (options = {}) => withSession(options, async (session) => {
            if (!session.runnerSession) return { ok: false, reason: 'not-built', filePath: session.filePath };
            try {
                const described = await session.runnerSession.slotRequest('describe_timber', session.slotName,
                    { timber: String(options.timber || '') });
                return { ok: true, filePath: session.filePath, ...described };
            } catch (error) {
                return { ok: false, reason: 'describe-failed', error: error.message || String(error), filePath: session.filePath };
            }
        }),

        'kigumi.automationReadSessionLogs': async (options = {}) => withSession(options, async (session) => {
            const snapshot = session.getLogSnapshot({
                minLevel: options.minLevel,
                contains: options.contains,
                clear: options.clear === true,
            });
            return { ok: true, filePath: session.filePath, slotName: session.slotName, ...snapshot };
        }, { entries: [] }),

        'kigumi.automationDrawings': async (options = {}) => withSession(options, async (session) => ({
            ok: true, filePath: session.filePath, ...(await session.drawings(options.open)),
        })),

        // A measurement added, changed or removed for an agent, unsaved (runner.py agent_measure).
        'kigumi.automationMeasure': async (options = {}) => withSession(options, async (session) => {
            const { filePath: _filePath, slotName: _slotName, ...request } = options;
            try {
                return { ok: true, filePath: session.filePath, ...(await session.measure(request)) };
            } catch (error) {
                return { ok: false, reason: 'measure-failed', error: error.message || String(error), filePath: session.filePath };
            }
        }),

        'kigumi.automationGetCameraState': async (options = {}) => withSession(options, async (session) => {
            const payload = await session.getCameraState();
            return { ok: true, payload };
        }),

        'kigumi.automationSetCameraState': async (options = {}) => withSession(options, async (session) => {
            const payload = await session.setCameraState(options.cameraState || {}, {
                timeoutMs: typeof options.timeoutMs === 'number' ? options.timeoutMs : undefined,
            });
            return { ok: true, payload };
        }),

        // Export a view's frame, or one timber of it (`timber`: its name, or its member key).
        'kigumi.automationExport': async (options = {}) => withSession(options, async (session) => {
            const timber = typeof options.timber === 'string' && options.timber ? options.timber : null;
            const result = await exportView(session, {
                formats: [options.format || 'stl'],
                member: timber && (timber.includes('#') ? timber : `${timber}#0`),
                includeIndividuals: options.individual === true,
                includeAccessories: options.accessories !== false,
                clearance: Number(options.clearance) || 0,
                scale: Number(options.scale) || 1,
            });
            return result.downloaded
                ? { ok: true, downloaded: result.downloaded }
                : { ok: true, files: result.files, outputDir: result.outputDir };
        }),

        'kigumi.captureScreenshot': async (options = {}) => {
            const session = await ensureViewerSessionForScreenshot(options);

            if (options.preRefresh === true) {
                if (options.preRefreshDirtyOnce === true) {
                    await session.refreshOnceIfDirty({
                        saveIfDirty: options.saveIfDirty !== false,
                        reason: 'automation screenshot pre-refresh (dirty once)',
                    });
                } else {
                    await session.refresh('automation screenshot pre-refresh');
                }
            }

            if (options.cameraState && typeof options.cameraState === 'object') {
                await session.setCameraState(options.cameraState, {
                    timeoutMs: typeof options.timeoutMs === 'number' ? options.timeoutMs : undefined,
                });
            }

            let screenshotPath = typeof options.outputPath === 'string' && options.outputPath
                ? options.outputPath
                : null;
            if (!screenshotPath) {
                const workspaceRoot = getWorkspaceRoot() || path.dirname(session.filePath);
                const outputDir = typeof options.outputDir === 'string' && options.outputDir
                    ? options.outputDir
                    : path.join(workspaceRoot, '.kigumi', 'automation');
                const basePrefix = typeof options.namePrefix === 'string' && options.namePrefix
                    ? options.namePrefix
                    : `${path.basename(session.filePath, path.extname(session.filePath))}-${Date.now()}`;
                fs.mkdirSync(outputDir, { recursive: true });
                screenshotPath = path.join(outputDir, `${basePrefix}.png`);
            } else {
                fs.mkdirSync(path.dirname(screenshotPath), { recursive: true });
            }

            const screenshotMeta = await session.captureScreenshot({
                outputPath: screenshotPath,
                timeoutMs: typeof options.timeoutMs === 'number' ? options.timeoutMs : undefined,
            });
            return {
                ok: true,
                filePath: session.filePath,
                slotName: session.slotName,
                screenshotPath,
                screenshot: screenshotMeta,
                // The PNG itself, base64, for a caller that can't read the file (the agent, anywhere).
                ...(options.includeData ? { data: fs.readFileSync(screenshotPath).toString('base64') } : {}),
            };
        },

        'kigumi.openFrameFromSidebar': (filePath) => openFileInViewer(filePath),

        'kigumi.openFileSource': (filePath) => host.showFile(filePath),

        // Go to File: any file in the workspace, by name; opens its source.
        'kigumi.quickOpenFile': async () => {
            const filePath = await pickWorkspaceFile({ placeholder: t('message.pickFileToOpen') });
            if (filePath) {
                await host.showFile(filePath);
            }
        },

        // Open in Viewer: a Python file in the workspace, frames and patternbooks first.
        'kigumi.quickOpenInViewer': async () => {
            const { frames, workspacePatternbooks } = sidebarModel.state;
            const known = new Set([...frames, ...workspacePatternbooks].map((entry) => entry.filePath));
            const filePath = await pickWorkspaceFile({
                placeholder: t('message.pickFileToView'),
                only: (candidate) => candidate.endsWith('.py'),
                first: (candidate) => known.has(candidate),
            });
            if (filePath) {
                await openFileOrPatternbookInViewer(filePath);
            }
        },

        // A file path, a VS Code Uri (its Explorer's right-click), or a sidebar row.
        'kigumi.openInViewer': async (target) => {
            const data = target && typeof target === 'object' && target.data ? target.data : null;
            if (data && data.sourceFile && data.patternName) {
                await openPatternRecord(data);
                return;
            }
            const filePath = typeof target === 'string' ? target
                : target && typeof target.fsPath === 'string' ? target.fsPath
                    : data && (data.filePath || data.sourceFile);
            if (!filePath) {
                host.showMessage('error', t('message.noFilePathProvided'));
                return;
            }
            await openFileOrPatternbookInViewer(filePath);
        },
        // A file path, or a sidebar row: shown selected in Finder / Explorer.
        'kigumi.revealInFileManager': async (target) => {
            const data = target && typeof target === 'object' && target.data ? target.data : null;
            const filePath = typeof target === 'string' ? target
                : target && typeof target.fsPath === 'string' ? target.fsPath
                    : data && (data.filePath || data.dirPath || data.sourceFile);
            if (!filePath) {
                host.showMessage('error', t('message.noFilePathProvided'));
                return;
            }
            await host.revealInFileManager(filePath);
        },
        'kigumi.openExampleFromSidebar': (sourceFile) => openFileInViewer(sourceFile),

        'kigumi.openPatternFromSidebar': (patternRecord) => openPatternRecord(patternRecord),

        'kigumi.openPatternInNewWindow': (element) => {
            // The sidebar row menu passes the row node; data lives in element.data
            return openPatternRecord(element && (element.data || element), { forceNewWindow: true });
        },

        'kigumi.openPatternbookGroup': async (groupData) => {
            if (!groupData || !groupData.patterns || groupData.patterns.length === 0) {
                host.showMessage('error', t('message.patternbookHasNoPatterns'));
                return;
            }
            // Opening the first pattern's file without a pattern name loads the whole patternbook.
            const firstPattern = groupData.patterns[0];
            if (!firstPattern || !firstPattern.sourceFile) {
                host.showMessage('error', t('message.cannotFindPatternSourceFile'));
                return;
            }
            try {
                const runner = await _getOrCreateBackgroundRunner(firstPattern.sourceFile);
                await _openBookFromWebview(runner, firstPattern.sourceFile);
            } catch (error) {
                outputChannel.appendLine(`Open patternbook error: ${error.message}\n${error.stack}`, 'error');
                host.showMessage('error', t('message.failedToOpenPatternbook', { error: error.message }));
            }
        },

        'kigumi.viewPatternSource': async (elementArg) => {
            const selectedElement = elementArg || sidebarController.getSelectedElementData();
            const sourcePath = _extractSourcePathFromSidebarElement(selectedElement);
            if (!selectedElement || !sourcePath) {
                host.showMessage('error', t('message.selectPatternOrFrameFirst'));
                return;
            }
            const workspaceRoot = getWorkspaceRoot();
            if (!workspaceRoot) {
                host.showMessage('error', t('message.openWorkspaceFolderFirst'));
                return;
            }
            try {
                const { viewShippedPatternSource } = require('./pattern-source-utils');
                if (sourcePath.startsWith(workspaceRoot)) {
                    await showPatternSource(sourcePath, selectedElement);
                } else {
                    // Library files open as a read-only copy in the workspace.
                    await showPatternSource(await viewShippedPatternSource(sourcePath, workspaceRoot), selectedElement);
                    host.showMessage('info', t('message.openedReadOnlyPatternCopy'));
                }
            } catch (error) {
                outputChannel.appendLine(`View source error: ${error.message}\n${error.stack}`, 'error');
                host.showMessage('error', t('message.failedToViewPatternSource', { error: error.message }));
            }
        },

        'kigumi.duplicatePatternToWorkspace': async (elementArg) => {
            const selectedElement = elementArg || sidebarController.getSelectedElementData();
            if (!_isDuplicableLibraryElement(selectedElement)) {
                host.showMessage('error', t('message.duplicateToWorkspaceUnavailable'));
                return;
            }
            const sourcePath = _extractSourcePathFromSidebarElement(selectedElement);
            if (!sourcePath) {
                host.showMessage('error', t('message.cannotDetermineSourceFile'));
                return;
            }
            const workspaceRoot = getWorkspaceRoot();
            if (!workspaceRoot && host.projects && host.projects.openDefault) {
                // None open: into the default project, set up the first time. Opening it builds the app
                // again, so the duplicate runs in the new one; the library is outside any project.
                await host.projects.openDefault();
                return host.runCommand('kigumi.duplicatePatternToWorkspace', selectedElement);
            }
            if (!workspaceRoot) {
                host.showMessage('error', t('message.openWorkspaceFolderFirst'));
                return;
            }
            try {
                const { duplicatePatternToWorkspace, duplicateFrameToWorkspace } = require('./pattern-source-utils');
                const frame = _isLibraryFrameElement(selectedElement);
                const newPath = await (frame ? duplicateFrameToWorkspace : duplicatePatternToWorkspace)(sourcePath, workspaceRoot);
                await showPatternSource(newPath, selectedElement);
                host.showMessage('info', t(frame ? 'message.frameDuplicatedTo' : 'message.patternDuplicatedTo',
                    { path: path.relative(workspaceRoot, newPath) }));
                await sidebarModel.refresh(true);
            } catch (error) {
                outputChannel.appendLine(`Duplicate pattern error: ${error.message}\n${error.stack}`, 'error');
                host.showMessage('error', t('message.failedToDuplicatePattern', { error: error.message }));
            }
        },

        // New File: in the explorer row's folder (a file's own folder), or the project's.
        'kigumi.newFile': async (target) => {
            const root = getWorkspaceRoot();
            if (!root) {
                host.showMessage('error', t('message.openWorkspaceFolderFirst'));
                return;
            }
            const data = target && typeof target === 'object' && target.data ? target.data : {};
            const dir = data.dirPath || (data.filePath ? path.dirname(data.filePath) : root);
            const folder = path.relative(root, dir) || path.basename(root);
            let value = newFiles.unusedName(dir, 'untitled', '.py');
            let prompt = t('message.newFilePrompt', { folder });
            for (;;) {
                const text = await host.askText({ prompt, value });
                if (text === undefined) return;
                const { filePath, error } = newFiles.newFilePath(root, dir, text);
                if (error) {
                    // Asked again, saying what was wrong.
                    prompt = t(error, { name: text.trim() });
                    value = text;
                    continue;
                }
                try {
                    newFiles.createFile(filePath);
                } catch (createError) {
                    host.showMessage('error', t('message.newFileFailed', { error: createError.message }));
                    return;
                }
                await sidebarModel.openFolder(path.dirname(filePath));
                await sidebarModel.refreshFiles();
                await host.showFile(filePath);
                return;
            }
        },

        // Delete File, from an explorer row: asked first; views open on it close.
        'kigumi.deleteFile': async (target) => {
            const data = target && typeof target === 'object' && target.data ? target.data : {};
            const filePath = typeof target === 'string' ? target : data.filePath;
            if (!filePath) {
                host.showMessage('error', t('message.noFilePathProvided'));
                return;
            }
            const name = path.basename(filePath);
            const confirmed = await host.confirm({
                message: t('message.deleteFileConfirm', { name }),
                detail: t('message.deleteFileDetail'),
                action: t('message.deleteFileAction'),
            });
            if (!confirmed) return;
            await Promise.allSettled(allSessions()
                .filter((session) => session.filePath === filePath)
                .map((session) => session.dispose()));
            try {
                fs.rmSync(filePath);
            } catch (error) {
                host.showMessage('error', t('message.deleteFileFailed', { error: error.message }));
                return;
            }
            await sidebarModel.refresh(true);
        },

        // New Frame: a frame file at the project's top, with one post to start from.
        'kigumi.newFrame': async () => {
            const root = getWorkspaceRoot();
            if (!root) {
                host.showMessage('error', t('message.openWorkspaceFolderFirst'));
                return;
            }
            let value = newFiles.unusedName(root, 'my_frame', '');
            let prompt = t('message.newFramePrompt');
            for (;;) {
                const text = await host.askText({ prompt, value });
                if (text === undefined) return;
                const frame = newFiles.frameName(text);
                const filePath = frame.error ? null : path.join(root, `${frame.name}.py`);
                const error = frame.error || (fs.existsSync(filePath) ? 'message.newFrameExists' : null);
                if (error) {
                    prompt = t(error, { name: frame.name ? `${frame.name}.py` : text.trim() });
                    value = text;
                    continue;
                }
                try {
                    newFiles.createFile(filePath, newFiles.newFrameSource(frame));
                } catch (createError) {
                    host.showMessage('error', t('message.newFileFailed', { error: createError.message }));
                    return;
                }
                await sidebarModel.refresh(true);
                await host.showFile(filePath);
                await openFileInViewer(filePath);
                return;
            }
        },

        'kigumi.browsePatterns': async () => {
            try {
                // Patterns are listed by a running runner; start one from the active file if needed.
                let mainSession = _findAnyAliveMainSession();
                if (!mainSession) {
                    const activeFilePath = getActivePythonFilePath();
                    if (!activeFilePath) {
                        host.showMessage('error', t('message.openPythonFileBeforeBrowsing'));
                        return;
                    }
                    await saveIfDirty(activeFilePath);
                    mainSession = await getOrCreateSession(activeFilePath);
                }

                const runner = mainSession.runnerSession;
                if (!runner || !runner.isAlive()) {
                    host.showMessage('error', t('message.runnerNotRunningRunFirst'));
                    return;
                }

                const result = await runner.request('list_available_patterns');
                if (!result || !result.sources || result.sources.length === 0) {
                    host.showMessage('info', t('message.noPatternsFoundLibraryOrProject'));
                    return;
                }

                const items = [];
                for (const source of result.sources) {
                    const sourceLabel = source.source === 'shipped' ? t('message.shippedLibrary') : t('message.localProject');
                    items.push({ label: sourceLabel, separator: true });
                    for (const pattern of source.patterns) {
                        const groupsStr = pattern.groups.length > 0 ? ` (${pattern.groups.join(', ')})` : '';
                        items.push({
                            label: pattern.name,
                            description: `${sourceLabel}${groupsStr}`,
                            detail: pattern.source_file,
                            value: { sourceFile: pattern.source_file, patternName: pattern.name },
                        });
                    }
                }

                const picked = await host.pickOne(items, {
                    placeholder: t('message.selectPatternToView'),
                    matchOnDescription: true,
                    matchOnDetail: true,
                });
                if (!picked || !picked.value) {
                    return;
                }

                patternSlotCounter += 1;
                const slotName = `pattern_${patternSlotCounter}`;
                await runner.request('raise_specific_pattern', {
                    slot: slotName,
                    sourceFile: picked.value.sourceFile,
                    patternName: picked.value.patternName,
                });
                await createPatternSession(runner, slotName, picked.value.sourceFile, picked.value.patternName, 'pattern open');
            } catch (error) {
                showOutputOnError(error, 'message.browsePatternsError');
            }
        },

        'kigumi.unloadPattern': async () => {
            if (patternSessions.size === 0) {
                host.showMessage('info', t('message.noPatternViewersOpen'));
                return;
            }
            const items = [...patternSessions].map(([slotName, session]) => ({
                label: session.patternName || slotName,
                description: slotName,
                value: slotName,
            }));
            const picked = await host.pickOne(items, { placeholder: t('message.selectPatternToUnload') });
            if (!picked) {
                return;
            }
            const session = patternSessions.get(picked.value);
            if (session) {
                await session.dispose();
            }
        },
    };

    if (enableTestCommands) {
        commands['kigumi.testGetSidebarSnapshot'] = async (options = {}) => sidebarModel.getTestSnapshot(options);

        commands['kigumi.testSetPublishBackend'] = (url) => { testPublishBackend = url || null; };
        commands['kigumi.testGetSessionSnapshot'] = async (options = {}) => {
            const active = host.activeFile();
            const targetFilePath = typeof options.filePath === 'string' && options.filePath
                ? options.filePath
                : (active ? active.filePath : null);
            if (!targetFilePath) {
                return { exists: false, reason: 'No file path was provided.' };
            }

            const session = getFrameSession(targetFilePath);
            if (!session || session.isDisposed) {
                return { exists: false, filePath: targetFilePath };
            }

            const snapshot = session.getTestSnapshot();
            if (options.includePanelSnapshot) {
                try {
                    snapshot.panelSnapshot = await session.capturePanelSnapshot({
                        timeoutMs: Number.isFinite(options.timeoutMs) ? options.timeoutMs : 3000,
                    });
                } catch (error) {
                    snapshot.panelSnapshot = null;
                    snapshot.panelSnapshotError = error && error.message ? error.message : String(error);
                }
            }
            return { exists: true, ...snapshot };
        };
    }

    // -------------------------------------------------------------------------
    // Project setup
    // -------------------------------------------------------------------------

    async function runProjectHeaderAction() {
        const activeFilePath = getActivePythonFilePath();
        const workspaceRoot = getWorkspaceRoot();
        if (!workspaceRoot && !activeFilePath) {
            host.showMessage('error', t('message.openWorkspaceOrPythonFileFirst'));
            return;
        }
        if (isInitializationInProgress()) {
            host.showMessage('info', t('message.initializationAlreadyInProgress'));
            return;
        }

        const rootHint = workspaceRoot || path.dirname(activeFilePath);
        const initStatus = getInitializationStatus(rootHint, activeFilePath);
        if (initStatus.projectStatus === 'local-dev') {
            host.showMessage('info', t('message.localDevModeInitDisabled'));
            await sidebarModel.refresh(true);
            return;
        }
        if (initStatus.isInitialized) {
            host.showMessage('info', t('message.projectAlreadyInitialized'));
            await sidebarModel.refresh(true);
            return;
        }

        try {
            let initializeResult = null;
            await host.withProgress(t('message.initializingProjectProgress'), async () => {
                const initializePromise = initializeWorkspaceProject(rootHint, activeFilePath);
                // initializeWorkspaceProject flips in-progress state synchronously,
                // so this refresh exposes the transient "Initializing project..." row.
                await sidebarModel.refresh(true);
                initializeResult = await initializePromise;
                logKumikiInstallResult('initialize', initializeResult);
            });
            if (initializeResult && Array.isArray(initializeResult.instructionWarnings)) {
                for (const warning of initializeResult.instructionWarnings) {
                    host.showMessage('warning', warning);
                }
            }
            const kumikiVer = initializeResult && initializeResult.kumikiVersion ? ` (kumiki ${initializeResult.kumikiVersion})` : '';
            host.showMessage('info', t('message.workspaceInitialized', { kumikiVer }));
        } catch (error) {
            if (error && error.code === 'INITIALIZATION_IN_PROGRESS') {
                host.showMessage('info', t('message.initializationAlreadyInProgress'));
            } else {
                outputChannel.show(true);
                host.showMessage('error', t('message.initializeProjectFailed', { error: error.message || error }));
            }
        } finally {
            await sidebarModel.refresh(true);
        }
    }

    /** Update the project's kumiki; resolves true if it did. */
    async function runProjectHeaderUpdateAction() {
        if (!canInstallPackages) {
            await host.showMessage('info', 'Kumiki is bundled with this version of Kigumi. Reload the site to use its latest release.');
            return false;
        }
        const activeFilePath = getActivePythonFilePath();
        const workspaceRoot = getWorkspaceRoot();
        if (!workspaceRoot && !activeFilePath) {
            host.showMessage('error', t('message.openWorkspaceOrPythonFileFirst'));
            return false;
        }
        if (isInitializationInProgress()) {
            host.showMessage('info', t('message.updateAlreadyInProgress'));
            return false;
        }

        const rootHint = workspaceRoot || path.dirname(activeFilePath);
        try {
            await host.withProgress(t('message.updatingKumikiProgress'), async () => {
                const result = await updateWorkspaceKumiki(rootHint, activeFilePath);
                logKumikiInstallResult('update', result);
                const ver = result && result.kumikiVersion ? ` to ${result.kumikiVersion}` : '';
                host.showMessage('info', t('message.kumikiUpdated', { ver }));
            });
            return true;
        } catch (error) {
            if (error && error.code === 'INITIALIZATION_IN_PROGRESS') {
                host.showMessage('info', t('message.updateAlreadyInProgress'));
            } else {
                outputChannel.show(true);
                host.showMessage('error', t('message.updateKumikiFailed', { error: error.message || error }));
            }
            return false;
        } finally {
            await sidebarModel.refresh(true);
        }
    }

    function logKumikiInstallResult(actionName, result) {
        if (!result) {
            return;
        }
        const action = actionName === 'update' ? 'Update' : 'Install';
        outputChannel.appendLine(`[kigumi] ${action} Kumiki complete.`);
        outputChannel.appendLine(`[kigumi] Installed Kumiki version: ${result.kumikiVersion || 'unknown'}`);
        if (Array.isArray(result.installSummary) && result.installSummary.length > 0) {
            outputChannel.appendLine('[kigumi] Summary:');
            for (const line of result.installSummary) {
                outputChannel.appendLine(`[kigumi] - ${line}`);
            }
        }
        for (const warning of (result.instructionWarnings || [])) {
            outputChannel.appendLine(`[kigumi] ${warning}`, 'warn');
        }
    }

    // -------------------------------------------------------------------------
    // Viewer sessions
    // -------------------------------------------------------------------------

    async function saveIfDirty(filePath) {
        const document = await host.getDocumentState(filePath);
        if (document && document.isDirty) {
            await document.save();
        }
    }

    async function renderActiveEditor(options = {}) {
        const active = host.activeFile();
        if (!active) {
            host.showMessage('error', t('message.noActiveEditor'));
            return;
        }
        if (active.languageId !== 'python') {
            host.showMessage('error', t('message.currentFileNotPython'));
            return;
        }
        await renderFile(active.filePath, options);
    }

    async function renderFile(filePath, options = {}) {
        await saveIfDirty(filePath);
        const session = await getOrCreateSession(filePath);
        session.reveal();
        await session.refresh(options.reason || 'open current file in viewer');
    }

    const publishIdOf = (target) => (target && target.data && target.data.publishId) || (typeof target === 'string' ? target : null);

    async function prepareLibrary() {
        const preparing = library.prepare();
        sidebarModel.changed();
        try {
            await host.withProgress(t('message.preparingLibrary'), () => preparing);
        } catch (error) {
            outputChannel.appendLine(`[library] [error] ${error.stack || error}`);
            host.showMessage('error', t('message.prepareLibraryFailed', { error: error.message }));
            sidebarModel.changed();
            return false;
        }
        await sidebarModel.refresh(true);
        return true;
    }

    /** "Share Publicly…": a frozen copy of a frame at a link, once the user says so. */
    async function publishFrame(filePath) {
        if (!publishes || !publishes.canPublish) {
            host.showMessage('error', t('message.publishUnavailable'));
            return null;
        }
        if (typeof filePath !== 'string' || !filePath) {
            host.showMessage('error', t('message.selectPatternOrFrameFirst'));
            return null;
        }
        const name = path.basename(filePath);
        const projectRoot = getWorkspaceRoot() || path.dirname(filePath);
        const { refused, notShared } = checkSharing(filePath, projectRoot);
        if (refused.length > 0) {
            host.showMessage('warning', t('message.publishUsesProjectFiles', { name, files: refused.map((one) => one.name).join(', ') }));
            return null;
        }
        // What the copy goes without, in red in the dialog: mesh files, measurements, parameter values.
        const warning = notShared.length > 0 ? t('message.publishNotShared', {
            files: notShared.map((one) => t(`message.publishNotShared.${one.kind}`, { name: one.name })).join(', '),
        }) : null;
        const ok = await host.confirm({ message: t('message.publishConfirm', { name }),
            detail: `${t('message.publishConfirmDetail')} ${t('message.publishAgree')}`, action: t('message.publishConfirmAction'), warning });
        if (!ok) return null;
        const { installedVersion } = await getWorkspaceKumikiVersionInfo(projectRoot, filePath).catch(() => ({}));
        if (!installedVersion || installedVersion === 'unknown') {
            host.showMessage('error', t('message.publishNoKumikiVersion', { name }));
            return null;
        }
        try {
            const { link } = await host.withProgress(t('message.publishProgress', { name }), () => publishes.publish(filePath, {
                projectRoot, kumikiVersion: installedVersion, kigumiVersion: getKigumiVersion(),
            }));
            await host.copyText(link);
            // A popup, so it is plain the frame was shared, with its link.
            const open = await host.confirm({ message: t('message.publishedTitle', { name }), detail: t('message.publishedDetail', { link }),
                action: t('message.publishedOpen'), cancel: t('message.publishedDone'), inApp: true,
                copy: { label: t('message.publishedCopy'), text: link, done: t('message.publishedCopied') } });
            if (open) await host.openExternal(link);
            outputChannel.appendLine(`[share] Shared ${name}: ${link}`);
            return link;
        } catch (error) {
            outputChannel.appendLine(`[share] [error] Sharing ${name} failed: ${error.stack || error}`);
            host.showMessage('error', t('message.publishFailed', { name, error: error.message }));
            return null;
        }
    }

    /** Open a shared frame from its link (or id): downloaded once, then shown read-only. */
    async function openPublish(idOrLink) {
        if (!publishes) {
            host.showMessage('error', t('message.publishUnavailable'));
            return null;
        }
        const id = parsePublishLink(idOrLink);
        if (!id) {
            host.showMessage('error', t('message.notAPublishLink'));
            return null;
        }
        // Covered from here until its tab is there: before that there is nothing to look at.
        let opened;
        try {
            opened = await host.withProgress(t('message.openingPublish'), async () => {
                if (!getWorkspaceRoot() && !library.ready() && !(await prepareLibrary())) return null;
                return publishes.open(id);
            }, { cover: true });
        } catch (error) {
            outputChannel.appendLine(`[share] [error] Opening ${id} failed: ${error.stack || error}`);
            host.showMessage('error', t('message.openPublishFailed', { error: error.message }));
            return null;
        }
        if (!opened) return null;
        sidebarModel.changed();
        const { manifest, entryPath } = opened;
        await openFileInViewer(entryPath);
        const root = getWorkspaceRoot() || library.root;
        const { installedVersion } = await getWorkspaceKumikiVersionInfo(root, entryPath).catch(() => ({}));
        const args = { title: manifest.title, version: manifest.kumikiVersion, installed: installedVersion };
        host.showMessage(installedVersion && installedVersion !== 'unknown' && isOlderVersion(installedVersion, manifest.kumikiVersion)
            ? 'warning' : 'info',
        t(installedVersion && installedVersion !== 'unknown' && isOlderVersion(installedVersion, manifest.kumikiVersion)
            ? 'message.publishNewerKumiki' : 'message.openedPublish', args));
        return entryPath;
    }

    /** The shared frame `filePath` is of, as listed, or null. */
    function sharedFrameAt(filePath) {
        const id = publishes ? publishes.idForPath(filePath) : null;
        return id ? publishes.list().find((one) => one.id === id) || { id, title: path.basename(filePath) } : null;
    }

    /** A shared frame copied into the open project, where it can be changed. */
    async function copyPublishToProject(id) {
        const workspaceRoot = getWorkspaceRoot();
        if (!workspaceRoot && id && host.projects && host.projects.openDefault) {
            // None open: into the default project, set up the first time. Opening it builds the app
            // again, so the copy runs in the new one.
            await host.projects.openDefault();
            return host.runCommand('kigumi.copyPublishToProject', id);
        }
        if (!workspaceRoot) {
            const openLabel = t('sidebar.openProject');
            const picked = await host.showMessage('info', t('message.openProjectToCopy'), ...(host.projects ? [openLabel] : []));
            if (picked === openLabel) void host.projects.open();
            return null;
        }
        if (!publishes || !id) return null;
        let entryPath = publishes.entryPath(id);
        if (!entryPath || !fs.existsSync(entryPath)) {
            entryPath = (await publishes.open(id)).entryPath;
        }
        const { duplicateFrameToWorkspace } = require('./pattern-source-utils');
        const copied = await duplicateFrameToWorkspace(entryPath, workspaceRoot);
        const entry = publishes.list().find((one) => one.id === id);
        // What the copy was written for, until it loads with another.
        if (entry) setFrameVersion(workspaceRoot, copied, entry.kumikiVersion);
        host.showMessage('info', t('message.copiedPublishToProject', { title: entry ? entry.title : path.basename(entryPath),
            path: path.relative(workspaceRoot, copied) }));
        await sidebarModel.refreshWorkspace();
        // A copy that fails to load is still a copy, perhaps made to be fixed: its view says what is wrong.
        await openFileInViewer(copied).catch((error) => outputChannel.appendLine(`[share] The copy failed to load: ${error.message}`, 'warn'));
        return copied;
    }

    /** Copy a frame of the open project into another project, picked from the recent ones. */
    async function copyFrameToOtherProject(filePath) {
        const projectRoot = getWorkspaceRoot();
        if (!filePath || !projectRoot || !host.projects || !host.projects.folderOf) return null;
        const here = path.resolve(projectRoot);
        const others = (host.projects.recent ? host.projects.recent() : [])
            .filter((one) => host.projects.folderOf(one.id) && path.resolve(host.projects.folderOf(one.id)) !== here);
        const name = path.basename(filePath);
        if (others.length === 0) {
            host.showMessage('info', t('message.noOtherProjects', { name }));
            return null;
        }
        const picked = await host.pickOne(others.map((one) => ({ label: one.label, description: one.description, value: one })),
            { placeholder: t('message.copyToWhichProject', { name }) });
        const project = picked && (picked.value || picked);
        if (!project || !project.id) return null;
        const targetRoot = host.projects.folderOf(project.id);
        let result;
        try {
            const { copyFrameToProject } = require('./copy-to-project');
            result = await copyFrameToProject(filePath, projectRoot, targetRoot);
        } catch (error) {
            host.showMessage('error', t('message.copyToProjectFailed', { name, error: error.message }));
            return null;
        }
        const copiedAs = path.relative(targetRoot, result.copied);
        const leftBehind = result.leftBehind.length > 0
            ? ` ${t('message.copiedLeftBehind', { files: result.leftBehind.map((one) => one.name).join(', ') })}` : '';
        const openLabel = t('message.openProjectNamed', { project: project.label });
        const choice = await host.showMessage(result.leftBehind.length > 0 ? 'warning' : 'info',
            t('message.copiedFrameToProject', { name, project: project.label, path: copiedAs }) + leftBehind, openLabel);
        if (choice === openLabel) await host.projects.openRecent(project.id);
        return result.copied;
    }

    async function openFileInViewer(filePath) {
        if (!filePath || typeof filePath !== 'string') {
            host.showMessage('error', t('message.noFilePathProvided'));
            return;
        }
        await host.showSourceBesideViewer(filePath);
        await renderFile(filePath);
    }

    /** Ask for a file of the workspace (leaving out app.filesExclude); returns its path, or null. */
    async function pickWorkspaceFile({ placeholder, only = () => true, first = () => false }) {
        const root = getWorkspaceRoot();
        if (!root) {
            host.showMessage('error', t('message.openWorkspaceFolderFirst'));
            return null;
        }
        const files = (await listFiles(root, host.getConfig('app.filesExclude', DEFAULT_FILES_EXCLUDE))).filter(only);
        const ordered = [...files.filter(first), ...files.filter((filePath) => !first(filePath))];
        const picked = await host.pickOne(ordered.map((filePath) => ({
            label: path.basename(filePath),
            description: path.relative(root, path.dirname(filePath)),
            value: filePath,
        })), { placeholder });
        return picked ? picked.value : null;
    }

    // A patternbook (and not a frame) opens one of its patterns, chosen when it has several.
    async function openFileOrPatternbookInViewer(filePath) {
        const { frames, workspacePatternbooks } = sidebarModel.state;
        const book = workspacePatternbooks.find((one) => one.filePath === filePath);
        const patterns = book && Array.isArray(book.patterns) ? book.patterns : [];
        if (patterns.length === 0 || frames.some((frame) => frame.filePath === filePath)) {
            await openFileInViewer(filePath);
            return;
        }
        const picked = patterns.length === 1 ? { value: patterns[0] } : await host.pickOne(
            patterns.map((pattern) => ({ label: pattern.path, value: pattern })),
            { placeholder: t('message.pickPatternToOpen') },
        );
        const pattern = picked && picked.value;
        if (pattern) {
            await openPatternRecord({ sourceFile: filePath, patternName: pattern.path });
        }
    }

    async function openPatternRecord(record, { forceNewWindow = false } = {}) {
        const sourceFile = record && record.sourceFile;
        const patternName = record && record.patternName;
        if (!sourceFile) {
            host.showMessage('error', t('message.patternMissingSourceFile'));
            return;
        }

        let runner;
        try {
            runner = await _getOrCreateBackgroundRunner(sourceFile);
        } catch (error) {
            outputChannel.appendLine(`Open pattern error: ${error.message}\n${error.stack}`, 'error');
            host.showMessage('error', t('message.failedToStartRunner', { error: error.message }));
            return;
        }

        if (patternName) {
            await _openPatternFromWebview(runner, patternName, sourceFile, { forceNewWindow });
            return;
        }
        await _openBookFromWebview(runner, sourceFile);
    }

    // The pattern session whose panel is active, else one that is visible.
    function _findActiveOrVisiblePatternSession() {
        const open = [...patternSessions.values()].filter((session) => !session.isDisposed && session.panel);
        return open.find((session) => session.panel.active)
            || open.find((session) => session.panel.visible)
            || null;
    }

    function _findAnyAliveMainSession() {
        for (const session of frameSessions.values()) {
            if (!session.isDisposed && session.runnerSession && session.runnerSession.isAlive()) {
                return session;
            }
        }
        return null;
    }

    // A runner for sidebar opens that doesn't force a main viewer open: an alive
    // main session's runner, else an alive standalone one, else a new one.
    async function _getOrCreateBackgroundRunner(sourceFile) {
        const mainSession = _findAnyAliveMainSession();
        if (mainSession && mainSession.runnerSession && mainSession.runnerSession.isAlive()) {
            return mainSession.runnerSession;
        }
        for (const existing of standaloneRunners) {
            if (existing && existing.isAlive && existing.isAlive()) {
                return existing;
            }
            standaloneRunners.delete(existing);
        }
        const runner = new PythonRunnerSession(sourceFile, context, outputChannel);
        await runner.start();
        standaloneRunners.add(runner);
        return runner;
    }

    // Creates a pattern session sharing `runner`, registers it and brings it up.
    async function createPatternSession(runner, slotName, sourceFile, patternName, refreshReason) {
        const patternSession = new FrameViewSession(
            sourceFile,
            context,
            outputChannel,
            (_filePath, disposedSlotName) => {
                if (patternSessions.get(disposedSlotName) === patternSession) {
                    patternSessions.delete(disposedSlotName);
                }
                sidebarController.postState();
            },
            {
                slotName,
                sessionType: 'pattern',
                sharedRunner: runner,
                patternName,
                openInSplitView,
                autoRefreshOnFileChange,
                onSelection: recordSelection,
            }
        );
        patternSessions.set(slotName, patternSession);
        sidebarController.postState();
        await patternSession.initialize();
        patternSession.reveal();
        await patternSession.refresh(refreshReason);
        return patternSession;
    }

    // Opens a pattern, replacing the active/visible pattern viewer unless forceNewWindow.
    async function _openPatternFromWebview(runner, patternName, sourceFile, { forceNewWindow = false } = {}) {
        if (!runner || !runner.isAlive()) {
            host.showMessage('error', t('message.runnerNotRunning'));
            return;
        }

        patternSlotCounter += 1;
        const slotName = `pattern_${patternSlotCounter}`;
        await runner.request('raise_specific_pattern', { slot: slotName, sourceFile, patternName });

        if (!forceNewWindow) {
            const existingSession = _findActiveOrVisiblePatternSession();
            if (existingSession) {
                const oldSlotName = existingSession.slotName;
                patternSessions.delete(oldSlotName);
                patternSessions.set(slotName, existingSession);
                try {
                    if (runner.isAlive() && oldSlotName !== slotName) {
                        await runner.request('unload_slot', { slot: oldSlotName });
                    }
                } catch (err) {
                    outputChannel.appendLine(`Failed to unload old slot '${oldSlotName}': ${err.message || err}`, 'warn');
                }
                existingSession.reassignPattern({ slotName, patternName, filePath: sourceFile });
                existingSession.reveal();
                await existingSession.refresh('pattern replaced from sidebar');
                return;
            }
        }

        await createPatternSession(runner, slotName, sourceFile, patternName, 'pattern open from webview');
    }

    // Opens a whole pattern book (the file's example/patternbook) as one tab.
    async function _openBookFromWebview(runner, sourceFile) {
        if (!runner || !runner.isAlive()) {
            host.showMessage('error', t('message.runnerNotRunning'));
            return;
        }

        patternSlotCounter += 1;
        const slotName = `pattern_${patternSlotCounter}`;
        const bookName = sourceFile.replace(/\\/g, '/').split('/').pop().replace(/\.py$/, '');
        await runner.request('load_slot', { slot: slotName, filePath: sourceFile });
        await createPatternSession(runner, slotName, sourceFile, bookName, 'book open from webview');
    }

    // The session for a file, reused if one is open.
    async function getOrCreateSession(filePath) {
        const normalizedFilePath = normalizeSessionFilePath(filePath);
        const existingSession = getFrameSession(normalizedFilePath || filePath);
        if (existingSession && !existingSession.isDisposed) {
            return existingSession;
        }

        const session = new FrameViewSession(
            normalizedFilePath || filePath,
            context,
            outputChannel,
            (disposedFilePath) => {
                if (frameSessions.get(disposedFilePath) === session) {
                    frameSessions.delete(disposedFilePath);
                }
                sidebarController.postState();
            },
            { slotName: 'main', sessionType: 'main', openInSplitView, autoRefreshOnFileChange, onSelection: recordSelection,
                updateKumiki: runProjectHeaderUpdateAction,
                sharedFrame: sharedFrameAt,
                // A pattern view borrowing this runner keeps it: it becomes a standalone runner.
                handOnRunner: (runner) => {
                    const borrowed = [...patternSessions.values()].some((one) => !one.isDisposed && one.runnerSession === runner);
                    if (borrowed) standaloneRunners.add(runner);
                    return borrowed;
                } }
        );
        frameSessions.set(normalizedFilePath || filePath, session);
        sidebarController.postState();
        await session.initialize();
        return session;
    }

    function getFrameSession(filePath) {
        const normalizedTarget = normalizeSessionFilePath(filePath);
        if (!normalizedTarget) {
            return null;
        }
        for (const [key, session] of frameSessions.entries()) {
            if (!session.isDisposed && normalizeSessionFilePath(key) === normalizedTarget) {
                return session;
            }
        }
        return null;
    }

    async function ensureViewerSessionForScreenshot(options) {
        const session = findSessionFromOptions(options);
        if (session && !session.isDisposed) {
            session.reveal();
            return session;
        }

        const requested = typeof options.filePath === 'string' && options.filePath
            ? options.filePath
            : getActivePythonFilePath();
        const targetFilePath = requested ? normalizeSessionFilePath(requested) : null;
        if (!targetFilePath) {
            throw new Error(
                'No Kigumi viewer is open. Open a Python frame file and run "Kigumi: Open Current File In Viewer", or pass filePath to the screenshot command.'
            );
        }

        const existingSession = getFrameSession(targetFilePath);
        if (existingSession && !existingSession.isDisposed) {
            existingSession.reveal();
            return existingSession;
        }

        await openFileInViewer(targetFilePath);
        const openedSession = getFrameSession(targetFilePath);
        if (!openedSession || openedSession.isDisposed) {
            throw new Error(`Could not open Kigumi viewer for ${targetFilePath}`);
        }
        return openedSession;
    }

    function findSessionFromOptions(options = {}) {
        if (options && typeof options.slotName === 'string' && options.slotName.length > 0) {
            const patternSession = patternSessions.get(options.slotName);
            if (patternSession && !patternSession.isDisposed) {
                return patternSession;
            }
        }

        const active = host.activeFile();
        const targetFilePath = typeof options.filePath === 'string' && options.filePath
            ? options.filePath
            : (active ? active.filePath : null);
        if (targetFilePath) {
            const frameSession = getFrameSession(targetFilePath);
            if (frameSession && !frameSession.isDisposed) {
                return frameSession;
            }
        }

        return allSessions().find((session) => !session.isDisposed) || null;
    }

    function pruneWorkspaceLogs() {
        for (const root of host.workspaceRoots()) {
            try {
                const result = pruneOldLogFiles(root, logRetentionDays);
                if (result.removedFiles.length > 0) {
                    outputChannel.appendLine(`[kigumi] Removed ${result.removedFiles.length} old log file(s) from ${result.logsDir}`);
                }
            } catch (error) {
                outputChannel.appendLine(`[kigumi] Failed to prune old logs in ${root}: ${error.message || error}`, 'warn');
            }
        }
    }

    // Disposes every session and runner, and the app's own listeners.
    async function dispose() {
        const sessions = allSessions();
        frameSessions.clear();
        patternSessions.clear();
        await Promise.allSettled(sessions.map((session) => session.dispose()));
        const runners = Array.from(standaloneRunners);
        standaloneRunners.clear();
        await Promise.allSettled(runners.map((runner) => runner.dispose()));
        for (const disposable of disposables.splice(0)) {
            disposable.dispose();
        }
    }

    // What an agent can ask about: the open views, the host's own panels, and recent selections.
    const panels = createPanelDirectory({
        selectionHistory,
        views: () => [
            ...[...frameSessions.values()].map((session) => ({ id: panelIdOf(session), session })),
            ...[...patternSessions.values()].map((session) => ({ id: panelIdOf(session), session })),
        ],
        host,
    });

    return {
        commands,
        panels,
        sidebarModel,
        sidebarController,
        get openInSplitView() { return openInSplitView; },
        dispose,
    };
}

module.exports = { createKigumiApp };
