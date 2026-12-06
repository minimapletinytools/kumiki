// A frame with finishing routines (the shed's drawings): "finishing design" shows at the view's bottom
// right while they run, lets clicks through, and goes when they end, also after a reload mid-run.

const path = require('path');

module.exports = {
    name: 'finishing',
    async run({ check, inShell, waitFor, capture, openFrame, viewDoc, REPO }) {
        await openFrame(path.join(REPO, 'patterns', 'structures', 'learn_to_timber_frame_shed.py'));
        const notice = () => inShell(`(() => {
            const doc = ${viewDoc};
            const el = doc && doc.getElementById('finishing-notice');
            if (!el) return null;
            const box = el.getBoundingClientRect();
            const view = doc.getElementById('viewport').getBoundingClientRect();
            return { text: el.textContent.replace(/\\s+/g, ' ').trim(), pointerEvents: getComputedStyle(el).pointerEvents,
                corner: view.right - box.right < 20 && view.bottom - box.bottom < 20 };
        })()`);
        const shown = await waitFor(notice, { timeoutMs: 120000, intervalMs: 100 }).catch(() => null);
        check('while the frame\'s finishing routines run, "finishing design..." shows at the bottom right and lets clicks through',
            shown && shown.text === 'finishing design...' && shown.pointerEvents === 'none' && shown.corner, JSON.stringify(shown));
        await capture('finishing-notice');

        // A reload cancels the running job and starts another; the notice follows the new one.
        await inShell(`${viewDoc}.querySelector('kigumi-app').requestRefresh()`);
        const hidden = () => notice().then((now) => now === null);
        const between = await waitFor(hidden, { timeoutMs: 120000, intervalMs: 100 }).catch(() => false);
        const again = between && await waitFor(notice, { timeoutMs: 120000, intervalMs: 100 }).catch(() => null);
        const gone = again && await waitFor(hidden, { timeoutMs: 300000, intervalMs: 500 }).catch(() => false);
        check('a reload while they run hides it, shows it for the new run, and it goes once that run is done',
            Boolean(gone), JSON.stringify({ between, again }));
    },
};
