/**
 * The editor/app services the viewer sessions use, so they run under VS Code
 * (hosts/vscode.js) or a standalone app. The host is set once at startup.
 *
 * @typedef {object} Disposable
 * @property {() => void} dispose
 *
 * @typedef {object} ViewerSurface  One webview page. The sidebar's surface has
 *   only setHtml, resourceUri, cspSource, postMessage, onMessage and onDispose.
 * @property {string} title
 * @property {boolean} active
 * @property {boolean} visible
 * @property {string} cspSource
 * @property {(html: string) => void} setHtml
 * @property {(absPath: string) => string} resourceUri
 * @property {(message: object) => Promise<boolean>} postMessage
 * @property {(callback: (message: object) => void) => Disposable} onMessage
 * @property {(callback: () => void) => Disposable} onDispose
 * @property {() => void} reveal
 * @property {() => void} dispose
 *
 * @typedef {object} Host
 * @property {string|undefined} locale
 * @property {(key: string, fallback: any) => any} getConfig  `kigumi.<key>`
 * @property {() => string[]} workspaceRoots
 * @property {(filePath: string) => string|null} workspaceRootFor
 * @property {(level: 'info'|'warning'|'error', text: string, ...actions: string[]) => Promise<string|undefined>} showMessage
 * @property {(filePath: string, line?: number) => Promise<void>} openFileAt  1-based line
 * @property {(filePath: string) => Promise<{isDirty: boolean, version: number, save: () => Promise<boolean>}>} getDocumentState
 * @property {(baseDir: string, glob: string, handlers: {onCreate?, onChange?, onDelete?}) => Disposable} watchFiles
 * @property {(command: string, ...args: any[]) => Promise<any>} runCommand  a Kigumi command by id
 * @property {() => {filePath: string, languageId: string}|null} activeFile  the focused editor's file
 * @property {(filePath: string) => Promise<void>} showFile  show a file to the user (VS Code: in an editor)
 * @property {(filePath: string) => Promise<void>} showSourceBesideViewer  when a file opens in the viewer
 * @property {(items: Array<{label, description?, detail?, separator?, value?}>, options?: {placeholder?}) => Promise<object|undefined>} pickOne
 * @property {(options: {prompt: string, value?: string}) => Promise<string|undefined>} askText  a line of text, such as a
 *   file name: `value` is filled in, with its name before the extension selected; undefined if cancelled
 * @property {(options: {message: string, detail?: string, action: string, warning?: string, cancel?: string}) => Promise<boolean>} confirm
 *   modal yes/no: `warning` in red where the host can, `cancel` the no button's label, `inApp` in Kigumi's own
 *   dialog where the host has one (its text can be selected), `copy` ({label, text, done?}) a button that copies `text`
 *   (in Kigumi's dialog, without closing it)
 * @property {(title: string, task: () => Promise<any>, options?: {cover?: boolean}) => Promise<any>} withProgress
 *   `cover`: over the whole window where the host can, for work with nothing to look at meanwhile
 * @property {(url: string) => Promise<void>} openExternal
 * @property {(text: string) => Promise<void>} copyText  to the system clipboard
 * @property {(filePath: string) => Promise<void>} revealInFileManager  show a file or folder in Finder / Explorer
 * @property {(key: string, value: any) => Promise<void>} updateConfig  `kigumi.<key>`
 * @property {(callback: (affects: (key: string) => boolean) => void) => Disposable} onConfigChange
 * @property {(callback: (change: {filePath, languageId, isDirty, saved}) => void) => Disposable} onDocumentChange
 * @property {(options: {title: string, beside: boolean, resourceRoot: string, filePath: string}) => ViewerSurface} createViewerSurface
 * @property {{state: () => object, onChange: (listener: (state: object) => void) => Disposable, copySetup: (clientId: string, options?: {ownAddress?: boolean}) => void, disconnectAgent?: (id: string) => Promise<void>}} [mcp]
 *   Kigumi's MCP server, where the host runs one (the standalone app's main.js)
 * @property {() => Promise<any>} [closeProject]  close the open project, leaving none: tabs close, asking about
 *   unsaved edits (the standalone app; VS Code has its own)
 * @property {{open: () => Promise<any>, recent?: () => Array<{id: string, label: string, description?: string}>,
 *   openRecent?: (id: string) => Promise<any>, folderOf?: (id: string) => string|null,
 *   openDefault?: () => Promise<string>}} [projects]  opening a project when none is open: the host's own way to
 *   choose one, and its recent ones (the standalone app's folders, the browser's projects); a recent one's folder,
 *   where a frame can be copied into it while it is closed; and the default project, made the first time
 * @property {boolean} [agentPanel]  the host has Kigumi's agent panel, turned on by `agent.enabled`
 * @property {(request: {text: string, full: string, draft: string, about?: {label: string, detail: string}}) => void} [promptAgent]  show the agent panel and ask it
 *   `full`, shown as `text`; `draft` is left in its box when there is no way to ask; `about` is what was selected for it
 * @property {(files: Array<{path: string, name: string}>, name: string) => Promise<string>} [deliverExport]  hand exported
 *   files to the user, where they can't be left in the project for them (the browser, as a download): each as its
 *   `name`, or several as one archive called `name`; resolves to the file name the user gets
 * @property {boolean} [stepExport]  false where Python can't have cadquery-ocp, so STEP export is not offered (the browser)
 * @property {boolean} [bundlesKumiki]  kumiki comes with the host and can't be updated on its own (the browser)
 * @property {boolean} [aboutLinksWebsite]  the host's own About links to the website, so the explorer has no row for it
 * @property {boolean} [showsFileBrowser]  the explorer lists the workspace's files ("All files"); off where the host has its own
 * @property {(options: {source?: string}) => void} [showLog]  show Kigumi's log, or one view's (`source`, its file name);
 *   where there is none, views show the log channel
 * @property {() => Array<object>} [listPanels]  the host's own panels, for agents (agent/panel-directory.js)
 * @property {(id: string) => Promise<object|null>} [describePanel]
 */

/** Whether a prompt made in a view goes anywhere: to the built-in agent, or to the one connected over MCP. */
function promptsOffered(host) {
    const on = (key) => host.getConfig(key, false) === true;
    return host.agentPanel === true && (on('agent.enabled') || (on('mcp.enabled') && on('mcp.prompts')));
}

let currentHost = null;

function setHost(host) {
    currentHost = host;
}

/** @returns {Host} */
function getHost() {
    if (!currentHost) {
        throw new Error('Kigumi host is not set; call setHost() at startup.');
    }
    return currentHost;
}

module.exports = { promptsOffered, setHost, getHost };
