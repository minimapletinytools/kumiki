/**
 * Loads the agent panel page in a hidden Electron window, served as the app serves it, plays its
 * session, and uses its controls. Prints one JSON line: the page's errors and what each control
 * posted. Run by __tests__/agent-panel.test.js.
 */

const fs = require('fs');
const path = require('path');
const { app, BrowserWindow, Menu, protocol } = require('electron');

const WEBVIEW = path.join(__dirname, '..', '..', 'webview');
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.ttf': 'font/ttf', '.svg': 'image/svg+xml' };

protocol.registerSchemesAsPrivileged([{ scheme: 'kigumi', privileges: { standard: true, secure: true, supportFetchAPI: true } }]);

const STATE = {
    type: 'agent:state', model: 'm1', via: 'openrouter', account: { configured: false }, strings: { 'agent.mcp.serving': 'Now serving', 'agent.context.images': 'Images: {count}', 'agent.tool.say.check_frame': 'Building {target} to check it' }, conversationBytes: 2048,
    models: [{ id: 'm1', label: 'Model one' }, { id: 'm2', label: 'Model two' }],
    settings: { 'agent.enabled': true, 'mcp.enabled': true, 'agent.conversationRetentionDays': 30,
        'agent.permissionMode': 'ask', 'agent.alwaysAllow': [], 'agent.showOnStartup': true, 'agent.planMode': false,
        'agent.maxOutputTokens': 16000 },
};
const MCP = { type: 'agent:mcp', state: { enabled: true, running: true, url: 'http://127.0.0.1:7345/mcp', error: null,
    clients: [{ name: 'smoke-agent' }], setups: [{ id: 'claude-code', label: 'Claude Code' }] } };

app.whenReady().then(async () => {
    protocol.handle('kigumi', (request) => {
        const file = path.join(WEBVIEW, ...new URL(request.url).pathname.split('/').slice(2).map(decodeURIComponent));
        if (!file.startsWith(WEBVIEW) || !fs.existsSync(file)) return new Response('not found', { status: 404 });
        return new Response(fs.readFileSync(file), { headers: { 'content-type': TYPES[path.extname(file)] || 'application/octet-stream' } });
    });
    // On Linux a menu bar comes late and makes the page shorter in the middle of a check.
    Menu.setApplicationMenu(null);
    const errors = [];
    // Offscreen, it keeps drawing though hidden: size changes and scrolls are only told to a page being drawn.
    const window = new BrowserWindow({ show: false, webPreferences: { offscreen: true, contextIsolation: false, preload: path.join(__dirname, 'preload.js') } });
    window.webContents.on('console-message', (event, level, message) => {
        const severity = event.level !== undefined ? event.level : level;
        if (severity === 'error' || severity === 3) errors.push(event.message !== undefined ? event.message : message);
    });
    const run = (code) => window.webContents.executeJavaScript(code);
    const send = (message) => run(`window.postMessage(${JSON.stringify(message)}, '*')`);
    /** The first message the page posted of `type` since `from`, waiting up to two seconds; or null. */
    const posted = async (type, from = 0) => {
        for (let waited = 0; waited < 2000; waited += 50) {
            const found = (await run('window.__posted')).slice(from).find((message) => message.type === type);
            if (found) return found;
            await new Promise((resolve) => setTimeout(resolve, 50));
        }
        return null;
    };
    const count = () => run('window.__posted.length');
    const result = { errors };
    try {
        await window.loadURL('kigumi://app/webview/agent/agent.html');
        result.ready = Boolean(await posted('agent:ready'));
        await send(STATE);

        // Read before trying it: sending clears the welcome.
        result.triedShown = await run(`document.querySelector('.suggestion-chip.is-try .suggestion-text').textContent`);
        result.examples = await run(`[...document.querySelectorAll('.suggestion-example')].map((one) => one.tagName)`);
        let from = await count();
        await run(`document.querySelector('.suggestion-chip.is-try').click()`);
        result.tried = await posted('agent:prompt', from);
        await send({ type: 'agent:replay', events: [] });

        from = await count();
        await run(`(() => {
            const input = document.getElementById('prompt-input');
            input.value = 'make it taller';
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true }));
        })()`);
        result.prompt = await posted('agent:prompt', from);

        from = await count();
        await run(`(() => {
            document.getElementById('settings-toggle').click();
            const auto = document.querySelector('input[name="permission-mode"][value="auto"]');
            auto.checked = true;
            auto.dispatchEvent(new Event('change', { bubbles: true }));
        })()`);
        result.settingsOpen = await run('!document.getElementById("settings-menu").hidden');
        result.setting = await posted('agent:setSetting', from);

        from = await count();
        await run(`(() => {
            const select = document.getElementById('model-select');
            select.value = 'm2';
            select.dispatchEvent(new Event('change', { bubbles: true }));
        })()`);
        result.setModel = await posted('agent:setModel', from);

        await send(MCP);
        result.mcpPointer = await run(`document.body.classList.contains('has-mcp')`);
        from = await count();
        await run(`document.querySelector('.mcp-setup[data-client="claude-code"]').click()`);
        result.mcpShown = await run('document.getElementById("mcp-details").textContent');
        result.mcpUrl = await run('document.querySelector(".mcp-url").title');
        result.copyMcp = await posted('agent:copyMcpSetup', from);
        result.mcpNext = await run('(() => { const next = document.querySelector(".mcp-next"); return next.hidden ? null : next.textContent; })()');
        from = await count();
        await run(`document.querySelector('.mcp-setup-all').click()`);
        result.copyMcpAll = await posted('agent:copyMcpSetup', from);
        result.mcpNextAll = await run('document.querySelector(".mcp-next").textContent');
        result.mcpNextAfterReopen = await run(`(() => {
            const toggle = document.getElementById('settings-toggle');
            const open = () => toggle.getAttribute('aria-expanded') === 'true';
            if (!open()) toggle.click();
            toggle.click();
            toggle.click();
            return { open: open(), noteShown: !document.querySelector('.mcp-next').hidden };
        })()`);

        // The address all the account's tabs share, with an agent on it and the tab's own address folded.
        const shared = { url: 'https://mcp.test/mcp', agents: [{ id: 'g1', name: '<b>Claude Code</b>' }] };
        await send({ ...MCP, state: { ...MCP.state, shared } });
        await run(`document.querySelector('.mcp-own').open = true`);
        from = await count();
        await run(`document.querySelector('#mcp-details > .mcp-setup-all').click()`);
        result.copyShared = await posted('agent:copyMcpSetup', from);
        from = await count();
        await run(`document.querySelector('.mcp-own .mcp-setup[data-client="claude-code"]').click()`);
        result.copyOwn = await posted('agent:copyMcpSetup', from);
        from = await count();
        await run(`document.querySelector('.mcp-agent button').click()`);
        result.disconnect = await posted('agent:disconnectMcpAgent', from);
        await send({ ...MCP, state: { ...MCP.state, shared: { ...shared, agents: [] } } });
        result.sharedShown = await run(`({ url: document.querySelector('.mcp-url').textContent,
            agents: document.querySelectorAll('.mcp-agent').length, ownStillOpen: document.querySelector('.mcp-own').open })`);
        await send(MCP);

        from = await count();
        await run(`(() => { window.confirm = () => true; document.getElementById('clear-conversations').click(); })()`);
        result.clearConversations = await posted('agent:clearConversations', from);

        from = await count();
        await run(`(() => { window.confirm = () => false; document.getElementById('btn-reset').click(); })()`);
        result.resetRefused = (await count()) - from;
        await run(`(() => { window.confirm = (text) => { window.__resetWarning = text; return true; }; document.getElementById('btn-reset').click(); })()`);
        result.reset = await posted('agent:resetSession', from);
        result.resetWarning = await run('window.__resetWarning');
        result.oldButtons = await run('Boolean(document.getElementById("btn-history") || document.getElementById("btn-clear") || document.getElementById("history-menu"))');

        await send({ type: 'agent:replay', events: [
            { type: 'agent:userMessage', text: 'a sawhorse please', images: 0 },
            { type: 'agent:text', text: 'Here is a sawhorse.' },
            { type: 'agent:tool', id: 'c1', name: 'check_frame', input: { file_path: 'sawhorse.py' } },
            { type: 'agent:toolResult', id: 'c1', isError: false, text: 'built' },
            { type: 'agent:done', isError: false, costUsd: 0.01 },
        ] });
        await new Promise((resolve) => setTimeout(resolve, 100));
        result.drawn = await run('document.getElementById("messages").textContent');
        result.toolSaid = await run('document.querySelector(".tool-chip .tool-name").textContent');

        // What a request was sent with is a pill each, which opens to show it.
        await send({ type: 'agent:replay', events: [
            { type: 'agent:userMessage', text: 'make this one longer', images: 0,
                about: { label: 'Left Side', detail: 'Frame "My Cute Frame"\n- Timber "Left Side" (member key t1)' } },
            { type: 'agent:userMessage', text: 'like this', images: 1, pictures: [{ mediaType: 'image/png', data: 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==' }] },
            { type: 'agent:userMessage', text: 'and this', images: 2 },
            { type: 'agent:done', isError: false },
        ] });
        await new Promise((resolve) => setTimeout(resolve, 100));
        result.pills = await run(`(() => {
            const pills = [...document.querySelectorAll('#messages .context-pill')];
            const closed = [...document.querySelectorAll('#messages .context-detail, #messages .bubble-images')].every((one) => one.hidden);
            for (const pill of pills) pill.click();
            const detail = document.querySelector('#messages .context-detail');
            const images = document.querySelector('#messages .bubble-images');
            return { labels: pills.map((pill) => pill.querySelector('.context-pill-label').textContent), closed,
                disabled: pills.map((pill) => pill.disabled), detail: !detail.hidden && detail.textContent,
                images: !images.hidden && images.querySelectorAll('img').length };
        })()`);

        // A reply is Markdown, never HTML: tags in it stay text, and a link does not navigate.
        await send({ type: 'agent:replay', events: [
            { type: 'agent:text', text: '## Plan\n- **one** `code`\n- [docs](https://kumiki.build)\n\n<img src=x onerror="window.pwned=1"><script>window.pwned=2</script>\n```py\nprint(1)\n```' },
            { type: 'agent:done', isError: false },
        ] });
        await new Promise((resolve) => setTimeout(resolve, 100));
        result.markdown = await run(`(() => {
            const reply = [...document.querySelectorAll('#messages *')].filter((node) => node.textContent.includes('onerror')).pop().closest('div');
            return { tags: [...new Set([...reply.querySelectorAll('*')].map((node) => node.tagName.toLowerCase()))].sort(),
                text: reply.textContent, pwned: window.pwned || null, anchors: reply.querySelectorAll('a').length,
                link: reply.querySelector('.md-link') && reply.querySelector('.md-link').title };
        })()`);

        // Scrolled up to read, the newest is a button away; following again, the button goes.
        result.scrolling = await run(`(async () => {
            const messages = document.getElementById('messages');
            const button = document.getElementById('scroll-down');
            const tall = Object.assign(document.createElement('div'), { style: 'height: 3000px' });
            messages.appendChild(tall);
            button.click();
            messages.scrollTop = 0;
            messages.dispatchEvent(new Event('scroll'));
            const shown = !button.hidden;
            button.click();
            // A hidden window may be slow to lay out: give it up to 10 s to arrive.
            let atEnd = false;
            for (let waited = 0; !atEnd && waited < 10000; waited += 50) {
                await new Promise((resolve) => setTimeout(resolve, 50));
                atEnd = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 2;
            }
            tall.remove();
            return { shown, atEnd, hiddenAfter: button.hidden };
        })()`);

        // Made shorter, it stays at the end if it was following it, else where it was.
        const shorter = (scrollTop) => run(`(async () => {
            const messages = document.getElementById('messages');
            const tall = Object.assign(document.createElement('div'), { style: 'height: 3000px; flex: none' });
            messages.appendChild(tall);
            document.getElementById('scroll-down').click();
            if (${scrollTop} !== null) {
                messages.scrollTop = ${scrollTop};
                messages.dispatchEvent(new Event('scroll'));
            }
            // In the same step as the scroll, which the page hears of only later.
            Object.assign(messages.style, { height: messages.offsetHeight - 50 + 'px', flex: 'none' });
            const atEnd = () => messages.scrollHeight - messages.scrollTop - messages.clientHeight < 2;
            // CI can take 6 s to draw the next frame.
            for (let waited = 0; waited < (${scrollTop} === null && !atEnd() ? 20000 : 300); waited += 50) {
                await new Promise((resolve) => setTimeout(resolve, 50));
            }
            const seen = { atEnd: atEnd(), top: messages.scrollTop };
            messages.style.flex = messages.style.height = '';
            tall.remove();
            return seen;
        })()`);
        result.shorter = { following: await shorter(null), scrolledUp: await shorter(500) };

        // On a phone the folded sheet hides the conversation; opened again it is where it was left:
        // at the end if it was following, else where it was scrolled to, with the button to the end.
        result.phoneScrolling = await run(`(async () => {
            const tick = () => new Promise((resolve) => setTimeout(resolve, 80));
            const sheet = (expanded) => { window.postMessage({ type: 'shell-ui:agent-sheet', expanded }, '*'); return tick(); };
            const messages = document.getElementById('messages');
            const button = document.getElementById('scroll-down');
            const tall = Object.assign(document.createElement('div'), { style: 'height: 3000px; flex: none' });
            messages.appendChild(tall);
            window.postMessage({ type: 'shell-ui:form', form: 'phone' }, '*');
            await sheet(true);
            messages.scrollTop = messages.scrollHeight;
            messages.dispatchEvent(new Event('scroll'));
            await tick();
            await sheet(false);
            await sheet(true);
            const atEnd = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 2 && button.hidden;
            messages.scrollTop = 500;
            // A hidden window may not draw a frame, so may not say it scrolled.
            messages.dispatchEvent(new Event('scroll'));
            await tick();
            await sheet(false);
            await sheet(true);
            const kept = { top: messages.scrollTop, button: !button.hidden };
            button.click();
            // A hidden window may be slow to lay out: give it up to 10 s to arrive.
            let arrived = false;
            for (let waited = 0; !arrived && waited < 10000; waited += 50) {
                await new Promise((resolve) => setTimeout(resolve, 50));
                arrived = messages.scrollHeight - messages.scrollTop - messages.clientHeight < 2;
            }
            messages.dispatchEvent(new Event('scroll'));
            const back = arrived && button.hidden;
            tall.remove();
            window.postMessage({ type: 'shell-ui:form', form: 'desktop' }, '*');
            await tick();
            return { atEnd, kept, back };
        })()`);

        await send({ type: 'agent:permission', requestId: 7, toolName: 'edit_file', input: { file_path: 'a.py' } });
        from = await count();
        await run('document.querySelector(".permission-card button.allow").click()');
        result.answer = await posted('agent:permissionAnswer', from);
        await send({ type: 'agent:permission', requestId: 8, toolName: 'edit_file', input: { file_path: 'b.py' } });
        await send({ type: 'agent:done', isError: false, stopped: true });
        result.unansweredLeft = await run('document.querySelectorAll(".permission-card .permission-buttons").length');

        await send({ type: 'agent:busy', busy: true });
        from = await count();
        await run('document.getElementById("send-btn").click()');
        result.stop = await posted('agent:stop', from);

        // Turned off, the settings stay open and the chat goes.
        await run('document.getElementById("settings-toggle").click()');
        await send({ ...STATE, settings: { ...STATE.settings, 'agent.enabled': false } });
        result.off = await run(`({
            settings: !document.getElementById('settings-menu').hidden,
            chat: document.getElementById('messages').offsetParent !== null,
            note: document.querySelector('.agent-off-note').offsetParent !== null,
        })`);

        // Still off: the account can be signed into and out of.
        const off = { ...STATE, via: null, settings: { ...STATE.settings, 'agent.enabled': false } };
        const account = () => run(`(() => {
            const shown = (id) => document.getElementById(id).offsetParent !== null;
            return { shown: shown('account-settings'), status: document.getElementById('account-status').textContent,
                signIn: shown('account-sign-in'), signOut: shown('account-sign-out'), error: shown('account-error'),
                key: shown('setting-openrouter-key') };
        })()`);
        result.accountUnconfigured = await account();
        await send({ ...off, account: { configured: true, signedIn: false } });
        result.accountSignedOut = await account();
        from = await count();
        await run(`document.querySelector('#account-sign-in [data-provider="google"]').click()`);
        result.signIn = await posted('agent:signIn', from);
        await send({ type: 'agent:error', key: 'agent.error.signIn', params: { error: 'no' } });
        result.accountFailed = await account();
        await send({ ...off, account: { configured: true, signedIn: true, email: 'a@example.com' } });
        result.accountSignedIn = await account();
        from = await count();
        await run(`document.getElementById('account-sign-out').click()`);
        result.signOut = await posted('agent:signOut', from);
    } catch (error) {
        result.failure = String((error && error.stack) || error);
    }
    process.stdout.write(`${JSON.stringify(result)}\n`);
    app.quit();
});
