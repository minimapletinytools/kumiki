const { phantomSegment, alongForPointer, slideRange, slidePlacementForPointer } = require('../webview/measurements.js');

describe('phantomSegment: a feature drawn on to a point past its end', () => {
    const extent = [[0, 0, 0], [3, 0, 0]];

    test('nothing when the point is on the feature', () => {
        expect(phantomSegment(extent, [1.5, 0, 0])).toBeNull();
        expect(phantomSegment(extent, [3, 0, 0])).toBeNull();
    });

    test('from the nearer end, past either end', () => {
        expect(phantomSegment(extent, [5, 0, 0])).toEqual({ from: [3, 0, 0], to: [5, 0, 0] });
        expect(phantomSegment(extent, [-2, 0, 0])).toEqual({ from: [0, 0, 0], to: [-2, 0, 0] });
    });

    test('nothing for a feature with no extent to draw on: a point, or a plane', () => {
        expect(phantomSegment(null, [5, 0, 0])).toBeNull();
    });
});

describe('alongForPointer: sliding a dimension along its features', () => {
    // Along the page's x, 10 pixels to a world unit.
    const slide = { x: 1, y: 0, perWorld: 10 };

    test('only the pointer travel along the slide counts', () => {
        expect(alongForPointer(0.5, { x: 20, y: 40 }, slide)).toBeCloseTo(2.5, 9);
    });

    test('backwards is negative', () => {
        expect(alongForPointer(0, { x: -15, y: 0 }, slide)).toBeCloseTo(-1.5, 9);
    });

    test('nothing to slide along when it has no length on the page', () => {
        expect(alongForPointer(0, { x: 5, y: 0 }, { x: 1, y: 0, perWorld: 0 })).toBeNull();
    });
});

describe('a sliding dimension dragged past the end of its features', () => {
    // Two posts seen from the front, z up the page: 2 m and 3 m tall, anchors 1 m up.
    const extents = { a: [[0, 0, 2], [0, 0, 0]], b: [[1, 0, 0], [1, 0, 3]] };
    const anchors = { a: [0, 0, 1], b: [1, 0, 1] };
    const range = slideRange(extents, anchors, [0, 0, 1]);
    const slide = { x: 0, y: -1, perWorld: 100 };
    const run = { from: { x: 0, y: 300 }, to: { x: 100, y: 300 }, perWorld: 100 };

    it('can slide as far as both features go', () => {
        expect(range).toEqual([-1, 1]);
        expect(slideRange({ a: extents.a, b: null }, anchors, [0, 0, 1])).toBeNull();
        expect(slideRange({ a: [[0, 0, 0], [0, 0, 1]], b: [[1, 0, 2], [1, 0, 3]] },
            { a: [0, 0, 1], b: [1, 0, 1] }, [0, 0, 1])).toBeNull();
    });

    it('rides on the features while the pointer is beside them', () => {
        const placed = slidePlacementForPointer({ along: 0, offsetPx: 0 }, { x: 0, y: -50 }, slide, run, range);
        expect(placed.along).toBeCloseTo(0.5);
        expect(placed.offset).toBeCloseTo(0);
    });

    it('stops its anchors at the end and goes on alone', () => {
        const placed = slidePlacementForPointer({ along: 0, offsetPx: 0 }, { x: 0, y: -150 }, slide, run, range);
        expect(placed.along).toBeCloseTo(1);
        // Up the page is against the offset's direction for anchors running left to right.
        expect(placed.offset).toBeCloseTo(-0.5);
    });

    it('starts from where a lane set it off, and comes back on to the features', () => {
        // 1.5 m below the anchors, so 0.5 m below the feet: dragged 1 m up, it sits 0.5 m up the posts.
        const placed = slidePlacementForPointer({ along: 0, offsetPx: 150 }, { x: 0, y: -100 }, slide, run, range);
        expect(placed.along).toBeCloseTo(-0.5);
        expect(placed.offset).toBeCloseTo(0);
    });

    it('is not placed this way in a view at a slant', () => {
        expect(slidePlacementForPointer({ along: 0, offsetPx: 0 }, { x: 0, y: -50 },
            { x: 0.7071, y: -0.7071, perWorld: 100 }, run, range)).toBeNull();
    });
});

describe('a note\'s lines', () => {
    const { noteLines } = require('../webview/measurements.js');

    test('without a box they are as written', () => {
        expect(noteLines('one long line that is never wrapped\nand a second', 0.01, null))
            .toEqual(['one long line that is never wrapped', 'and a second']);
    });

    test('in a box they wrap at its width, keeping a long word whole, and stop at its height', () => {
        // Letters are taken as 0.55 of the text height: 10 fit across, and lines are 1.25 heights apart.
        expect(noteLines('aaa bbb ccc ddd', 1, [5.5, 2.6])).toEqual(['aaa bbb', 'ccc ddd']);
        expect(noteLines('aaa bbb ccc ddd', 1, [5.5, 1.3])).toEqual(['aaa bbb']);
        expect(noteLines('extraordinarily long', 1, [5.5, 10])).toEqual(['extraordinarily', 'long']);
        expect(noteLines('tiny box', 1, [0.1, 0.1])).toEqual(['tiny']);
    });
});
