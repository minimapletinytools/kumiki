/**
 * "Open in desktop", at the right of the tabs while a shared frame is the active one: opens it in the
 * Kigumi app (kigumi://publish/<id>). A page can't tell whether the app opened, so once pressed it
 * also offers the app's download. Its x hides it until the browser tab is closed.
 */
(function () {
    'use strict';
    const DISMISSED_KEY = 'kigumi.web.openInDesktopDismissed';
    const INSTALL_URL = 'https://kumiki.build/install';
    // How long the app has to come up before the page offers its download.
    const OFFER_AFTER_MS = 2000;

    let dismissed = false;
    try {
        dismissed = sessionStorage.getItem(DISMISSED_KEY) === '1';
    } catch (_error) {
        // No storage: dismissing it lasts until a reload.
    }

    function el(tag, className, text) {
        const node = document.createElement(tag);
        node.className = className;
        if (text) node.textContent = text;
        return node;
    }

    const bar = el('div', 'web-open-desktop');
    bar.hidden = true;
    const open = el('a', 'web-open-desktop-button', 'Open in desktop');
    open.title = 'Open this shared frame in the Kigumi app';
    const install = el('a', 'web-open-desktop-install', 'Didn’t open? Get the app');
    install.href = INSTALL_URL;
    install.target = '_blank';
    install.rel = 'noopener';
    install.hidden = true;
    const dismiss = el('button', 'web-open-desktop-dismiss');
    dismiss.type = 'button';
    dismiss.title = 'Dismiss';
    dismiss.setAttribute('aria-label', 'Dismiss Open in desktop');
    dismiss.append(el('span', 'codicon codicon-close'));
    bar.append(open, install, dismiss);
    document.querySelector('.tabs-bar').append(bar);

    let shownId = null;
    let offer = null;
    function show(id) {
        bar.hidden = dismissed || !id;
        if (id === shownId) return;
        shownId = id;
        clearTimeout(offer);
        install.hidden = true;
        if (id) open.href = `kigumi://publish/${id}`;
        else open.removeAttribute('href');
    }

    open.addEventListener('click', () => {
        clearTimeout(offer);
        offer = setTimeout(() => { install.hidden = false; }, OFFER_AFTER_MS);
    });
    dismiss.addEventListener('click', () => {
        dismissed = true;
        bar.hidden = true;
        try {
            sessionStorage.setItem(DISMISSED_KEY, '1');
        } catch (_error) {
            // As above.
        }
    });
    window.kigumiShell.onMessage((message) => {
        if (message && message.type === 'shell:state') show((message.web && message.web.sharedId) || null);
    });
})();
