// The agent panel's page: the conversation as it streams in, and the controls around it. The
// conversation itself lives in the app (agent/agent-session.js); this only draws it and sends what
// the user does. Messages each way are listed in protocol.js; HANDLERS handles each one the session sends.
import { setStrings, t, textOf, translatePage } from './i18n.js';
import { SHELL_UI, listenForForm } from '../shell-ui.js';
import { Conversation } from './conversation.js';
import { Composer } from './composer.js';
import { Menus } from './menus.js';
import { Status } from './status.js';

const vscode = window.acquireVsCodeApi();
const post = (message) => vscode.postMessage(message);
const $ = (id) => document.getElementById(id);

let busy = false;

const status = new Status({
    activity: $('activity'), activityLabel: $('activity-label'), modelSelect: $('model-select'),
    routeNote: $('route-note'), contextMeter: $('context-meter'), todos: $('todos'),
}, { post });
const conversation = new Conversation($('messages'), {
    post, setActivity: (label) => status.setActivity(label), scrollDown: $('scroll-down'),
});
const composer = new Composer({
    input: $('prompt-input'), sendButton: $('send-btn'), attachments: $('attachments'), mentions: $('mentions'), planSelect: $('plan-select'),
}, { post, isBusy: () => busy, canSend: () => {
    if (!document.body.classList.contains('needs-sign-in')) return true;
    openSheet();
    $('prompt-sign-in').hidden = false;
    return false;
}, onSent: (text, imageUrls) => {
    status.hideFinishedTodos();
    conversation.userBubble(text, { imageUrls });
} });
const menus = new Menus({
    settingsToggle: $('settings-toggle'), settingsCollapse: $('settings-collapse'), settingsMenu: $('settings-menu'),
    alwaysAllowed: $('always-allowed'), startupToggle: $('setting-startup'), outputLimit: $('setting-output-limit'),
    retention: $('setting-retention'), usage: $('conversation-usage'), clearButton: $('clear-conversations'),
    accountSettings: $('account-settings'), accountStatus: $('account-status'), accountSignIn: $('account-sign-in'),
    accountSignOut: $('account-sign-out'), accountError: $('account-error'),
    mcpSettings: $('mcp-settings'), mcpToggle: $('setting-mcp'), mcpDetails: $('mcp-details'),
    mcpPrompts: $('mcp-prompts'), mcpPromptsToggle: $('setting-mcp-prompts'), mcpPromptsNote: $('mcp-prompts-note'),
    agentToggle: $('setting-agent-enabled'), agentSettings: $('agent-settings'),
    keyInput: $('setting-openrouter-key'), keyNote: $('setting-openrouter-key-note'), banner: $('bypass-banner'),
    permissionSelect: $('permission-select'),
}, {
    post,
    saved: vscode.getState() || {},
    save: (values) => vscode.setState({ ...(vscode.getState() || {}), ...values }),
});
let mcpState = null;
let signedIn = false;
let via = null; // how requests go: through the backend on the signed-in account, or to OpenRouter on a key

function reset() {
    conversation.reset();
    status.showTodos([]);
    status.clearContext();
    composer.forgetFiles();
}

// One session per project: resetting it deletes what the agent knows of the conversation.
$('btn-reset').addEventListener('click', () => {
    if (!window.confirm(t('agent.reset.confirm'))) return;
    post({ type: 'agent:resetSession' });
    reset();
});
// In the browser version the panel says how the agent can be run there (agent.html, .web-agent-notice).
if (new URLSearchParams(location.search).get('host') === 'web') document.body.classList.add('host-web');

document.addEventListener('click', (event) => {
    const chip = event.target.closest('.suggestion-chip');
    if (!chip) return;
    if (chip.classList.contains('sign-in-chip')) post({ type: 'agent:signIn', provider: chip.dataset.provider });
    else composer.send(chip.querySelector('.suggestion-text').textContent);
});

// A reopened conversation: drawn again from what the panel showed.
function replay(events) {
    reset();
    for (const event of events) handle(event);
    conversation.settle();
}

/** What to do with each message the session sends (protocol.js SESSION_TO_PANEL). */
const HANDLERS = {
    'agent:state': (message) => {
        setStrings(message.strings);
        translatePage();
        menus.showSettings(message.settings || {}, message.conversationBytes);
        composer.setPlanMode((message.settings || {})['agent.planMode'] === true);
        status.showModels(message.models || [], message.model);
        status.showRoute(message.via, message.account || { configured: false });
        menus.showAccount(message.account || { configured: false });
        if (!document.body.classList.contains('needs-sign-in')) $('prompt-sign-in').hidden = true;
        signedIn = Boolean(message.account && message.account.signedIn);
        via = message.via;
        menus.showMcp(mcpState, { signedIn });
    },
    'agent:mcp': (message) => {
        mcpState = message.state || null;
        // Where there is an MCP server, the welcome points up to it.
        document.body.classList.toggle('has-mcp', Boolean(mcpState));
        menus.showMcp(mcpState, { signedIn });
    },
    'agent:busy': (message) => {
        busy = Boolean(message.busy);
        composer.setBusy(busy);
        status.setBusy(busy);
        if (!busy) conversation.endThinking();
    },
    'agent:replay': (message) => replay(message.events || []),
    'agent:context': (message) => status.showContext(message),
    'agent:text': (message) => conversation.appendText(message.text || ''),
    'agent:reasoning': (message) => conversation.appendReasoning(message.text || ''),
    'agent:notice': (message) => conversation.note(textOf(message.key, message.params, message.text || '')),
    'agent:tool': (message) => conversation.addTool(message.id, message.name || 'tool', message.input),
    'agent:toolResult': (message) => conversation.finishTool(message.id, message.isError, message.text),
    'agent:toolImages': (message) => conversation.showToolImages(message.id, message.before, message.after),
    'agent:permission': (message) => conversation.askPermission(message.requestId, message.toolName || 'tool', message.input || {}),
    'agent:done': (message) => conversation.done({ ...message, error: textOf(message.errorKey, null, message.error),
        outOfTokens: message.errorKey === 'agent.error.noCredit' && via === 'backend' && document.body.classList.contains('host-web') }),
    'agent:error': (message) => {
        const text = textOf(message.key, message.params, message.message || t('agent.failed'));
        if (message.key === 'agent.error.signIn') menus.showAccountError(text);
        conversation.error(text);
    },
    'agent:userMessage': (message) => {
        status.hideFinishedTodos();
        conversation.userBubble(message.text || '', {
            imageUrls: (message.pictures || []).map((one) => `data:${one.mediaType || 'image/png'};base64,${one.data}`),
            imageCount: message.images || 0, about: message.about || null,
        });
    },
    'agent:todos': (message) => status.showTodos(message.items || []),
    'agent:files': (message) => composer.setFiles(message.files || []),
    'agent:queued': (message) => conversation.showQueued(message.id, message.text || ''),
    'agent:dequeued': (message) => conversation.dropQueued(message.id),
    'agent:checkpoint': (message) => conversation.showCheckpoint(message.turn, message.files || []),
    'agent:restored': (message) => conversation.showRestored(message.turn),
    'agent:restoreConflict': (message) => conversation.showRestoreConflict(message.turn, message.files || []),
};

function handle(message) {
    const handler = HANDLERS[message.type];
    if (handler) handler(message);
}

window.addEventListener('message', (event) => {
    const message = event.data;
    if (message && message.type === SHELL_UI.agentSheet) {
        document.body.classList.toggle('is-sheet-open', message.expanded === true);
        if (message.expanded === true) conversation.laidOut();
        // Left focused, the text box would open the sheet again when the page next gets focus.
        if (message.expanded !== true && document.activeElement) document.activeElement.blur();
    } else if (message && message.type === SHELL_UI.agentDraft) {
        // A prompt to finish: put in an empty box, leaving a draft the user already has (or, with `append`, after it).
        const input = $('prompt-input');
        if (!input.value.trim()) input.value = message.text;
        else if (message.append) input.value = `${input.value.trimEnd()}\n${message.text}`;
        input.focus();
        input.setSelectionRange(input.value.length, input.value.length);
        if (message.signIn && document.body.classList.contains('needs-sign-in')) {
            openSheet();
            $('prompt-sign-in').hidden = false;
        }
    } else if (message && message.type === SHELL_UI.agentOpen) {
        openSheet();
    } else if (message && typeof message.type === 'string') {
        handle(message);
    }
});

// On a phone the panel is a sheet along the bottom (webview/shell/phone-layout.js): folded, just the
// text box; a tap on it, or on the bar while the agent is off, opens it.
listenForForm((form) => {
    document.body.classList.toggle('is-phone', form === 'phone');
    // Shorter, for the folded sheet; kept when the page is translated again.
    if (form === 'phone') {
        $('prompt-input').dataset.i18nPlaceholder = 'agent.phone.placeholder';
        $('prompt-input').placeholder = t('agent.phone.placeholder');
    }
});
function openSheet() {
    if (document.body.classList.contains('is-phone') && !document.body.classList.contains('is-sheet-open')) {
        post({ type: SHELL_UI.agentExpand });
    }
}
$('prompt-input').addEventListener('focus', openSheet);
$('prompt-input').addEventListener('pointerdown', openSheet);
$('phone-agent-bar').addEventListener('click', openSheet);
$('phone-collapse').addEventListener('click', () => post({ type: SHELL_UI.agentCollapse }));

post({ type: 'agent:ready' });
