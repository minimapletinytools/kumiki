const { memberStateFor, appearanceFor, edgeLook } = require('../webview/member-states.js');
const {
    SELECTION_VISUAL_STATES, computeSelectionVisualContext, selectionVisualPolicy,
} = require('../webview/selection-visuals.js');

const DRAWING_CONTEXT_OPACITY = 0.12;
const PROFILE = { edgeOpacity: 0.9, reflectionOpacity: 0.2 };

/** _memberAppearance as it was before member states, kept to check nothing changed. */
function previousAppearance(memberKey, { hidden, visualContext, policy, baseSelectedOpacity, drawnMembers,
    showDrawingGhosts, profile, edgeLineVisibilityPercent, edgeMode }) {
    let name = 'normal';
    let opacity = baseSelectedOpacity;
    if (hidden) {
        name = 'hidden';
    } else if (visualContext.state === SELECTION_VISUAL_STATES.TIMBER_SELECTED_NO_SUB) {
        const selected = visualContext.selectedTimberSet.has(memberKey);
        name = selected ? 'selected' : 'ghost';
        opacity = selected ? baseSelectedOpacity : policy.dimmedOpacity;
    } else if (visualContext.hasSubselection) {
        const selected = visualContext.subselectionTimberKey === memberKey;
        name = selected ? 'selected' : 'ghost';
        opacity = selected ? policy.selectedTimberOpacity : policy.dimmedOpacity;
    }
    const isDrawingContext = name !== 'hidden' && Boolean(drawnMembers) && !drawnMembers.has(memberKey);
    if (isDrawingContext) {
        name = showDrawingGhosts ? 'ghost' : 'hidden';
        opacity = Math.min(opacity, DRAWING_CONTEXT_OPACITY);
    }
    const edgeOpacity = (profile ? profile.edgeOpacity * (edgeLineVisibilityPercent / 100)
        : (edgeLineVisibilityPercent / 100)) * (isDrawingContext ? DRAWING_CONTEXT_OPACITY : 1);
    return {
        name, opacity, edgeOpacity, edgesVisible: edgeMode !== 'none',
        reflectionOpacity: (profile ? profile.reflectionOpacity : 0.14) * opacity,
    };
}

const SELECTIONS = {
    nothing: [[], null],
    timber: [['post'], null],
    node: [['post'], { timberKey: 'post', path: ['cut'] }],
    deeperNode: [['post'], { timberKey: 'post', path: ['cut', 'tenon'] }],
    feature: [['post'], { timberKey: 'post', path: ['cut'], featureLabel: 'cheek' }],
};

describe('member states reproduce the appearance they replaced', () => {
    const cases = [];
    for (const [selectionName, [selected, focus]] of Object.entries(SELECTIONS)) {
        for (const memberKey of ['post', 'girt']) {
            for (const hidden of [false, true]) {
                for (const drawnMembers of [null, new Set(['post']), new Set(['girt'])]) {
                    for (const showDrawingGhosts of [true, false]) {
                        for (const profile of [PROFILE, null]) {
                            cases.push([selectionName, memberKey, hidden, drawnMembers, showDrawingGhosts,
                                profile, selected, focus]);
                        }
                    }
                }
            }
        }
    }

    test.each(cases)('%s / %s hidden=%s drawn=%p ghosts=%s', (
        _name, memberKey, hidden, drawnMembers, showDrawingGhosts, profile, selected, focus) => {
        const visualContext = computeSelectionVisualContext(selected, focus);
        const policy = selectionVisualPolicy(visualContext.state, 0.4);
        const settings = {
            baseSelectedOpacity: 0.95, policy, profile, edgeLineVisibilityPercent: 70, edgeMode: 'overlay',
            showDrawingGhosts, drawingContextOpacity: DRAWING_CONTEXT_OPACITY,
        };

        const state = memberStateFor(memberKey, { hidden, visualContext, drawnMembers });

        expect(appearanceFor(state, settings)).toEqual(previousAppearance(memberKey, {
            hidden, visualContext, policy, drawnMembers, ...settings,
        }));
    });
});

describe('member states', () => {
    const context = (selected, focus) => computeSelectionVisualContext(selected, focus);

    test.each([
        ['nothing', 'post', 'none'],
        ['timber', 'post', 'selected'],
        ['timber', 'girt', 'dimmed'],
        ['feature', 'post', 'drilledInto'],
        ['feature', 'girt', 'dimmed'],
    ])('with %s selected, %s is %s', (selection, key, expected) => {
        const [selected, focus] = SELECTIONS[selection];

        expect(memberStateFor(key, { visualContext: context(selected, focus) }).selection).toBe(expected);
    });

    test('a drawing names its subjects and leaves the rest as context', () => {
        const drawnMembers = new Set(['post']);
        const visualContext = context([], null);

        expect(memberStateFor('post', { visualContext, drawnMembers, inDrawing: true }).drawing).toBe('subject');
        expect(memberStateFor('girt', { visualContext, drawnMembers, inDrawing: true }).drawing).toBe('context');
        expect(memberStateFor('girt', { visualContext, inDrawing: false }).drawing).toBe('none');
    });

    test('a state is plain data, so it can be compared and folded', () => {
        const state = memberStateFor('post', { hidden: true, visualContext: context(['post'], null) });

        expect(JSON.parse(JSON.stringify(state))).toEqual(state);
    });
});

describe('a drawing has no timber selection', () => {
    const visualContext = computeSelectionVisualContext(
        ['post'], { timberKey: 'post', path: ['cut'], featureLabel: 'cheek' });
    const settings = {
        baseSelectedOpacity: 1,
        policy: selectionVisualPolicy(visualContext.state, 0.3),
        profile: PROFILE,
        edgeLineVisibilityPercent: 100,
        edgeMode: 'noOverlay',
        showDrawingGhosts: true,
        drawingContextOpacity: DRAWING_CONTEXT_OPACITY,
    };

    test('a picked feature leaves its timber opaque', () => {
        const state = memberStateFor('post',
            { visualContext, drawnMembers: new Set(['post']), inDrawing: true });
        const appearance = appearanceFor(state, settings);

        expect(state.selection).toBe('none');
        expect(appearance.name).toBe('normal');
        expect(appearance.opacity).toBe(1);
    });

    test('and leaves the drawing’s other subjects opaque too', () => {
        const state = memberStateFor('girt',
            { visualContext, drawnMembers: new Set(['post', 'girt']), inDrawing: true });

        expect(state.selection).toBe('none');
        expect(appearanceFor(state, settings).opacity).toBe(1);
    });

    test('the drawing still ghosts what it is not about', () => {
        const state = memberStateFor('girt',
            { visualContext, drawnMembers: new Set(['post']), inDrawing: true });

        expect(appearanceFor(state, settings).opacity).toBe(DRAWING_CONTEXT_OPACITY);
    });

    test('a drawing about everything makes every member a subject', () => {
        const state = memberStateFor('girt',
            { visualContext, drawnMembers: null, inDrawing: true });

        expect(state.drawing).toBe('subject');
        expect(appearanceFor(state, settings).opacity).toBe(1);
    });

    test('the model still fades the timber a feature is picked on', () => {
        const state = memberStateFor('post', { visualContext, inDrawing: false });

        expect(state.selection).toBe('drilledInto');
        expect(appearanceFor(state, settings).opacity).toBe(
            selectionVisualPolicy(SELECTION_VISUAL_STATES.FEATURE_SELECTED, 0.3).selectedTimberOpacity);
    });
});

describe('a locked member', () => {
    const { LOCKED_OPACITY_FACTOR } = require('../webview/member-states.js');
    const visualContext = computeSelectionVisualContext([], null);
    const settings = {
        baseSelectedOpacity: 1,
        policy: selectionVisualPolicy(visualContext.state, 0.3),
        profile: PROFILE,
        edgeLineVisibilityPercent: 100,
        edgeMode: 'noOverlay',
        showDrawingGhosts: true,
        drawingContextOpacity: DRAWING_CONTEXT_OPACITY,
    };

    test('is a state of its own', () => {
        expect(memberStateFor('post', { locked: true, visualContext }).locked).toBe(true);
        expect(memberStateFor('post', { visualContext }).locked).toBe(false);
    });

    test('is faded, faces and edges both', () => {
        const free = appearanceFor(memberStateFor('post', { visualContext }), settings);
        const locked = appearanceFor(memberStateFor('post', { locked: true, visualContext }), settings);

        expect(locked.name).toBe('locked');
        expect(locked.opacity).toBeCloseTo(free.opacity * LOCKED_OPACITY_FACTOR, 9);
        expect(locked.edgeOpacity).toBeCloseTo(free.edgeOpacity * LOCKED_OPACITY_FACTOR, 9);
    });

    test('hidden still wins', () => {
        expect(appearanceFor(memberStateFor('post', { hidden: true, locked: true, visualContext }), settings).name)
            .toBe('hidden');
    });

    test('in a drawing’s context it is context, capped like any other', () => {
        const state = memberStateFor('girt', { locked: true, visualContext, drawnMembers: new Set(['post']), inDrawing: true });
        expect(appearanceFor(state, settings).opacity).toBeLessThanOrEqual(DRAWING_CONTEXT_OPACITY);
    });
});

describe('edge darkness', () => {
    const profile = { edgeColor: 0x804020, edgeOpacity: 0.5, reflectionOpacity: 0.2 };

    test('none leaves the profile\'s edges as they are', () => {
        expect(edgeLook(profile, 0)).toEqual({ color: 0x804020, opacity: 0.5 });
        expect(edgeLook(profile, undefined)).toEqual({ color: 0x804020, opacity: 0.5 });
    });

    test('all of it is solid black', () => {
        expect(edgeLook(profile, 100)).toEqual({ color: 0x000000, opacity: 1 });
    });

    test('half is halfway in colour and in opacity', () => {
        expect(edgeLook(profile, 50)).toEqual({ color: 0x402010, opacity: 0.75 });
    });

    test('a member\'s edge opacity follows it, under the visibility slider', () => {
        const visualContext = computeSelectionVisualContext([], null);
        const settings = {
            baseSelectedOpacity: 1, policy: selectionVisualPolicy(visualContext.state, 0.3), profile,
            edgeLineVisibilityPercent: 50, edgeLineDarknessPercent: 100, edgeMode: 'noOverlay',
            showDrawingGhosts: true, drawingContextOpacity: DRAWING_CONTEXT_OPACITY,
        };
        const state = memberStateFor('post', { hidden: false, visualContext, drawnMembers: null });
        expect(appearanceFor(state, settings).edgeOpacity).toBeCloseTo(0.5);
        expect(appearanceFor(state, { ...settings, edgeLineDarknessPercent: 0 }).edgeOpacity).toBeCloseTo(0.25);
    });
});
