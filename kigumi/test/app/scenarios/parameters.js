// A frame's parameters: typed in the view's sidebar, held by the view, shown back.

module.exports = {
    name: 'parameters',
    async run({ check, inShell, waitFor, capture, openFrame, viewDoc, showTab, shownPage, PARAMETER_FRAME }) {
        await openFrame(PARAMETER_FRAME);
        await waitFor(() => inShell(`!!${viewDoc}?.querySelector('.vsb-tab[data-tab="parameters"]')`), { timeoutMs: 60000 }).catch(() => false);
        await showTab('parameters');
        const pageAfterClick = await shownPage();
        const parameterRows = await waitFor(() => inShell(`${viewDoc}?.querySelectorAll(".kiwari-row").length || 0`), { timeoutMs: 60000 })
            .catch(() => 0);
        await inShell(`(() => {
            const box = ${viewDoc}.querySelector('input.kiwari-box[type="text"]');
            box.value = '7';
            box.dispatchEvent(new Event('input', { bubbles: true }));
        })()`);
        const parameterEdits = await waitFor(() => inShell(`${viewDoc}.querySelectorAll(".kiwari-row-changed, .kiwari-problem").length`), { timeoutMs: 5000 })
            .catch(() => 0);
        const pageAfterEdit = await shownPage();
        check('the sidebar shows a frame\'s parameters, and an edit there reaches the view',
            pageAfterEdit === 'parameters' && parameterRows > 0 && parameterEdits > 0,
            `${parameterRows} parameters; page ${pageAfterClick} -> ${pageAfterEdit}`);
        await capture('03d-parameters');

        // A ratio: switched on, it has a box per part, labelled by the frame.
        await inShell(`${viewDoc}.getElementById('kiwari-leg_side_splay-on').click()`);
        const parts = await waitFor(() => inShell(`[...${viewDoc}.querySelectorAll('#kiwari-leg_side_splay-rise, #kiwari-leg_side_splay-run')]
            .map((box) => box.closest('.kiwari-axis').querySelector('.kiwari-axis-name').textContent).join('/')`)
            .then((text) => text || null), { timeoutMs: 5000 }).catch(() => '');
        await capture('03e-parameters-ratio');
        await inShell(`${viewDoc}.getElementById('kiwari-leg_side_splay-on').click()`);
        check('a ratio parameter shows a box for each of its parts', parts === 'rise/run', parts);

        // The frame's meshes in: arriving after the tool's accessories, they'd clear them.
        await waitFor(() => inShell(`(() => { const app = ${viewDoc}.querySelector('kigumi-app');
            return app.layers.timbers.length > 0 && app.layers.timbers.every(({ key }) => app.sceneManager.has(key)) || null; })()`),
        { timeoutMs: 120000 }).catch(() => null);

        // Under the parameters, the frame's tools: run from there, with what one gave shown under it.
        const tab = await inShell(`${viewDoc}.querySelector('.vsb-tab[data-tab="parameters"]').textContent.trim()`);
        const tools = await inShell(`[...${viewDoc}.querySelectorAll('#tool-controls .tool-row > .kiwari-row-header .kiwari-key')].map((key) => key.textContent).join('|')`);
        // Its own parameters, under it: one typed before running.
        const toolParameters = await inShell(`[...${viewDoc}.querySelectorAll('#tool-controls .tool-parameters .kiwari-key')].map((key) => key.textContent).join('|')`);
        await inShell(`(() => {
            const box = ${viewDoc}.getElementById('kiwari-tool0-base_support_width');
            box.value = '3in';
            box.dispatchEvent(new Event('input', { bubbles: true }));
        })()`);
        // TEMP diagnostics for a CI-only failure: what reaches the viewer's extra accessories, and what removes them.
        await inShell(`(() => { const app = ${viewDoc}.querySelector('kigumi-app'); const log = app.__diag = [];
            const state = () => 'phase ' + app.viewState.phase + ' scene ' + app.sceneManager.size + ' at ' + Math.round(performance.now());
            const set = app.setExtraAccessories.bind(app);
            app.setExtraAccessories = (meshes) => { log.push('set ' + meshes.length + ' ' + state()); return set(meshes); };
            const update = app.updateMeshScene.bind(app);
            app.updateMeshScene = (data, ...rest) => { log.push('update ' + ((data && data.meshes) || []).length + ' ' + state()); return update(data, ...rest); };
            const dispose = app.sceneManager.disposeMember.bind(app.sceneManager);
            app.sceneManager.disposeMember = (key) => { if (log.length < 40) log.push('dispose ' + key + ' ' + state() + ' ' + new Error().stack.split('\\n').slice(2, 4).join(' < ')); return dispose(key); };
            log.push('click ' + state());
        })()`);
        await inShell(`${viewDoc}.querySelector('#tool-controls .tool-run').click()`);
        const output = await waitFor(() => inShell(`${viewDoc}.querySelector('#tool-controls .tool-output')?.textContent || null`), { timeoutMs: 60000 })
            .catch(() => '');
        await capture('03f-kiwari-tools');
        check('the Kiwari tab lists the frame\'s tools under its parameters, with their own, and runs one',
            tab.includes('Kiwari') && tools === 'export router templates' && toolParameters === 'beam_bushing_offset|leg_bushing_offset|top_depth|bottom_depth|base_support_width|supports|support_thickness|sides|clamp_width|clamp_depth|clamp_clearance|tail_clamp_length|leg_template_wide_runout|leg_template_narrow_runout|chamfer_exiting_corners|add_jigs_and_accessories'
                && output.startsWith('Wrote 4 router templates'),
            `tab "${tab}", tools "${tools}", its parameters "${toolParameters}", output "${output.split('\n')[0]}"`);
        await showTab('tree');

        // What the tool exported, shown as extra accessories: a section of the tree, each one deletable,
        // gone when the frame is rebuilt.
        const app = `${viewDoc}.querySelector("kigumi-app")`;
        const extras = () => inShell(`(() => {
            const rows = [...${viewDoc}.querySelectorAll('.lp-row-extraAccessory .lp-label')].map((label) => label.textContent);
            const drawn = [...${app}.memberMetadataByKey.values()].filter((meta) => meta.mesh?.extraAccessory).length;
            return rows.join('|') + ' / ' + drawn;
        })()`);
        const shown = await waitFor(() => extras().then((text) => text.endsWith(' / 4') ? text : null), { timeoutMs: 60000 })
            .catch(() => extras());
        await capture('03g-extra-accessories');
        // How long the A leg template is, along the longest side of its box, in mm.
        const legTemplate = () => inShell(`(() => {
            const app = ${app};
            const entry = [...app.sceneManager.entries()].find(([key]) => app.memberMetadataByKey.get(key)?.name === 'A leg template');
            if (!entry) return null;
            entry[1].mesh.geometry.computeBoundingBox();
            const size = entry[1].mesh.geometry.boundingBox.getSize(new entry[1].mesh.position.constructor());
            return Math.round(1000 * Math.max(size.x, size.y, size.z));
        })()`);
        const legBefore = await legTemplate();
        const tints = await inShell(`(() => {
            const app = ${app};
            return [...new Set([...app.sceneManager.entries()]
                .filter(([key]) => app.memberMetadataByKey.get(key)?.mesh?.extraAccessory)
                .map(([, bundle]) => bundle.mesh.material.color.getHex().toString(16)))].join();
        })()`);
        await inShell(`${app}.removeExtraAccessories([...${app}.memberMetadataByKey.entries()]
            .filter(([, meta]) => meta.mesh?.extraAccessory && meta.name === 'A leg template').map(([key]) => key))`);
        const afterDelete = await waitFor(() => extras().then((text) => text.endsWith(' / 3') ? text : null), { timeoutMs: 60000 })
            .catch(() => extras());
        await inShell(`${app}.requestRefresh()`);
        const afterRebuild = await waitFor(() => extras().then((text) => text === ' / 0' ? text : null), { timeoutMs: 60000 })
            .catch(() => extras());
        // A tool parameter typed in the panel reaches the tool: a longer runout, a longer leg template.
        await inShell(`(() => {
            const box = ${viewDoc}.getElementById('kiwari-tool0-leg_template_wide_runout');
            box.value = '100mm';
            box.dispatchEvent(new Event('input', { bubbles: true }));
        })()`);
        await inShell(`${viewDoc}.querySelector('#tool-controls .tool-run').click()`);
        const legAfter = await waitFor(() => legTemplate().then((size) => (size && size !== legBefore ? size : null)), { timeoutMs: 60000 })
            .catch(() => legTemplate());
        check('a runout typed for the tool lengthens the leg template it shows',
            legBefore > 0 && legAfter > legBefore + 50, `${legBefore} mm -> ${legAfter} mm`);
        check('a tool\'s extra accessories are listed and drawn, one can be deleted, and a rebuild clears them',
            shown === 'A beam template|A leg template|B beam template|B leg template / 4'
                && afterDelete === 'A beam template|B beam template|B leg template / 3' && afterRebuild === ' / 0'
                && tints === '5fa894',
            `${shown} (tint ${tints}) -> ${afterDelete} -> ${afterRebuild}; TEMP ${await inShell(`${app}.__diag.join(' ; ')`)}`);
    },
};
