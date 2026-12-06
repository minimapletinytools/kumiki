// A frame with finishing routines (the shed's drawings): "finishing design" shows at the view's bottom
// right while they run, lets clicks through, and goes when they end, also after a reload mid-run.

const path = require('path');

module.exports = {
    name: 'finishing',
    async run({ check, inShell, waitFor, capture, openFrame, viewDoc, REPO, logEntries }) {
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

        // A reload cancels the running job and starts another; the notice follows the new one, staying up
        // if the new one starts before the old one's end arrives. A run can be quicker than a poll, so
        // each time the notice comes or goes is recorded as it happens.
        const runs = () => new Set(logEntries().map((entry) => /finishing work in the background \((finishing-\d+)\)/.exec(entry.text))
            .filter(Boolean).map((match) => match[1]));
        // The notice can show before the first run's line is logged.
        await waitFor(() => (runs().size ? true : null), { timeoutMs: 30000 }).catch(() => null);
        const before = runs();
        await inShell(`(() => {
            const doc = ${viewDoc};
            const seen = doc.defaultView.__finishingSeen = [true];
            new MutationObserver(() => {
                const now = Boolean(doc.getElementById('finishing-notice'));
                if (seen.at(-1) !== now) seen.push(now);
            }).observe(doc.body, { childList: true, subtree: true });
            doc.querySelector('kigumi-app').requestRefresh();
        })()`);
        const seen = () => inShell(`${viewDoc}.defaultView.__finishingSeen`);
        const newRun = () => [...runs()].find((id) => !before.has(id));
        // A new run started, and the notice went once it was done.
        const done = await waitFor(async () => {
            const now = await seen();
            return newRun() && now && now.at(-1) === false && !(await notice()) ? { before: [...before], run: newRun(), seen: now } : null;
        }, { timeoutMs: 300000, intervalMs: 500 }).catch(() => null);
        check('a reload while they run shows it for the new run, and it goes once that run is done',
            Boolean(done), done ? JSON.stringify(done) : `${JSON.stringify(await seen())}; the log: ${logEntries()
                .filter((entry) => /finishing|refresh|[Bb]uilt|job/.test(entry.text)).slice(-15).map((entry) => entry.text).join(' | ')}`);
    },
};
