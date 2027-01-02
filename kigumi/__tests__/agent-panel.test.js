/**
 * The agent panel's page, loaded in a hidden Electron window as the app serves it, with its controls
 * used (test/agent-panel/drive.js). Skipped where Electron can't run: not installed, or Linux with no display.
 */
const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

let electron = null;
try {
    electron = require('electron');
} catch (_error) {
    electron = null;
}
const canRun = typeof electron === 'string' && fs.existsSync(electron) && (process.platform !== 'linux' || Boolean(process.env.DISPLAY));

(canRun ? describe : describe.skip)('the agent panel page', () => {
    let result;

    beforeAll(() => {
        const env = { ...process.env };
        delete env.ELECTRON_RUN_AS_NODE;
        // Linux CI's Electron has no set-up sandbox helper; the switch must come before it starts.
        const args = [...(process.platform === 'linux' ? ['--no-sandbox'] : []), path.join(__dirname, '..', 'test', 'agent-panel', 'drive.js')];
        const ran = spawnSync(electron, args, { encoding: 'utf8', timeout: 60000, env });
        const line = (ran.stdout || '').trim().split('\n').pop();
        result = line && line.startsWith('{') ? JSON.parse(line) : { failure: `${ran.stderr || ''}${ran.error || ''}`.slice(-2000) };
    }, 70000);

    test('loads without errors and says it is ready', () => {
        expect(result.failure).toBeUndefined();
        expect(result.errors).toEqual([]);
        expect(result.ready).toBe(true);
    });

    test('Enter sends the request', () => {
        expect(result.prompt).toEqual({ type: 'agent:prompt', text: 'make it taller', images: [] });
    });

    test('the settings menu opens and sets the permission mode; the model picker sets the model', () => {
        expect(result.settingsOpen).toBe(true);
        expect(result.setting).toEqual({ type: 'agent:setSetting', key: 'agent.permissionMode', value: 'auto' });
        expect(result.setModel).toEqual({ type: 'agent:setModel', id: 'm2' });
    });

    test('the settings row shows the MCP server, copies a setup, and deletes past conversations', () => {
        // Serving, with its address on hover rather than in the way.
        expect(result.mcpUrl).toBe('http://127.0.0.1:7345/mcp');
        expect(result.mcpShown).not.toContain('http://127.0.0.1:7345/mcp');
        expect(result.copyMcp).toEqual({ type: 'agent:copyMcpSetup', client: 'claude-code' });
        // Each copy says what to do next, under the buttons.
        expect(result.mcpNext).toBeTruthy();
        expect(result.copyMcpAll).toEqual({ type: 'agent:copyMcpSetup', client: 'all' });
        expect(result.mcpNextAll).not.toBe(result.mcpNext);
        // Closing the settings puts it away: open again, it is gone.
        expect(result.mcpNextAfterReopen).toEqual({ open: true, noteShown: false });
        expect(result.clearConversations).toEqual({ type: 'agent:clearConversations' });
    });

    test('with the built-in agent off, only the settings show', () => {
        expect(result.off).toEqual({ settings: true, chat: false, note: true });
    });

    test('with the built-in agent off, the account can still be signed into and out of', () => {
        expect(result.accountUnconfigured.shown).toBe(false);
        expect(result.accountSignedOut).toEqual({ shown: true, status: 'agent.account.signedOut',
            signIn: true, signOut: false, error: false, key: false });
        expect(result.signIn).toEqual({ type: 'agent:signIn', provider: 'google' });
        expect(result.accountFailed.error).toBe(true);
        expect(result.accountSignedIn).toEqual({ shown: true, status: 'a@example.com',
            signIn: false, signOut: true, error: false, key: false });
        expect(result.signOut).toEqual({ type: 'agent:signOut' });
    });

    test('resetting the session warns first and asks only when confirmed; stop while busy asks the session', () => {
        expect(result.oldButtons).toBe(false);
        expect(result.resetRefused).toBe(0);
        // The page has few strings here, so the warning shows as its key.
        expect(result.resetWarning).toBe('agent.reset.confirm');
        expect(require('../i18n/locales/en.json')['agent.reset.confirm']).toMatch(/permanently destroys/);
        expect(result.reset).toEqual({ type: 'agent:resetSession' });
        expect(result.stop).toEqual({ type: 'agent:stop' });
    });

    test('a permission card answers its question; one left when the turn ends can no longer be answered', () => {
        expect(result.answer).toEqual({ type: 'agent:permissionAnswer', requestId: 7, allow: true, always: false });
        expect(result.unansweredLeft).toBe(0);
    });

    test('with a shared address, its setup comes first, its agents can be disconnected, and the tab\'s own stays at hand', () => {
        expect(result.copyShared).toEqual({ type: 'agent:copyMcpSetup', client: 'all' });
        expect(result.copyOwn).toEqual({ type: 'agent:copyMcpSetup', client: 'claude-code', ownAddress: true });
        expect(result.disconnect).toEqual({ type: 'agent:disconnectMcpAgent', id: 'g1' });
        expect(result.sharedShown).toEqual({ url: 'https://mcp.test/mcp', agents: 0, ownStillOpen: true });
    });

    test('of the example prompts only the first is sent, without its "try me"; the welcome points up to the MCP', () => {
        expect(result.tried).toMatchObject({ type: 'agent:prompt', text: result.triedShown });
        expect(result.tried.text).not.toMatch(/try me/);
        expect(result.examples).toEqual(['DIV', 'DIV']);
        expect(result.mcpPointer).toBe(true);
    });

    test("a tool call says what it is doing, not the tool's name", () => {
        expect(result.toolSaid).toBe('Building sawhorse.py to check it');
    });

    test('scrolled up, a button brings the newest back', () => {
        expect(result.scrolling).toEqual({ shown: true, atEnd: true, hiddenAfter: true });
    });

    test('made shorter, it stays at the end if following, else where it was scrolled to', () => {
        expect(result.shorter.following.atEnd).toBe(true);
        expect(result.shorter.scrolledUp).toEqual({ atEnd: false, top: 500 });
    });

    test('on a phone, the sheet opened again is where it was left, with the button to the end if scrolled away', () => {
        expect(result.phoneScrolling).toEqual({ atEnd: true, kept: { top: 500, button: true }, back: true });
    });

    test("a reply's Markdown is drawn, and any HTML in it stays text", () => {
        const { tags, text, pwned, anchors, link } = result.markdown;
        expect(tags).not.toContain('img');
        expect(tags).not.toContain('script');
        expect(tags).toEqual(expect.arrayContaining(['h4', 'li', 'strong', 'code', 'pre']));
        expect(text).toContain('<img src=x onerror="window.pwned=1">');
        expect(pwned).toBeNull();
        expect(anchors).toBe(0);
        expect(link).toBe('https://kumiki.build');
    });

    test('what a request was sent with is a pill, which opens to show it', () => {
        expect(result.pills).toEqual({
            labels: ['Left Side', 'Images: 1', 'Images: 2'], closed: true, disabled: [false, false, true],
            detail: 'Frame "My Cute Frame"\n- Timber "Left Side" (member key t1)', images: 1,
        });
    });

    test('a replayed conversation is drawn', () => {
        expect(result.drawn).toContain('a sawhorse please');
        expect(result.drawn).toContain('Here is a sawhorse.');
        expect(result.drawn).toContain('check_frame');
    });
});
