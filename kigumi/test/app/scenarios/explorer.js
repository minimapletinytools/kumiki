// The explorer: the workspace scanned, and All Files opened folder by folder down to a frame,
// opened in a viewer from its right-click menu, and revealed in the file manager from it. "More options"
// under Kigumi options opens the view's options, once a frame is open.

const path = require('path');

module.exports = {
    name: 'explorer',
    async run({ check, inShell, waitFor, capture, runAppCommand, connection, settings, shownPage, REPO, FRAME }) {
        const sidebar = await waitFor(async () => {
            const snapshot = await runAppCommand('kigumi.testGetSidebarSnapshot', { forceRefresh: false });
            return snapshot && snapshot.state.workspaceRoot && !snapshot.state.isScanning ? snapshot : null;
        });
        const roots = sidebar.roots.map((root) => root.label);
        check('explorer scans the workspace', sidebar.state.frameCount > 0 && sidebar.state.workspacePatternbookCount > 0,
            `${sidebar.state.frameCount} frames, ${sidebar.state.workspacePatternbookCount} patternbooks`);
        check('explorer shows Frames and Patterns', roots.some((l) => l.startsWith('Frames')) && roots.some((l) => l.startsWith('Patterns')));
        const rows = await waitFor(() => inShell(
            'document.querySelector("#slot-left iframe")?.contentDocument?.querySelectorAll(".ks-row").length || 0'));
        check('the explorer panel renders in the left slot', rows > 0, `${rows} rows`);
        await capture('01-shell');

        const inExplorer = (body) => inShell(`(() => {
            const doc = document.querySelector("#slot-left iframe")?.contentDocument;
            if (!doc) return null;
            const row = (key) => doc.querySelector('.ks-row[data-key="' + CSS.escape(key) + '"]');
            ${body}
        })()`);
        const moreOptions = () => inExplorer(`const one = doc.querySelector('.ks-more-options');
            return one && { text: one.textContent.trim(), disabled: one.disabled };`);
        // Kigumi options starts closed, and is left closed.
        const toggleOptions = () => inExplorer(`doc.querySelector('[data-section="options"] .ks-section-header').click(); return true;`);
        await toggleOptions();
        const withoutFrame = await waitFor(moreOptions, { timeoutMs: 5000 }).catch(() => null);
        await toggleOptions();
        check('with no frame open, Kigumi options says to open one for more', withoutFrame && withoutFrame.disabled
            && withoutFrame.text === 'Open a frame for more options', JSON.stringify(withoutFrame));

        const firstRow = await inExplorer(`const first = doc.querySelector('.ks-tree .ks-row');
            return first && { key: first.dataset.key, expanded: first.getAttribute('aria-expanded') };`);
        check('All files is the explorer\'s first row, collapsed', firstRow && firstRow.key === 'files-root' && firstRow.expanded === 'false',
            JSON.stringify(firstRow));
        const openFolder = async (key, child) => {
            await inExplorer(`row(${JSON.stringify(key)})?.querySelector('.ks-twistie')?.click(); return true;`);
            return waitFor(() => inExplorer(`return !!row(${JSON.stringify(child)});`), { timeoutMs: 10000 }).catch(() => false);
        };
        try {
            const rootListed = await openFolder('files-root', `file-folder:${path.join(REPO, 'patterns')}`);
            const venvHidden = await inExplorer(`return !row(${JSON.stringify(`file-folder:${path.join(REPO, '.venv')}`)});`);
            check('All files lists the workspace when opened, leaving out .venv', rootListed && venvHidden);
            await openFolder(`file-folder:${path.join(REPO, 'patterns')}`, `file-folder:${path.join(REPO, 'patterns', 'structures')}`);
            const frameListed = await openFolder(`file-folder:${path.join(REPO, 'patterns', 'structures')}`, `file:${FRAME}`);
            const frameIcon = await inExplorer(`return !!row(${JSON.stringify(`file:${FRAME}`)})?.querySelector('.codicon-fish2-very-sad');`);
            check('a frame in All files has the frame icon', frameListed && frameIcon);
            await inExplorer(`const target = row(${JSON.stringify(`file:${FRAME}`)});
                const box = target.getBoundingClientRect();
                target.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: box.left + 10, clientY: box.top + 5 }));
                return true;`);
            const choseOpen = await waitFor(() => inExplorer(`const item = [...doc.querySelectorAll('.ks-menu-item')]
                .find((one) => one.textContent.includes('Open in Viewer'));
                if (!item) return false;
                item.click();
                return true;`), { timeoutMs: 10000 }).catch(() => false);
            const openedFromMenu = await waitFor(async () => {
                const snapshot = await runAppCommand('kigumi.testGetSessionSnapshot', { filePath: FRAME });
                return snapshot && snapshot.exists ? snapshot : null;
            }, { timeoutMs: 60000 }).catch(() => null);
            check('right-click > Open in Viewer on a frame in All files opens it', choseOpen && openedFromMenu && connection().tabs.tabs.length === 1);

            await toggleOptions();
            const withFrame = await waitFor(async () => { const one = await moreOptions(); return one && !one.disabled ? one : null; },
                { timeoutMs: 10000 }).catch(() => null);
            await inExplorer(`doc.querySelector('.ks-more-options').click(); return true;`);
            const page = await waitFor(async () => ((await shownPage()) === 'options' ? 'options' : null), { timeoutMs: 10000 })
                .catch(() => shownPage());
            check('"More options..." opens the view\'s options', withFrame && withFrame.text === 'More options...' && page === 'options',
                `${JSON.stringify(withFrame)} ${page}`);
            await capture('01b-more-options');
            await toggleOptions();

            // Revealing is caught here rather than opening Finder.
            const host = require('../../../host').getHost();
            const reveal = host.revealInFileManager;
            const revealed = [];
            host.revealInFileManager = async (filePath) => { revealed.push(filePath); };
            try {
                await inExplorer(`const target = row(${JSON.stringify(`file:${FRAME}`)});
                    const box = target.getBoundingClientRect();
                    target.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: box.left + 10, clientY: box.top + 5 }));
                    return true;`);
                const label = process.platform === 'darwin' ? 'Reveal in Finder' : process.platform === 'win32' ? 'Show in Explorer' : 'Open Containing Folder';
                const choseReveal = await waitFor(() => inExplorer(`const item = [...doc.querySelectorAll('.ks-menu-item')]
                    .find((one) => one.textContent.includes(${JSON.stringify(label)}));
                    if (!item) return false;
                    item.click();
                    return true;`), { timeoutMs: 10000 }).catch(() => false);
                await waitFor(() => revealed.length > 0, { timeoutMs: 5000 }).catch(() => null);
                check(`right-click > ${label} on a file in All files reveals it`, choseReveal && revealed[0] === FRAME, JSON.stringify(revealed));
            } finally {
                host.revealInFileManager = reveal;
            }
        } finally {
            await inExplorer(`row('files-root')?.querySelector('.ks-twistie')?.click(); return true;`);
        }

        // Above the tree: Project status, open; Kigumi options, closed until opened. MCP is in the agent panel.
        const sections = await inExplorer(`return [...doc.querySelectorAll('.ks-section')].map((one) => ({
            id: one.dataset.section, open: one.querySelector('.ks-section-header').getAttribute('aria-expanded'),
            rows: one.querySelectorAll('.ks-status-row, .ks-option').length }));`);
        check('the explorer has Project status open, then Kigumi options closed, above the tree',
            JSON.stringify(sections) === JSON.stringify([{ id: 'status', open: 'true', rows: sections[0].rows },
                { id: 'options', open: 'false', rows: 0 }])
                && sections[0].rows > 0, JSON.stringify(sections));
        await inExplorer(`doc.querySelector('.ks-section[data-section="options"] .ks-section-header').click(); return true;`);
        const noMcpSwitch = await waitFor(() => inExplorer(`return !!doc.querySelector('.ks-option')
            && !doc.querySelector('input[data-option="mcp.enabled"]') || null;`), { timeoutMs: 5000 }).catch(() => false);
        check('the explorer has no MCP switch: it is in the agent panel', noMcpSwitch === true);
        const drawingsBefore = settings.get('viewer.autoRefreshOnFileChange', true);
        const toggled = await waitFor(() => inExplorer(`const box = doc.querySelector('.ks-option input[data-option="viewer.autoRefreshOnFileChange"]');
            if (!box) return false; box.click(); return true;`), { timeoutMs: 5000 }).catch(() => false);
        const changed = await waitFor(() => settings.get('viewer.autoRefreshOnFileChange', true) !== drawingsBefore, { timeoutMs: 5000 })
            .then(() => true, () => false);
        await capture('01b-explorer-options');
        settings.set('viewer.autoRefreshOnFileChange', drawingsBefore);
        const shownBack = await waitFor(() => inExplorer(`return doc.querySelector('.ks-option input[data-option="viewer.autoRefreshOnFileChange"]').checked === ${drawingsBefore};`),
            { timeoutMs: 5000 }).then(() => true, () => false);
        await inExplorer(`doc.querySelector('.ks-section[data-section="options"] .ks-section-header').click(); return true;`);
        check('Kigumi options switches a setting, and shows one changed elsewhere', toggled && changed && shownBack);
    },
};
