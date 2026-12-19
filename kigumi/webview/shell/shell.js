// The app shell: panels as iframes, laid out for a desktop (desktop-layout.js) or a phone
// (phone-layout.js). Everything it shows comes from the core as `shell:state`; it talks to the
// core only through window.kigumiShell ({ send, onMessage, layouts? }), which the host provides.
// See app-shell/.
//
// The layout is chosen here, once, and told to the core in shell:ready: nothing else looks at the
// screen to decide.

import { createPanelFrames } from './panel-frames.js';
import { setupDialogs } from './dialogs.js';
import { setupAbout } from './about.js';
import { createDesktopLayout } from './desktop-layout.js';
import { createPhoneLayout } from './phone-layout.js';
import { chooseLayout } from './choose-layout.js';

const core = window.kigumiShell;

function command(name, ...args) {
    core.send({ type: 'shell:command', command: name, args });
}

function isTyping(target) {
    return Boolean(target && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName || '')));
}

function init() {
    const layoutName = chooseLayout({
        offered: core.layouts || ['desktop'],
        asked: new URLSearchParams(window.location.search).get('layout'),
        coarsePointer: window.matchMedia('(pointer: coarse)').matches,
        shortestSide: Math.min(window.screen.width, window.screen.height),
    });
    document.body.dataset.layout = layoutName;

    let state = { panels: [], activeId: null };
    // Built before the frames, which ask it where each panel goes.
    let layout = null;
    const frames = createPanelFrames({
        core,
        place: (panel, iframe) => layout.place(panel, iframe),
        intercept: (type, message) => Boolean(layout.intercept && layout.intercept(type, message)),
        onKeyCommand: (name) => command('keyCommand', name),
        loaded: (panel) => layout.loaded && layout.loaded(panel),
    });
    layout = layoutName === 'phone'
        ? createPhoneLayout({ core, command, frames })
        : createDesktopLayout({ core, command, showAbout: () => about.show(state.about) });
    const dialogs = setupDialogs(core);
    const about = setupAbout();

    // The app's shortcuts, from the core (app-shell/keyboard-shortcuts.js shellKeys). Where the core
    // says to (the browser version, which has no menus), the shell runs them: those pressed here, and
    // those pressed in a panel, which panel-bridge.js matches and sends on.
    window.addEventListener('keydown', (event) => {
        const keys = state.keys;
        if (!keys || !keys.dispatch || typeof window.kigumiKeyFromEvent !== 'function') return;
        const pressed = window.kigumiKeyFromEvent(event);
        // While typing, only keys held with ctrl, alt or cmd are shortcuts.
        if (isTyping(event.target) && !/(^|\+)(ctrl|alt|cmd)\+/.test(pressed)) return;
        const binding = pressed && keys.bindings.find((one) => one.keys.includes(pressed));
        if (!binding) return;
        event.preventDefault();
        event.stopPropagation();
        command('keyCommand', binding.command);
    }, true);

    // Over the whole window while the core works with nothing to show yet (a shared frame downloading).
    const cover = document.createElement('div');
    cover.className = 'progress-cover';
    cover.setAttribute('role', 'status');
    cover.hidden = true;
    const coverCard = document.createElement('div');
    coverCard.className = 'progress-cover-card';
    const coverSpinner = document.createElement('span');
    coverSpinner.className = 'codicon codicon-loading codicon-modifier-spin';
    const coverText = document.createElement('span');
    // Hidden by hand, it stays away until the work it was for is over.
    let coverHidden = false;
    const coverHide = document.createElement('button');
    coverHide.type = 'button';
    coverHide.className = 'progress-cover-hide codicon codicon-close';
    coverHide.title = 'Hide';
    coverHide.setAttribute('aria-label', 'Hide');
    coverHide.addEventListener('click', () => {
        coverHidden = true;
        cover.hidden = true;
    });
    coverCard.append(coverSpinner, coverText, coverHide);
    cover.appendChild(coverCard);
    document.body.appendChild(cover);

    function render() {
        const covered = Boolean(state.progress && state.progressCover);
        if (!covered) coverHidden = false;
        cover.hidden = !covered || coverHidden;
        coverText.textContent = state.progress || '';
        frames.render(state.panels, (panel) => layout.shown(panel, state));
        layout.render(state);
        frames.setKeyBindings(state.keys && state.keys.dispatch ? state.keys.bindings : null);
    }

    core.onMessage((message) => {
        if (!message) return;
        if (message.type === 'shell:state') {
            state = message;
            render();
        } else if (message.type === 'panel:message') {
            frames.send(message.id, message.message);
        } else if (message.type === 'quickpick:show') {
            dialogs.showQuickPick(message);
        } else if (message.type === 'confirm:show') {
            dialogs.showConfirm(message);
        } else if (message.type === 'about:show') {
            about.show(state.about);
        }
    });
    render();
    core.send({ type: 'shell:ready', layout: layoutName });
}

if (core) init();
