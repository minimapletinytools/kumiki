import { LitElement, html, nothing } from 'lit';
import * as KigumiContextMenu from '../context-menu.js';
import * as KigumiI18n from '../i18n.js';
import * as KigumiSidebarTree from './sidebar-tree.js';
import { SHELL_UI, listenForForm } from '../shell-ui.js';

// The Kigumi explorer page. Renders the tree the host posts (sidebar-model.js)
// and sends back what the user does. Row logic lives in sidebar-tree.js.

const { visibleRows, highlightParts, collapseAll, keyAction } = KigumiSidebarTree;
const { ContextMenu, menuPosition } = KigumiContextMenu;
const payload = window.__KIGUMI_INITIAL_PAYLOAD__ || {};
const t = KigumiI18n.createTranslator(payload.i18n && payload.i18n.strings);
const ROW_ACTIONS = payload.rowActions || {};
const STATUS_TYPES = new Set(['projectStatusAction', 'kumikiVersionAction', 'kumikiWebsiteAction', 'closeProjectAction', 'openProjectAction']);
// The phone menu's home page lists this many of the project's frames; the rest are a page of their own.
const PHONE_FRAMES_SHOWN = 5;
// The phone menu's pages beyond home, each a top-level row of the tree (sidebar-model.js).
const PHONE_PAGES = { frames: 'frames-root', examples: 'example-frames-root', patterns: 'patterns-root' };

const hostApi = window.__kigumiVsCode
    || (typeof acquireVsCodeApi === 'function' ? acquireVsCodeApi() : null);

function post(message) {
    if (hostApi) {
        hostApi.postMessage(message);
    }
}

function loadSavedState() {
    const saved = hostApi && typeof hostApi.getState === 'function' ? hostApi.getState() : null;
    return saved && typeof saved === 'object' ? saved : {};
}

function icon(name, spin = false) {
    if (!name) {
        return html`<span class="codicon codicon-blank"></span>`;
    }
    return html`<span class="codicon codicon-${name}${spin ? ' codicon-modifier-spin' : ''}"></span>`;
}

class KigumiSidebar extends LitElement {
    static properties = {
        tree: { state: true },
        groupByPatternbook: { state: true },
        isScanning: { state: true },
        filter: { state: true },
        overrides: { state: true },
        focusedKey: { state: true },
        selectedKey: { state: true },
        menuState: { state: true },
        options: { state: true },
        hasViewer: { state: true },
        sections: { state: true },
        form: { state: true },
        phonePage: { state: true },
    };

    constructor() {
        super();
        const saved = loadSavedState();
        this.tree = [];
        this.groupByPatternbook = true;
        this.isScanning = false;
        this.filter = typeof saved.filter === 'string' ? saved.filter : '';
        this.overrides = new Map(Array.isArray(saved.overrides) ? saved.overrides : []);
        this.selectedKey = saved.selectedKey || null;
        this.focusedKey = this.selectedKey;
        this.menuState = null;
        // The switches under "Kigumi options" (sidebar-controller.js sidebarOptions).
        this.options = [];
        // Whether a frame is open in a viewer, which has the rest of the options.
        this.hasViewer = false;
        // Which titled sections are open: project status open, options closed, until toggled.
        this.sections = { status: true, options: false, ...(saved.sections || {}) };
        // Keys of unlisted folders already asked for (sidebarExpand).
        this.requestedFolders = new Set();
        this.contextMenu = new ContextMenu();
        // 'phone' in the phone layout (shell-ui.js): a menu of frames, examples and patterns instead.
        this.form = 'desktop';
        this.phonePage = 'home';
        this.onWindowMessage = this.onWindowMessage.bind(this);
        this.onWindowPointerDown = this.onWindowPointerDown.bind(this);
    }

    createRenderRoot() {
        return this;
    }

    connectedCallback() {
        super.connectedCallback();
        window.addEventListener('message', this.onWindowMessage);
        window.addEventListener('pointerdown', this.onWindowPointerDown);
        post({ type: 'sidebarReady' });
        listenForForm((form) => { this.form = form; });
    }

    disconnectedCallback() {
        window.removeEventListener('message', this.onWindowMessage);
        window.removeEventListener('pointerdown', this.onWindowPointerDown);
        super.disconnectedCallback();
    }

    onWindowMessage(event) {
        const message = event.data;
        if (message && message.type === 'sidebarState') {
            this.tree = Array.isArray(message.tree) ? message.tree : [];
            this.groupByPatternbook = message.groupByPatternbook !== false;
            this.isScanning = !!message.isScanning;
            this.options = Array.isArray(message.options) ? message.options : [];
            this.hasViewer = message.hasViewer === true;
            const unlisted = new Set();
            const walk = (nodes) => nodes.forEach((one) => {
                if (one.lazyDir) unlisted.add(one.key);
                if (one.children) walk(one.children);
            });
            walk(this.tree);
            this.requestedFolders = new Set([...this.requestedFolders].filter((key) => unlisted.has(key)));
        } else if (message && message.type === 'sidebarReveal' && Array.isArray(message.keys)) {
            this.reveal(message.keys);
        }
    }

    /** Expand the rows `keys`, with no filter hiding them, and scroll the first to the top. */
    async reveal(keys) {
        const overrides = new Map(this.overrides);
        keys.forEach((key) => overrides.set(key, true));
        this.overrides = overrides;
        this.filter = '';
        this.focusedKey = keys[0];
        this.saveState();
        await this.updateComplete;
        const first = this.querySelector(`[data-key="${CSS.escape(keys[0])}"]`);
        if (first) first.scrollIntoView({ block: 'start' });
    }

    onWindowPointerDown(event) {
        if (this.contextMenu.isOpen && !event.target.closest('.ks-menu')) {
            this.closeMenu();
        }
    }

    saveState() {
        if (hostApi && typeof hostApi.setState === 'function') {
            hostApi.setState({
                filter: this.filter,
                overrides: [...this.overrides.entries()],
                selectedKey: this.selectedKey,
                sections: this.sections,
            });
        }
    }

    get statusNodes() {
        return this.tree.filter((node) => STATUS_TYPES.has(node.type));
    }

    get treeNodes() {
        return this.tree.filter((node) => !STATUS_TYPES.has(node.type));
    }

    rows() {
        return visibleRows(this.treeNodes, { overrides: this.overrides, filter: this.filter });
    }

    toggle(key) {
        const row = this.rows().find((one) => one.node.key === key);
        if (!row || !row.isContainer) {
            return;
        }
        const overrides = new Map(this.overrides);
        overrides.set(key, !row.isExpanded);
        this.overrides = overrides;
        this.saveState();
    }

    select(key) {
        this.selectedKey = key;
        this.focusedKey = key;
        post({ type: 'sidebarSelect', key });
        this.saveState();
    }

    activate(row) {
        this.select(row.node.key);
        if (row.isContainer) {
            this.toggle(row.node.key);
        }
        if (row.node.action) {
            post({ type: 'sidebarRun', key: row.node.key });
        }
    }

    runRowAction(node, actionId) {
        this.select(node.key);
        post({ type: 'sidebarRun', key: node.key, actionId });
    }

    openMenu(node, x, y) {
        const items = (node.rowActions || [])
            .filter((id) => ROW_ACTIONS[id])
            .map((id) => ({ id, label: t(ROW_ACTIONS[id].labelKey), icon: ROW_ACTIONS[id].icon }));
        this.select(node.key);
        const opened = this.contextMenu.open({
            x,
            y,
            items,
            onChoose: (id) => this.runRowAction(node, id),
        });
        this.menuState = opened ? this.contextMenu.state : null;
    }

    closeMenu() {
        this.contextMenu.close();
        this.menuState = null;
    }

    onTreeKeyDown(event) {
        if (this.contextMenu.isOpen) {
            if (event.key === 'Escape') {
                event.preventDefault();
                this.closeMenu();
            }
            return;
        }
        const rows = this.rows();
        if ((event.key === 'F10' && event.shiftKey) || event.key === 'ContextMenu') {
            const row = rows.find((one) => one.node.key === this.focusedKey);
            const element = row && this.querySelector(`[data-key="${CSS.escape(row.node.key)}"]`);
            if (row && element) {
                event.preventDefault();
                const box = element.getBoundingClientRect();
                this.openMenu(row.node, box.left + 24, box.bottom);
            }
            return;
        }
        const result = keyAction(rows, this.focusedKey, event.key);
        if (!result) {
            return;
        }
        event.preventDefault();
        if (result.focus) {
            this.focusedKey = result.focus;
        } else if (result.toggle) {
            this.toggle(result.toggle);
        } else if (result.run) {
            const row = rows.find((one) => one.node.key === result.run);
            if (row) {
                this.activate(row);
            }
        }
    }

    onFilterInput(event) {
        this.filter = event.target.value;
        this.saveState();
    }

    onFilterKeyDown(event) {
        if (event.key === 'Escape' && this.filter) {
            event.preventDefault();
            this.clearFilter();
        } else if (event.key === 'ArrowDown') {
            event.preventDefault();
            const rows = this.rows();
            if (rows.length > 0) {
                this.focusedKey = rows[0].node.key;
                this.querySelector('.ks-tree').focus();
            }
        }
    }

    clearFilter() {
        this.filter = '';
        this.saveState();
        this.querySelector('.ks-filter input').focus();
    }

    collapseAll() {
        this.overrides = collapseAll(this.treeNodes);
        this.saveState();
    }

    updated() {
        // An open folder that isn't listed yet is asked for, however it came to be open.
        for (const row of this.rows()) {
            if (row.isExpanded && row.node.lazyDir && !this.requestedFolders.has(row.node.key)) {
                this.requestedFolders.add(row.node.key);
                post({ type: 'sidebarExpand', key: row.node.key });
            }
        }
        if (this.menuState) {
            const menu = this.querySelector('.ks-menu');
            if (menu) {
                const at = menuPosition(
                    { x: this.menuState.x, y: this.menuState.y },
                    { width: menu.offsetWidth, height: menu.offsetHeight },
                    { width: window.innerWidth, height: window.innerHeight },
                );
                menu.style.left = `${at.x}px`;
                menu.style.top = `${at.y}px`;
            }
        }
        const focused = this.focusedKey && this.querySelector(`[data-key="${CSS.escape(this.focusedKey)}"]`);
        if (focused && this.querySelector('.ks-tree') === document.activeElement) {
            focused.scrollIntoView({ block: 'nearest' });
        }
    }

    /** A titled section above the tree, opened and closed from its title. */
    renderSection(id, title, body) {
        const open = this.sections[id] === true;
        return html`
            <section class="ks-section ${open ? 'is-open' : ''}" data-section=${id}>
                <button class="ks-section-header" aria-expanded=${String(open)}
                    @click=${() => { this.sections = { ...this.sections, [id]: !open }; this.saveState(); }}>
                    <span class="codicon ${open ? 'codicon-chevron-down' : 'codicon-chevron-right'}"></span>
                    <span class="ks-section-title">${title}</span>
                </button>
                ${open ? body : nothing}
            </section>`;
    }

    renderKigumiOptions() {
        return html`
            <div class="ks-options">
                ${this.options.map((option) => this.renderOption(option))}
                <button class="ks-more-options" type="button" ?disabled=${!this.hasViewer}
                    @click=${() => post({ type: 'sidebarMoreOptions' })}>
                    ${t(this.hasViewer ? 'sidebar.options.more' : 'sidebar.options.moreNeedsFrame')}
                </button>
            </div>`;
    }

    renderOption(option) {
        return html`
            <label class="ks-option">
                <input type="checkbox" data-option=${option.key} .checked=${option.value === true}
                    @change=${(event) => post({ type: 'sidebarSetOption', key: option.key, value: event.target.checked })}>
                <span>${t(option.labelKey)}</span>
            </label>`;
    }

    renderStatus() {
        return html`
            <div class="ks-status">
                ${this.statusNodes.map((node) => {
                    const body = html`
                        ${icon(node.icon, node.spin)}
                        <span class="ks-status-text">
                            <span class="ks-status-label">${node.label}</span>
                            ${node.description ? html`<span class="ks-description">${node.description}</span>` : nothing}
                        </span>`;
                    return node.action
                        ? html`<button class="ks-status-row ks-status-action ${node.nested ? 'is-nested' : ''}" title=${node.tooltip || node.label}
                            @click=${() => post({ type: 'sidebarRun', key: node.key })}>${body}</button>`
                        : html`<div class="ks-status-row" title=${node.tooltip || node.label}>${body}</div>`;
                })}
            </div>`;
    }

    renderToolbar() {
        return html`
            <div class="ks-toolbar">
                <label class="ks-filter">
                    ${icon('filter')}
                    <input type="search" .value=${this.filter} placeholder=${t('sidebar.ui.filterPlaceholder')}
                        aria-label=${t('sidebar.ui.filterPlaceholder')}
                        @input=${this.onFilterInput} @keydown=${this.onFilterKeyDown}>
                    ${this.filter ? html`<button class="ks-icon-button" title=${t('sidebar.ui.clearFilter')}
                        aria-label=${t('sidebar.ui.clearFilter')} @click=${this.clearFilter}>${icon('close')}</button>` : nothing}
                </label>
                <button class="ks-icon-button ${this.groupByPatternbook ? 'is-on' : ''}"
                    title=${t('sidebar.ui.groupByPatternbook')} aria-label=${t('sidebar.ui.groupByPatternbook')}
                    aria-pressed=${this.groupByPatternbook ? 'true' : 'false'}
                    @click=${() => post({ type: 'sidebarToggleGroup' })}>${icon('list-tree')}</button>
                <button class="ks-icon-button" title=${t('sidebar.ui.collapseAll')} aria-label=${t('sidebar.ui.collapseAll')}
                    @click=${this.collapseAll}>${icon('collapse-all')}</button>
                <button class="ks-icon-button" title=${t('sidebar.ui.refresh')} aria-label=${t('sidebar.ui.refresh')}
                    ?disabled=${this.isScanning}
                    @click=${() => post({ type: 'sidebarRefresh' })}>${icon('refresh', this.isScanning)}</button>
            </div>`;
    }

    renderRow(row, index) {
        const { node } = row;
        const [before, match, after] = highlightParts(node.label, this.filter);
        const inlineActions = (node.rowActions || []).filter((id) => ROW_ACTIONS[id] && ROW_ACTIONS[id].inline);
        const classes = [
            'ks-row',
            node.key === this.selectedKey ? 'is-selected' : '',
            node.key === this.focusedKey ? 'is-focused' : '',
            node.type === 'placeholder' || node.type === 'loading' ? 'is-muted' : '',
        ].join(' ');
        return html`
            <div class=${classes} id=${`ks-row-${index}`} data-key=${node.key} role="treeitem"
                aria-level=${row.depth + 1} aria-selected=${node.key === this.selectedKey ? 'true' : 'false'}
                aria-expanded=${row.isContainer ? String(row.isExpanded) : nothing}
                .style=${`--ks-depth: ${row.depth}`} title=${node.tooltip || node.label}
                @click=${() => this.activate(row)}
                @contextmenu=${(event) => { event.preventDefault(); this.openMenu(node, event.clientX, event.clientY); }}>
                <span class="ks-twistie codicon ${row.isContainer ? (row.isExpanded ? 'codicon-chevron-down' : 'codicon-chevron-right') : 'codicon-blank'}"
                    @click=${(event) => { event.stopPropagation(); this.select(node.key); this.toggle(node.key); }}></span>
                ${icon(node.icon, node.spin)}
                <span class="ks-label">${before}${match ? html`<mark>${match}</mark>` : nothing}${after}</span>
                ${node.description ? html`<span class="ks-description">${node.description}</span>` : nothing}
                ${inlineActions.length > 0 ? html`
                    <span class="ks-row-actions">
                        ${inlineActions.map((id) => html`
                            <button class="ks-icon-button" tabindex="-1" title=${t(ROW_ACTIONS[id].labelKey)}
                                aria-label=${t(ROW_ACTIONS[id].labelKey)}
                                @click=${(event) => { event.stopPropagation(); this.runRowAction(node, id); }}>${icon(ROW_ACTIONS[id].icon)}</button>`)}
                    </span>` : nothing}
            </div>`;
    }

    renderMenu() {
        if (!this.menuState) {
            return nothing;
        }
        return html`
            <div class="ks-menu" role="menu">
                ${this.menuState.items.map((item) => html`
                    <button class="ks-menu-item" role="menuitem"
                        @click=${(event) => { this.contextMenu.choose(item.id, event); this.menuState = null; }}>
                        ${icon(item.icon)}<span>${item.label}</span>
                    </button>`)}
            </div>`;
    }

    /** A row chosen on the phone menu: open it, and close the menu if it opens something. */
    phoneOpen(node) {
        if (node.action) {
            post({ type: 'sidebarRun', key: node.key });
            post({ type: SHELL_UI.closeMenu });
        }
    }

    renderPhoneButton(label, iconName, onClick, className = '') {
        return html`<button class="ks-phone-button ${className}" type="button" @click=${onClick}>
            ${icon(iconName)}<span>${label}</span></button>`;
    }

    renderPhoneHome() {
        const top = (key) => this.tree.find((node) => node.key === key) || null;
        const framesRoot = top('frames-root');
        const frames = framesRoot ? (framesRoot.children || []).filter((node) => node.type === 'frameFile') : [];
        const closeProject = this.statusNodes.find((node) => node.type === 'closeProjectAction');
        return html`
            <div class="ks-phone">
                ${framesRoot ? html`
                    <div class="ks-phone-heading">${framesRoot.label}</div>
                    ${this.renderPhoneList(frames.slice(0, PHONE_FRAMES_SHOWN), html`
                        ${frames.length > PHONE_FRAMES_SHOWN
                            ? this.renderPhoneLink(t('sidebar.phone.moreFrames', { count: frames.length - PHONE_FRAMES_SHOWN }),
                                'ellipsis', () => { this.phonePage = 'frames'; })
                            : nothing}
                        ${this.renderPhoneLink(t('sidebar.phone.newFrame'), 'sparkle',
                            () => post({ type: SHELL_UI.agentDraft, text: t('sidebar.phone.newFramePrompt') }), 'new-frame')}`)}`
                : nothing}
                <div class="ks-phone-heading">${t('sidebar.phone.browse')}</div>
                <ul class="ks-phone-list">
                    ${top('example-frames-root')
                        ? this.renderPhoneLink(t('sidebar.exampleFrames'), 'symbol-folder', () => { this.phonePage = 'examples'; })
                        : nothing}
                    ${top('patterns-root')
                        ? this.renderPhoneLink(t('sidebar.patterns'), 'book', () => { this.phonePage = 'patterns'; })
                        : nothing}
                </ul>
                ${closeProject ? html`
                    <div class="ks-phone-heading"></div>
                    ${this.renderPhoneButton(closeProject.label, closeProject.icon, () => this.phoneOpen(closeProject), 'is-quiet')}`
                : nothing}
            </div>`;
    }

    renderPhoneRow({ node, depth, isContainer, isExpanded }) {
        const toggle = () => {
            this.overrides = new Map(this.overrides).set(node.key, !isExpanded);
            this.saveState();
        };
        const chevron = icon(isExpanded ? 'chevron-down' : 'chevron-right');
        const label = html`${icon(node.icon)}<span class="ks-label">${node.label}</span>`;
        return html`<li .style=${`--ks-depth: ${depth}`}>
            ${isContainer ? html`
                <button type="button" aria-label=${node.label} aria-expanded=${String(isExpanded)}
                    data-key=${node.key} @click=${toggle}>${chevron}${node.action ? nothing : label}</button>` : nothing}
            ${node.action ? html`<button type="button" class="is-open" data-key=${node.key}
                @click=${() => this.phoneOpen(node)}>${label}${icon('chevron-right')}</button>` : nothing}
            ${!isContainer && !node.action ? html`<span class="ks-description">${node.label}</span>` : nothing}
        </li>`;
    }

    /** A row of the phone menu's list that opens a page of it, with the same › as a frame. */
    renderPhoneLink(label, iconName, onClick, key = '') {
        return html`<li><button type="button" class="ks-phone-button is-open" data-key=${key} @click=${onClick}>
            ${icon(iconName)}<span class="ks-label">${label}</span>${icon('chevron-right')}</button></li>`;
    }

    /** Rows of the tree as a list; `extra`, a last row after them. */
    renderPhoneList(nodes, extra = nothing) {
        const rows = visibleRows(nodes, { overrides: this.overrides });
        return html`<ul class="ks-phone-list">${rows.map((row) => this.renderPhoneRow(row))}${extra}</ul>`;
    }

    renderPhonePage(page) {
        const root = this.tree.find((node) => node.key === PHONE_PAGES[page]);
        const children = (root?.children || []).filter((node) => node.type !== 'newFrameAction');
        return html`
            <div class="ks-phone">
                ${this.renderPhoneButton(t('sidebar.phone.back'), 'arrow-left', () => { this.phonePage = 'home'; }, 'is-quiet')}
                <div class="ks-phone-heading">${root ? root.label : ''}</div>
                ${this.renderPhoneList(children)}
            </div>`;
    }

    render() {
        if (this.form === 'phone') {
            return this.phonePage === 'home' || !PHONE_PAGES[this.phonePage]
                ? this.renderPhoneHome() : this.renderPhonePage(this.phonePage);
        }
        const rows = this.rows();
        const focusedIndex = rows.findIndex((row) => row.node.key === this.focusedKey);
        return html`
            ${this.renderSection('status', t('sidebar.section.projectStatus'), this.renderStatus())}
            ${this.renderSection('options', t('sidebar.section.options'), this.renderKigumiOptions())}
            ${this.renderToolbar()}
            <div class="ks-tree" role="tree" tabindex="0" aria-label=${t('sidebar.ui.treeLabel')}
                aria-activedescendant=${focusedIndex === -1 ? nothing : `ks-row-${focusedIndex}`}
                @keydown=${this.onTreeKeyDown}
                @focus=${() => { if (focusedIndex === -1 && rows.length > 0) this.focusedKey = rows[0].node.key; }}>
                ${rows.map((row, index) => this.renderRow(row, index))}
                ${this.filter && rows.length === 0
                    ? html`<div class="ks-empty">${t('sidebar.ui.noMatches', { filter: this.filter })}</div>`
                    : nothing}
            </div>
            ${this.renderMenu()}`;
    }
}

customElements.define('kigumi-sidebar', KigumiSidebar);
