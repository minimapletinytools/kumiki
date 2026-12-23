// The options' save button: greyed out until an option changes, "options saved" beside it once
// clicked; reset puts the options back to their defaults. The workspace's settings file is put
// back as it was.

const fs = require('fs');
const path = require('path');

module.exports = {
    name: 'options-save',
    async run({ check, inShell, waitFor, openFrame, viewDoc, showTab, FRAME, REPO }) {
        const file = path.join(REPO, '.kigumi', 'kigumi-settings.json');
        const before = fs.existsSync(file) ? fs.readFileSync(file) : null;
        const state = () => inShell(`(() => {
            const doc = ${viewDoc};
            const save = doc.getElementById('save-settings-btn');
            const reset = doc.getElementById('reset-settings-btn');
            return save && reset ? { save: save.disabled, reset: reset.disabled, ruler: doc.getElementById('scale-ruler-toggle').checked,
                inverted: doc.getElementById('invert-vertical-orbit-toggle').checked,
                saved: !!doc.querySelector('#render-controls .viewer-settings-saved') } : null;
        })()`);
        const settle = () => inShell('new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))');
        try {
            await openFrame(FRAME);
            await showTab('options');
            const opened = await waitFor(async () => { const s = await state(); return s && s.save ? s : null; }, { timeoutMs: 20000 }).catch(() => null);
            check('save is greyed out while nothing has changed', opened);

            await inShell(`${viewDoc}.getElementById('scale-ruler-toggle').click()`);
            await settle();
            check('changing an option makes save clickable', (await state())?.save === false);

            // Up/down turns the other way once inverted; left/right as before.
            const turned = () => inShell(`(() => {
                const app = ${viewDoc}.querySelector('kigumi-app');
                const controller = app.activeViewport.cameraController;
                const before = controller.getOffsetAngles();
                app.orbitActiveViewport(5, 5);
                const after = controller.getOffsetAngles();
                app.orbitActiveViewport(-5, -5);
                return { across: after.theta - before.theta, up: after.phi - before.phi };
            })()`);
            const usual = await turned();
            await inShell(`${viewDoc}.getElementById('invert-vertical-orbit-toggle').click()`);
            await settle();
            const inverted = await turned();
            check('inverting up/down turns the camera the other way up and down only', usual.up !== 0
                && Math.abs(usual.up + inverted.up) < 1e-9 && Math.abs(usual.across - inverted.across) < 1e-9,
                JSON.stringify({ usual, inverted }));

            await inShell(`${viewDoc}.getElementById('save-settings-btn').click()`);
            const saved = await waitFor(async () => { const s = await state(); return s && s.saved && s.save ? s : null; }, { timeoutMs: 10000 }).catch(() => null);
            check('saving says so beside the button and greys it out again', saved);
            const kept = JSON.stringify(JSON.parse(fs.readFileSync(file, 'utf8')));
            check('the saved options say up/down is inverted', kept.includes('"invertVerticalOrbit":true'), kept);

            await inShell(`${viewDoc}.getElementById('reset-settings-btn').click()`);
            await settle();
            const reset = await state();
            check('reset puts the options back to their defaults', reset && reset.reset === true && reset.ruler === false && reset.inverted === false);
            
        } finally {
            if (before === null) fs.rmSync(file, { force: true });
            else fs.writeFileSync(file, before);
        }
    },
};
