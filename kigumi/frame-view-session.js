const path = require('path');
const fs = require('fs');
const { getHost } = require('./host');
const { PythonRunnerSession } = require('./runner-session');
const { FileWatcher } = require('./file-watcher');
const { RefreshProfiler } = require('./refresh-profiler');
const { createFrameViewer, initializeFrameViewer, renderFrameViewer, forgetViewerPage, requestViewerScreenshot } = require('./viewer');
const { requestWebviewRoundTrip } = require('./webview-request');
const { applyFeatureFlagsToLayersPayload } = require('./webview/feature-flags');
const { createTranslator } = require('./i18n');
const { describeSelection } = require('./webview/selection-copy');
const { promptAbout } = require('./agent/prompt-content');
const { isAgentsEdit } = require('./agent/agent-edits');
const { failureKind, failurePrompt } = require('./frame-failure');
const { frameVersion, setFrameVersion } = require('./frame-versions');
const { kumikiFit } = require('./python-env');
const { isReadOnly } = require('./read-only');
const { extractRunnerErrorDetails, parseTracebackLocation, describeTracebackLocation, deriveViewerErrorMessage } = require('./runner-errors');
const { deliver, exportDirectory, exportFormats, exportMember, installCadqueryOcp, pushCadqueryStatus } = require('./export-requests');

// Resolved once from VS Code's own display language (no user override yet).
const t = (key, params) => createTranslator(getHost().locale)(key, params);

/** The most a view's session log keeps; it is started afresh with each view. */
const SESSION_LOG_MAX_BYTES = 1024 * 1024;

const VIEWER_LOG_LEVEL_ORDER = {
    debug: 10,
    info: 20,
    warn: 30,
    error: 40,
};

// User-facing toggle for the assembly preview timeline (the package-time
// FEATURE_FLAGS.assemblyPreview stays the master switch on top of this).
// Read fresh at each use so toggling applies on the next refresh.
// The settings behind the options panel's beta features (viewer-app.js, setBetaFeature).
const BETA_FEATURE_SETTINGS = Object.freeze({
    assemblyPreview: 'viewer.assemblyPreview',
    agent: 'agent.enabled',
});

function assemblyPreviewSettingEnabled() {
    return getHost().getConfig('viewer.assemblyPreview', false) === true;
}

/**
 * The line a finished build leaves in the log, e.g.
 * "Built frame.py: 48 timbers in 595ms (loading 351ms, meshes 242ms; file change)".
 */
function refreshSummary(name, { reason, totalS, timbers, reloadResult, geometryData }) {
    const ms = (seconds) => `${Math.round(seconds * 1000)}ms`;
    const reloadS = reloadResult && reloadResult.profiling && reloadResult.profiling.reload_s;
    const geometryS = geometryData && geometryData.profiling && geometryData.profiling.geometry_s;
    const steps = [];
    if (typeof reloadS === 'number' && reloadS > 0) steps.push(`loading ${ms(reloadS)}`);
    if (typeof geometryS === 'number') steps.push(`meshes ${ms(geometryS)}`);
    const why = [steps.join(', '), reason].filter(Boolean).join('; ');
    const count = typeof timbers === 'number' ? `${timbers} timber${timbers === 1 ? '' : 's'} ` : '';
    return `Built ${name}: ${count}in ${ms(totalS)}${why ? ` (${why})` : ''}`;
}

/**
 * The level of a line the runner or the frame printed: runner.py tags its own (log_stderr's
 * "[warn] "), and a Python warning ("file.py:12: FrameWarning: ...") counts as one, so an
 * agent's edit reports it.
 */
function pythonLineLevel(line) {
    const tag = /^\[(debug|warn|error)\] /.exec(line);
    if (tag) return tag[1];
    return /\b[A-Z]\w*Warning: /.test(line) ? 'warn' : 'info';
}

function normalizeViewerLogLevel(level) {
    if (typeof level !== 'string') {
        return 'info';
    }
    // "warning" too: the agent's read_view_log offers it, and it was read as info.
    const normalized = level.toLowerCase() === 'warning' ? 'warn' : level.toLowerCase();
    if (!Object.prototype.hasOwnProperty.call(VIEWER_LOG_LEVEL_ORDER, normalized)) {
        return 'info';
    }
    return normalized;
}

function sanitizeLogPathSegment(value, fallback) {
    const normalized = String(value || fallback || 'session')
        .replace(/[^a-zA-Z0-9._-]+/g, '_')
        .replace(/^_+|_+$/g, '');
    return normalized || fallback || 'session';
}

/**
 * What a click or a hover asks the runner about the point under the pointer: the viewer's request
 * whole, so the two ask the same thing and nothing the viewer adds is dropped on the way (it was,
 * four times, when this was rebuilt field by field). candidateIndex stays null, never 0: null is
 * "choose for me" and zero is a choice.
 */
function pickQuery(message) {
    const { type: _type, request: _request, ...query } = message;
    return {
        ...query,
        currentPath: query.currentPath || [],
        ctrlClick: Boolean(query.ctrlClick),
        candidateIndex: query.candidateIndex ?? null,
    };
}

class FrameViewSession {
    /**
     * @param {string} filePath
     * @param {{extensionPath: string}} context
     * @param {{appendLine: Function, append: Function, show: Function}} channel
     * @param {Function} onDispose
     * @param {object} [options]
     * @param {string} [options.slotName]      - runner slot name (default: 'main')
     * @param {'main'|'pattern'} [options.sessionType] - controls panel-close behaviour
     * @param {PythonRunnerSession} [options.sharedRunner] - reuse an existing runner
     * @param {string} [options.patternName]   - human-readable pattern label
     */
    constructor(filePath, context, channel, onDispose, options = {}) {
        this.filePath = filePath;
        this.context = context;
        this.channel = channel;
        this.onDispose = onDispose;
        this.panel = null;
        this.runnerSession = options.sharedRunner || null;
        this.ownsRunner = !options.sharedRunner;
        // Asked when this session closes, if it owns its runner: true if another session still uses
        // the runner and it has been handed on, so it is left running.
        this.handOnRunner = options.handOnRunner || (() => false);
        this.fileWatcher = null;
        this.isDisposed = false;
        this.isRefreshing = false;
        this.pendingRefreshReason = null;
        this.refreshSequence = 0;
        this.refreshOptions = {};
        // What the viewer last said the frame should be built from. Held
        // here so a reload triggered by anything else -- a file save, a
        // watcher -- rebuilds with the values on screen rather than reverting
        // to the defaults behind the user's back.
        this.kiwariValues = null;
        this.profiler = new RefreshProfiler({ log: (msg, level) => this.log(msg, level) });
        this.slotName = options.slotName || 'main';
        this.sessionType = options.sessionType || 'main';
        this.patternName = options.patternName || null;
        this.openInSplitView = options.openInSplitView !== false;
        this.autoRefreshOnFileChange = options.autoRefreshOnFileChange === true;
        // (session, { view, drawing, selection }) on each settled selection in the view.
        this.onSelection = options.onSelection || null;
        // Updates the project's kumiki; resolves true if it did.
        this.updateKumiki = options.updateKumiki || (async () => false);
        // The shared frame this shows, { id, title, kumikiVersion }, or null.
        this.sharedFrame = options.sharedFrame || (() => null);
        // Why the frame last failed to load (frame-failure.js), or null once it loads.
        this._failure = null;
        this.lastDirtyRefreshVersion = null;
        this.lastRefreshReason = null;
        this.lastRefreshAt = null;
        this.sourceHasPendingChanges = false;
        this.viewerSettings = null;
        // Cached payloads for potential panel re-open flows
        this._lastFrameData = null;
        this._lastGeometryData = null;
        this._lastProfiling = null;
        this._lastLayersData = null;
        // The id of the finishing job running now, or null.
        this._finishingJobId = null;
    }

    /** Draw the view's page anew from what it last showed, so it reads the settings again (the beta features). */
    reloadPage() {
        if (!this.panel || !this._lastFrameData || !this._lastGeometryData) {
            return;
        }
        forgetViewerPage(this.panel);
        this._renderFromCache();
        this.log(`[settings] Reloaded the page for slot '${this.slotName}'`);
    }

    _renderFromCache() {
        renderFrameViewer(this.panel, this.filePath, this._lastFrameData, this._lastGeometryData, this._lastProfiling, {
            phase: 'ready',
            refreshToken: this.refreshSequence,
            loadingText: '',
            keepLoading: false,
        }, this.refreshOptions, this.viewerSettings);
        if (this._lastLayersData) {
            this.panel.postMessage({
                type: 'layersTree',
                payload: this._lastLayersData,
            }).catch((err) => {
                this.log(`[layers] Failed to post layers tree: ${err.message || err}`, 'warn');
            });
            this._fetchAssemblyInBackground(this._lastLayersData);
        }
        this._postFinishingState();
    }

    // Project root for this session: the runner's resolved root if available,
    // else the directory of the frame file. (getViewerSettingsPath adds a
    // workspace-folder fallback in the middle and does not use this.)
    get projectRoot() {
        return (this.runnerSession && this.runnerSession.projectRoot) || path.dirname(this.filePath);
    }

    // Post a message to the webview if the panel is still live.
    /** Tell the view whether the agent panel is on, and whether a prompt made in the view goes anywhere. */
    postAgentState({ enabled, prompts }) {
        this._postToWebview({ type: 'agentState', enabled, prompts });
    }

    _postToWebview(message) {
        if (this.panel && !this.isDisposed) {
            this.panel.postMessage(message);
        }
    }

    getViewerSettingsPath() {
        const projectRoot = (this.runnerSession && this.runnerSession.projectRoot)
            || getHost().workspaceRootFor(this.filePath)
            || path.dirname(this.filePath);
        return path.join(projectRoot, '.kigumi', 'kigumi-settings.json');
    }

    loadViewerSettingsFromDisk() {
        const settingsPath = this.getViewerSettingsPath();
        if (!fs.existsSync(settingsPath)) {
            return null;
        }
        try {
            const raw = fs.readFileSync(settingsPath, 'utf8');
            const parsed = JSON.parse(raw);
            if (!parsed || typeof parsed !== 'object') {
                return null;
            }
            return parsed;
        } catch (error) {
            this.log(`[settings] Failed to read ${settingsPath}: ${error.message || error}`, 'error');
            return null;
        }
    }

    async saveViewerSettingsToDisk(settings) {
        const settingsPath = this.getViewerSettingsPath();
        fs.mkdirSync(path.dirname(settingsPath), { recursive: true });
        await fs.promises.writeFile(settingsPath, `${JSON.stringify(settings, null, 2)}\n`, 'utf8');
        return settingsPath;
    }

    getRefreshStatsPath() {
        return path.join(this.projectRoot, '.kigumi', 'refresh-stats.json');
    }

    getLogsDirectoryPath() {
        return path.join(this.projectRoot, '.kigumi', 'logs');
    }

    getSessionLogPath() {
        const baseFileName = sanitizeLogPathSegment(path.basename(this.filePath, path.extname(this.filePath)), 'frame');
        const slotName = sanitizeLogPathSegment(this.slotName, 'main');
        return path.join(this.getLogsDirectoryPath(), `${baseFileName}.${slotName}.jsonl`);
    }

    postLoadingStatus(stage, details = {}) {
        if (!this.panel) {
            return;
        }
        this.panel.postMessage({
            type: 'viewerState',
            viewerOptions: this.refreshOptions,
            viewerSettings: this.viewerSettings,
            uiState: {
                phase: 'waiting_for_runner',
                loadingText: stage,
                keepLoading: true,
                refreshToken: Number.isFinite(details.refreshToken) ? details.refreshToken : this.refreshSequence,
                error: null,
            },
        }).catch((error) => {
            this.log(`[webview] Failed to post loading status '${stage}': ${error.message || error}`, 'warn');
        });
    }

    writeRefreshStats(statsPayload) {
        return this.profiler.writeRefreshStats(statsPayload, this.getRefreshStatsPath());
    }

    async initialize() {
        if (this.isDisposed) {
            throw new Error(`Cannot initialize disposed frame view session for ${this.filePath}`);
        }
        if (this.panel) {
            return;
        }
        // Each view starts its session log afresh; it would otherwise grow across every run of the app.
        try {
            fs.rmSync(this.getSessionLogPath(), { force: true });
        } catch (_error) {
            // Logging must not break the viewer session.
        }
        this.sessionLogBytes = 0;

        const initTiming = this.profiler.createTimingTracker({ stage: 'initialize' });
        this.profiler.markTiming(initTiming, 'initialize.start');

        if (!this.runnerSession) {
            this.runnerSession = new PythonRunnerSession(this.filePath, this.context, this.channel);
            this.ownsRunner = true;
        }

        this.viewerSettings = this.loadViewerSettingsFromDisk();
        if (this.viewerSettings && this.viewerSettings.viewerOptions && typeof this.viewerSettings.viewerOptions === 'object') {
            this.refreshOptions = {
                ...this.refreshOptions,
                ...this.viewerSettings.viewerOptions,
            };
        }

        this._setupRunnerMilestoneHandler();

        this.profiler.markTiming(initTiming, 'initialize.createPanel.start');
        const isLocalDev = this.runnerSession.isLocalDev;
        this.panel = createFrameViewer(this.filePath, this.patternName, isLocalDev, this.openInSplitView);
        this.profiler.markTiming(initTiming, 'initialize.createPanel.end');

        this.profiler.markTiming(initTiming, 'initialize.webviewHtml.start');
        initializeFrameViewer(this.panel, this.filePath, {
            loadingText: 'initial creation',
            viewerOptions: this.refreshOptions,
            viewerSettings: this.viewerSettings,
        }, this.runnerSession.isLocalDev);
        this.profiler.markTiming(initTiming, 'initialize.webviewHtml.end');
        this.panel.onDispose(() => {
            this.panel = null;
            this.log(`[panel] Panel closed, disposing session for slot '${this.slotName}'`, 'debug');
            void this.dispose();
        });
        this._setupWebviewMessageHandler();
        this.setSourceHasPendingChanges(false, { force: true });
        this.postLoadingStatus('raising frame', { reason: 'session initialize', refreshToken: this.refreshSequence });

        this.profiler.resetMilestones();
        this.profiler.markTiming(initTiming, 'initialize.runner.start');
        try {
            await this.runnerSession.start();
            this._slotIsFresh = true;
        } catch (startError) {
            // Closed while starting: its runner was ended on purpose.
            if (this.isDisposed) return;
            this.profiler.markTiming(initTiming, 'initialize.runner.error', {
                message: startError && startError.message ? startError.message : String(startError),
            });
            const startDetails = extractRunnerErrorDetails(startError);
            const startWhere = describeTracebackLocation(startDetails.traceback, { prefer: this.filePath });
            this.logBlock('error', `Runner startup failed: ${startDetails.type ? `${startDetails.type}: ` : ''}${startDetails.message}`
                + (startWhere ? `\n${startWhere}` : '') + (startDetails.traceback ? `\n${startDetails.traceback}` : ''));
            // A frame that raised while loading says so, as a failed refresh does.
            const errorMessage = startDetails.traceback
                ? deriveViewerErrorMessage(startDetails)
                : 'Failed to start Python runner. See the log for details.';
            this.pushViewerErrorStateWithLink(errorMessage, `Kigumi Python Runner Error: ${startError && startError.message ? startError.message : 'unknown'}`,
                startDetails.traceback, this._noteFailure(startDetails, startError));
            // The file fixed, it is tried again.
            if (!this.isDisposed && this.runnerSession) this._startWatcher();
            throw startError;
        }
        this.profiler.markTiming(initTiming, 'initialize.runner.end');
        await pushCadqueryStatus(this);
        // Closed while starting: nothing left to watch for.
        if (this.isDisposed || !this.runnerSession) return;

        // For shared-runner pattern sessions, load the slot now
        if (this.sessionType === 'pattern' && !this.ownsRunner) {
            // Slot was already loaded by the caller (extension.js raise_specific_pattern)
        }

        this.profiler.markTiming(initTiming, 'initialize.watcher.start');
        this._startWatcher();
        this.profiler.markTiming(initTiming, 'initialize.watcher.end');

        this.profiler.markTiming(initTiming, 'initialize.end');

        this.log(`Session initialized for ${this.filePath} (slot=${this.slotName}, type=${this.sessionType})`, 'debug');
    }

    _startWatcher() {
        this.fileWatcher = new FileWatcher(
            this.filePath,
            this.runnerSession.projectRoot,
            (source) => this.onFileChanged(source),
            (message) => this.log(`[watcher] ${message}`, 'debug')
        );
        this.fileWatcher.start({ enabled: this.autoRefreshOnFileChange });
    }

    _setupWebviewMessageHandler() {
        if (!this.panel) {
            return;
        }
        this.panel.onMessage((message) => {
            if (!message) {
                return;
            }
            if (message.type === 'requestSTLPlacement' || message.type === 'updateSTLPlacement') {
                this.handleSTLPlacement(message);
                return;
            }
            if (message.type === 'copySTLPlacement') {
                getHost().copyText(String(message.text || ''));
                return;
            }
            if (message.type === 'requestRefresh') {
                this.log('[webview] Manual refresh requested from viewer');
                if (message.kiwari && typeof message.kiwari === 'object') {
                    this.kiwariValues = { ...message.kiwari };
                }
                this.refresh('manual refresh button').catch((error) => {
                    this.log(`[refresh] Manual refresh failed: ${error.message || error}`, 'error');
                });
                return;
            }
            if (message.type === 'saveParameters') {
                if (message.kiwari && typeof message.kiwari === 'object') {
                    this.kiwariValues = { ...message.kiwari };
                }
                this.saveParameters().catch((error) => {
                    this.log(`[parameters] Save failed: ${error.message || error}`, 'error');
                    getHost().showMessage('error', t('message.saveParametersFailed', { error: error.message || error }));
                });
                return;
            }
            if (message.type === 'runTool') {
                this.runTool(String(message.name || ''), message.kiwari || null);
                return;
            }
            if (message.type === 'removeExtraAccessories') {
                this.removeExtraAccessories(Array.isArray(message.keys) ? message.keys.map(String) : []);
                return;
            }
            if (message.type === 'setRefreshOptions') {
                // Merge viewer-supplied refresh options (e.g. geometryMode) into the
                // session's stored options so subsequent get_geometry calls include
                // them. We do NOT trigger a refresh here: the viewer applies
                // client-side options (like geometryMode mesh swap) locally, and
                // any future refresh will pick up the stored options automatically.
                const options = (message.options && typeof message.options === 'object') ? message.options : {};
                this.refreshOptions = { ...this.refreshOptions, ...options };
                this.log(`[webview] setRefreshOptions: ${JSON.stringify(options)}`);
                return;
            }
            if (message.type === 'selectionChanged') {
                if (this.onSelection && message.selection) {
                    this.onSelection(this, { view: message.view || null, drawing: message.drawing || null, selection: message.selection });
                }
                return;
            }
            if (message.type === 'setBetaFeature') {
                const key = BETA_FEATURE_SETTINGS[message.feature];
                if (key) {
                    Promise.resolve(getHost().updateConfig(key, message.enabled === true)).catch((error) => {
                        this.log(`[settings] setBetaFeature error: ${error.message || error}`, 'error');
                    });
                }
                return;
            }
            if (message.type === 'requestSaveViewerSettings') {
                this._handleSaveViewerSettingsRequest(message).catch((error) => {
                    this.log(`[settings] requestSaveViewerSettings error: ${error.message || error}`, 'error');
                });
                return;
            }
            if (message.type === 'openOutputChannel' || message.type === 'openKigumiOutput') {
                // The host's log showing this view's (the standalone app's Log tab), else the channel.
                const host = getHost();
                if (typeof host.showLog === 'function') host.showLog({ source: path.basename(this.filePath) });
                else this.channel.show(true);
                return;
            }
            if (message.type === 'openLogLocation') {
                if (typeof message.filePath === 'string' && Number.isInteger(message.lineNumber)) {
                    void this.openTracebackLocation({ filePath: message.filePath, lineNumber: message.lineNumber });
                }
                return;
            }
            if (message.type === 'promptAgent' || message.type === 'copyAgentPrompt') {
                const host = getHost();
                const text = typeof message.text === 'string' ? message.text.trim() : '';
                const sourceFile = path.relative(this.projectRoot, this.filePath) || path.basename(this.filePath);
                const selected = () => describeSelection({ ...(message.selection || {}), sourceFile });
                if (!text) return;
                if (message.type === 'copyAgentPrompt') void host.copyText(promptAbout(text, selected()));
                else if (typeof host.promptAgent === 'function') {
                    const detail = selected();
                    const label = typeof message.label === 'string' && message.label ? message.label : path.basename(this.filePath);
                    host.promptAgent({ text, full: promptAbout(text, detail), draft: `${text} @selection`, about: { label, detail } });
                }
                return;
            }
            if (message.type === 'askAgentToFix') {
                this._handleAskAgentToFix().catch((err) => {
                    this.log(`[agent] askAgentToFix error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'copySelectionForAI') {
                // Formatted here, where the source file is known: relative to the project, as
                // an assistant working in it would name it.
                const sourceFile = path.relative(this.projectRoot, this.filePath) || path.basename(this.filePath);
                getHost().copyText(describeSelection({ ...(message.selection || {}), sourceFile })).catch((err) => {
                    this.log(`[selection] copy for AI failed: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'findCSGAtPoint') {
                this._handleFindCSGAtPoint(message).catch((err) => {
                    this.log(`[csg-nav] findCSGAtPoint error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'hoverFeatureAtPoint') {
                // Reported once and then not again. This fires while the
                // pointer moves, so logging every failure would bury the log --
                // but logging none of them is how a hover that never worked
                // looked exactly like a hover that found nothing.
                this._handleHoverFeatureAtPoint(message).catch((err) => {
                    if (!this._hoverErrorReported) {
                        this._hoverErrorReported = true;
                        this.log(`[hover] ${err.message || err} (further hover errors are not logged)`, 'warn');
                    }
                });
                return;
            }
            if (message.type === 'requestDrawings') {
                this._handleDrawingsCommand('get_drawings', {}, { enter: false }).catch((err) => {
                    if (!this.isDisposed) this.log(`[drawing] requestDrawings error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'exportDrawingSvg') {
                void this._writeDrawingSvg(message);
                return;
            }
            if (message.type === 'exportDrawingPng') {
                void this._writeDrawingPng(message);
                return;
            }
            if (message.type === 'requestSaveDrawings') {
                this._handleDrawingsCommand('save_drawings', {}, { enter: false }).catch((err) => {
                    this.log(`[drawing] requestSaveDrawings error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'setDrawingLayout') {
                this._handleDrawingsCommand('set_drawing_layout', {
                    drawingId: message.drawingId,
                    layout: message.layout || null,
                }, { enter: false }).catch((err) => {
                    this.log(`[drawing] ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'addMeasurement' || message.type === 'updateMeasurement'
                || message.type === 'deleteMeasurement' || message.type === 'restoreMeasurement') {
                // Through the same path every other drawings command takes, so
                // the whole set comes back as one 'scenes' message and the
                // panels redraw from one answer. Posting a shape of its own is
                // how a measurement gets made and never appears.
                //
                // Rebuilt field by field rather than forwarded: anything added
                // to the message has to be added here too, which is how a field
                // arrives empty and something silently stops working.
                const command = {
                    addMeasurement: 'add_measurement',
                    updateMeasurement: 'update_measurement',
                    deleteMeasurement: 'delete_measurement',
                    restoreMeasurement: 'restore_measurement',
                }[message.type];
                this._handleDrawingsCommand(command, {
                    drawingId: message.drawingId,
                    viewportId: message.viewportId,
                    a: message.a,
                    b: message.b,
                    measureId: message.measureId || null,
                    kind: message.kind || null,
                    plane: message.plane || null,
                    // Where it sat. Undoing a delete has to put the dimension
                    // back where it was, not at the default -- losing a drag to
                    // an undo is the quiet edit this path avoids everywhere
                    // else.
                    placement: message.placement || null,
                    changes: message.changes || null,
                }, { enter: false }).catch((err) => {
                    this.log(`[measure] ${err.message || err}`);
                });
                return;
            }
            if (message.type === 'requestDrawingFromSelection') {
                this._handleRequestDrawingFromSelection(message).catch((err) => {
                    this.log(`[drawing] requestDrawingFromSelection error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'requestDebugDrawing') {
                this._handleRequestDebugDrawing().catch((err) => {
                    this.log(`[drawing] requestDebugDrawing error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'requestCSGTree') {
                this._handleRequestCSGTree(message).catch((err) => {
                    this.log(`[layers] requestCSGTree error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'requestDrawingLines') {
                void this._handleRequestDrawingLines(message);
                return;
            }
            if (message.type === 'requestFeatureHighlights') {
                this._handleRequestFeatureHighlights(message).catch((err) => {
                    this.log(`[highlight] requestFeatureHighlights error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'requestCSGByPath') {
                this._handleRequestCSGByPath(message).catch((err) => {
                    this.log(`[layers] requestCSGByPath error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'requestExportFiles') {
                exportFormats(this, message).catch((err) => {
                    this.log(`[export] requestExportFiles error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'requestExportMember') {
                exportMember(this, message).catch((err) => {
                    this.log(`[export] requestExportMember error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'requestInstallCadqueryOcp') {
                installCadqueryOcp(this).catch((err) => {
                    this.log(`[export] requestInstallCadqueryOcp error: ${err.message || err}`, 'error');
                });
                return;
            }
            if (message.type === 'assemblyFailureLog') {
                // The ✕ on the assembly timeline was clicked: print the
                // failure (message + diagnostics) to the output channel.
                const lines = Array.isArray(message.lines)
                    ? message.lines.filter((line) => typeof line === 'string')
                    : [];
                for (const line of lines) {
                    this.log(`[assembly] ${line}`);
                }
                if (lines.length > 0 && this.channel && typeof this.channel.show === 'function') {
                    this.channel.show(true);
                }
                return;
            }
            if (message.type !== 'viewerLog') {
                return;
            }
            const eventName = typeof message.event === 'string' ? message.event : 'unknown';
            const source = typeof message.source === 'string' ? message.source : 'webview';
            const level = normalizeViewerLogLevel(message.level);
            const details = message.details && typeof message.details === 'object'
                ? JSON.stringify(message.details)
                : '{}';
            this.log(`[webview:${source}] ${eventName} ${details}`, level);
        });
    }

    getLogSnapshot(options = {}) {
        const minLevel = normalizeViewerLogLevel(options.minLevel || 'debug');
        const containsText = typeof options.contains === 'string' ? options.contains.trim().toLowerCase() : '';
        const logPath = this.getSessionLogPath();
        const allEntries = [];

        if (fs.existsSync(logPath)) {
            const rawLines = fs.readFileSync(logPath, 'utf8')
                .split('\n')
                .map((line) => line.trim())
                .filter((line) => line.length > 0);
            for (const line of rawLines) {
                try {
                    const parsed = JSON.parse(line);
                    if (parsed && typeof parsed === 'object') {
                        allEntries.push(parsed);
                    }
                } catch (_error) {
                    // Ignore malformed trailing or partial log lines.
                }
            }
        }

        const entries = allEntries.filter((entry) => {
            if (VIEWER_LOG_LEVEL_ORDER[entry.level] < VIEWER_LOG_LEVEL_ORDER[minLevel]) {
                return false;
            }
            if (containsText && !String(entry.message).toLowerCase().includes(containsText)) {
                return false;
            }
            return true;
        });
        if (options.clear === true) {
            fs.mkdirSync(path.dirname(logPath), { recursive: true });
            fs.writeFileSync(logPath, '', 'utf8');
        }
        return {
            logPath,
            totalEntries: allEntries.length,
            returnedEntries: entries.length,
            entries,
        };
    }

    async refreshOnceIfDirty(options = {}) {
        const textDocument = await getHost().getDocumentState(this.filePath);
        if (!textDocument.isDirty) {
            this.lastDirtyRefreshVersion = null;
            return {
                refreshed: false,
                reason: 'not-dirty',
                filePath: this.filePath,
                version: textDocument.version,
            };
        }

        const targetVersion = textDocument.version;
        if (this.lastDirtyRefreshVersion === targetVersion) {
            return {
                refreshed: false,
                reason: 'already-refreshed-for-version',
                filePath: this.filePath,
                version: targetVersion,
            };
        }

        const saveIfDirty = options.saveIfDirty !== false;
        if (saveIfDirty) {
            await textDocument.save();
        }

        await this.refresh(options.reason || 'automation dirty refresh once');
        this.lastDirtyRefreshVersion = targetVersion;
        return {
            refreshed: true,
            reason: saveIfDirty ? 'dirty-save-and-refresh' : 'dirty-refresh',
            filePath: this.filePath,
            version: targetVersion,
        };
    }

    setWatcherEnabled(enabled) {
        this.autoRefreshOnFileChange = Boolean(enabled);
        if (this.fileWatcher) {
            this.fileWatcher.setEnabled(this.autoRefreshOnFileChange);
        }
    }

    isWatcherEnabled() {
        if (!this.fileWatcher) {
            return this.autoRefreshOnFileChange;
        }
        return this.fileWatcher.isEnabled;
    }

    /** Load a placement preview or apply a verified source edit. */
    async handleSTLPlacement(message) {
        try {
            await this.ensureRunnerSession();
            const updating = message.type === 'updateSTLPlacement';
            const result = await this.runnerSession.slotRequest(
                updating ? 'prepare_stl_placement' : 'get_stl_placement', this.slotName,
                { memberKey: message.memberKey, placement: message.placement });
            if (this.isDisposed) return;
            if (updating) {
                const { applyPlacementEdit } = require('./stl-placement-source');
                await applyPlacementEdit(getHost(), result);
            }
            this.panel.postMessage({ type: 'stlPlacementResult', requestId: message.requestId,
                memberKey: message.memberKey, updated: updating, result });
            if (updating) await this.refresh('STL placement saved');
        } catch (error) {
            if (message.type === 'requestSTLPlacement') getHost().showMessage('error', String(error.message || error));
            else {
                const configuration = `placement=${JSON.stringify(message.placement)}`;
                getHost().showMessage('error', `Could not update STL placement: ${error.message || error} Edit it manually or ask the agent.`,
                    'Copy configuration', 'Copy prompt for agent').then(action => {
                    if (action === 'Copy configuration') getHost().copyText(configuration);
                    if (action === 'Copy prompt for agent') getHost().copyText(
                        `Update the create_stl_timber call for ${message.memberKey} with ${configuration}. Translation is in metres; rotation is intrinsic XYZ degrees. If the call is shared, separate this member first. Preserve other source edits.`);
                });
            }
            this.panel?.postMessage({ type: 'stlPlacementResult', requestId: message.requestId,
                memberKey: message.memberKey, error: String(error.message || error) });
        }
    }

    /** Ask the runner to write this frame's parameters beside its source. */
    async saveParameters() {
        await this.ensureRunnerSession();
        const result = await this.runnerSession.slotRequest('save_parameters', this.slotName, {});
        const written = (result && result.path) ? path.basename(result.path) : 'parameters';
        this.log(`[parameters] Saved ${written}`);
        getHost().showMessage('info', t('message.parametersSaved', { file: written }));
        return result;
    }

    getCameraState() {
        return this._requestWebviewAction('getCameraState', 'get-camera-state');
    }

    /** What the view shows and what is selected in it. See agent/panel-directory.js. */
    async describePanel() {
        const view = await this._requestWebviewAction('describePanel', 'describe-panel');
        return { ...view, filePath: this.filePath, slotName: this.slotName };
    }

    /** The view's drawings and the one open, after opening `open` if given (viewer-drawings.js agentDrawings). */
    async drawings(open) {
        // Fetched first, so a view opened a moment ago has them too.
        await this._handleDrawingsCommand('get_drawings', {}, { enter: false });
        return this._requestWebviewAction('drawings', 'drawings', open ? { open } : {});
    }

    /**
     * Add, change or remove a measurement for an agent (runner.py agent_measure), and show the view the result.
     * It is unsaved, as one made by hand is until saved.
     */
    async measure(request) {
        if (!this.runnerSession || this.isDisposed) {
            throw new Error(`No frame is built for ${this.filePath}`);
        }
        const { scenes, ...result } = await this.runnerSession.slotRequest('agent_measure', this.slotName, request);
        if (!this.isDisposed) {
            this._postToWebview({ type: 'scenes', payload: { scenes: scenes || [], enter: false } });
        }
        return result;
    }

    setCameraState(cameraState, options = {}) {
        return this._requestWebviewAction('setCameraState', 'set-camera-state', {
            cameraState,
            options,
        });
    }

    _requestWebviewAction(type, requestPrefix, payload = {}, options = {}) {
        if (this.isDisposed || !this.panel) {
            return Promise.reject(new Error(`Viewer panel is not available for ${this.filePath}`));
        }

        const timeoutMs = Number.isFinite(options.timeoutMs) ? Number(options.timeoutMs) : 6000;
        const requestId = `${requestPrefix}-${Date.now()}-${Math.floor(Math.random() * 1000000)}`;

        return requestWebviewRoundTrip(this.panel, {
            requestType: `${type}Request`,
            resultType: `${type}Result`,
            requestId,
            payload,
            timeoutMs,
            label: type,
        });
    }

    /**
     * Re-create the webview panel for a pattern session whose runner is still alive.
     */
    async reopenPanel() {
        if (this.isDisposed) {
            throw new Error(`Cannot reopen disposed session for ${this.filePath}`);
        }
        if (this.panel) {
            return; // already has a panel
        }
        if (!this.runnerSession || !this.runnerSession.isAlive()) {
            throw new Error(`Runner is not alive for ${this.filePath}`);
        }

        const isLocalDev = this.runnerSession.isLocalDev;
        this.panel = createFrameViewer(this.filePath, this.patternName, isLocalDev, this.openInSplitView);
        this.panel.onDispose(() => {
            this.panel = null;
            this.log(`[panel] Panel closed, disposing session for slot '${this.slotName}'`, 'debug');
            void this.dispose();
        });
        this._setupWebviewMessageHandler();

        if (this._lastFrameData && this._lastGeometryData) {
            // Fast path: use cached data, no round-trip to runner
            this._renderFromCache();
            this.log(`[reopen] Re-rendered from cached data for slot '${this.slotName}'`);
        } else {
            initializeFrameViewer(this.panel, this.filePath, {
                loadingText: 'reopening',
                viewerOptions: this.refreshOptions,
                viewerSettings: this.viewerSettings,
            }, isLocalDev);
            await this.refresh('panel reopen');
        }
    }

    reveal() {
        if (this.panel) {
            this.panel.reveal();
        }
    }

    /** Bring the view forward with its options showing. */
    showOptions() {
        if (this.panel) {
            this.panel.reveal();
            this.panel.postMessage({ type: 'showSidebarTab', tab: 'options' });
        }
    }

    /**
     * Swap this session to point at a new pattern slot without recreating the panel.
     * Call this after the new slot has already been loaded in the runner.
     * The caller is responsible for updating `patternSessions` and unloading the old slot.
     */
    reassignPattern({ slotName, patternName, filePath }) {
        this.slotName = slotName;
        this.patternName = patternName;
        // The new slot was just raised fresh server-side (raise_specific_pattern,
        // called by the caller before this), so there is nothing to reload.
        // Its values are its own: carrying the previous pattern's over would
        // be wrong, and silently wrong wherever the two share a key.
        this.kiwariValues = null;
        this._slotIsFresh = true;
        if (filePath !== this.filePath) {
            this.filePath = filePath;
            if (this.fileWatcher) {
                this.fileWatcher.dispose();
                this.fileWatcher = new FileWatcher(
                    this.filePath,
                    this.runnerSession && this.runnerSession.projectRoot,
                    (source) => this.onFileChanged(source),
                    (message) => this.log(`[watcher] ${message}`, 'debug')
                );
                this.fileWatcher.start({ enabled: this.autoRefreshOnFileChange });
            }
        }
    }

    async ensureRunnerSession() {
        if (this.isDisposed) {
            throw new Error(`Session is disposed for ${this.filePath}`);
        }

        if (this.runnerSession && this.runnerSession.isAlive()) {
            return;
        }

        // Shared runners are managed by the owner — don't restart here
        if (!this.ownsRunner) {
            throw new Error(`Shared runner is dead for slot '${this.slotName}'; owner must restart it`);
        }

        if (this.runnerSession) {
            try {
                await this.runnerSession.dispose();
            } catch (error) {
                this.log(`[runner] dispose after failure: ${error.message || error}`, 'warn');
            }
        }

        this.log(`[runner] Restarting Python runner for ${path.basename(this.filePath)}`);
        this.runnerSession = new PythonRunnerSession(this.filePath, this.context, this.channel);
        this._setupRunnerMilestoneHandler();
        // The dead runner's finishing job sends no more events.
        if (this._finishingJobId !== null) {
            this._finishingJobId = null;
            this._postFinishingState();
        }
        await this.runnerSession.start();
        this._slotIsFresh = true;
    }

    async refresh(reason = 'manual render') {
        if (this.isDisposed) {
            return;
        }
        if (this.isRefreshing) {
            this.pendingRefreshReason = reason;
            this.log(`[refresh] Queuing pending refresh for ${this.filePath} (${reason})`, 'debug');
            return;
        }

        this.isRefreshing = true;
        this.pendingRefreshReason = null;
        this.refreshSequence += 1;
        const refreshToken = this.refreshSequence;
        this.lastRefreshReason = reason;
        this.lastRefreshAt = new Date().toISOString();
        this.log(`[refresh] Reloading ${path.basename(this.filePath)} (${reason})`, 'debug');
        this.postLoadingStatus('raising frame', { reason, refreshToken });
        let refreshError = null;
        const timing = this.profiler.createTimingTracker({ reason, refreshToken });
        this.profiler.markTiming(timing, 'refresh.start', { reason, refreshToken });
        this.profiler.resetMilestones();
        try {
            const refreshStartNs = process.hrtime.bigint();

            this.profiler.markTiming(timing, 'ensureRunner.start');
            await this.ensureRunnerSession();
            this.profiler.markTiming(timing, 'ensureRunner.end');

            let reloadResult = null;
            if (this._slotIsFresh) {
                this.log(`[refresh] Skipping reload_example for ${path.basename(this.filePath)} (slot freshly loaded during runner launch)`, 'debug');
                this._slotIsFresh = false;
                reloadResult = { profiling: { reload_s: 0 } };
            } else {
                this._slotIsFresh = false;
                this.profiler.markTiming(timing, 'runner.reload_example.start');
                reloadResult = await this.runnerSession.slotRequest('reload_example', this.slotName, {
                    filePath: this.filePath,
                    kiwari: this.kiwariValues,
                });
                this.profiler.markTiming(timing, 'runner.reload_example.end');
            }

            this.profiler.markTiming(timing, 'runner.get_frame.start');
            const frameData = await this.runnerSession.slotRequest('get_frame', this.slotName);
            this.profiler.markTiming(timing, 'runner.get_frame.end');

            this.profiler.markTiming(timing, 'runner.get_geometry.start');
            const geometryData = await this.runnerSession.slotRequest('get_geometry', this.slotName, this.refreshOptions);
            this.profiler.markTiming(timing, 'runner.get_geometry.end');

            this.profiler.markTiming(timing, 'runner.get_layers_tree.start');
            let layersData = null;
            try {
                layersData = applyFeatureFlagsToLayersPayload(
                    await this.runnerSession.slotRequest('get_layers_tree', this.slotName),
                    { assemblyPreviewSetting: assemblyPreviewSettingEnabled() }
                );
            } catch (err) {
                // Closed while the tree was being built: there is nothing to report to.
                if (this.isDisposed) return;
                // An error, so read_view_log filtered to errors finds it; the frame still draws.
                const details = extractRunnerErrorDetails(err);
                const where = details.traceback ? describeTracebackLocation(details.traceback, { prefer: this.filePath }) : null;
                this.logBlock('error', `[layers] Building the tree failed, so the tree is empty: `
                    + `${details.type ? `${details.type}: ` : ''}${details.message}`
                    + `${where ? `\n${where}` : ''}${details.traceback ? `\n${details.traceback}` : ''}`);
            }
            this.profiler.markTiming(timing, 'runner.get_layers_tree.end');

            const refresh_total_s = Number(process.hrtime.bigint() - refreshStartNs) / 1e9;

            const changedKeys = Array.isArray(geometryData && geometryData.changedKeys) ? geometryData.changedKeys : [];
            const removedKeys = Array.isArray(geometryData && geometryData.removedKeys) ? geometryData.removedKeys : [];
            const meshes = Array.isArray(geometryData && geometryData.meshes) ? geometryData.meshes : [];
            const remeshMetrics = Array.isArray(geometryData && geometryData.remeshMetrics) ? geometryData.remeshMetrics : [];
            const totalTimbers = geometryData && geometryData.counts && Number.isFinite(geometryData.counts.totalTimbers)
                ? geometryData.counts.totalTimbers
                : meshes.length;

            const refreshStatsPayload = {
                timestamp: new Date().toISOString(),
                sourceFile: this.filePath,
                reason,
                refresh: {
                    scriptReloadDuration_ms: reloadResult && reloadResult.profiling && typeof reloadResult.profiling.reload_s === 'number'
                        ? Math.round(reloadResult.profiling.reload_s * 1000)
                        : null,
                    meshBuildDuration_ms: geometryData && geometryData.profiling && typeof geometryData.profiling.geometry_s === 'number'
                        ? Math.round(geometryData.profiling.geometry_s * 1000)
                        : null,
                    totalRefreshDuration_ms: Math.round(refresh_total_s * 1000),
                    changedTimberCount: changedKeys.length,
                    removedTimberCount: removedKeys.length,
                    totalTimberCount: totalTimbers,
                    changedTimberKeys: changedKeys,
                    removedTimberKeys: removedKeys,
                    timings: this.profiler.buildTimingSummary(timing, reloadResult, geometryData),
                    perTimberMetrics: remeshMetrics.map((entry) => ({
                        timberKey: entry.timberKey,
                        remeshDuration_ms: typeof entry.remesh_s === 'number' ? Math.round(entry.remesh_s * 1000) : null,
                        csgDepth: typeof entry.csg_depth === 'number' ? entry.csg_depth : null,
                        triangleCount: typeof entry.triangle_count === 'number' ? entry.triangle_count : null,
                    })),
                },
            };

            this.profiler.markTiming(timing, 'stats.write.start');
            const statsPath = this.writeRefreshStats(refreshStatsPayload);
            this.profiler.markTiming(timing, 'stats.write.end', { statsPath });

            this.profiler.markTiming(timing, 'webview.renderFrameViewer.start');
            const profiling = {
                reload_s: reloadResult && reloadResult.profiling ? reloadResult.profiling.reload_s : null,
                geometry_s: geometryData && geometryData.profiling ? geometryData.profiling.geometry_s : null,
                refresh_total_s,
                changed_timbers: changedKeys.length,
                removed_timbers: removedKeys.length,
                total_timbers: totalTimbers,
                remesh_metrics: remeshMetrics,
                timing: this.profiler.buildTimingSummary(timing, reloadResult, geometryData),
                milestones: this.profiler.getMilestones(),
                stats_path: statsPath,
            };
            // The view may have closed while it built: nothing to draw into, and nothing wrong.
            if (this.isDisposed || !this.panel) return;
            renderFrameViewer(this.panel, this.filePath, frameData, geometryData, profiling, {
                phase: 'ready',
                refreshToken,
                loadingText: '',
                keepLoading: false,
            }, this.refreshOptions, this.viewerSettings);
            this.setSourceHasPendingChanges(false);
            this._failure = null;
            this._noteFrameVersion(frameData && frameData.kumikiVersion);
            // Cache payloads for panel re-open (pattern sessions)
            this._lastFrameData = frameData;
            this._lastGeometryData = geometryData;
            this._lastProfiling = profiling;
            this._lastLayersData = layersData;
            if (layersData && this.panel && !this.isDisposed) {
                this.panel.postMessage({
                    type: 'layersTree',
                    payload: layersData,
                }).catch((err) => {
                    this.log(`[layers] Failed to post layers tree: ${err.message || err}`, 'warn');
                });
                this._fetchAssemblyInBackground(layersData);
            }
            this._runFinishingInBackground();
            // The drawings again, measured on the frame just built.
            this._handleDrawingsCommand('get_drawings', {}, { enter: false }).catch((err) => {
                if (!this.isDisposed) this.log(`[drawing] get_drawings after refresh failed: ${err.message || err}`, 'error');
            });
            this.profiler.markTiming(timing, 'webview.renderFrameViewer.end');
            this.profiler.markTiming(timing, 'refresh.end', { refresh_total_ms: Math.round(refresh_total_s * 1000) });
            await pushCadqueryStatus(this);
            this.log(`[refresh] ${refreshSummary(path.basename(this.filePath), {
                reason, totalS: refresh_total_s, timbers: totalTimbers, reloadResult, geometryData })}`);
        } catch (error) {
            refreshError = error;
            this.profiler.markTiming(timing, 'refresh.error', {
                message: error && error.message ? error.message : String(error),
            });
        } finally {
            this.isRefreshing = false;
        }

        // Drain pending refresh before blocking on error reporting
        if (this.pendingRefreshReason) {
            const pendingReason = this.pendingRefreshReason;
            this.pendingRefreshReason = null;
            this.log(`[refresh] Draining pending refresh (${pendingReason})`);
            // Fire-and-forget so it doesn't block error reporting
            this.refresh(pendingReason).catch((err) => {
                this.log(`[refresh] Pending refresh failed: ${err.message || err}`, 'error');
            });
        }

        if (refreshError) {
            // Closed while it built (on a phone, opening another file closes this one): nothing to report.
            if (this.isDisposed) {
                this.log(`[refresh] ${path.basename(this.filePath)} was closed while it built`, 'debug');
                return;
            }
            await this.reportRunnerError(refreshError, `[refresh] ${path.basename(this.filePath)} (${reason})`);
            throw refreshError;
        }
    }

    async captureScreenshot(options = {}) {
        if (this.isDisposed || !this.panel) {
            throw new Error(`Viewer panel is not available for ${this.filePath}`);
        }

        // The webview's capture handler waits on requestAnimationFrame, which browsers
        // (and VS Code's webview host) suspend while the panel isn't visible — e.g. after
        // some other editor/document took focus. Reveal it first so rAF actually fires;
        // otherwise this hangs until the caller's own timeout (if any) gives up.
        // Note: reveal() only fixes in-app focus (another editor/tab stealing focus
        // within the same VS Code window). If the whole VS Code/extension-host window
        // loses OS-level focus (e.g. the developer alt-tabs to another app while an
        // automation test is running), rAF can still be suspended and this can hang
        // regardless — keep the window foregrounded while running automation tests
        // interactively.
        this.panel.reveal();

        const timeoutMs = typeof options.timeoutMs === 'number' ? options.timeoutMs : 8000;
        const result = await requestViewerScreenshot(this.panel, { timeoutMs });

        const dataUrl = result.dataUrl || '';
        const match = /^data:image\/png;base64,(.+)$/u.exec(dataUrl);
        if (!match) {
            throw new Error('Screenshot payload is not a PNG data URL');
        }

        const imageBuffer = Buffer.from(match[1], 'base64');
        if (options.outputPath) {
            fs.mkdirSync(path.dirname(options.outputPath), { recursive: true });
            fs.writeFileSync(options.outputPath, imageBuffer);
            this.log(`[screenshot] Wrote ${options.outputPath}`, 'debug');
        }

        return {
            outputPath: options.outputPath || null,
            byteLength: imageBuffer.length,
            width: result.width,
            height: result.height,
        };
    }

    async capturePanelSnapshot(options = {}) {
        if (this.isDisposed || !this.panel) {
            throw new Error(`Viewer panel is not available for ${this.filePath}`);
        }

        const timeoutMs = typeof options.timeoutMs === 'number' ? options.timeoutMs : 3000;
        const requestId = `panel-snapshot-${Date.now()}-${Math.floor(Math.random() * 1000000)}`;

        return requestWebviewRoundTrip(this.panel, {
            requestType: 'capturePanelSnapshotRequest',
            resultType: 'capturePanelSnapshotResult',
            requestId,
            timeoutMs,
            extractResult: (message) => message.snapshot || {},
            label: 'panel snapshot',
            failMessage: 'Panel snapshot failed',
            postFailMessage: 'Failed to post panel snapshot request to webview',
        });
    }

    getTestSnapshot() {
        const frameData = this._lastFrameData || null;
        const geometryData = this._lastGeometryData || null;
        const profilingData = this._lastProfiling || null;
        return {
            filePath: this.filePath,
            isDisposed: this.isDisposed,
            hasPanel: Boolean(this.panel),
            panelTitle: this.panel ? this.panel.title : null,
            sessionType: this.sessionType,
            slotName: this.slotName,
            refreshSequence: this.refreshSequence,
            lastRefreshReason: this.lastRefreshReason,
            lastRefreshAt: this.lastRefreshAt,
            lastDirtyRefreshVersion: this.lastDirtyRefreshVersion,
            watcherEnabled: this.isWatcherEnabled(),
            logPath: this.getSessionLogPath(),
            hasRunner: Boolean(this.runnerSession),
            runnerAlive: Boolean(this.runnerSession && this.runnerSession.isAlive()),
            frame: frameData ? {
                name: frameData.name || null,
                timberCount: Number.isFinite(frameData.timber_count) ? frameData.timber_count : 0,
                accessoryCount: Number.isFinite(frameData.accessories_count) ? frameData.accessories_count : 0,
            } : null,
            geometry: geometryData ? {
                meshCount: Array.isArray(geometryData.meshes) ? geometryData.meshes.length : 0,
                changedCount: Array.isArray(geometryData.changedKeys) ? geometryData.changedKeys.length : 0,
                removedCount: Array.isArray(geometryData.removedKeys) ? geometryData.removedKeys.length : 0,
            } : null,
            profiling: profilingData ? {
                reloadSeconds: typeof profilingData.reload_s === 'number' ? profilingData.reload_s : null,
                geometrySeconds: typeof profilingData.geometry_s === 'number' ? profilingData.geometry_s : null,
                refreshTotalSeconds: typeof profilingData.refresh_total_s === 'number' ? profilingData.refresh_total_s : null,
            } : null,
        };
    }

    async _handleFindCSGAtPoint(message) {
        if (!this.runnerSession) {
            return;
        }
        const payload = pickQuery(message);
        const result = await this.runnerSession.slotRequest('find_csg_at_point', this.slotName, payload);
        this._postToWebview({ type: 'csgSelectionResult', ...result });
    }

    async _handleHoverFeatureAtPoint(message) {
        if (!this.runnerSession) {
            return;
        }
        const result = await this.runnerSession.slotRequest('hover_feature_at_point', this.slotName, pickQuery(message));
        // The request number goes out and comes back untouched, so the viewer
        // can tell an answer about where the pointer is now from one about
        // where it was two moves ago.
        this._postToWebview({ type: 'hoverFeatureResult', request: message.request, ...result });
    }

    async _handleRequestCSGTree(message) {
        if (!this.runnerSession) {
            return;
        }
        // The whole timber's rendered CSG, not one cutting's negative -- that is
        // the tree picking runs against, so it is the one worth debugging.
        const payload = { memberKey: message.memberKey };
        const result = await this.runnerSession.slotRequest('get_csg_tree', this.slotName, payload);
        this._postToWebview({ type: 'csgTree', payload: result });
    }

    /** The lines a drawing draws over some members. Always answered: the viewer asks for the rest after. */
    async _handleRequestDrawingLines(message) {
        let members = {};
        try {
            if (this.runnerSession) {
                const result = await this.runnerSession.slotRequest(
                    'get_drawing_lines', this.slotName, { memberKeys: message.memberKeys });
                members = (result && result.members) || {};
            }
        } catch (err) {
            this.log(`[drawing] requestDrawingLines error: ${err.message || err}`, 'error');
        }
        this._postToWebview({ type: 'drawingLines', request: message.request, members });
    }

    /** What to light for features nobody is pointing at -- a selected measurement's ends. */
    async _handleRequestFeatureHighlights(message) {
        if (!this.runnerSession) {
            return;
        }
        const references = Array.isArray(message.references) ? message.references : [];
        const result = await this.runnerSession.slotRequest(
            'feature_highlights', this.slotName, { references });
        this._postToWebview({
            type: 'featureHighlights',
            keys: Array.isArray(message.keys) ? message.keys : [],
            highlights: (result && result.highlights) || [],
        });
    }

    async _handleRequestCSGByPath(message) {
        if (!this.runnerSession) {
            return;
        }
        const payload = {
            memberKey: message.memberKey,
            path: Array.isArray(message.path) ? message.path : [],
            featureLabel: message.featureLabel || null,
        };
        try {
            const result = await this.runnerSession.slotRequest('find_csg_by_path', this.slotName, payload);
            this._postToWebview({ type: 'csgSelectionResult', ...result });
        } catch (err) {
            this.log(`[layers] find_csg_by_path failed: ${err.message || err}`, 'error');
        }
    }

    // The layers payload only announces a pending disassembly solve; the
    // actual solve runs afterwards via get_assembly so the frame renders
    // first (the webview shows a "figuring out how to disassemble…" state
    // until the result lands). A generation counter drops results made stale
    // by a newer refresh.
    /**
     * Ask the runner about drawings and hand the answer to the viewer.
     *
     * Every drawing command answers with the whole set, because python is where
     * a drawing comes from -- the viewer holds no list of its own to keep in
     * step, it just renders what it was last told.
     */
    async _handleDrawingsCommand(command, payload = {}, options = {}) {
        if (!this.runnerSession || this.isDisposed) {
            return;
        }
        const result = await this.runnerSession.slotRequest(command, this.slotName, payload);
        if (this.isDisposed) {
            return;
        }
        if (result && result.path) {
            this.log(result.removed ? `[drawing] No drawings to save: ${result.path} is gone` : `[drawing] Saved drawings to ${result.path}`);
        }
        this._postToWebview({
            type: 'scenes',
            payload: {
                scenes: (result && result.scenes) || [],
                enter: options.enter === true,
                enterId: result && result.enterId,
            },
        });
    }

    /**
     * Build a drawing of the selected members and go to it.
     *
     * The layout is python's to decide -- it knows the timber's own axes, which
     * is what the four-long-sides sheet is arranged around -- so the viewer
     * sends the selection and renders whatever comes back.
     */
    /** Write a drawing the view rendered as a PNG into the frame's exports, and say where. */
    async _writeDrawingPng(message) {
        const fileName = message && typeof message.fileName === 'string' ? path.basename(message.fileName) : '';
        const match = message && typeof message.dataUrl === 'string' && /^data:image\/png;base64,(.+)$/u.exec(message.dataUrl);
        if (!fileName.endsWith('.png') || !match) {
            const error = (message && typeof message.error === 'string' && message.error) || 'the view sent no PNG';
            this.log(`[drawing] PNG export failed: ${error}`, 'error');
            void getHost().showMessage('error', t('message.drawingExportFailed', { error }));
            return;
        }
        const outputPath = path.join(exportDirectory(this), 'drawings', fileName);
        fs.mkdirSync(path.dirname(outputPath), { recursive: true });
        fs.writeFileSync(outputPath, Buffer.from(match[1], 'base64'));
        this.log(`[drawing] Wrote ${outputPath}`);
        void getHost().showMessage('info', t('message.drawingExported', { path: await deliver(this, [outputPath]) || outputPath }));
    }

    async _writeDrawingSvg(message) {
        try {
            const fileName = path.basename(message.fileName || '');
            if (message.error || !fileName.endsWith('.svg') || !message.sheet) {
                throw new Error(message.error || 'Missing SVG sheet');
            }
            const outputPath = path.join(exportDirectory(this), 'drawings', fileName);
            const result = await this.runnerSession.slotRequest('render_drawing_svg', this.slotName, { sheet: message.sheet });
            fs.mkdirSync(path.dirname(outputPath), { recursive: true });
            fs.writeFileSync(outputPath, result.svg, 'utf8');
            this.log(`[drawing] Wrote ${outputPath}`);
            void getHost().showMessage('info', t('message.drawingExported', { path: await deliver(this, [outputPath]) || outputPath }));
        } catch (error) {
            this.log(`[drawing] SVG export failed: ${error.message}`, 'error');
            void getHost().showMessage('error', t('message.drawingExportFailed', { error: error.message }));
        }
    }

    async _handleRequestDrawingFromSelection(message) {
        const memberKeys = Array.isArray(message.memberKeys) ? message.memberKeys : [];
        await this._handleDrawingsCommand(
            'create_drawing_from_selection', { member_keys: memberKeys }, { enter: true },
        );
    }

    /**
     * Fetch the scaffolding drawing (see build_default_drawing_for_debugging in
     * runner.py) and hand it to the viewer.
     *
     * Asked for on demand rather than fetched with the frame: it exists to
     * exercise the multi-viewport path, and the normal load should not pay a
     * round trip for it.
     */
    async _handleRequestDebugDrawing() {
        if (!this.runnerSession || this.isDisposed) {
            return;
        }
        const result = await this.runnerSession.slotRequest('get_default_drawing_for_debugging', this.slotName);
        if (this.isDisposed) {
            return;
        }
        this._postToWebview({
            type: 'scenes',
            payload: { scenes: (result && result.scenes) || [] },
        });
    }

    /** Run the frame's tool `name`, with `kiwari` for its parameters, and send the viewer what it gave or why it failed. */
    async runTool(name, kiwari = null) {
        let reply;
        try {
            if (!this.runnerSession) {
                throw new Error('the runner is not running');
            }
            this.log(`[tools] Running "${name}"`);
            const result = await this.runnerSession.slotRequest('run_tool', this.slotName, kiwari ? { name, kiwari } : { name });
            reply = { type: 'toolResult', name, output: (result && result.output) || '' };
            if (result && Array.isArray(result.extraAccessories)) {
                await this._postExtraAccessories(result.extraAccessories);
            }
        } catch (error) {
            const message = error.message || String(error);
            this.log(`[tools] "${name}" failed: ${message}`, 'error');
            reply = { type: 'toolResult', name, error: message };
        }
        if (this.panel && !this.isDisposed) {
            await this.panel.postMessage(reply).catch(() => {});
        }
    }

    /** Remove the extra accessories with member keys `keys`, and send the viewer those left. */
    async removeExtraAccessories(keys) {
        if (!this.runnerSession || keys.length === 0) {
            return;
        }
        try {
            const result = await this.runnerSession.slotRequest('remove_extra_accessories', this.slotName, { keys });
            await this._postExtraAccessories((result && result.extraAccessories) || []);
        } catch (error) {
            this.log(`[tools] Removing extra accessories failed: ${error.message || error}`, 'error');
        }
    }

    /** Send the viewer the meshes of every extra accessory now shown. */
    async _postExtraAccessories(meshes) {
        if (this.panel && !this.isDisposed) {
            await this.panel.postMessage({ type: 'extraAccessories', meshes }).catch(() => {});
        }
    }

    /** Ask the runner to run the frame's finishing routines, now that the frame is shown. */
    _runFinishingInBackground() {
        if (!this.runnerSession) {
            return;
        }
        this.runnerSession.slotRequest('run_finishing', this.slotName)
            .then((result) => {
                if (result && result.jobId) {
                    this.log(`[finishing] Running the frame's finishing work in the background (${result.jobId})`);
                }
            })
            .catch((err) => {
                if (!this.isDisposed) this.log(`[finishing] run_finishing failed: ${err.message || err}`, 'error');
            });
    }

    /** Fetch the drawings again shortly, once a burst of added drawings settles. */
    _refreshDrawingsSoon() {
        clearTimeout(this._drawingsRefreshTimer);
        this._drawingsRefreshTimer = setTimeout(() => {
            if (this.isDisposed) {
                return;
            }
            this._handleDrawingsCommand('get_drawings', {}, { enter: false }).catch((err) => {
                if (!this.isDisposed) this.log(`[drawing] get_drawings after a finishing drawing failed: ${err.message || err}`, 'error');
            });
        }, 200);
    }

    /** Tell the viewer whether the frame's finishing job is running. */
    _postFinishingState() {
        this._postToWebview({ type: 'finishingState', running: this._finishingJobId !== null });
    }

    /** A job event about the frame's finishing work: log it, refresh the drawings when one is added,
     * and tell the viewer when the job starts or ends. */
    _handleFinishingJobEvent(message) {
        if (message.type === 'job_started') {
            this._finishingJobId = message.jobId;
            this._postFinishingState();
        } else if (message.jobId === this._finishingJobId
            && ['job_result', 'job_failed', 'job_cancelled'].includes(message.type)) {
            this._finishingJobId = null;
            this._postFinishingState();
        }
        if (message.type === 'job_progress' && typeof message.drawing === 'string') {
            this.log(`[finishing] Added drawing "${message.drawing}"`);
            this._refreshDrawingsSoon();
        } else if (message.type === 'job_result') {
            const seconds = message.timing && message.timing.elapsedS;
            const count = message.result && Array.isArray(message.result.drawings) ? message.result.drawings.length : 0;
            this.log(`[finishing] Finished: ${count} drawing(s) in ${seconds}s`);
            this._refreshDrawingsSoon();
        } else if (message.type === 'job_failed') {
            const error = message.error || {};
            this.log(`[error] [finishing] ${error.type || 'Error'}: ${error.message}\n${error.traceback || ''}`);
            this._refreshDrawingsSoon();
        }
    }

    _fetchAssemblyInBackground(layersPayload) {
        if (!layersPayload || !layersPayload.assembly || layersPayload.assembly.pending !== true) {
            return;
        }
        if (!this.runnerSession) {
            return;
        }
        this._assemblyFetchGeneration = (this._assemblyFetchGeneration || 0) + 1;
        const generation = this._assemblyFetchGeneration;
        this.log(`[assembly] Requesting background assembly solve for ${path.basename(this.filePath)}...`, 'debug');
        const startMs = Date.now();
        this.runnerSession.slotRequest('get_assembly', this.slotName)
            .then(() => {
                // This only resolves the *request* -- runner.py always
                // acks get_assembly immediately with {pending: true} and
                // solves in a background thread. The real result arrives
                // later as a job_result event, handled by onJobEvent
                // (see _setupRunnerMilestoneHandler).
                // Posting this ack's payload as if it were the solved data
                // would wipe out the "still solving" UI state almost
                // instantly, well before the actual solve finishes.
                const elapsedMs = Date.now() - startMs;
                this.log(`[assembly] Background assembly solve request acknowledged in ${elapsedMs}ms (solving in background)`, 'debug');
            })
            .catch((err) => {
                const elapsedMs = Date.now() - startMs;
                this.log(`[assembly] get_assembly failed after ${elapsedMs}ms: ${err.message || err}`, 'error');
                if (generation !== this._assemblyFetchGeneration || this.isDisposed) {
                    return;
                }
                this._postToWebview({ type: 'assemblyData', payload: null });
            });
    }

    async _handleSaveViewerSettingsRequest(message) {
        const payload = (message && message.settings && typeof message.settings === 'object')
            ? message.settings
            : null;

        if (!payload) {
            throw new Error('requestSaveViewerSettings requires a settings payload');
        }

        const viewerOptions = (payload.viewerOptions && typeof payload.viewerOptions === 'object')
            ? payload.viewerOptions
            : {};
        const ui = (payload.ui && typeof payload.ui === 'object') ? payload.ui : {};
        const settings = {
            version: Number.isFinite(payload.version) ? Number(payload.version) : 1,
            savedAt: new Date().toISOString(),
            viewerOptions,
            ui,
        };

        const settingsPath = await this.saveViewerSettingsToDisk(settings);
        this.viewerSettings = settings;
        this.refreshOptions = { ...this.refreshOptions, ...viewerOptions };
        this.log(`[settings] Saved viewer settings to ${settingsPath}`);

        if (this.panel && !this.isDisposed) {
            this.panel.postMessage({
                type: 'viewerSettingsSaved',
                ok: true,
                path: settingsPath,
                savedAt: settings.savedAt,
            }).catch((error) => {
                this.log(`[settings] Failed to post viewerSettingsSaved: ${error.message || error}`, 'warn');
            });
        }
    }

    async onFileChanged(source) {
        if (this.isDisposed) {
            return;
        }
        // Deleted (or moved) while its view is open: keep what was built rather than fail to build.
        if (!fs.existsSync(this.filePath)) {
            this.log(`[watcher] ${path.basename(this.filePath)} is gone; the view keeps its last build.`);
            return;
        }

        if (!this.autoRefreshOnFileChange) {
            this.log(`[watcher] Detected ${source} change; awaiting manual refresh.`);
            this.setSourceHasPendingChanges(true);
            return;
        }

        try {
            await this.refresh(`${source} change`);
        } catch (error) {
            this.log(`[watcher] Auto-reload failed for ${path.basename(this.filePath)}: ${error.message || error}`, 'error');
        }
    }

    setSourceHasPendingChanges(nextValue, options = {}) {
        const normalized = Boolean(nextValue);
        const force = options && options.force === true;
        if (!force && this.sourceHasPendingChanges === normalized) {
            return;
        }
        this.sourceHasPendingChanges = normalized;
        this._postSourceChangeState();
    }

    _postSourceChangeState() {
        if (!this.panel) {
            return;
        }
        this.panel.postMessage({
            type: 'sourceChangeState',
            payload: {
                sourceHasPendingChanges: this.sourceHasPendingChanges,
            },
        }).catch((error) => {
            this.log(`[webview] Failed to post source change state: ${error.message || error}`, 'warn');
        });
    }

    /** Keep the version of kumiki this frame is known to load with. */
    _noteFrameVersion(version) {
        try {
            setFrameVersion(this.projectRoot, this.filePath, version);
        } catch (error) {
            this.log(`[frame] Could not record the kumiki version: ${error.message || error}`, 'warn');
        }
    }

    /** Keep why the frame failed, and return what its error screen says about it, or null. */
    _noteFailure(details, error) {
        const mismatch = (error && error.kumikiMismatch) || null;
        const location = parseTracebackLocation(details.traceback, { prefer: this.filePath });
        const shared = this.sharedFrame(this.filePath);
        const builtWith = shared ? shared.kumikiVersion || null : frameVersion(this.projectRoot, this.filePath);
        const kind = failureKind({
            mismatch,
            agentEdited: [this.filePath, location && location.filePath].filter(Boolean).some(isAgentsEdit),
            builtWithFit: builtWith ? kumikiFit(builtWith) : 'fits',
        });
        this._failure = kind ? { kind, details, mismatch, builtWith: mismatch ? mismatch.installed : builtWith } : null;
        return kind ? { kind, canAsk: kind !== 'agent' && (shared !== null || !isReadOnly(this.filePath)) } : null;
    }

    /** Ask an agent to fix the frame that failed. A kumiki too old for Kigumi is updated first, which may be all it needs. */
    async _handleAskAgentToFix() {
        const host = getHost();
        let failure = this._failure;
        if (!failure || failure.kind === 'agent' || typeof host.promptAgent !== 'function') {
            return;
        }
        if (failure.mismatch) {
            // What the frame was written with: once kumiki is updated nothing else says so.
            this._noteFrameVersion(failure.mismatch.installed);
            if (!await this.updateKumiki()) return;
            await this.refresh('kumiki updated').catch(() => {});
            if (!this._failure || this._failure.mismatch) return;
            failure = { ...this._failure, kind: 'outdated' };
        }
        const { text, full } = failurePrompt({
            kind: failure.kind,
            file: path.relative(this.projectRoot, this.filePath) || path.basename(this.filePath),
            details: failure.details,
            builtWith: failure.builtWith,
            installed: (this.runnerSession && this.runnerSession.kumikiVersion) || null,
            shared: this.sharedFrame(this.filePath),
            projectOpen: host.workspaceRoots().length > 0,
        });
        host.promptAgent({ text, full, draft: full });
    }

    pushViewerErrorState(details, failure = null) {
        if (!this.panel) {
            return;
        }

        const refreshToken = this.refreshSequence;
        const loadingText = deriveViewerErrorMessage(details);
        this.panel.postMessage({
            type: 'viewerState',
            uiState: {
                phase: 'error',
                loadingText,
                keepLoading: true,
                refreshToken,
                error: details && typeof details.message === 'string' ? details.message : null,
                // For the overlay's "go to error".
                errorLocation: parseTracebackLocation(details && details.traceback, { prefer: this.filePath }),
                failure,
            },
        }).catch((postError) => {
            this.log(`[webview] Failed to post error state: ${postError.message || postError}`, 'warn');
        });
    }

    pushViewerErrorStateWithLink(displayMessage, fullError, traceback = null, failure = null) {
        if (!this.panel) {
            return;
        }

        const refreshToken = this.refreshSequence;
        this.panel.postMessage({
            type: 'viewerState',
            uiState: {
                phase: 'error',
                loadingText: displayMessage,
                keepLoading: true,
                refreshToken,
                error: fullError,
                errorLocation: parseTracebackLocation(traceback, { prefer: this.filePath }),
                failure,
            },
        }).catch((postError) => {
            this.log(`[webview] Failed to post error state with link: ${postError.message || postError}`, 'warn');
        });
    }

    async openTracebackLocation(location) {
        if (!location) {
            return;
        }
        try {
            await getHost().openFileAt(location.filePath, location.lineNumber);
        } catch (openError) {
            this.log(`[error] Failed to open traceback location: ${openError.message || openError}`, 'warn');
        }
    }

    async reportRunnerError(error, contextLabel) {
        const details = extractRunnerErrorDetails(error);
        const errorTypePart = details.type ? `${details.type}: ` : '';
        this.log(`[error] ${contextLabel} -> ${errorTypePart}${details.message}`);
        this.pushViewerErrorState(details, this._noteFailure(details, error));

        if (details.traceback) {
            // One entry, whose frames the Log tab opens at their lines, and in the session log an
            // agent's build report reads.
            // The user's line first: an agent reads this, and the traceback starts in the runner.
            const where = describeTracebackLocation(details.traceback, { prefer: this.filePath });
            this.logBlock('error', `${errorTypePart}${details.message}\n${where ? `${where}\n` : ''}${details.traceback}`);
        }
        // No pop-up: the view shows the error itself, and a dialog would stop an agent at work.

        if (error && typeof error === 'object') {
            error.kigumiErrorNotified = true;
        }
    }

    async dispose() {
        if (this.isDisposed) {
            return;
        }
        this.isDisposed = true;

        this.log(`Disposing session for ${this.filePath} (slot=${this.slotName})`);

        if (this.fileWatcher) {
            this.fileWatcher.dispose();
            this.fileWatcher = null;
        }

        if (this.runnerSession) {
            if (this.ownsRunner && !this.handOnRunner(this.runnerSession)) {
                await this.runnerSession.dispose();
            } else if (this.ownsRunner) {
                this.log(`[slot] Leaving the runner running: a pattern view still uses it`);
            } else {
                // Unload our slot from the shared runner, but don't kill the process
                try {
                    if (this.runnerSession.isAlive() && this.slotName !== 'main') {
                        await this.runnerSession.request('unload_slot', { slot: this.slotName });
                    }
                } catch (error) {
                    this.log(`[slot] Failed to unload slot '${this.slotName}': ${error.message || error}`, 'warn');
                }
            }
            this.runnerSession = null;
        }

        if (this.panel) {
            const panel = this.panel;
            this.panel = null;
            panel.dispose();
        }

        if (this.onDispose) {
            this.onDispose(this.filePath, this.slotName);
        }
    }

    /**
     * Add `entry` to the session log (getLogSnapshot, an agent's build report), keeping it under
     * SESSION_LOG_MAX_BYTES: past that, the older half goes.
     */
    appendSessionLog(entry) {
        try {
            const logPath = this.getSessionLogPath();
            fs.mkdirSync(path.dirname(logPath), { recursive: true });
            const line = `${JSON.stringify(entry)}\n`;
            this.sessionLogBytes = (this.sessionLogBytes || 0) + line.length;
            if (this.sessionLogBytes > SESSION_LOG_MAX_BYTES) {
                const kept = fs.readFileSync(logPath, 'utf8').split('\n');
                const tail = kept.slice(Math.floor(kept.length / 2)).join('\n');
                fs.writeFileSync(logPath, tail, 'utf8');
                this.sessionLogBytes = tail.length;
            }
            fs.appendFileSync(logPath, line, 'utf8');
        } catch (_error) {
            // Logging must not break the viewer session.
        }
    }

    /** One line of this view's log, at `level`; without one, a `[warn]`-style tag in it decides. */
    log(message, level) {
        const formatted = `[${path.basename(this.filePath)}] ${message}`;
        if (!level) {
            const match = /\[(debug|info|warn|error)\]/i.exec(String(message));
            // Timings are for looking into speed, not for reading: debug unless they say otherwise.
            level = match ? match[1] : /\[timing\]/.test(message) ? 'debug' : 'info';
        }
        level = normalizeViewerLogLevel(level);
        const entry = {
            timestamp: new Date().toISOString(),
            level,
            message: formatted,
            filePath: this.filePath,
            slotName: this.slotName,
            sessionType: this.sessionType,
        };
        this.appendSessionLog(entry);
        this.channel.appendLine(formatted, level);
    }

    /** Several lines (a traceback) as one entry of the log channel and the session log, at `level`. */
    logBlock(level, text) {
        const entry = {
            timestamp: new Date().toISOString(),
            level: normalizeViewerLogLevel(level),
            message: `[${path.basename(this.filePath)}] ${text}`,
            filePath: this.filePath,
            slotName: this.slotName,
            sessionType: this.sessionType,
        };
        this.appendSessionLog(entry);
        this.channel.appendLine(entry.message, entry.level);
    }

    _setupRunnerMilestoneHandler() {
        if (!this.runnerSession) {
            return;
        }
        // What the frame prints goes in this view's log, where the agent's read_view_log finds it.
        let partial = '';
        this.runnerSession.onOutput = (text) => {
            const lines = (partial + text).split('\n');
            partial = lines.pop();
            for (const line of lines) {
                if (line.trim()) this.log(`[python] ${line}`, pythonLineLevel(line));
            }
        };
        this.runnerSession.onMilestone = (milestone) => {
            const name = typeof milestone.name === 'string' ? milestone.name : 'milestone';
            this.profiler.addMilestone(name);
            this.postLoadingStatus(name);
        };
        // The runner's background jobs (runner.py Jobs): an assembly's result, or the frame's finishing work.
        this.runnerSession.onJobEvent = (message) => {
            if (!message || message.slot !== this.slotName || this.isDisposed) {
                return;
            }
            if (message.kind === 'finishing') {
                this._handleFinishingJobEvent(message);
                return;
            }
            if (message.kind !== 'assembly') {
                return;
            }
            const seconds = message.timing && message.timing.elapsedS;
            if (message.type === 'job_result') {
                this.log(`[assembly] Solved the assembly in ${seconds}s`);
                this._postToWebview({ type: 'assemblyData', payload: message.result ? message.result.assembly : null });
            } else if (message.type === 'job_failed') {
                this.log(`[assembly] Background assembly solve failed: ${message.error && message.error.message}`, 'error');
                this._postToWebview({ type: 'assemblyData', payload: null });
            }
        };
    }
}

module.exports = { FrameViewSession, pickQuery, pythonLineLevel, refreshSummary };
