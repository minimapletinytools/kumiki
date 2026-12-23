// A frame in a viewer tab: drawn, screenshotted, described to an agent; its panels collapse and come
// back; a timber in the layers tree is copied for an assistant.

const path = require('path');

module.exports = {
    name: 'viewer',
    async run({ check, inShell, waitFor, sleep, capture, runAppCommand, connection, panels, openFrame, viewDoc, clipboard, REPO, FRAME, ARTIFACTS }) {
        const drew = await openFrame(FRAME);
        const session = await runAppCommand('kigumi.testGetSessionSnapshot', { filePath: FRAME });
        check('a frame opens in a viewer tab', session && session.exists && connection().tabs.tabs.length === 1, session && session.panelTitle);
        check('the viewer panel draws into a canvas', drew);
        await sleep(1000);
        await capture('02-viewer');

        const shotPath = ARTIFACTS ? path.join(ARTIFACTS, '03-screenshot-command.png') : path.join(REPO, '.kigumi', 'automation', 'app-smoke.png');
        const shot = await runAppCommand('kigumi.captureScreenshot', { filePath: FRAME, outputPath: shotPath, timeoutMs: 15000 });
        check('the viewer answers a screenshot round trip', shot && shot.ok && shot.screenshot.byteLength > 1000,
            shot && shot.screenshot && `${shot.screenshot.width}x${shot.screenshot.height}`);

        // What an agent is told about the view: the frame, 3D, and what is selected (nothing yet).
        const listed = panels().list();
        const described = await panels().describe(`viewer:${FRAME}`);
        check('an agent can list the view and ask what it shows',
            listed.some((panel) => panel.kind === 'viewer' && panel.filePath === FRAME)
                && described && described.kind === 'viewer' && described.view === '3d' && described.frameName === 'My Cute Frame'
                && described.selection && Array.isArray(described.selection.members),
            described && JSON.stringify({ view: described.view, frame: described.frameName }));

        const grain = await inShell(`(() => {
            const doc = ${viewDoc};
            const app = doc.querySelector('kigumi-app');
            const select = doc.getElementById('timber-texture-select');
            const choose = (style) => { select.value = style; select.dispatchEvent(new Event('change')); };
            const before = app.timberTexture;
            choose('rings');
            const saved = app.collectViewerSettingsPayload();
            const bundles = [...app.sceneManager.bundles()];
            const materialsMatch = bundles.every(bundle =>
                Boolean(bundle.mesh.material.defines.TIMBER_GRAIN) === (bundle.memberType === 'timber'));
            choose('none');
            app.applyPersistedViewerSettings(saved);
            const restored = app.timberTexture;
            app.setTimberTexture(before);
            return { before, materialsMatch, restored, saved: saved.ui.timberTexture };
        })()`);
        check('a timber texture is drawn on the wood and survives saving and restoring options',
            grain.materialsMatch && grain.saved === 'rings' && grain.restored === 'rings', JSON.stringify(grain));

        // Joint faces are shaded apart from the stock, from the options' control.
        const shading = await inShell(`(() => {
            const doc = ${viewDoc};
            const app = doc.querySelector('kigumi-app');
            const select = doc.getElementById('joint-render-mode-select');
            const choose = (mode) => { select.value = mode; select.dispatchEvent(new Event('change')); };
            const jointed = [...app.sceneManager.bundles()].filter(b => b.mesh.userData.faceColorSource?.jointFaces.length);
            const shaded = () => jointed.filter(b => b.mesh.material.vertexColors
                && Array.from(b.mesh.geometry.getAttribute('color').array).some(v => v < 1)).length;
            const before = shaded();
            choose('shadeJointFaces');
            const saved = app.collectViewerSettingsPayload().ui.jointRenderMode;
            return { jointed: jointed.length, before, during: shaded(), saved };
        })()`);
        await sleep(300);
        await capture('03b-shaded-joint-faces');
        const unshaded = await inShell(`(() => {
            const doc = ${viewDoc};
            const select = doc.getElementById('joint-render-mode-select');
            select.value = 'plain';
            select.dispatchEvent(new Event('change'));
            return [...doc.querySelector('kigumi-app').sceneManager.bundles()].filter(b => b.mesh.material.vertexColors).length;
        })()`);
        check('shading joint faces colours every jointed timber, is saved with the options, and turns off again',
            shading.jointed > 0 && shading.before === 0 && shading.during === shading.jointed
                && shading.saved === 'shadeJointFaces' && unshaded === 0, JSON.stringify({ ...shading, unshaded }));

        // The edge darkness slider takes the edge lines to solid black, and back.
        const edges = (percent) => inShell(`(() => {
            const doc = ${viewDoc};
            const app = doc.querySelector('kigumi-app');
            const slider = doc.getElementById('edge-darkness-slider');
            slider.value = '${percent}';
            slider.dispatchEvent(new Event('input'));
            const material = [...app.sceneManager.bundles()].find(b => b.edges && b.edges.visible).edges.material;
            return { color: material.color.getHex(), saved: app.collectViewerSettingsPayload().ui.edgeLineDarknessPercent };
        })()`);
        const themed = await edges(0);
        const black = await edges(100);
        // The opacity follows on the viewer's next render.
        const opacity = () => inShell(`[...${viewDoc}.querySelector('kigumi-app').sceneManager.bundles()].find(b => b.edges && b.edges.visible).edges.material.opacity`);
        await waitFor(async () => (await opacity()) === 1, { timeoutMs: 5000 }).catch(() => null);
        const blackOpacity = await opacity();
        await capture('03c-dark-edges');
        const edgesRestored = await edges(0);
        check('edge darkness takes the edge lines to opaque black, is saved with the options, and turns off again',
            themed.color !== 0 && black.color === 0 && blackOpacity === 1 && black.saved === 100 && edgesRestored.color === themed.color,
            JSON.stringify({ themed, black, blackOpacity, edgesRestored }));

        // The mouse controls hint can be turned off, and back on.
        const hint = () => inShell(`(() => {
            const el = ${viewDoc}.getElementById('hint');
            return el ? getComputedStyle(el).fontSize : null;
        })()`);
        const hintShown = await hint();
        await inShell(`${viewDoc}.querySelector('kigumi-app').setShowNavigationHint(false)`);
        await sleep(200);
        const hintHidden = await hint();
        await inShell(`${viewDoc}.querySelector('kigumi-app').setShowNavigationHint(true)`);
        await sleep(200);
        check('the mouse controls hint shows at 13px and can be turned off', hintShown === '13px' && hintHidden === null && (await hint()) === '13px',
            `${hintShown} -> ${hintHidden}`);

        // Touch: one finger orbits, two fingers spreading zoom in.
        const touched = await inShell(`(async () => {
            const doc = ${viewDoc};
            const app = doc.querySelector('kigumi-app');
            const canvas = doc.getElementById('c');
            const box = canvas.getBoundingClientRect();
            const cx = box.left + box.width / 2;
            const cy = box.top + box.height / 2;
            const touch = (type, id, x, y) => canvas.dispatchEvent(new PointerEvent(type, {
                pointerId: id, pointerType: 'touch', isPrimary: id === 1, clientX: x, clientY: y, bubbles: true, cancelable: true }));
            const camera = () => ({ dir: app.cameraController.cameraOffsetDir.toArray().map((n) => n.toFixed(4)).join(), dist: app.cameraController.orbitDist });
            const start = camera();
            const c = app.cameraController;
            const saved = { dir: c.cameraOffsetDir.clone(), up: c.cameraUpVector.clone(), dist: c.orbitDist, cx: c.cx, cy: c.cy, cz: c.cz };
            touch('pointerdown', 1, cx, cy);
            for (let step = 1; step <= 8; step++) touch('pointermove', 1, cx + step * 15, cy);
            touch('pointerup', 1, cx + 120, cy);
            const orbited = camera();
            touch('pointerdown', 1, cx - 40, cy);
            touch('pointerdown', 2, cx + 40, cy);
            for (let step = 1; step <= 8; step++) touch('pointermove', 2, cx + 40 + step * 15, cy);
            touch('pointerup', 2, cx + 160, cy);
            touch('pointerup', 1, cx - 40, cy);
            const pinched = camera();
            c.cameraOffsetDir.copy(saved.dir);
            c.cameraUpVector.copy(saved.up);
            Object.assign(c, { orbitDist: saved.dist, cx: saved.cx, cy: saved.cy, cz: saved.cz });
            app.updateCamera();
            return { turned: orbited.dir !== start.dir, closer: pinched.dist < orbited.dist };
        })()`);
        check('one finger orbits the view and two fingers spreading zoom in', touched && touched.turned && touched.closer, JSON.stringify(touched));

        // Every panel over the view collapses from its header, and comes back.
        const overlayState = () => inShell(`(() => {
            const doc = ${viewDoc};
            return {
                selection: !doc.querySelector('#info-panel .ip-body'),
                layers: doc.querySelector('#layers-view .lp-panel').classList.contains('lp-collapsed'),
                camera: doc.getElementById('gizmo-panel').classList.contains('is-collapsed'),
            };
        })()`);
        const clickHeaders = () => inShell(`(() => {
            const doc = ${viewDoc};
            for (const selector of ['#info-panel .ov-header', '#layers-view .ov-header', '#gizmo-panel .ov-header']) {
                doc.querySelector(selector).click();
            }
        })()`);
        const before = await overlayState();
        await clickHeaders();
        await sleep(200);
        const toggled = await overlayState();
        await capture('02b-collapsed');
        await clickHeaders();
        await sleep(200);
        const restored = await overlayState();
        await capture('02c-expanded');
        const cubeWidth = await waitFor(() => inShell(`${viewDoc}.getElementById('gizmo-cube-c').width`), { timeoutMs: 5000 });
        check('the selection, layers and camera panels collapse from their headers and come back',
            ['selection', 'layers', 'camera'].every((name) => toggled[name] !== before[name] && restored[name] === before[name])
                && cubeWidth > 50,
            `${JSON.stringify(before)} -> ${JSON.stringify(toggled)}, cube ${cubeWidth}px`);

        const kinds = await inShell(`(() => {
            const doc = ${viewDoc}, app = doc.querySelector('kigumi-app');
            const key = Array.from(app.sceneManager.keys())[0];
            const metadata = app.memberMetadataByKey.get(key);
            const originalClass = metadata.mesh.timberClass;
            const titles = {};
            try {
                for (const kind of ['Timber', 'Board', 'RoundTimber', 'RegularPolygonTimber', 'MeshTimber', 'STLTimber']) {
                    metadata.mesh.timberClass = kind;
                    app.selectMembers([key], false);
                    app.selectionPanel.updateInfo(app.currentFrameData);
                    titles[kind] = doc.querySelector('#info-panel .ip-breadcrumb').textContent;
                }
            } finally {
                metadata.mesh.timberClass = originalClass;
                app.selectMembers([], false);
            }
            return { titles, name: metadata.name };
        })()`);
        for (const [kind, suffix] of Object.entries({Timber:'', Board:'', RoundTimber:' (round)', RegularPolygonTimber:' (polygon)', MeshTimber:' (mesh)', STLTimber:' (mesh)'})) {
            check('selection title labels ' + kind, kinds.titles[kind] === 'Selected: ' + kinds.name + suffix, kinds.titles[kind]);
        }
        check('assembly preview has one beta option and no separate timeline toggle', await inShell(`(() => {
            const doc = ${viewDoc};
            return !!doc.querySelector('#beta-assembly-toggle') && !doc.querySelector('#assembly-timeline-toggle');
        })()`));

        // A right click on a timber in the view: focus on it, the features lit under the pointer, export it.
        const rightClick = await inShell(`(async () => {
            const doc = ${viewDoc};
            const app = doc.querySelector('kigumi-app');
            const canvas = app.renderRoot.querySelector('#c');
            const box = canvas.getBoundingClientRect();
            let at = null;
            for (let fy = 0.3; fy <= 0.7 && !at; fy += 0.05) {
                for (let fx = 0.3; fx <= 0.7 && !at; fx += 0.05) {
                    const x = box.left + box.width * fx, y = box.top + box.height * fy;
                    const hit = app._findMemberAtClientPoint(x, y);
                    if (hit) at = { x, y, key: hit.memberKey };
                }
            }
            if (!at) return { error: 'no timber under the canvas middle' };
            // Features light on a timber that is selected, as a first click selects it.
            app.selectMembers([at.key], false);
            await new Promise((resolve) => setTimeout(resolve, 100));
            const pointer = { bubbles: true, clientX: at.x, clientY: at.y };
            canvas.dispatchEvent(new doc.defaultView.PointerEvent('pointermove', pointer));
            for (let i = 0; i < 40 && !(app._hover && app._hover.drawn); i += 1) {
                await new Promise((resolve) => setTimeout(resolve, 100));
            }
            canvas.dispatchEvent(new doc.defaultView.MouseEvent('mousedown', { ...pointer, button: 2 }));
            doc.defaultView.dispatchEvent(new doc.defaultView.MouseEvent('mouseup', { ...pointer, button: 2 }));
            await new Promise((resolve) => setTimeout(resolve, 200));
            const menu = doc.querySelector('#member-context-menu');
            return {
                rows: menu ? Array.from(menu.children).map((row) => row.className.includes('divider') ? '---'
                    : (row.className.includes('heading') ? '# ' : '') + row.textContent.trim()) : [],
            };
        })()`);
        await capture('02e-timber-menu');
        const rows = rightClick.rows || [];
        const exportAt = rows.findIndex((row) => row.startsWith('# export '));
        await inShell(`${viewDoc}.querySelector('kigumi-app').selectMembers([], false)`);
        check('a right click on a timber offers to focus on it, the features under the pointer, then export',
            /^focus camera on \S/.test(rows[0] || '') && rows[1] === '---' && rows[2] && rows[2].startsWith('# features here')
                && rows[exportAt - 1] === '---' && rows[exportAt + 1] === 'stl' && rows[exportAt + 2] === 'step'
                && !rows.includes('copy for ai'),
            JSON.stringify(rightClick));
        const focused = await inShell(`(async () => {
            const app = ${viewDoc}.querySelector('kigumi-app');
            const before = app.cameraController.orbitDist;
            const row = ${viewDoc}.querySelector('#member-context-menu .context-menu-item');
            if (row) row.click();
            await new Promise((resolve) => setTimeout(resolve, 600));
            return { before, after: app.cameraController.orbitDist, open: Boolean(${viewDoc}.querySelector('#member-context-menu')) };
        })()`);
        check('choosing "focus camera on" frames that timber and closes the menu',
            focused.after < focused.before && !focused.open, JSON.stringify(focused));

        // A right click on a row of the layers tree offers to copy it for an assistant, not the
        // browser's cut/copy/paste.
        clipboard.writeText('');
        const menuItems = await inShell(`(async () => {
            const doc = ${viewDoc};
            if (doc.querySelector('#layers-view .lp-panel').classList.contains('lp-collapsed')) {
                doc.querySelector('#layers-view .ov-header').click();
            }
            await new Promise((resolve) => setTimeout(resolve, 100));
            const row = doc.querySelector('#layers-view .lp-row-timber');
            const box = row.getBoundingClientRect();
            row.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: box.left + 5, clientY: box.top + 5 }));
            await new Promise((resolve) => setTimeout(resolve, 100));
            return Array.from(doc.querySelectorAll('#member-context-menu .context-menu-item')).map((item) => item.textContent.trim());
        })()`);
        await inShell(`(() => {
            const doc = ${viewDoc};
            const copy = Array.from(doc.querySelectorAll('#member-context-menu .context-menu-item'))
                .find((item) => item.textContent.trim() === 'copy for ai');
            if (copy) copy.click();
        })()`);
        const copied = await waitFor(() => clipboard.readText() || null, { timeoutMs: 5000 }).catch(() => '');
        check('a right click on a timber in the layers tree copies its name for an assistant',
            menuItems.includes('copy for ai') && menuItems.includes('copy with details for ai')
                && copied.startsWith('patterns/structures/my_cute_frame.py › '),
            `${menuItems.join(' | ')} -> ${JSON.stringify(copied)}`);
    },
};
