jest.mock('../webview/viewer-shared.js', () => ({ THREE_D_MEASUREMENTS_ID: 'three-d-measurements', vscode: null }));
const { CompactChrome } = require('../webview/viewer-compact.js');

const timbers = [{ key: 'a#0', name: 'a' }, { key: 'b#0', name: 'b' }, { key: 'c#0', name: 'c' }];
const joints = [{ id: 1, name: 'lap', timberKeys: ['a#0', 'b#0'] }, { id: 2, name: 'scarf', timberKeys: ['c#0'] }];
const FRAMES = [{ name: 'Shed', timberKeys: ['a#0', 'b#0'], jointIds: ['1'] }, { name: 'Bench', timberKeys: ['c#0'], jointIds: ['2'] }];
const frameOf = { plan: 0, bench: 1, both: -1 };

function chrome({ frames = [], inDrawing = false, locked = [] } = {}) {
    const app = {
        isInDrawing: inDrawing,
        layers: { timbers, joints, frames, drawingFrameIndex: ({ id }) => frameOf[id] },
        selectionManager: { selectedTimbers: new Set() },
        sceneStore: { activeScene: () => ({ id: '3d' }), drawings: () => [...Object.keys(frameOf), 'three-d-measurements'].map((id) => ({ id })) },
        isMemberLocked: (key) => locked.includes(key),
        leaveDrawing() { app.isInDrawing = false; },
        selectMembers(keys) { app.selectionManager.selectedTimbers = new Set(keys); },
        setActiveScene(id) { app.opened = id; },
        requestUpdate() {},
        sidebar: { show() {} },
    };
    return { app, compact: new CompactChrome(app, { html: null, nothing: null, t: (key) => key }) };
}
const labels = (compact) => compact.listed().rows.map(({ label }) => label);
const tap = (compact, label) => compact.listed().rows.find((row) => row.label === label).open();

test('with one frame, each list is its things, and a joint opens its timbers', () => {
    const { compact } = chrome();
    compact.openSheet('timbers');
    expect(labels(compact)).toEqual(['a', 'b', 'c']);
    compact.openSheet('drawings');
    expect(labels(compact)).toEqual(['plan', 'bench', 'both']);
    compact.openSheet('joints');
    tap(compact, 'lap');
    expect(labels(compact)).toEqual(['a', 'b']);
    compact.listed().back();
    expect(labels(compact)).toEqual(['lap', 'scarf']);
    expect(compact.listed().back).toBeNull();
});

test('with several frames, each list is the frames, then what is in one', () => {
    const { compact } = chrome({ frames: FRAMES });
    compact.openSheet('timbers');
    expect(labels(compact)).toEqual(['Shed', 'Bench']);
    tap(compact, 'Shed');
    expect(compact.listed().title).toBe('Shed');
    expect(labels(compact)).toEqual(['a', 'b']);
    compact.listed().back();
    expect(labels(compact)).toEqual(['Shed', 'Bench']);

    compact.openSheet('joints');
    tap(compact, 'Shed');
    tap(compact, 'lap');
    expect(labels(compact)).toEqual(['a', 'b']);
    compact.listed().back();
    expect(labels(compact)).toEqual(['lap']);

    // A drawing of both frames is listed beside them.
    compact.openSheet('drawings');
    expect(labels(compact)).toEqual(['Shed', 'Bench', 'both']);
    tap(compact, 'Bench');
    expect(labels(compact)).toEqual(['bench']);
});

test('a tap selects one timber alone, again lets it go; a locked one stays; in a drawing it goes to 3D', () => {
    const { app, compact } = chrome({ inDrawing: true, locked: ['c#0'] });
    const selected = () => [...app.selectionManager.selectedTimbers];
    compact.openSheet('timbers');
    tap(compact, 'c');
    expect([selected(), app.isInDrawing]).toEqual([[], true]);
    tap(compact, 'a');
    expect([selected(), app.isInDrawing]).toEqual([['a#0'], false]);
    tap(compact, 'b');
    expect(selected()).toEqual(['b#0']);
    expect(compact.listed().rows.map((row) => row.selected)).toEqual([false, true, false]);
    tap(compact, 'b');
    expect(selected()).toEqual([]);
});

test('opening a drawing closes the list', () => {
    const { app, compact } = chrome();
    compact.openSheet('drawings');
    tap(compact, 'bench');
    expect([app.opened, compact.sheet]).toEqual(['bench', null]);
});
