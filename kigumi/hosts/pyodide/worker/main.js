/**
 * Kigumi in a browser, with nothing on a server: this Web Worker runs Kigumi's core (bundled by
 * ../build.mjs) and Python in Pyodide, and the page (../page/) shows the app's shell, explorer,
 * viewers and editor on top of it.
 *
 * Where the core expects Node, the stand-ins in ./shims/ work through Pyodide: files are Pyodide's
 * (in memory), and Python "processes" run in it (../python/kigumi_pyodide.py). The page holds the
 * projects and the agent's saved conversations (IndexedDB) and the settings (localStorage); the open
 * project is written into Pyodide's files, and every change made there goes back to the page.
 */

const path = require('path');
const fs = require('fs');
const runtime = require('./shims/runtime');
const { PageStore, injectBridge } = require('../../../app-shell/page-store');
const { ShellConnection } = require('../../../app-shell/shell-connection');
const { aboutInfo } = require('../../../app-shell/about');
const { createProjectLifecycle } = require('../../../app-shell/project-lifecycle');
const { createLogPanel } = require('../../../app-shell/log-panel');
const { createEditorTabs } = require('../../../app-shell/editor-tabs');
const { webviewDir } = require('../../../webview-html');
const { setHost } = require('../../../host');
const { createKigumiApp } = require('../../../kigumi-app');
const { ensureKigumiYaml } = require('../../../project-root');
const { getInlineExampleFrameContent } = require('../../../project-initializer');
const { SettingsStore, defaultsFromPackageJson } = require('../../../app-shell/settings-store');
const { createWebUpdateCheck } = require('./web-update');
const { LogChannel } = require('../../../app-shell/log-channel');
const { createBrowserHost } = require('../browser-host');
const { LANGUAGE_SETTING, LANGUAGE_CHOICES, chooseLanguage } = require('../../../i18n');
const { KEYBINDINGS_SETTING } = require('../../../keybindings');
const { createKeyboardShortcutsPanel, shellKeys, runKeyCommand } = require('../../../app-shell/keyboard-shortcuts');

// The keys as written for the browser's system: ⌘ on a Mac, Ctrl elsewhere.
const PLATFORM = /Mac/i.test((self.navigator && (self.navigator.platform || self.navigator.userAgent)) || '') ? 'darwin' : 'linux';
const { writeProjectFiles, readProjectFiles, watchProjectFiles } = require('../project-files');
const { exportDownload } = require('../export-download');
const { createAgentPanel } = require('../../../agent/agent-panel');
const { createAccount } = require('../../../agent/account');
const { backendConfig } = require('../../../agent/backend-config');
const { createMcpRelay } = require('../../../agent/mcp-relay');
const browserBackend = backendConfig(typeof KIGUMI_WEB_BACKEND_CONFIG === 'undefined' ? {} : KIGUMI_WEB_BACKEND_CONFIG);
const { createModelList } = require('../../../agent/models');
const { createProjectContext } = require('../../../agent/project-context');
const { mcpTools } = require('../../../agent/agent');

const { bootPyodide, unpackKumiki, HOME, DATA, PROJECTS } = require('./boot-python');
const { PythonPool } = require('./python-pool');

const CONVERSATIONS = `${DATA}/conversations`;
// Python workers at most: one, and spares for when it's busy (each is its own Pyodide, ~200 MB).
const MAX_PYTHON_WORKERS = 2;
const PROJECT_ID = /^[a-zA-Z0-9-]{1,64}$/;
const MAX_DOWNLOAD_BYTES = 64 * 1024 * 1024;
const BASE = new URL('.', self.location.href).href.replace(/\/$/, '');
// The site's own folder, above this release's (build.mjs): the sign-in page and version.json.
const SITE = new URL('..', `${BASE}/`).href;

const post = (message) => self.postMessage(message);
// `step` is the start-up step (page/loading.js STEPS); `detail` a package as it loads.
const status = (text, step, detail) => post({ type: 'web:loading', text, step, detail });

/**
 * Load this worker's Pyodide, for its files, and the pool of Python workers that run kumiki;
 * resolve once the first of those is ready.
 */
async function bootPython() {
    status('Loading Python…', 0);
    // The first Python worker loads alongside this one's Pyodide.
    const pool = new PythonPool({
        createWorker: () => new Worker(`${BASE}/python-worker.js`, { type: 'module' }),
        fs,
        max: MAX_PYTHON_WORKERS,
        // Not the logs and conversations: Python doesn't read them.
        synced: (target) => target.startsWith('/tmp/') || (target.startsWith(`${HOME}/`)
            && !target.startsWith(`${DATA}/logs`) && !target.startsWith(CONVERSATIONS)),
        onStatus: status,
        log: (line) => console.log(line),
    });
    runtime.py = (await bootPyodide(BASE)).py;
    // kumiki's own files, where Python says they are: the agent reads them, and copies its examples.
    await unpackKumiki(runtime.py, BASE);
    runtime.pool = pool;
    await pool.ready();
}

/** Create the project's marker for the managed Python runtime. */
function prepareProjectDir(dir) {
    ensureKigumiYaml(dir);
}

function folderName(name) {
    return name.replace(/[^\w .-]+/g, '_').replace(/^[ ._]+|[ ._]+$/g, '') || 'project';
}

async function start() {
    const queued = [];
    let receive = (message) => queued.push(message);
    let onAuthLink = (url) => queued.push({ authLink: url });
    let onPublishLink = (id) => queued.push({ publishLink: id });
    let runTestTool = null;
    self.onmessage = (event) => {
        // For the browser test (test/browser-smoke.cjs): a file changed as an editor save would.
        if (event.data && event.data.type === 'test:appendToFile') {
            fs.appendFileSync(event.data.file, event.data.text);
            return;
        }
        // For the browser test: run one of the agent's tools, as a model's call would.
        if (event.data && event.data.type === 'test:agentTool' && runTestTool) {
            runTestTool(event.data);
            return;
        }
        // Sign-in came back (page/auth.html): finish it.
        if (event.data && event.data.type === 'web:authLink') {
            onAuthLink(String(event.data.url));
            return;
        }
        // A shared frame's link the page was opened with.
        if (event.data && event.data.type === 'web:openPublish') {
            onPublishLink(String(event.data.id));
            return;
        }
        receive(event.data);
    };

    await bootPython();
    status('Starting Kigumi…', 3, '');

    const packageJson = JSON.parse(fs.readFileSync('/kigumi/package.json', 'utf8'));
    const settings = new SettingsStore(`${DATA}/settings.json`, {
        ...defaultsFromPackageJson(packageJson), 'viewer.autoRefreshOnFileChange': true,
        // On here, unlike the standalone app: the browser has no other agent to reach Kigumi with.
        'agent.enabled': true,
        // Kigumi's language: default (the browser's), en or ja.
        [LANGUAGE_SETTING]: 'default',
        // Keyboard shortcuts that differ from the defaults (keybindings.js).
        [KEYBINDINGS_SETTING]: {},
    });
    // This browser's settings, which the page sent while Python loaded: in force before anything
    // starts, so Kigumi starts in its language.
    for (const message of queued) {
        if (message && message.type === 'shell:command' && message.command === 'web:settings') {
            settings.replace((message.args[0] || {}).values);
        }
    }
    /** The language Kigumi's views are in: app.language's, else the browser's. */
    const locale = () => chooseLanguage(settings.get(LANGUAGE_SETTING, 'default'),
        (self.navigator && self.navigator.language) || 'en');
    const channel = new LogChannel(`${DATA}/logs/kigumi.log`);
    const log = (line) => channel.appendLine(line);
    runtime.pool.log = log;

    // Panel pages go to the page, which shows each as a blob: there is no server to fetch them from.
    class BlobPageStore extends PageStore {
        serve(html) {
            const id = String(this.nextId++);
            const page = injectBridge(html, this.bridgeUrl);
            this.pages.set(id, page);
            post({ type: 'web:page', id, html: page });
            return `kigumi-page:${id}`;
        }

        release(url) {
            if (url && url.startsWith('kigumi-page:')) {
                this.pages.delete(url.slice('kigumi-page:'.length));
                post({ type: 'web:releasePage', id: url.slice('kigumi-page:'.length) });
            }
        }
    }
    const pages = new BlobPageStore({ origin: BASE, webviewDir, cspSource: self.location.origin,
        bridgeUrl: `${BASE}/webview/shell/panel-bridge.js` });

    let connection;
    // A newer Kigumi deployed since this page loaded, for the title bar's Update button.
    let updates = null;
    let kigumiApp = null;
    let project = null; // { id, name, dir }
    let projectWatch = null;
    let shown = null;
    let progress = null;
    let progressCover = false;
    let knownProjects = [];

    function setStatus(level, message) {
        shown = message ? { level, message } : null;
        connection.pushState();
    }
    function setProgress(title, cover = false) {
        progress = title;
        progressCover = Boolean(title && cover);
        connection.pushState();
    }
    async function runCommand(id, ...args) {
        try {
            const command = kigumiApp && kigumiApp.commands[id];
            if (!command) throw new Error(`Unknown command: ${id}`);
            return await command(...args);
        } catch (error) {
            log(`[web] ${error.stack || error}`);
            setStatus('error', error.message);
            return undefined;
        }
    }
    /** The id of the shared frame in the active tab (its view or its source), or null. */
    function sharedShown() {
        const panel = connection && connection.activePanel;
        if (!panel || !panel.filePath || !kigumiApp) return null;
        const shared = kigumiApp.commands['kigumi.listShared']().find((one) => one.file === panel.filePath);
        return shared ? shared.id : null;
    }
    /** The file of the example frame in the active tab, or null: the title bar offers to duplicate it. */
    function exampleShown() {
        const panel = connection && connection.activePanel;
        if (!panel || !panel.filePath || !kigumiApp) return null;
        return kigumiApp.commands['kigumi.isExampleFrame'](panel.filePath) ? panel.filePath : null;
    }
    connection = new ShellConnection({
        transport: { send: post, onMessage: (callback) => { receive = callback; } },
        pages,
        status: () => ({
            // `path` is what the status bar shows; `root`, where its files are.
            workspace: project ? { name: project.name, path: project.name, root: project.dir } : null,
            web: { projectId: project ? project.id : null, sharedId: sharedShown() },
            example: exampleShown(),
            status: shown,
            progress,
            progressCover,
            version: `${packageJson.version} · browser`,
            update: updates && updates.available ? { version: updates.available } : null,
            about: aboutInfo(packageJson.version, ['Kigumi in the browser. Your projects are kept in this browser.']),
            autoRefresh: settings.get('viewer.autoRefreshOnFileChange', true),
            // No menus here: the shell runs the keys itself, and tells the panels them.
            keys: shellKeys(settings, { platform: PLATFORM, desktop: false, dispatch: true }),
        }),
        onCommand: (id, ...args) => {
            void onCommand(id, ...args).catch((error) => {
                log(`[web] ${id} failed: ${error.stack || error}`);
                setStatus('error', error.message);
            });
        },
        closeRequest: (panelId) => editors.confirmClose(panelId),
    });
    updates = createWebUpdateCheck({
        currentVersion: packageJson.version,
        versionUrl: new URL('version.json', SITE).href,
        fetchJson: async (url) => {
            const response = await fetch(`${url}?t=${Date.now()}`, { cache: 'no-store' });
            if (!response.ok) throw new Error(`${response.status} for ${url}`);
            return response.json();
        },
        onChange: () => {
            connection.pushState();
            void onCommand('showUpdate');
        },
        log,
    });
    updates.start();
    const editors = createEditorTabs({
        connection,
        editorUrl: `${BASE}/webview/editor/editor.html`,
        log,
        setStatus,
        askToSave: async (name) => {
            const picked = await connection.pick([{ label: 'Save' }, { label: "Don't Save" }, { label: 'Cancel' }],
                `Save the changes you made to ${name}?`);
            return picked ? { Save: 'save', "Don't Save": 'discard' }[picked.label] || 'cancel' : 'cancel';
        },
    });

    const openLog = createLogPanel({ connection, channel, pageUrl: `${BASE}/webview/shell/log.html`,
        openLocation: (filePath, line) => editors.open(filePath, line) });
    const openKeyboardShortcuts = createKeyboardShortcutsPanel({ connection, settings,
        pageUrl: `${BASE}/webview/shell/keyboard-shortcuts.html`, platform: PLATFORM, desktop: false });

    function sendProjectFiles(update) {
        if (project) post({ type: 'web:files', id: project.id, name: project.name, ...update });
    }

    function startKigumi() {
        setHost(createBrowserHost({
            connection, workspaceFolder: project ? project.dir : null, settings, locale: locale(), runCommand, setStatus, setProgress,
            editors, showLog: openLog, log, mcp: mcp.controls, closeProject: () => switchProject(null), agentPanel: true,
            promptAgent: (request) => agentPanel && agentPanel.prompt(request),
            publishing: { backendUrl: browserBackend.backendUrl },
            // Exports go to the browser as a download; nothing is kept of them here.
            deliverExport: async (files, name) => {
                const download = exportDownload(files.map((file) => ({ name: file.name, bytes: fs.readFileSync(file.path) })), name, MAX_DOWNLOAD_BYTES);
                post({ type: 'browser:download', name: download.name, base64: Buffer.from(download.bytes).toString('base64') });
                for (const file of files) fs.rmSync(file.path, { force: true });
                return download.name;
            },
            projects: {
                open: () => pickProject(),
                recent: () => knownProjects.map((one) => ({ id: one.id, label: one.name, description: 'In this browser' })),
                openRecent: async (id) => post({ type: 'web:requestOpen', id }),
                openDefault: () => agentProjects().openDefault(),
            },
        }));
        kigumiApp = createKigumiApp({ extensionPath: '/kigumi', storagePath: `${DATA}/tools`, channel });
        kigumiApp.sidebarController.attach(connection.createPanel('explorer', { title: 'Explorer' }));
    }

    const switchProject = createProjectLifecycle({ connection, editors, replace: async (next, { starter = false } = {}) => {
        if (projectWatch) projectWatch.dispose();
        projectWatch = null;
        const old = kigumiApp;
        kigumiApp = null;
        if (old) await old.dispose();
        project = null;
        if (next) {
            const home = path.join(PROJECTS, next.id);
            const dir = path.join(home, folderName(next.name));
            fs.rmSync(home, { recursive: true, force: true });
            fs.mkdirSync(dir, { recursive: true });
            prepareProjectDir(dir);
            writeProjectFiles(dir, next.files || {});
            if (starter && !fs.existsSync(path.join(dir, 'my_cute_frame.py'))) {
                fs.writeFileSync(path.join(dir, 'my_cute_frame.py'), getInlineExampleFrameContent());
            }
            project = { id: next.id, name: next.name, dir };
            projectWatch = watchProjectFiles(dir, {
                onFiles: (update) => sendProjectFiles(update),
            });
            log(`[web] Project: ${next.name} (${next.id})`);
        } else {
            log('[web] Project: (none)');
        }
        startKigumi();
        mcp.setTab({ project: project ? project.name : null });
        if (project) sendProjectFiles({ full: true, files: readProjectFiles(project.dir) });
    } });

    /** Project status's Open Project: one of the projects kept in this browser. */
    async function pickProject() {
        if (knownProjects.length === 0) {
            setStatus('info', 'No projects yet: make one with New Project.');
            return;
        }
        const picked = await connection.pick(knownProjects.map((one) => ({ label: one.name, value: one.id })), 'Open a project kept in this browser');
        if (picked && picked.value) post({ type: 'web:requestOpen', id: picked.value });
    }

    function checkProject({ id, name } = {}) {
        if (typeof id !== 'string' || !PROJECT_ID.test(id)) throw new Error('A project id is letters, digits and dashes.');
        if (typeof name !== 'string' || !name.trim() || name.length > 80) throw new Error('A project needs a name of up to 80 characters.');
        return { id, name: name.trim() };
    }

    function revealInExplorer(keys) {
        connection.setSideShown('left', true);
        return kigumiApp.sidebarController.reveal(keys).length > 0;
    }

    /** The settings quick pick, the status bar's gear. */
    async function chooseSetting() {
        const onOff = (key, fallback = false) => (settings.get(key, fallback) === true ? 'on' : 'off');
        const language = settings.get(LANGUAGE_SETTING, 'default');
        const languageLabel = (LANGUAGE_CHOICES.find((one) => one.id === language) || LANGUAGE_CHOICES[0]).label;
        const picked = await connection.pick([
            { label: `Auto refresh on file change: ${onOff('viewer.autoRefreshOnFileChange', true)}`, value: 'viewer.autoRefreshOnFileChange' },
            { label: `Language: ${languageLabel}`, value: LANGUAGE_SETTING },
            { label: 'Keyboard shortcuts…', value: KEYBINDINGS_SETTING },
        ], 'Change a setting (kept in this browser)');
        if (picked && picked.value === KEYBINDINGS_SETTING) {
            openKeyboardShortcuts();
        } else if (picked && picked.value === LANGUAGE_SETTING) {
            await chooseLanguageSetting();
        } else if (picked && picked.value) {
            settings.set(picked.value, settings.get(picked.value, picked.value === 'viewer.autoRefreshOnFileChange') !== true);
        }
    }

    /** Pick Kigumi's language; a new one shows once the page reloads, as the open views have their strings. */
    async function chooseLanguageSetting() {
        const before = locale();
        const picked = await connection.pick(LANGUAGE_CHOICES.map(({ id, label }) => ({ label, value: id })), 'Kigumi\'s language');
        if (!picked) return;
        settings.set(LANGUAGE_SETTING, picked.value);
        if (locale() === before) return;
        const reload = await connection.pick([{ label: 'Reload' }, { label: 'Later' }], 'Reload the page to change Kigumi\'s language?');
        if (!reload || reload.label !== 'Reload') return;
        for (const id of editors.dirtyIds()) {
            if (!(await editors.confirmClose(id))) return;
        }
        post({ type: 'web:reload', projectId: project ? project.id : null });
    }

    // The agent: as the standalone app's (hosts/electron/main.js), its requests sent from here.
    const agentEnabled = () => settings.get('agent.enabled', false) === true;
    // What the page keeps for the account and the model list (localStorage), as web:store.
    const stored = {};
    const store = {
        getItem: (key) => (key in stored ? stored[key] : null),
        setItem: (key, value) => { stored[key] = String(value); post({ type: 'web:store', values: { ...stored } }); },
        removeItem: (key) => { delete stored[key]; post({ type: 'web:store', values: { ...stored } }); },
    };
    // What the page keeps for this tab alone (sessionStorage), as web:tabStore.
    const tabStored = {};
    const tabStore = {
        getItem: (key) => (key in tabStored ? tabStored[key] : null),
        setItem: (key, value) => { tabStored[key] = String(value); post({ type: 'web:tabStore', values: { ...tabStored } }); },
        removeItem: (key) => { delete tabStored[key]; post({ type: 'web:tabStore', values: { ...tabStored } }); },
    };
    const heldMcpSessions = new Set();
    /**
     * Hold an MCP session until this worker ends. Resolves to false when another tab holds it, as a
     * duplicated tab's original does; waits first for a reloaded page's old worker to let go.
     */
    const claimMcpSession = (id) => new Promise((resolve) => {
        if (!self.navigator.locks || heldMcpSessions.has(id)) return resolve(true);
        self.navigator.locks.request(`kigumi-mcp-${id}`, { signal: AbortSignal.timeout(3000) }, () => {
            heldMcpSessions.add(id);
            resolve(true);
            return new Promise(() => {});
        }).catch(() => resolve(false));
    });
    let account = null;
    let modelList = null;
    let agentPanel = null;
    let markConversationsRestored;
    const conversationsRestored = new Promise((resolve) => { markConversationsRestored = resolve; });

    /** Write the agent's saved conversations the page kept ({ relative path: content }) where the store reads them. */
    function restoreConversations(files) {
        for (const [relative, content] of Object.entries(files || {})) {
            const target = path.join(CONVERSATIONS, relative);
            if (typeof content !== 'string' || !target.startsWith(`${CONVERSATIONS}/`)) continue;
            fs.mkdirSync(path.dirname(target), { recursive: true });
            fs.writeFileSync(target, content);
        }
        markConversationsRestored();
    }

    function prepareAgent() {
        const config = browserBackend;
        if (!account) {
            account = createAccount({
                ...config,
                storage: store,
                // page/auth.html hands the code back to this page (web:authLink).
                redirectTo: new URL('auth.html', SITE).href,
                openExternal: (url) => post({ type: 'browser:signIn', url }),
                onChange: () => {
                    if (agentPanel && agentPanel.session) agentPanel.session.postState();
                    setTimeout(() => {
                        if (!account.state().signedIn && settings.get('mcp.enabled', false)) settings.set('mcp.enabled', false);
                        else void mcp.sync();
                    }, 0);
                },
            });
        }
        if (!modelList) {
            modelList = createModelList({
                backendUrl: config.backendUrl,
                storage: {
                    load: () => JSON.parse(store.getItem('kigumi.models')),
                    save: (models) => store.setItem('kigumi.models', JSON.stringify(models)),
                },
                onChange: () => agentPanel && agentPanel.session && agentPanel.session.postState(),
            });
        }
        return { account, models: modelList };
    }

    onAuthLink = (url) => {
        log('[account] sign-in link received');
        prepareAgent();
        account.completeSignIn(url).then(() => log('[account] signed in')).catch((error) => {
            log(`[account] sign-in failed: ${error.message}`);
            setStatus('error', `Could not sign in: ${error.message}`);
        });
    };

    /** Wait until the project `id` is the one open; the page opens it (web:requestOpen). */
    async function projectOpened(id) {
        for (let waited = 0; waited < 60000; waited += 100) {
            if (project && project.id === id) return;
            await new Promise((resolve) => setTimeout(resolve, 100));
        }
        throw new Error('The project did not open.');
    }

    /** The project an agent works in when none is open and the user named none. */
    const DEFAULT_PROJECT = 'Default Project';

    /** The agent's project tools here: projects by name, kept in this browser. */
    function agentProjects() {
        const done = (switched, what) => {
            if (!switched) throw new Error(`The user kept the project open (an editor had unsaved changes), so ${what} did not happen.`);
        };
        const named = (name) => knownProjects.find((one) => one.name === name)
            || knownProjects.find((one) => one.name.toLowerCase() === String(name).trim().toLowerCase());
        return {
            byName: true,
            current: () => (project ? project.name : null),
            recent: () => knownProjects.map((one) => one.name),
            open: async (name) => {
                const found = named(name);
                if (!found) throw new Error(`No project is named ${name}. list_projects lists them.`);
                if (project && project.id === found.id) return;
                post({ type: 'web:requestOpen', id: found.id });
                await projectOpened(found.id);
            },
            create: async (name) => {
                done(await switchProject(checkProject({ id: crypto.randomUUID(), name: String(name) }), { starter: true }), `making ${name}`);
            },
            openDefault: async () => {
                const found = named(DEFAULT_PROJECT);
                if (found) {
                    post({ type: 'web:requestOpen', id: found.id });
                    await projectOpened(found.id);
                } else {
                    done(await switchProject(checkProject({ id: crypto.randomUUID(), name: DEFAULT_PROJECT }), { starter: true }), 'making the default project');
                }
                return DEFAULT_PROJECT;
            },
            close: async () => {
                if (!project) throw new Error('No project is open.');
                done(await switchProject(null), 'closing it');
            },
        };
    }

    function runToolCommand(id, args) {
        const handler = kigumiApp && kigumiApp.commands[id];
        if (!handler) throw new Error(`Kigumi has no command ${id}`);
        return handler(args);
    }

    const agentHost = createProjectContext({ root: () => project ? project.dir : null,
        panels: () => kigumiApp && kigumiApp.panels, run: runToolCommand, projects: agentProjects });

    runTestTool = ({ id, name, input }) => {
        const host = agentHost();
        const tool = mcpTools(host, { fileAccess: true }).find((one) => one.name === name);
        Promise.resolve().then(() => tool.run(input || {})).then(
            (result) => post({ type: 'test:agentToolResult', id, result }),
            (error) => post({ type: 'test:agentToolResult', id, error: String(error && error.message || error) }));
    };

    agentPanel = createAgentPanel({
        connection,
        pageUrl: `${BASE}/webview/agent/agent.html?host=web`,
        settings,
        makeHost: agentHost,
        prepare: prepareAgent,
        conversationsDir: CONVERSATIONS,
        // The page keeps them (IndexedDB), and gives them back at start (web:conversations).
        onConversationFiles: (update) => post({ type: 'web:conversationFiles', ...update }),
        mcp: { state: () => mcp.controls.state(), onChange: (listener) => mcp.controls.onChange(listener),
            copySetup: (clientId, options) => mcp.controls.copySetup(clientId, options),
            disconnectAgent: (id) => mcp.controls.disconnectAgent(id) },
        locale: locale(),
        log,
    });

    async function onCommand(id, ...args) {
        if (updates && id !== 'showUpdate') void updates.checkSoon();
        if (id === 'web:openProject') {
            const { files } = args[0] || {};
            await switchProject({ ...checkProject(args[0]), files });
        } else if (id === 'web:newProject') {
            await switchProject(checkProject(args[0]), { starter: true });
        } else if (id === 'web:closeProject' || id === 'openFolder') {
            await switchProject(null);
        } else if (id === 'web:projects') {
            knownProjects = ((args[0] || {}).projects || []).filter((one) => one && PROJECT_ID.test(one.id));
            // With none open, Project status lists them.
            if (!project && kigumiApp) await runCommand('kigumi.refreshSidebar');
        } else if (id === 'web:settings') {
            settings.replace((args[0] || {}).values);
        } else if (id === 'web:tabFocus') {
            mcp.setTab({ focused: Boolean((args[0] || {}).focused) });
        } else if (id === 'web:store') {
            Object.assign(stored, (args[0] || {}).values);
        } else if (id === 'web:tabStore') {
            Object.assign(tabStored, (args[0] || {}).values);
        } else if (id === 'web:conversations') {
            restoreConversations((args[0] || {}).files);
        } else if (id === 'showUpdate') {
            const version = updates && updates.available;
            if (!version) return;
            const reload = await connection.confirm({
                message: `Kigumi ${version} is out`,
                detail: 'Reload the page to use it: until then, newly opened views may stay blank. Your projects are kept in this browser; save any edits first.',
                action: 'Reload',
                cancel: 'Later',
            });
            if (reload) post({ type: 'browser:reload' });
        } else if (id === 'toggleAgent') {
            agentPanel.toggle();
        } else if (id === 'run') {
            await runCommand(...args);
        } else if (id === 'browsePatterns') {
            if (project) revealInExplorer(['patterns-root', 'pattern-section:workspace-patternbooks', 'pattern-section:shipped-patterns']);
        } else if (id === 'browseExamples') {
            if (project && !revealInExplorer(['example-frames-root', 'library-frames:kumiki', 'library-frames:dep:kumiki-designs'])) {
                setStatus('info', 'No examples were found in kumiki.');
            }
        } else if (id === 'openLog') {
            openLog();
        } else if (id === 'openSettings') {
            await chooseSetting();
        } else if (id === 'openKeyboardShortcuts') {
            openKeyboardShortcuts();
        } else if (id === 'keyCommand') {
            await runKeyCommand(args[0], { runCommand, actions: {
                toggleAgent: () => agentPanel.toggle(),
                showLog: () => openLog(),
                openSettings: () => chooseSetting(),
                keyboardShortcuts: () => openKeyboardShortcuts(),
            } });
        }
    }

    const mcp = createMcpRelay({
        settings, storage: store, tabStorage: tabStore, claimSession: claimMcpSession,
        account: () => prepareAgent().account, backendUrl: browserBackend.backendUrl,
        tools: () => mcpTools(agentHost(), { fileAccess: true }), setStatus,
        copyText: (text) => post({ type: 'browser:clipboard', text }),
    });
    startKigumi();
    // Not opened on the settings arriving at start: showOnStartup decides that, below.
    let agentWasEnabled = true;
    let mcpReady = false;
    settings.onChange(() => {
        // The page keeps the settings: each change goes back to it.
        post({ type: 'web:settings', values: settings.values });
        if (mcpReady) void mcp.sync();
        agentPanel.refresh();
        // Turned on just now: show it, rather than leave the user to find its button.
        if (agentEnabled() && !agentWasEnabled) agentPanel.show();
        agentWasEnabled = agentEnabled();
        connection.pushState();
    });
    post({ type: 'web:ready' });
    onPublishLink = (id) => {
        if (!kigumiApp) return;
        void Promise.resolve(kigumiApp.commands['kigumi.openPublish'](id)).catch((error) => log(`[share] [error] ${error.message}`));
    };
    for (const message of queued.splice(0)) {
        if (message.authLink) onAuthLink(message.authLink);
        else if (message.publishLink) onPublishLink(message.publishLink);
        else receive(message);
    }
    mcpReady = true;
    void mcp.sync();
    agentWasEnabled = agentEnabled();
    // After the page gave back the saved conversations, so the panel can open the latest.
    await Promise.race([conversationsRestored, new Promise((resolve) => setTimeout(resolve, 5000))]);
    if (agentEnabled() && settings.get('agent.showOnStartup', true)) agentPanel.show();
    self.__kigumi = { connection, settings, get project() { return project; }, get app() { return kigumiApp; }, switchProject, knownProjects: () => knownProjects };
}

start().catch((error) => {
    console.error(error);
    post({ type: 'web:failed', message: String(error && error.stack || error) });
});
