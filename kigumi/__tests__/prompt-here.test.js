const { BUTTON_SIZE, cornerPlaces, extentsOf, placeBox, placeButton } = require('../webview/prompt-here.js');

const view = { width: 800, height: 600 };
const extents = { left: 300, top: 200, right: 500, bottom: 400 };
const nothing = () => 0;

test('the extents are the box around the points', () => {
    expect(extentsOf([{ x: 3, y: 9 }, { x: 1, y: 4 }, { x: NaN, y: 0 }])).toEqual({ left: 1, top: 4, right: 3, bottom: 9 });
    expect(extentsOf([])).toBeNull();
});

test('the button goes outside the corner nearest the click', () => {
    const corner = (x, y) => placeButton({ extents, view, clicked: { x, y }, covering: nothing });
    expect(corner(320, 220).corner).toBe('topLeft');
    expect(corner(490, 390).corner).toBe('bottomRight');
    const { x, y } = corner(490, 210);
    expect([x >= 500, y + BUTTON_SIZE <= 200]).toEqual([true, true]);
});

test('a corner that covers something gives way to the next nearest; if all do, the one covering least', () => {
    const at = (covering) => placeButton({ extents, view, clicked: { x: 320, y: 220 }, covering }).corner;
    expect(at(({ corner }) => (corner === 'topLeft' ? 1 : 0))).not.toBe('topLeft');
    expect(at(({ corner }) => (corner === 'bottomRight' ? 1 : 5))).toBe('bottomRight');
});

test('every place is in the view, however far the selection runs out of it', () => {
    for (const place of cornerPlaces({ left: -900, top: -50, right: 2000, bottom: 9000 }, view)) {
        expect(place.x).toBeGreaterThanOrEqual(0);
        expect(place.y).toBeGreaterThanOrEqual(0);
        expect(place.x + BUTTON_SIZE).toBeLessThanOrEqual(view.width);
        expect(place.y + BUTTON_SIZE).toBeLessThanOrEqual(view.height);
    }
});

test('out of view, or with nothing to place it by, there is no button', () => {
    expect(placeButton({ extents: { left: 900, top: 0, right: 950, bottom: 10 }, view, clicked: { x: 0, y: 0 }, covering: nothing })).toBeNull();
    expect(placeButton({ extents: null, view, clicked: { x: 0, y: 0 }, covering: nothing })).toBeNull();
});

test('the box opens at the button, kept in the view', () => {
    expect(placeBox({ x: 100, y: 100 }, { width: 280, height: 90 }, view)).toEqual({ x: 100, y: 100 });
    const { x, y } = placeBox({ x: 790, y: 590 }, { width: 280, height: 90 }, view);
    expect(x + 280).toBeLessThanOrEqual(view.width);
    expect(y + 90).toBeLessThanOrEqual(view.height);
});
