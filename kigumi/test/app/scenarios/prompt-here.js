// The button beside what is selected that prompts the agent about it: shown for a timber and a feature,
// in the view and covering no timber it needn't; its box goes to the agent panel (its draft, with no key)
// or, when chosen, waits for the agent over MCP. Off by its option, and with nothing to prompt.

module.exports = {
    name: 'prompt-here',
    async run({ check, inShell, waitFor, sleep, capture, settings, clipboard, openFrame, viewDoc, FRAME }) {
        await openFrame(FRAME);
        const app = `${viewDoc}.querySelector('kigumi-app')`;
        await waitFor(() => inShell(`(() => { const a = ${app};
            return Boolean(a && a._lastGeometryData && a.viewState.phase === 'ready' && [...a.sceneManager.bundles()].length === a._lastGeometryData.meshes.length); })()`));
        await sleep(500);
        // A real click, at a point of the view over `member`.
        const clickOn = (member) => inShell(`(() => {
            const a = ${app}; const doc = ${viewDoc}; const canvas = doc.getElementById('c'); const box = canvas.getBoundingClientRect();
            for (let y = 20; y < box.height - 20; y += 6) for (let x = 20; x < box.width - 20; x += 6) {
                const found = a._findMemberAtClientPoint(box.left + x, box.top + y);
                if (!found || found.memberKey !== ${JSON.stringify(member)} || doc.elementFromPoint(box.left + x, box.top + y) !== canvas) continue;
                const near = [[-8, 0], [8, 0], [0, -8], [0, 8]].every(([dx, dy]) => {
                    const one = a._findMemberAtClientPoint(box.left + x + dx, box.top + y + dy);
                    return one && one.memberKey === found.memberKey;
                });
                if (!near) continue;
                const at = { clientX: box.left + x, clientY: box.top + y, button: 0, bubbles: true, cancelable: true };
                canvas.dispatchEvent(new PointerEvent('pointerdown', { ...at, pointerType: 'mouse' }));
                canvas.dispatchEvent(new MouseEvent('mousedown', at));
                canvas.dispatchEvent(new MouseEvent('mouseup', at));
                return { x: at.clientX, y: at.clientY };
            }
            return null;
        })()`);
        const button = () => inShell(`(() => {
            const doc = ${viewDoc}; const one = doc.getElementById('prompt-here-btn');
            if (!one || one.hidden) return null;
            const a = ${app}; const box = one.getBoundingClientRect(); const view = doc.getElementById('viewport').getBoundingClientRect();
            const middle = [box.left + box.width / 2, box.top + box.height / 2];
            return { inView: box.left >= view.left && box.top >= view.top && box.right <= view.right && box.bottom <= view.bottom,
                overMember: a._findMembersAlongRay(...middle).hits.length > 0, onTop: doc.elementFromPoint(...middle) === one,
                corner: a._promptHereCorner, left: box.left, top: box.top };
        })()`);
        const shown = () => waitFor(button, { timeoutMs: 8000 }).catch(() => null);
        const settled = async () => { await shown(); await sleep(600); return button(); };
        const gone = () => waitFor(async () => !(await button()), { timeoutMs: 5000 }).catch(() => false);

        check('with nothing selected there is no button', (await button()) === null);
        const clicked = await clickOn('Front Cross#0');
        const onTimber = await settled();
        check('a selected timber has the button, in the view and covering no timber',
            Boolean(clicked) && onTimber && onTimber.inView && onTimber.onTop && !onTimber.overMember, JSON.stringify({ clicked, onTimber }));
        await capture('prompt-here-timber');

        await clickOn('Front Cross#0');
        await waitFor(() => inShell(`Boolean(${app}.selectionManager.csgFocus)`), { timeoutMs: 8000 });
        const onFeature = await settled();
        check('a selected feature has it too', onFeature && onFeature.inView && onFeature.onTop, JSON.stringify(onFeature));
        await capture('prompt-here-feature');

        // Turned a little, it stays at its corner.
        await inShell(`(() => { const a = ${app}; a.cameraController.cx += 0.02; a.updateCamera(); })()`);
        const turned = await waitFor(async () => {
            const now = await button();
            return now && (now.left !== onFeature.left || now.top !== onFeature.top) ? now : null;
        }, { timeoutMs: 3000 }).catch(() => button());
        check('it follows what is selected as the view moves', turned && turned.corner === onFeature.corner
            && (turned.left !== onFeature.left || turned.top !== onFeature.top), JSON.stringify({ onFeature, turned }));

        const open = () => inShell(`(() => { const doc = ${viewDoc}; doc.getElementById('prompt-here-btn').click();
            const input = doc.querySelector('#prompt-here-box textarea');
            return { focused: doc.activeElement === input, label: doc.querySelector('.prompt-here-label').textContent }; })()`);
        const write = (text) => inShell(`(() => { const input = ${viewDoc}.querySelector('#prompt-here-box textarea'); input.value = ${JSON.stringify(text)};
            input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true, cancelable: true })); })()`);
        await settled();
        const opened = await open();
        check('it opens a box, named for what is selected, ready to type in', opened.focused && opened.label.startsWith('Front Cross'), JSON.stringify(opened));
        await capture('prompt-here-box');
        await inShell(`${viewDoc}.querySelector('#prompt-here-box textarea').dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`);
        const kept = await inShell(`${viewDoc}.getElementById('prompt-here-box').hidden && Boolean(${app}.selectionManager.csgFocus)`);
        check('escape closes the box and leaves the selection', kept);

        // Copied for an agent outside Kigumi: what is typed and what it is about; the box stays open.
        await open();
        clipboard.writeText('');
        await inShell(`(() => { const doc = ${viewDoc}; doc.querySelector('#prompt-here-box textarea').value = 'make it shorter';
            doc.querySelector('#prompt-here-box .prompt-here-copy').click(); })()`);
        const prompt = await waitFor(() => clipboard.readText() || null, { timeoutMs: 5000 }).catch(() => '');
        const stillOpen = await inShell(`!${viewDoc}.getElementById('prompt-here-box').hidden`);
        await capture('prompt-here-copied');
        check('its copy button copies a prompt for another agent, about what is selected, and keeps the box',
            prompt.includes('make it shorter') && prompt.includes('Front Cross') && prompt.includes('.py') && stillOpen, prompt.slice(0, 300));
        await inShell(`${viewDoc}.querySelector('#prompt-here-box textarea').dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }))`);

        await open();
        await write('make it longer');
        const draft = await waitFor(() => inShell(`(() => { const frame = document.querySelector('#slot-right iframe');
            const input = frame && frame.contentDocument && frame.contentDocument.getElementById('prompt-input');
            return input && input.value.includes('make it longer') && input.value; })()`), { timeoutMs: 10000 }).catch(() => null);
        check('with no way to ask yet, the prompt is left in the agent panel', Boolean(draft) && draft.endsWith('make it longer @selection'), String(draft));

        settings.set('mcp.prompts', true);
        settings.set('mcp.port', 0);
        settings.set('mcp.enabled', true);
        const waits = () => inShell(`(() => { const doc = document.querySelector('#slot-right iframe').contentDocument;
            const note = doc.getElementById('mcp-prompts-note'); return doc.getElementById('mcp-prompts').hidden ? '' : note.textContent; })()`);
        await waitFor(waits, { timeoutMs: 8000 }).catch(() => null);
        const before = await waits();
        await settled();
        await open();
        await write('for my own agent');
        const after = await waitFor(async () => { const now = await waits(); return now !== before ? now : null; }, { timeoutMs: 8000 }).catch(() => null);
        check('sent to the agent over MCP instead, it waits for that agent to listen', Boolean(after) && /1/.test(after), JSON.stringify({ before, after }));
        await inShell(`document.querySelector('#slot-right iframe').contentDocument.getElementById('settings-toggle').click()`);
        await sleep(300);
        await capture('prompt-here-mcp');
        await inShell(`document.querySelector('#slot-right iframe').contentDocument.getElementById('settings-toggle').click()`);

        settings.set('agent.enabled', false);
        const forMcp = await settled();
        settings.set('mcp.prompts', false);
        const nowhere = await gone();
        check('it is offered while a prompt goes somewhere: the built-in agent, or MCP', Boolean(forMcp) && nowhere, JSON.stringify({ forMcp, nowhere }));
        settings.set('agent.enabled', true);
        await shown();
        await inShell(`${viewDoc}.getElementById('prompt-here-toggle').click()`);
        const off = await gone();
        await inShell(`${viewDoc}.getElementById('prompt-here-toggle').click()`);
        check('its option turns it off, and on again', off && Boolean(await shown()));
        settings.set('mcp.enabled', false);
    },
};
