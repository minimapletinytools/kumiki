const { controlFor, inProject, sheetHeight } = require('../webview/shell/phone-layout.js');

const workspace = { name: 'Shed', path: 'Shed', root: '/projects/shed' };
const own = { id: 'a', filePath: '/projects/shed/frame.py' };
const example = { id: 'b', filePath: '/lib/kumiki/patterns/x.py' };
const of = (more) => controlFor({ active: own, chrome: null, workspace, menuOpen: false, agentExpanded: false, ...more });

test("a project's own file has neither Back nor close", () => {
    expect(of({})).toBeNull();
    expect(of({ active: null })).toBeNull();
    expect(of({ active: { id: 'log', filePath: null } })).toBeNull();
});

test('Back is for a file outside the project, or a drawing, which comes first', () => {
    expect(of({ active: example })).toBe('file');
    expect(of({ chrome: { sheet: false, drawing: true } })).toBe('drawing');
    expect(of({ active: example, chrome: { sheet: false, drawing: true } })).toBe('drawing');
});

test('an open panel has its close button, and no Back', () => {
    expect(of({ chrome: { sheet: true, drawing: false } })).toBe('close');
    expect(of({ active: example, chrome: { sheet: true, drawing: true } })).toBe('close');
});

test('there is no Back behind the project menu or the open agent', () => {
    expect(of({ active: example, menuOpen: true })).toBeNull();
    expect(of({ active: example, agentExpanded: true })).toBeNull();
    expect(of({ chrome: { sheet: false, drawing: true }, agentExpanded: true })).toBeNull();
});

test('a folder that only starts alike is not the project', () => {
    expect(inProject('/projects/shed-2/frame.py', workspace)).toBe(false);
});

test("the agent sheet's handle keeps it between a least height and short of the top; dragged well below, it folds", () => {
    expect(sheetHeight(400, 800)).toBe(400);
    expect(sheetHeight(100, 800)).toBe(160);
    expect(sheetHeight(2000, 800)).toBe(736);
    expect(sheetHeight(60, 800)).toBeNull();
    // With the keyboard up there is little room: never less than the least.
    expect(sheetHeight(300, 200)).toBe(160);
});
