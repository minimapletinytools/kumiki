// The view's sidebar: it opens on its tree; its members tab lists the view's members and a click on
// one selects it; an option changes the view; collapsing it gives the 3D view its width.

module.exports = {
    name: 'sidebar',
    async run({ check, inShell, waitFor, sleep, capture, window, panels, openFrame, viewDoc, showTab, shownPage, FRAME }) {
        await openFrame(FRAME);
        // With a real mouse: a button changes under the pointer, and again when pressed.
        const looks = async (selector) => {
            const at = await waitFor(() => inShell(`(() => { const doc = ${viewDoc}; const one = doc.querySelector('${selector}');
                if (!one) return null;
                const box = one.getBoundingClientRect(); const frame = doc.defaultView.frameElement.getBoundingClientRect();
                return box.width ? { x: Math.round(frame.left + box.left + box.width / 2), y: Math.round(frame.top + box.top + box.height / 2) } : null; })()`),
            { timeoutMs: 20000 });
            const style = () => inShell(`(() => { const s = getComputedStyle(${viewDoc}.querySelector('${selector}')); return [s.backgroundImage, s.boxShadow, s.translate].join(); })()`);
            // The look once it differs from `before`, or as it is after a while: a slow machine is late to restyle.
            const look = async (before, ...events) => {
                for (const event of events) window().webContents.sendInputEvent(event);
                return waitFor(async () => { const now = await style(); return now !== before ? now : null; }, { timeoutMs: 2000 })
                    .catch(() => style());
            };
            const away = { type: 'mouseMove', x: 2, y: 2 };
            const rest = await look(null, away);
            const hovered = await look(rest, { type: 'mouseMove', ...at });
            const pressed = await look(hovered, { type: 'mouseDown', ...at, button: 'left', clickCount: 1 });
            await look(pressed, away, { type: 'mouseUp', x: 2, y: 2, button: 'left', clickCount: 1 });
            return new Set([rest, hovered, pressed]).size;
        };
        const responded = [await looks('#focus-btn'), await looks('.vsb-collapse')];
        check('a button shows being hovered, and being pressed', responded.every((count) => count === 3), responded.join());
        check('the view\'s sidebar opens on its tree', await shownPage() === 'tree', await shownPage());
        // With nothing selected the selection pane is small and the layers tree has the rail: the
        // pane once filled it and hid the tree.
        const panes = await waitFor(() => inShell(`(() => {
            const doc = ${viewDoc};
            const height = (selector) => { const el = doc.querySelector(selector); return el ? Math.round(el.getBoundingClientRect().height) : null; };
            const sizes = { rail: height('#view-sidebar'), info: height('.ip-panel'), tree: height('kigumi-layers-view') };
            return sizes.rail && sizes.tree ? sizes : null;
        })()`), { timeoutMs: 15000 }).catch(() => null);
        check('with nothing selected, the layers tree fills most of the sidebar, under a small selection pane',
            Boolean(panes) && panes.tree > panes.rail * 0.7 && (panes.info || 0) < panes.rail * 0.25, JSON.stringify(panes));
        await showTab('members');
        const memberRows = await waitFor(() => inShell(`${viewDoc}?.querySelectorAll("#timber-rows tr").length || 0`), { timeoutMs: 15000 })
            .catch(() => 0);
        check('the sidebar\'s members tab lists the members of the view', await shownPage() === 'members' && memberRows > 0,
            `${memberRows} members`);
        await inShell(`${viewDoc}.querySelector("#timber-rows tr").click()`);
        const selectedRows = await waitFor(() => inShell(`${viewDoc}?.querySelectorAll("#timber-rows tr.is-selected").length || 0`), { timeoutMs: 5000 })
            .catch(() => 0);
        const viewSelection = (await panels().describe(`viewer:${FRAME}`)).selection;
        check('a click on a member row selects it in the view, and shows it',
            selectedRows === 1 && viewSelection && viewSelection.members.length === 1,
            `${selectedRows} row, ${viewSelection && viewSelection.members.length} selected in the view`);
        await capture('03b-members');

        const lengthOfFirstRow = () => inShell(`${viewDoc}.querySelector("#timber-rows tr").children[4].textContent`);
        const setUnits = (units) => inShell(`(() => {
            const select = ${viewDoc}.getElementById('units-select');
            select.value = ${JSON.stringify(units)};
            select.dispatchEvent(new Event('change', { bubbles: true }));
        })()`);
        const metricLength = await lengthOfFirstRow();
        await showTab('options');
        await setUnits('imperial');
        try {
            const imperialLength = await waitFor(async () => {
                const length = await lengthOfFirstRow();
                return length !== metricLength ? length : null;
            }, { timeoutMs: 5000 }).catch(() => null);
            check('an option changed in the sidebar changes the view', imperialLength !== null, `${metricLength} -> ${imperialLength}`);
            await capture('03c-options');
        } finally {
            await setUnits('metric');
            await waitFor(async () => (await lengthOfFirstRow()) === metricLength, { timeoutMs: 5000 }).catch(() => null);
        }

        const viewportWide = () => inShell(`${viewDoc}.getElementById('viewport').getBoundingClientRect().width`);
        const widthOpen = await viewportWide();
        await inShell(`${viewDoc}.querySelector('.vsb-collapse').click()`);
        const widthCollapsed = await waitFor(async () => {
            const width = await viewportWide();
            return width > widthOpen ? width : null;
        }, { timeoutMs: 5000 }).catch(() => null);
        await sleep(300);
        await capture('03e-sidebar-collapsed');
        await inShell(`${viewDoc}.querySelector('.vsb-expand').click()`);
        check('collapsing the sidebar gives the 3D view its width', widthCollapsed !== null, `${widthOpen} -> ${widthCollapsed}`);
        await showTab('tree');
    },
};
