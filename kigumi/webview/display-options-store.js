import { TIMBER_TEXTURES } from './timber-grain.js';
import * as KigumiUnits from './units.js';

// The display settings a viewer carries: how the frame is drawn, rather
// than what is drawn or how the panel behaves. Export formats, debug and
// the assembly timeline are deliberately not here -- they are not things a
// drawing would ever want to override.
//
// Each option normalizes its own input, because the rules genuinely differ:
// a percent snaps to a step, a bad theme id is ignored outright, and a bad
// edge mode falls back to the default. Those rules used to live inside ten
// setters on the viewer where nothing could reach them.
//
// reject() means "leave the value alone", which is not the same as
// returning the default -- setTheme('nonsense') must not repaint the frame.
const REJECT = Symbol('reject');

function oneOf(allowed, fallback) {
    return (value) => (allowed.includes(value) ? value : fallback);
}

/**
 * Whether a drawing draws a kind of reference line: 'off', 'measured' (only where a dimension in the
 * view goes to it) or 'on'. An older saved true or false reads as 'measured' or 'off'.
 */
const LINE_MODES = ['off', 'measured', 'on'];
function lineMode(value) {
    if (value === false) return 'off';
    return LINE_MODES.includes(value) ? value : 'measured';
}

function oneOfOrReject(allowed) {
    return (value) => (allowed.includes(value) ? value : REJECT);
}

function percent(min, max, step, fallback) {
    return (value) => (Number.isFinite(value)
        ? Math.max(min, Math.min(max, Math.round(value / step) * step))
        : fallback);
}

function range(min, max, fallback) {
    return (value) => (Number.isFinite(value) ? Math.max(min, Math.min(max, value)) : fallback);
}

function bool(value) {
    return Boolean(value);
}

const EDGE_MODES = ['none', 'overlay', 'noOverlay'];
// How joints are drawn: like the rest of the timber, or with the faces a joint cut shaded.
const JOINT_RENDER_MODES = ['plain', 'shadeJointFaces'];
const FOOTPRINT_COLORS = ['slate', 'moss', 'orange', 'transparent'];
const { UNIT_SYSTEMS, PRECISIONS, DEFAULT_PRECISIONS } = KigumiUnits;

/**
 * The options, their defaults and how each takes a value.
 *
 * `themes` is passed in rather than baked in: the viewer owns the theme
 * registry, and this store only needs to know which ids are real.
 */
function optionSpecs(themeIds) {
    return {
        activeTheme: { value: 'workshop', normalize: oneOfOrReject(themeIds) },
        // Whether a drawing shows the timbers it is not about, faintly, to
        // place the piece among its neighbours.
        showDrawingGhosts: { value: true, normalize: (value) => (typeof value === 'boolean' ? value : undefined) },
        // What a drawing's views draw over the timbers: the perfect timber within's faces and
        // its centerplanes, dotted, and the reference features, lit.
        colorReferenceFaces: { value: false, normalize: bool },
        jointRenderMode: { value: 'plain', normalize: oneOf(JOINT_RENDER_MODES, 'plain') },
        drawingXray: { value: 'on', normalize: oneOf(['off', 'selection', 'on'], 'on') },
        showDrawingPerfectFaces: { value: 'measured', normalize: lineMode },
        showDrawingCenterplanes: { value: 'measured', normalize: lineMode },
        highlightReferenceEdges: { value: true, normalize: bool },
        // A scale ruler at the bottom right of the 3D view and drawings (scale-ruler.js).
        showScaleRuler: { value: false, normalize: bool },
        // A button beside what is selected, to prompt the agent about it (viewer-prompt-here.js).
        promptHere: { value: true, normalize: bool },
        // Light a selected feature's parent (the CSG node it is on) as well as the feature.
        showFeatureParent: { value: false, normalize: bool },
        edgeMode: { value: 'noOverlay', normalize: oneOf(EDGE_MODES, 'noOverlay') },
        edgeLineVisibilityPercent: { value: 100, normalize: percent(0, 100, 5, 100) },
        // How far the theme's edge lines are pushed toward solid black: 0 leaves them as the theme draws them.
        edgeLineDarknessPercent: { value: 0, normalize: percent(0, 100, 5, 0) },
        edgeLineThicknessPx: { value: 1.5, normalize: range(0.5, 6, 1.5) },
        // The texture timbers are drawn with: the theme's own, or one of timber-grain.js.
        timberTexture: { value: 'theme', normalize: oneOf(['theme', ...Object.keys(TIMBER_TEXTURES)], 'theme') },
        shadowsEnabled: { value: false, normalize: bool },
        reflectionsEnabled: { value: true, normalize: bool },
        footprintColor: { value: 'orange', normalize: oneOf(FOOTPRINT_COLORS, 'orange') },
        unselectedTransparencyPercent: { value: 70, normalize: percent(0, 95, 5, 70) },
        selectedTransparencyPercent: { value: 0, normalize: percent(0, 95, 5, 0) },
        units: { value: 'metric', normalize: oneOf(UNIT_SYSTEMS, 'metric') },
        // What lengths are read to, kept per system so that going to inches
        // and back does not lose the millimetre setting.
        metricPrecision: {
            value: DEFAULT_PRECISIONS.metric,
            normalize: oneOf(PRECISIONS.metric, DEFAULT_PRECISIONS.metric),
        },
        imperialPrecision: {
            value: DEFAULT_PRECISIONS.imperial,
            normalize: oneOf(PRECISIONS.imperial, DEFAULT_PRECISIONS.imperial),
        },
        shakuPrecision: {
            value: DEFAULT_PRECISIONS.shaku,
            normalize: oneOf(PRECISIONS.shaku, DEFAULT_PRECISIONS.shaku),
        },
    };
}

class DisplayOptionsStore {
    constructor(options = {}) {
        const themeIds = options.themeIds || ['forest'];
        this.specs = optionSpecs(themeIds);
        this.values = {};
        for (const [key, spec] of Object.entries(this.specs)) {
            this.values[key] = spec.value;
        }
        // Per-scene overrides, for when a drawing wants to look unlike the
        // 3D view. Nothing writes this yet; resolve() is the seam so that
        // when something does, no reader has to change.
        this.overridesBySceneId = new Map();
        this.listeners = new Set();
    }

    keys() {
        return Object.keys(this.specs);
    }

    get(key) {
        return this.values[key];
    }

    /** What *scene* should use for *key*: its override, else the global. */
    resolve(sceneId, key) {
        const overrides = this.overridesBySceneId.get(sceneId);
        if (overrides && Object.prototype.hasOwnProperty.call(overrides, key)) {
            return overrides[key];
        }
        return this.values[key];
    }

    /**
     * Take a value for *key*. Returns whether anything changed, so callers
     * can keep their early return and skip the work of applying it.
     */
    set(key, value) {
        const spec = this.specs[key];
        if (!spec) {
            return false;
        }
        const next = spec.normalize(value);
        if (next === REJECT || this.values[key] === next) {
            return false;
        }
        this.values[key] = next;
        this.emit(key, next);
        return true;
    }

    /** The saved shape, and the only thing that goes to disk. */
    toPayload() {
        return { ...this.values };
    }

    /** Take what was saved, ignoring anything unknown or unusable. */
    applyPayload(payload) {
        if (!payload || typeof payload !== 'object') {
            return [];
        }
        const changed = [];
        for (const key of this.keys()) {
            if (Object.prototype.hasOwnProperty.call(payload, key) && this.set(key, payload[key])) {
                changed.push(key);
            }
        }
        return changed;
    }

    onChanged(callback) {
        this.listeners.add(callback);
        return () => {
            this.listeners.delete(callback);
        };
    }

    emit(key, value) {
        for (const listener of this.listeners) {
            listener({ key, value });
        }
    }
}

const KigumiDisplayOptions = { DisplayOptionsStore, EDGE_MODES, FOOTPRINT_COLORS, UNIT_SYSTEMS };

export { DisplayOptionsStore, EDGE_MODES, FOOTPRINT_COLORS, UNIT_SYSTEMS };
