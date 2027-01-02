// The panel's settings row (Agent Settings and MCP: the Kigumi account, the MCP server, the built-in agent on or off,
// how freely it changes things, tools always allowed, the longest step, opening at startup, the key,
// how long the saved session is kept), the banner saying plan mode is on, and
// the permission menu under the box.
import { t } from './i18n.js';

function size(bytes) {
    if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

const el = (tag, className, textContent) => Object.assign(document.createElement(tag), className ? { className } : {},
    textContent !== undefined ? { textContent } : {});

export class Menus {
    /** `saved` and `save` keep whether the settings row is open, across reloads. */
    constructor(elements, { post, saved = {}, save = () => {} }) {
        Object.assign(this, elements, { post, save });
        const { settingsToggle, settingsCollapse, startupToggle, outputLimit, retention, keyInput,
            mcpToggle, agentToggle, clearButton, permissionSelect } = elements;
        this.modeRadios = [...this.settingsMenu.querySelectorAll('input[name="permission-mode"]')];
        this.allowedTools = [];
        this.agentOn = true;
        this.rowOpen = saved.settingsOpen === true;
        const setOpen = (open) => {
            this.rowOpen = open;
            this.save({ settingsOpen: open });
            this.showRow();
        };
        settingsToggle.addEventListener('click', () => setOpen(!this.rowOpen));
        // At the bottom too: once the settings are open, their top can be a long way up.
        settingsCollapse.addEventListener('click', () => {
            setOpen(false);
            settingsToggle.scrollIntoView({ block: 'nearest' });
        });
        const setSetting = (key, value) => post({ type: 'agent:setSetting', key, value });
        for (const radio of this.modeRadios) radio.addEventListener('change', () => setSetting('agent.permissionMode', radio.value));
        permissionSelect.addEventListener('change', () => setSetting('agent.permissionMode', permissionSelect.value));
        startupToggle.addEventListener('change', () => setSetting('agent.showOnStartup', startupToggle.checked));
        outputLimit.addEventListener('change', () => setSetting('agent.maxOutputTokens', Number(outputLimit.value)));
        retention.addEventListener('change', () => setSetting('agent.conversationRetentionDays', Number(retention.value)));
        this.mcpPromptsToggle.addEventListener('change', () => setSetting('mcp.prompts', this.mcpPromptsToggle.checked));
        mcpToggle.addEventListener('change', () => setSetting('mcp.enabled', mcpToggle.checked));
        agentToggle.addEventListener('change', () => setSetting('agent.enabled', agentToggle.checked));
        this.accountSignOut.addEventListener('click', () => post({ type: 'agent:signOut' }));
        clearButton.addEventListener('click', () => {
            if (window.confirm(t('agent.settings.clearConfirm'))) post({ type: 'agent:clearConversations' });
        });
        // A key typed here is sent once, on Enter or leaving the box, and the box empties again.
        const sendKey = () => {
            if (!keyInput.value.trim()) return;
            setSetting('agent.openrouterApiKey', keyInput.value.trim());
            keyInput.value = '';
        };
        keyInput.addEventListener('change', sendKey);
        keyInput.addEventListener('keydown', (event) => { if (event.key === 'Enter') sendKey(); });
        this.showRow();
    }

    /** Open or close the settings row; with the agent off it stays open, being all there is. */
    showRow() {
        const open = this.rowOpen || !this.agentOn;
        this.settingsMenu.hidden = !open;
        // What to do with a copied setup was for then: closing the settings puts it away.
        if (!open) for (const next of this.mcpDetails.querySelectorAll('.mcp-next')) next.hidden = true;
        // With the agent off there is nothing to collapse to.
        this.settingsCollapse.hidden = !this.agentOn;
        this.settingsToggle.setAttribute('aria-expanded', String(open));
        const chevron = this.settingsToggle.querySelector('.codicon');
        chevron.classList.toggle('codicon-chevron-down', open);
        chevron.classList.toggle('codicon-chevron-right', !open);
    }

    showSettings(settings, conversationBytes) {
        this.agentOn = settings['agent.enabled'] === true;
        document.body.classList.toggle('agent-off', !this.agentOn);
        this.agentToggle.checked = this.agentOn;
        this.mcpToggle.checked = settings['mcp.enabled'] === true;
        this.mcpPromptsToggle.checked = settings['mcp.prompts'] === true;
        this.showMcpPrompts();
        this.agentSettings.hidden = !this.agentOn;
        this.showRow();
        const mode = settings['agent.permissionMode'] || 'auto';
        for (const radio of this.modeRadios) radio.checked = radio.value === mode;
        this.permissionSelect.value = mode;
        this.startupToggle.checked = settings['agent.showOnStartup'] !== false;
        this.outputLimit.value = String(settings['agent.maxOutputTokens'] ?? 32000);
        this.retention.value = String(settings['agent.conversationRetentionDays'] ?? 30);
        this.usage.textContent = typeof conversationBytes === 'number' && conversationBytes > 0
            ? t('agent.settings.usage', { size: size(conversationBytes) }) : '';
        this.clearButton.hidden = !(conversationBytes > 0);
        const hasKey = settings['agent.openrouterApiKey'] === true;
        this.keyNote.replaceChildren(document.createTextNode(hasKey ? t('agent.settings.openrouterKey.saved') : t('agent.settings.openrouterKey.none')));
        if (hasKey) {
            const clear = el('button', 'link-btn', t('agent.settings.openrouterKey.clear'));
            clear.addEventListener('click', () => this.post({ type: 'agent:setSetting', key: 'agent.openrouterApiKey', value: '' }));
            this.keyNote.append(' ', clear);
        }
        // Whether it asks is shown under the box; plan mode, which refuses edits, also up here.
        const planning = settings['agent.planMode'] === true;
        this.banner.hidden = !this.agentOn || !planning;
        this.banner.textContent = planning ? t('agent.banner.plan') : '';
        this.banner.classList.toggle('is-plan', planning);
        // Tools allowed for good from a permission card, each with a way to take it back.
        this.allowedTools = settings['agent.alwaysAllow'] || [];
        const hint = this.allowedTools.length ? [el('div', 'settings-hint', t('agent.settings.alwaysAllowed'))] : [];
        this.alwaysAllowed.replaceChildren(...hint, ...this.allowedTools.map((name) => {
            const chip = el('span', 'allowed-tool', name);
            const remove = Object.assign(el('button', '', '×'), { type: 'button', title: t('agent.settings.askAgain', { tool: name }) });
            remove.addEventListener('click', () => this.post({ type: 'agent:setSetting', key: 'agent.alwaysAllow',
                value: this.allowedTools.filter((tool) => tool !== name) }));
            chip.appendChild(remove);
            return chip;
        }));
    }

    /** The Kigumi account, where the app has one: who is signed in, or the ways to sign in. */
    showAccount(account) {
        this.accountSettings.hidden = !account.configured;
        this.accountStatus.textContent = account.signedIn ? account.email || t('agent.route.signedIn') : t('agent.account.signedOut');
        this.accountSignOut.hidden = !account.signedIn;
        this.accountSignIn.hidden = Boolean(account.signedIn);
        this.showAccountError('');
    }

    showAccountError(text) {
        this.accountError.textContent = text;
        this.accountError.hidden = !text;
    }

    /** Whether prompts made in the views go to the agent over MCP, and whether it is listening. */
    showMcpPrompts() {
        const state = this.mcpState;
        const prompts = state && state.enabled ? state.prompts : null;
        this.mcpPrompts.hidden = !prompts;
        if (!prompts) return;
        this.mcpPromptsNote.hidden = !this.mcpPromptsToggle.checked;
        this.mcpPromptsNote.textContent = [
            t(prompts.listening ? 'agent.mcp.prompts.listening' : 'agent.mcp.prompts.notListening'),
            prompts.waiting ? t('agent.mcp.prompts.waiting', { count: prompts.waiting }) : '',
        ].filter(Boolean).join(' ');
    }

    /** The MCP server, where the host runs one: whether it serves, the setups to copy, who is connected. */
    showMcp(state, { signedIn = true } = {}) {
        this.mcpSettings.hidden = !state;
        this.mcpState = state;
        this.showMcpPrompts();
        if (!state) return;
        this.mcpDetails.hidden = !state.enabled;
        if (!state.enabled) return this.mcpDetails.replaceChildren();
        if (!signedIn && document.body.classList.contains('host-web')) {
            return this.mcpDetails.replaceChildren(el('div', 'settings-hint-block', t('agent.mcp.signIn')));
        }
        if (!state.running) {
            return this.mcpDetails.replaceChildren(el('div', 'settings-hint-block', state.error || t('agent.mcp.starting')));
        }
        if (state.shared) return this.mcpDetails.replaceChildren(...this.sharedMcp(state));
        const clients = state.clients || [];
        const count = clients.length === 0 ? t('agent.mcp.agents.none')
            : clients.length === 1 ? t('agent.mcp.agents.one') : t('agent.mcp.agents.many', { count: clients.length });
        const agents = el('div', 'settings-hint-block', count);
        agents.title = clients.map((client) => client.name || client.id || '').join(', ');
        const serving = el('div', 'settings-hint-block mcp-url', t('agent.mcp.serving'));
        serving.title = state.url;
        this.mcpDetails.replaceChildren(serving, ...this.mcpSetups(state.setups), agents);
    }

    /** Return the buttons that copy each of `setups`, and the note on what to do with the one just copied. */
    mcpSetups(setups = [], { strings = 'agent.mcp.next', ...options } = {}) {
        const next = el('div', 'settings-hint-block mcp-next');
        next.hidden = true;
        const copy = (client) => {
            this.post({ type: 'agent:copyMcpSetup', client, ...options });
            next.textContent = t(`${strings}.${client}`);
            next.hidden = false;
        };
        const all = Object.assign(el('button', 'mcp-setup-all', t('agent.mcp.copyAll')), { type: 'button' });
        all.addEventListener('click', () => copy('all'));
        const each = el('div', 'mcp-setups');
        each.append(...setups.map((setup) => {
            const button = Object.assign(el('button', 'mcp-setup', setup.label), { type: 'button' });
            button.dataset.client = setup.id;
            button.addEventListener('click', () => copy(setup.id));
            return button;
        }));
        return [all, el('div', 'settings-hint-block', t('agent.mcp.copyFor')), each, next];
    }

    /** Return the setup for the address all the account's tabs share, its agents, and this tab's own address, folded. */
    sharedMcp({ shared, setups }) {
        const signInSetups = setups.map((setup) => (setup.id === 'url' ? { ...setup, label: 'URL' } : setup));
        const agents = el('div', 'mcp-agents');
        agents.append(...shared.agents.map(({ id, name }) => {
            const row = el('div', 'mcp-agent');
            const button = Object.assign(el('button', 'mcp-setup', t('agent.mcp.disconnect')), { type: 'button' });
            button.setAttribute('aria-label', t('agent.mcp.disconnectNamed', { name }));
            button.addEventListener('click', () => {
                button.disabled = true;
                this.post({ type: 'agent:disconnectMcpAgent', id });
            });
            row.append(el('span', 'mcp-agent-name', name), button);
            return row;
        }));
        if (!shared.agents.length) agents.append(el('div', 'settings-hint-block', t('agent.mcp.allowed.none')));
        const own = el('details', 'mcp-own');
        own.open = this.ownAddressOpen === true;
        own.addEventListener('toggle', () => { this.ownAddressOpen = own.open; });
        own.append(el('summary', null, t('agent.mcp.own')), el('div', 'settings-hint-block', t('agent.mcp.own.note')),
            ...this.mcpSetups(setups, { ownAddress: true }));
        return [el('div', 'settings-hint-block', t('agent.mcp.shared.note')), el('code', 'mcp-url', shared.url),
            ...this.mcpSetups(signInSetups, { strings: 'agent.mcp.sharedNext' }),
            el('div', 'settings-subheading', t('agent.mcp.allowed')), agents, own];
    }

}
