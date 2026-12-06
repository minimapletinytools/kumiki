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

            await inShell(`${viewDoc}.getElementById('save-settings-btn').click()`);
            const saved = await waitFor(async () => { const s = await state(); return s && s.saved && s.save ? s : null; }, { timeoutMs: 10000 }).catch(() => null);
            check('saving says so beside the button and greys it out again', saved);

            await inShell(`${viewDoc}.getElementById('reset-settings-btn').click()`);
            await settle();
            const reset = await state();
            check('reset puts the options back to their defaults', reset && reset.reset === true && reset.ruler === false);
            
        } finally {
            if (before === null) fs.rmSync(file, { force: true });
            else fs.writeFileSync(file, before);
        }
    },
};
