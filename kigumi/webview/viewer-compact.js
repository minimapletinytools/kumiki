// The view's own controls in the phone layout: a menu at the top left named for the frame, what it opens
// as a sheet (the options or parameters, or a list of timbers, joints or drawings), and a chip naming
// what is selected. The shell draws what closes a sheet and leaves a drawing (webview/shell/phone-layout.js),
// told here what is open.
//
// The options and parameters are the pages the desktop sidebar shows (view-sidebar.js, in its sheet form).

import { SHELL_UI } from './shell-ui.js';
import { THREE_D_MEASUREMENTS_ID, vscode } from './viewer-shared.js';

/** The lists the menu opens, in its order. */
const LISTS = ['timbers', 'joints', 'drawings'];

export class CompactChrome {
    /**
     * @param {object} app  the viewer (viewer-app.js)
     * @param {{html: Function, nothing: any, t: Function}} runtime
     */
    constructor(app, { html, nothing, t }) {
        this.app = app;
        this.html = html;
        this.nothing = nothing;
        this.t = t;
        this.menuOpen = false;
        /** The sidebar page or list (LISTS) open as a sheet, or null. */
        this.sheet = null;
        /** How far into the open list: the frame's index, and the joint's id, once chosen. */
        this.frame = null;
        this.joint = null;
        this._told = null;
    }

    /** Whether the open sheet is a page of the sidebar, rather than a list. */
    get showsPage() {
        return this.sheet !== null && !LISTS.includes(this.sheet);
    }

    toggleMenu() {
        this.menuOpen = !this.menuOpen;
        this.app.requestUpdate();
    }

    closeMenu() {
        if (!this.menuOpen) return;
        this.menuOpen = false;
        this.app.requestUpdate();
    }

    openSheet(sheet) {
        this.menuOpen = false;
        this.sheet = sheet;
        this.frame = null;
        this.joint = null;
        if (this.showsPage) this.app.sidebar.show(sheet);
        this.app.requestUpdate();
    }

    closeSheet() {
        this.sheet = null;
        this.app.requestUpdate();
    }

    openDrawing(id) {
        this.menuOpen = false;
        this.sheet = null;
        this.app.setActiveScene(id);
    }

    /** Tell the shell what is open over the view, when that changes. */
    tellShell() {
        const open = { sheet: this.sheet !== null, drawing: Boolean(this.app.isInDrawing) };
        const said = JSON.stringify(open);
        if (said === this._told || !vscode) return;
        this._told = said;
        vscode.postMessage({ type: SHELL_UI.viewChrome, ...open });
    }

    /** Select a timber alone, or let go of it if it is. A timber can only be selected in 3D, so a drawing is left. */
    tapTimber(key) {
        const { app } = this;
        if (app.isMemberLocked(key)) return;
        if (app.isInDrawing) app.leaveDrawing();
        const { selectionManager } = app;
        const alone = selectionManager.selectedTimbers.size === 1 && selectionManager.selectedTimbers.has(key);
        app.selectMembers(alone ? [] : [key], false);
        app.requestUpdate();
    }

    /** The selected timbers' names: the first, and how many more. */
    selectionLabel() {
        const app = this.app;
        const keys = app.selectionManager.getSelectedTimbers();
        if (keys.length === 0) return null;
        const name = (app.memberMetadataByKey.get(keys[0]) || {}).name || keys[0];
        return keys.length === 1 ? name : `${name} +${keys.length - 1}`;
    }

    /** The drawings that can be opened. */
    drawings() {
        return this.app.sceneStore.drawings().filter((drawing) => drawing.id !== THREE_D_MEASUREMENTS_ID);
    }

    /**
     * What the open list shows where it is: its title, where back goes (null at its top), and its rows,
     * each {id, label, open, selected?, into?} (`into`: it opens another list).
     */
    listed() {
        const { t } = this;
        const layers = this.app.layers;
        const frames = layers.frames;
        const within = this.frame === null ? null : frames[this.frame];
        const title = within ? within.name : t(`viewer.compact.${this.sheet}`);
        const toTop = within ? () => { this.frame = null; } : null;
        const chooseFrame = (indices) => indices.map((index) => ({
            id: `frame:${index}`, label: frames[index].name, into: true, open: () => { this.frame = index; },
        }));
        const every = frames.map((_frame, index) => index);
        const timberRow = ({ key, name }) => ({ id: `timber:${key}`, label: name, open: () => this.tapTimber(key),
            selected: this.app.selectionManager.selectedTimbers.has(key) });

        if (this.sheet === 'drawings') {
            const row = (drawing) => ({ id: `drawing:${drawing.id}`, label: drawing.name || drawing.id,
                open: () => this.openDrawing(drawing.id), selected: this.app.sceneStore.activeScene().id === drawing.id });
            const drawings = this.drawings();
            if (!frames.length) return { title, back: null, rows: drawings.map(row) };
            const of = (index) => drawings.filter((drawing) => layers.drawingFrameIndex(drawing) === index);
            if (within) return { title, back: toTop, rows: of(this.frame).map(row) };
            // A drawing of several frames is of none of them.
            return { title, back: null, rows: [...chooseFrame(every.filter((index) => of(index).length)), ...of(-1).map(row)] };
        }
        if (frames.length && !within) return { title, back: null, rows: chooseFrame(every) };
        if (this.sheet === 'timbers') {
            const timbers = layers.timbers.filter(({ key }) => !within || within.timberKeys.includes(key));
            return { title, back: toTop, rows: timbers.map(timberRow) };
        }
        const joint = this.joint === null ? null : layers.joints.find(({ id }) => id === this.joint);
        if (joint) {
            const byKey = new Map(layers.timbers.map((timber) => [timber.key, timber]));
            return { title: joint.name, back: () => { this.joint = null; },
                rows: (joint.timberKeys || []).map((key) => byKey.get(key)).filter(Boolean).map(timberRow) };
        }
        const joints = layers.joints.filter(({ id }) => !within || within.jointIds.includes(String(id)));
        return { title, back: toTop, rows: joints.map(({ id, name }) => ({
            id: `joint:${id}`, label: name, into: true, open: () => { this.joint = id; },
        })) };
    }

    renderList() {
        const { html, nothing, t } = this;
        if (this.frame !== null && !this.app.layers.frames[this.frame]) this.frame = null;
        const { title, back, rows } = this.listed();
        const go = (act) => () => {
            act();
            this.app.requestUpdate();
        };
        return html`
            <section id="compact-list" data-list=${this.sheet} aria-label=${title}>
                <header class="compact-list-header">
                    <span class="compact-list-title">${title}</span>
                    ${back ? html`<button class="compact-list-back" type="button" title=${t('viewer.compact.up')}
                        @click=${go(back)}><span aria-hidden="true">‹</span>${t('viewer.compact.back')}</button>` : nothing}
                </header>
                <div class="compact-list-rows">
                    ${rows.map((row) => html`
                        <button class="compact-list-row ${row.selected ? 'is-selected' : ''}" type="button" data-item=${row.id}
                            aria-pressed=${row.selected === undefined ? nothing : String(row.selected)} @click=${go(row.open)}>
                            <span class="compact-list-label">${row.label}</span>
                            ${row.into ? html`<span aria-hidden="true">›</span>` : nothing}
                        </button>`)}
                    ${rows.length ? nothing : html`<div class="compact-list-empty">${t('viewer.compact.none')}</div>`}
                </div>
            </section>`;
    }

    render() {
        const { app, html, nothing, t } = this;
        this.tellShell();
        const frameName = (app.currentFrameData && app.currentFrameData.name) || app.fileName || t('viewer.compact.frame');
        const hasKiwari = (app.kiwariSections || []).length > 0;
        const selected = app.isInDrawing || this.sheet ? null : this.selectionLabel();
        const item = (id) => html`<button class="compact-menu-item" type="button" role="menuitem"
            data-item=${id} @click=${() => this.openSheet(id)}>${t(`viewer.compact.${id}`)}</button>`;
        return html`
            <button id="compact-menu-btn" type="button" aria-haspopup="menu" aria-expanded=${this.menuOpen ? 'true' : 'false'}
                @click=${() => this.toggleMenu()}>
                <span class="compact-menu-name">${frameName}</span><span aria-hidden="true">▾</span>
            </button>
            ${this.menuOpen ? html`
                <div id="compact-menu-backdrop" @click=${() => this.closeMenu()}></div>
                <div id="compact-menu" role="menu">
                    ${item('options')}
                    ${LISTS.map(item)}
                    ${hasKiwari ? item('parameters') : nothing}
                </div>` : nothing}
            ${LISTS.includes(this.sheet) ? this.renderList() : nothing}
            ${selected ? html`<button id="compact-selection-chip" type="button" title=${t('viewer.compact.focusSelection')}
                @click=${() => app.focusSelection()}>${selected}</button>` : nothing}`;
    }
}
