/**
 * Connect the browser shell to Kigumi's core, which runs in a Web Worker (../worker/main.js) with
 * Python in Pyodide. Panel pages arrive as HTML and are shown as blobs; project files, settings and
 * downloads go to web-projects.js.
 */
(function () {
    'use strict';
    const listeners = new Set();
    const pageUrls = new Map(); // page id -> blob URL
    const base = new URL('.', document.baseURI.replace(/webview\/shell\/$/, '')).href;
    const worker = new Worker(new URL('worker.js', base), { type: 'module' });
    // The site's own folder, above this release's (build.mjs): the sign-in page lives there.
    const site = new URL('../', base).href;

    function showStatus(text, isError) {
        const status = document.getElementById('status-message');
        if (!status) return;
        status.textContent = text || '';
        status.hidden = !text;
        status.classList.toggle('is-error', Boolean(isError));
        const lead = document.getElementById('welcome-lead');
        if (lead && text && !document.body.classList.contains('kigumi-ready')) lead.textContent = text;
    }

    // A shell state whose panels name pages by id: give each its blob's URL.
    function withPageUrls(message) {
        if (!message || message.type !== 'shell:state' || !Array.isArray(message.panels)) return message;
        return {
            ...message,
            panels: message.panels.map((panel) => (typeof panel.url === 'string' && panel.url.startsWith('kigumi-page:')
                ? { ...panel, url: pageUrls.get(panel.url.slice('kigumi-page:'.length)) || 'about:blank' }
                : panel)),
        };
    }

    worker.onmessage = (event) => {
        const message = event.data;
        if (!message) return;
        if (message.type === 'web:page') {
            pageUrls.set(message.id, URL.createObjectURL(new Blob([message.html], { type: 'text/html' })));
        } else if (message.type === 'web:releasePage') {
            const url = pageUrls.get(message.id);
            if (url) setTimeout(() => URL.revokeObjectURL(url), 5000);
            pageUrls.delete(message.id);
        } else if (message.type === 'web:loading') {
            if (message.text) showStatus(message.text);
            if (window.kigumiLoading) window.kigumiLoading.update(message.text, message.step, message.detail);
        } else if (message.type === 'web:ready') {
            document.body.classList.add('kigumi-ready');
            showStatus('');
            if (window.kigumiLoading) window.kigumiLoading.done();
        } else if (message.type === 'web:failed') {
            showStatus(`Kigumi couldn't start: ${message.message.split('\n')[0]}`, true);
            if (window.kigumiLoading) window.kigumiLoading.fail(`Kigumi couldn't start: ${message.message.split('\n')[0]}`);
            console.error(message.message);
        } else if (message.type === 'browser:external') {
            const url = new URL(message.url);
            if (['https:', 'http:'].includes(url.protocol)) window.open(url.href, '_blank', 'noopener');
        } else if (message.type === 'browser:reload') {
            window.location.reload();
        } else if (message.type === 'browser:clipboard') {
            navigator.clipboard.writeText(message.text).catch((error) => console.warn(error));
        } else if (message.type === 'browser:download') {
            window.kigumiWeb.downloadBase64(message.name, message.base64);
        } else if (message.type === 'web:files') {
            window.kigumiWeb.receiveFiles(message);
        } else if (message.type === 'web:conversationFiles') {
            window.kigumiWeb.receiveConversationFiles(message);
        } else if (message.type === 'web:settings') {
            window.kigumiWeb.storeSettings(message.values);
        } else if (message.type === 'web:reload') {
            window.kigumiWeb.reloadInto(message.projectId);
        } else if (message.type === 'web:store') {
            window.kigumiWeb.storeValues(message.values);
        } else if (message.type === 'web:tabStore') {
            window.kigumiWeb.storeTabValues(message.values);
        } else if (message.type === 'browser:signIn') {
            signIn(message.url);
        } else if (message.type === 'web:requestOpen') {
            window.kigumiWeb.openProject(message.id);
        } else {
            const delivered = withPageUrls(message);
            for (const listener of listeners) listener(delivered);
        }
    };
    worker.onerror = (event) => {
        showStatus(`Kigumi's worker failed: ${event.message}`, true);
        if (window.kigumiLoading) window.kigumiLoading.fail(`Kigumi's worker failed: ${event.message}`);
    };

    // Signing in: the provider's page in a new tab, which comes back to auth.html. If the browser
    // blocks the tab, this one goes there, and auth.html brings it back here afterwards.
    const AUTH_CHANNEL = 'kigumi-auth';
    const AUTH_LINK_KEY = 'kigumi.web.authLink';
    function signIn(url) {
        const target = new URL(url);
        if (target.protocol !== 'https:') return;
        const tab = window.open(target.href, '_blank');
        if (tab) tab.opener = null;
        else window.location.assign(target.href);
    }
    function deliverAuthLink(url) {
        if (typeof url === 'string' && url.startsWith(new URL('auth.html', site).href)) {
            worker.postMessage({ type: 'web:authLink', url });
            return true;
        }
        return false;
    }
    if ('BroadcastChannel' in window) {
        const channel = new BroadcastChannel(AUTH_CHANNEL);
        channel.onmessage = (event) => {
            if (event.data && event.data.type === 'authLink' && deliverAuthLink(event.data.url)) {
                channel.postMessage({ type: 'received' });
            }
        };
    }
    try {
        const pending = localStorage.getItem(AUTH_LINK_KEY);
        if (pending) {
            localStorage.removeItem(AUTH_LINK_KEY);
            deliverAuthLink(pending);
        }
    } catch (_error) {
        // No storage: sign-in that came back in this tab is lost, and can be tried again.
    }

    function send(message) {
        worker.postMessage(message);
    }

    // A shared frame's link (kumiki.build/p/ sends here with #publish=<id>): open it, and take it
    // out of the address so a reload doesn't open it again.
    function deliverPublishLink() {
        const match = /[#&]publish=([A-Za-z0-9]{22})/.exec(window.location.hash);
        if (!match) return;
        worker.postMessage({ type: 'web:openPublish', id: match[1] });
        history.replaceState(null, '', window.location.pathname + window.location.search);
    }
    deliverPublishLink();
    window.addEventListener('hashchange', deliverPublishLink);

    window.kigumiShell = Object.freeze({
        onMessage: (listener) => listeners.add(listener),
        send,
        // The browser version can be laid out for a phone (webview/shell/phone-layout.js).
        layouts: ['desktop', 'phone'],
        // The projects page, drawn in the shell's welcome area when no project is open.
        renderWelcome: (state, tools) => window.kigumiWeb.renderWelcome(state, tools),
    });
    window.kigumiWeb.connect(send);
    window.__kigumiWorker = worker;
})();
