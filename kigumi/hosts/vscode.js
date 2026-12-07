/**
 * The Host (see ../host.js) backed by the VS Code extension API.
 */

const vscode = require('vscode');

const SHOW_MESSAGE = {
    info: (...args) => vscode.window.showInformationMessage(...args),
    warning: (...args) => vscode.window.showWarningMessage(...args),
    error: (...args) => vscode.window.showErrorMessage(...args),
};

function existingWorkspaceFolders() {
    return (vscode.workspace.workspaceFolders || []).filter((folder) => folder && folder.uri);
}

// The parts of a surface every VS Code webview shares.
function webviewSurface(webview, owner) {
    return {
        get cspSource() { return webview.cspSource; },
        setHtml(html) { webview.html = html; },
        resourceUri(absPath) { return webview.asWebviewUri(vscode.Uri.file(absPath)).toString(); },
        postMessage(message) { return Promise.resolve(webview.postMessage(message)); },
        onMessage(callback) { return webview.onDidReceiveMessage(callback); },
        onDispose(callback) { return owner.onDidDispose(callback); },
    };
}

function createViewerSurface({ title, beside, resourceRoot }) {
    const panel = vscode.window.createWebviewPanel(
        'kigumiViewer',
        title,
        beside ? vscode.ViewColumn.Beside : vscode.ViewColumn.Active,
        {
            enableScripts: true,
            retainContextWhenHidden: true,
            localResourceRoots: [vscode.Uri.file(resourceRoot)],
        }
    );
    return Object.defineProperties(webviewSurface(panel.webview, panel), {
        title: { get: () => panel.title, set: (value) => { panel.title = value; } },
        active: { get: () => panel.active },
        visible: { get: () => panel.visible },
        reveal: { value: () => panel.reveal(panel.viewColumn, false) },
        dispose: { value: () => panel.dispose() },
    });
}

// Registers the sidebar webview view; `onSurface` gets a surface each time
// VS Code resolves it.
function registerSidebarView(context, viewId, resourceRoot, onSurface) {
    const provider = {
        resolveWebviewView(view) {
            view.webview.options = {
                enableScripts: true,
                localResourceRoots: [vscode.Uri.file(resourceRoot)],
            };
            onSurface(webviewSurface(view.webview, view));
        },
    };
    context.subscriptions.push(vscode.window.registerWebviewViewProvider(viewId, provider, {
        webviewOptions: { retainContextWhenHidden: true },
    }));
}

function createVscodeHost() {
    return {
        // Project status's Open Folder…, with no folder open (VS Code keeps its own recent ones).
        projects: { open: () => Promise.resolve(vscode.commands.executeCommand('workbench.action.files.openFolder')) },
        get locale() {
            return vscode.env && vscode.env.language;
        },

        getConfig(key, fallback) {
            return vscode.workspace.getConfiguration('kigumi').get(key, fallback);
        },

        workspaceRoots() {
            return existingWorkspaceFolders().map((folder) => folder.uri.fsPath);
        },

        workspaceRootFor(filePath) {
            const folder = vscode.workspace.getWorkspaceFolder(vscode.Uri.file(filePath));
            return folder && folder.uri ? folder.uri.fsPath : null;
        },

        showMessage(level, text, ...actions) {
            return Promise.resolve(SHOW_MESSAGE[level](text, ...actions));
        },

        async openFileAt(filePath, line = 1) {
            const document = await vscode.workspace.openTextDocument(vscode.Uri.file(filePath));
            const editor = await vscode.window.showTextDocument(document, { preview: false });
            const lineIndex = Math.max(0, line - 1);
            const range = new vscode.Range(lineIndex, 0, lineIndex, 0);
            editor.selection = new vscode.Selection(range.start, range.end);
            editor.revealRange(range, vscode.TextEditorRevealType.InCenter);
        },

        async getDocumentState(filePath) {
            const document = await vscode.workspace.openTextDocument(vscode.Uri.file(filePath));
            return {
                isDirty: document.isDirty,
                version: document.version,
                save: () => Promise.resolve(document.save()),
            };
        },

        watchFiles(baseDir, glob, { onCreate, onChange, onDelete } = {}) {
            const watcher = vscode.workspace.createFileSystemWatcher(
                new vscode.RelativePattern(baseDir, glob),
                !onCreate,
                !onChange,
                !onDelete,
            );
            const toPath = (handler) => (uri) => handler(uri && uri.fsPath);
            if (onCreate) watcher.onDidCreate(toPath(onCreate));
            if (onChange) watcher.onDidChange(toPath(onChange));
            if (onDelete) watcher.onDidDelete(toPath(onDelete));
            return watcher;
        },

        activeFile() {
            const editor = vscode.window.activeTextEditor;
            return editor && editor.document
                ? { filePath: editor.document.fileName, languageId: editor.document.languageId }
                : null;
        },

        async showFile(filePath) {
            const document = await vscode.workspace.openTextDocument(vscode.Uri.file(filePath));
            await vscode.window.showTextDocument(document, { preview: false });
        },

        showSourceBesideViewer(filePath) {
            return this.showFile(filePath);
        },

        async askText({ prompt, value = '' }) {
            const dot = value.lastIndexOf('.');
            return vscode.window.showInputBox({ prompt, value, valueSelection: [0, dot > 0 ? dot : value.length] });
        },

        async pickOne(items, { placeholder, matchOnDescription, matchOnDetail } = {}) {
            const quickPickItems = items.map((item) => (item.separator
                ? { label: item.label, kind: vscode.QuickPickItemKind.Separator }
                : { label: item.label, description: item.description, detail: item.detail, item }));
            const picked = await vscode.window.showQuickPick(quickPickItems, {
                placeHolder: placeholder,
                matchOnDescription,
                matchOnDetail,
            });
            return picked ? picked.item : undefined;
        },

        async confirm({ message, detail, action, warning, copy }) {
            const text = warning ? `${detail ? `${detail}\n\n` : ''}⚠ ${warning}` : detail;
            // A modal closes on any button: copy is one more way out.
            const buttons = copy && copy.text ? [action, copy.label] : [action];
            const choice = await (warning ? vscode.window.showWarningMessage : vscode.window.showInformationMessage)(
                message, { modal: true, detail: text }, ...buttons);
            if (copy && choice === copy.label) await vscode.env.clipboard.writeText(copy.text);
            return choice === action;
        },

        withProgress(title, task) {
            return Promise.resolve(vscode.window.withProgress({
                location: vscode.ProgressLocation.Notification,
                title,
                cancellable: false,
            }, task));
        },

        openExternal(url) {
            return Promise.resolve(vscode.env.openExternal(vscode.Uri.parse(url)));
        },

        copyText(text) {
            return Promise.resolve(vscode.env.clipboard.writeText(text));
        },

        revealInFileManager(filePath) {
            return Promise.resolve(vscode.commands.executeCommand('revealFileInOS', vscode.Uri.file(filePath)));
        },

        updateConfig(key, value) {
            return Promise.resolve(vscode.workspace.getConfiguration('kigumi').update(key, value, vscode.ConfigurationTarget.Workspace));
        },

        onConfigChange(callback) {
            return vscode.workspace.onDidChangeConfiguration((event) => {
                callback((key) => event.affectsConfiguration(`kigumi.${key}`));
            });
        },

        onDocumentChange(callback) {
            const report = (document, saved) => {
                if (document) {
                    callback({ filePath: document.fileName, languageId: document.languageId, isDirty: document.isDirty, saved });
                }
            };
            const changed = vscode.workspace.onDidChangeTextDocument((event) => report(event && event.document, false));
            const saved = vscode.workspace.onDidSaveTextDocument((document) => report(document, true));
            return { dispose: () => { changed.dispose(); saved.dispose(); } };
        },

        runCommand(command, ...args) {
            return Promise.resolve(vscode.commands.executeCommand(command, ...args));
        },

        createViewerSurface,
    };
}

module.exports = { createVscodeHost, registerSidebarView };
