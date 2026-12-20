// A frame's own 3D measurements and notes (Frame.with_measurements, with_notes): the 3D view draws them, the
// measurements marked as the code's and the notes lying in their planes. A drawing's note is set on its sheet.

const fs = require('fs');
const path = require('path');

// The starter frame, renamed, measured along its left side and across its two sides.
const MEASURED_FRAME = (starter) => `${starter.replace('@frame\ndef my_cute_frame(', 'def my_cute_frame(')
    .replace(/my_cute_frame\(/g, '_base_frame(').replace(/"My Cute Frame"/g, '"Measured Frame"')}

@frame
def measured_frame(k: Optional[Kiwari] = None) -> Frame:
    built = _base_frame(k)
    left, right = (built.cut_timber_of(one) for one in built.timbers_matching("Left Side", "Right Side"))
    from kumiki.drawings.drawing import Drawing, shop_drawing_viewports
    noted = Drawing(name="noted side", timbers=[left.timber], viewports=shop_drawing_viewports(),
                    notes={"Front": [Note("LEFT SIDE", at=left.face(TimberFace.BOTTOM), font_size=mm(8))]})
    return replace(built, drawings=[*built.drawings, noted]).with_measurements([
        Measure(left.face(TimberFace.BOTTOM), left.face(TimberFace.TOP), label="side {value}"),
        Measure(left.face(TimberFace.LEFT), right.face(TimberFace.RIGHT)),
    ]).with_notes([
        Note("FLOOR", at=(0, 0, 0), font_size=mm(60)),
        Note("a note on the side of this timber, wrapped in its box", at=left.face(TimberFace.RIGHT),
             plane=left.face(TimberFace.RIGHT), font_size=mm(20), box_size=(mm(220), mm(80))),
    ])
`;

module.exports = {
    name: 'frame-measurements',
    async run({ check, inShell, waitFor, sleep, capture, runAppCommand, openFrame, viewDoc, FRAME }) {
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
            const notes = () => inShell(`[...${viewDoc}.querySelectorAll('#measurement-overlay .drawing-note')].map((one) => ({
                lines: [...one.querySelectorAll('text')].map((line) => line.textContent),
                matrix: one.getAttribute('transform').match(/-?[\\d.e-]+/g).map(Number) }))`);
            // Once the camera has come to rest on the frame.
            const laid = await waitFor(async () => {
                const found = await notes();
                const flat = found.find((one) => one.lines.join() === 'FLOOR');
                return flat && Math.abs(flat.matrix[1]) > 1e-4 ? found : null;
            }, { timeoutMs: 30000 }).catch(() => notes());
            const floor = laid.find((one) => one.lines.join() === 'FLOOR');
            const wrapped = laid.find((one) => one.lines.length > 1);
            // Seen from above at an angle, text on the floor leans: its across is not level on screen.
            check('the 3D view lays the frame\'s notes in their planes, wrapping one in its box',
                laid.length === 2 && floor && Math.abs(floor.matrix[1]) > 1e-4 && wrapped && wrapped.lines.length <= 3
                && wrapped.lines.join(' ') === 'a note on the side of this timber, wrapped in its box'.split(' ').slice(0, wrapped.lines.join(' ').split(' ').length).join(' '),
                JSON.stringify(laid));
            // The picture is for a person: give the frame time to finish drawing.
            await sleep(6000);
            await capture('frame-measurements-3d');

            // What the agent's measure tool runs: shown in the view at once, and not saved.
            const ends = { a: { timber: 'Back Cross', feature: 'front' }, b: { timber: 'Back Cross', feature: 'back' } };
            const measured = await runAppCommand('kigumi.automationMeasure', { filePath: file, ...ends, label: 'cross {value}' });
            const drawn = await waitFor(() => inShell(`(() => {
                const labels = [...${viewDoc}.querySelectorAll('#measurement-overlay .dim-label')].map((one) => one.textContent.trim());
                return labels.some((label) => label.startsWith('cross ')) ? labels : null; })()`), { timeoutMs: 10000 }).catch(() => null);
            const saved = fs.existsSync(path.join(path.dirname(file), '.kigumi', 'drawings', `${path.basename(file, '.py')}.json`));
            check('a measurement the agent asks for is drawn in the 3D view with its value, unsaved',
                measured && measured.ok && measured.value && measured.value.unit === 'length' && measured.value.value > 0
                && drawn && drawn.length === 3 && !saved, JSON.stringify({ measured, drawn, saved }));
            const gone = await runAppCommand('kigumi.automationMeasure', { filePath: file, ...ends, remove: true });
            const missing = await runAppCommand('kigumi.automationMeasure', { filePath: file, a: { timber: 'Nope', feature: 'top' }, b: ends.b });
            check('the agent can take it away again, and is told of a timber that is not there',
                gone && gone.removed === true && missing && missing.ok === false && /The timbers are/.test(missing.error),
                JSON.stringify({ gone, missing }));

            await runAppCommand('kigumi.automationDrawings', { filePath: file, open: 'noted side' });
            const onSheet = await waitFor(async () => { const found = await notes(); return found.some((one) => one.lines.join() === 'LEFT SIDE') ? found : null; },
                { timeoutMs: 30000 }).catch(() => []);
            check('a drawing\'s note is set upright on its sheet',
                onSheet.length === 1 && onSheet[0].lines.join() === 'LEFT SIDE' && Math.abs(onSheet[0].matrix[1]) < 1e-9
                && onSheet[0].matrix[0] > 0, JSON.stringify(onSheet));
            await sleep(3000);
            await capture('frame-notes-drawing');
        } finally {
            fs.rmSync(file, { force: true });
        }
    },
};
