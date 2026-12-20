// A frame's own 3D measurements (Frame.with_measurements): the 3D view draws them, marked as the code's.

const fs = require('fs');
const path = require('path');

// The starter frame, renamed, measured along its left side and across its two sides.
const MEASURED_FRAME = (starter) => `${starter.replace('@frame\ndef my_cute_frame(', 'def my_cute_frame(')
    .replace(/my_cute_frame\(/g, '_base_frame(').replace(/"My Cute Frame"/g, '"Measured Frame"')}

@frame
def measured_frame(k: Optional[Kiwari] = None) -> Frame:
    built = _base_frame(k)
    left, right = (built.cut_timber_of(one) for one in built.timbers_matching("Left Side", "Right Side"))
    return built.with_measurements([
        Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP), label="side {value}"),
        Measure(left.face(TimberFace.LEFT), right.face(TimberFace.RIGHT)),
    ])
`;

module.exports = {
    name: 'frame-measurements',
    async run({ check, inShell, waitFor, sleep, capture, openFrame, viewDoc, FRAME }) {
        const file = path.join(path.dirname(FRAME), '_frame_measurements_scenario_frame.py');
        fs.writeFileSync(file, MEASURED_FRAME(fs.readFileSync(FRAME, 'utf8')));
        try {
            await openFrame(file);
            const shown = await waitFor(() => inShell(`(() => {
                const app = ${viewDoc}.querySelector('kigumi-app');
                const drawing = app && app.sceneStore.drawings().find((one) => one.id === 'three-d-measurements');
                const measures = drawing ? drawing.viewports.flatMap((viewport) => viewport.measurements || []) : [];
                const labels = [...app.querySelectorAll('#measurement-overlay .dim-label')].map((one) => one.textContent.trim());
                return measures.length && labels.length >= measures.length
                    ? { origins: measures.map((one) => one.origin), labels, inDrawing: app.isInDrawing } : null;
            })()`), { timeoutMs: 60000 }).catch(() => null);
            check('the 3D view draws the measurements the frame declares, as the code\'s',
                shown && !shown.inDrawing && shown.origins.join() === 'code,code'
                && shown.labels.some((label) => /^side \d/.test(label)), JSON.stringify(shown));
            // The picture is for a person: give the frame time to finish drawing.
            await sleep(6000);
            await capture('frame-measurements-3d');
        } finally {
            fs.rmSync(file, { force: true });
        }
    },
};
