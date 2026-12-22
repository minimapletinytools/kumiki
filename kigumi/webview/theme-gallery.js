/**
 * The stylized themes and the material profiles they use.
 *
 * Beyond the plain themes' fields, one may have `backdrop` and `panelTexture` (layers for
 * theme-surfaces.js), `environment` (what shiny members reflect), `lights` (over MODEL_LIGHTS in
 * render-mode.js) and `texture` (a style of timber-grain.js). A profile may have `palette` (one of its
 * colours per member), `edgeWidth` (times the edge thickness option), `overshoot` (pixels an edge runs
 * on past its ends) `envMapIntensity`, and `linearColors` when its colours are
 * linear rather than sRGB.
 */

// The renderer takes a material's colour as linear: these are chosen as they look.
function toLinear(hex) {
    const channel = (shift) => {
        const value = ((hex >> shift) & 255) / 255;
        return Math.round(255 * (value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4)) << shift;
    };
    return channel(16) | channel(8) | channel(0);
}

function profile(label, solidColor, edgeColor, { palette, ...more } = {}) {
    return Object.freeze({
        label,
        solidColor: toLinear(solidColor),
        edgeColor: toLinear(edgeColor),
        reflectionColor: toLinear(solidColor),
        linearColors: true,
        ...(palette ? { palette: palette.map(toLinear) } : {}),
        roughness: 0.75,
        metalness: 0,
        reflectionRoughness: 0.35,
        reflectionMetalness: 0,
        edgeOpacity: 0.8,
        reflectionOpacity: 0.08,
        ...more,
    });
}

export const GALLERY_PROFILES = Object.freeze({
    'timber-drafting': profile('Drafting', 0xd2cdc2, 0x161616, { roughness: 1, edgeOpacity: 1, reflectionOpacity: 0, overshoot: 5, edgeWidth: 0.9 }),
    'accessory-drafting': profile('Drafting accessory', 0x9a968e, 0x161616, { roughness: 1, edgeOpacity: 1, reflectionOpacity: 0, edgeWidth: 0.9 }),
    'timber-pencil': profile('Pencil', 0xefe3cc, 0x2b2622, { roughness: 1, edgeOpacity: 0.85, reflectionOpacity: 0, overshoot: 9, edgeWidth: 1.1 }),
    'timber-cyanotype': profile('Cyanotype', 0x1d5590, 0xeaf4ff, { roughness: 1, edgeOpacity: 0.95, reflectionOpacity: 0, overshoot: 6 }),
    'accessory-cyanotype': profile('Cyanotype accessory', 0x5e93c4, 0xffffff, { roughness: 1, edgeOpacity: 1, reflectionOpacity: 0 }),
    'timber-hinoki': profile('Hinoki', 0xdcb98a, 0x7a5737, { edgeOpacity: 0.6 }),
    'timber-keyaki': profile('Keyaki', 0x8a5530, 0x2a170c, { roughness: 0.6, edgeOpacity: 0.7, reflectionOpacity: 0 }),
    'timber-woodblock': profile('Woodblock', 0xd89a52, 0x1c2c52, { roughness: 1, edgeOpacity: 1, reflectionOpacity: 0, edgeWidth: 1.6 }),
    'accessory-woodblock': profile('Woodblock accessory', 0xb53a2a, 0x1c2c52, { roughness: 1, edgeOpacity: 1, reflectionOpacity: 0, edgeWidth: 1.4 }),
    'timber-yakisugi': profile('Yakisugi', 0x8a6a50, 0xe0a372, { roughness: 0.6, edgeOpacity: 0.5, reflectionOpacity: 0.05 }),
    'timber-toy': profile('Toy', 0xf0a040, 0x5a3a52, {
        palette: [0xf2341f, 0xffc400, 0x27a844, 0x1a74e8, 0xff7a12, 0x9a44dc, 0x00b4b0],
        roughness: 0.3, edgeOpacity: 0, reflectionOpacity: 0.14, envMapIntensity: 0.4,
    }),
    'accessory-toy': profile('Toy accessory', 0xf4ead8, 0x5a3a52, { roughness: 0.28, edgeOpacity: 0, reflectionOpacity: 0.16, envMapIntensity: 0.8 }),
    'timber-clay': profile('Clay', 0xe0b7a4, 0x8a5c50, {
        palette: [0xe6b8a2, 0xecd0a8, 0xb9cbb0, 0xa9c2d2, 0xd3b6cc, 0xe8c0b4],
        roughness: 0.9, edgeOpacity: 0.12, reflectionOpacity: 0.06, envMapIntensity: 0.4,
    }),
    'timber-chrome': profile('Chrome', 0xd5dce6, 0x7fe6ff, { roughness: 0.14, metalness: 1, edgeOpacity: 0.6, reflectionOpacity: 0.07, envMapIntensity: 1.5 }),
    'accessory-chrome': profile('Chrome accessory', 0xff9a3c, 0xffd9a8, { roughness: 0.2, metalness: 1, edgeOpacity: 0.6, reflectionOpacity: 0.07, envMapIntensity: 1.5 }),
    'timber-holo': profile('Iridescent', 0xe8e2ff, 0xffffff, { roughness: 0.12, metalness: 0.85, edgeOpacity: 0.7, reflectionOpacity: 0.1, envMapIntensity: 1.1 }),
    'timber-neon': profile('Neon', 0x1a1030, 0x28f0ff, { roughness: 0.35, metalness: 0.5, edgeOpacity: 1, reflectionOpacity: 0.1, edgeWidth: 1.4, envMapIntensity: 0.6 }),
    'accessory-neon': profile('Neon accessory', 0x300a2c, 0xff3ca8, { roughness: 0.35, metalness: 0.5, edgeOpacity: 1, reflectionOpacity: 0.1, edgeWidth: 1.4, envMapIntensity: 0.6 }),
    'timber-fusion': profile('Fusion steel', 0x9aa0a6, 0x1d1f22, { roughness: 0.38, metalness: 0.4, edgeOpacity: 0.9, reflectionOpacity: 0.05, edgeWidth: 0.8, envMapIntensity: 0.75 }),
    'accessory-fusion': profile('Fusion accessory', 0xd0a23c, 0x1d1f22, { roughness: 0.32, metalness: 0.6, edgeOpacity: 0.9, edgeWidth: 0.8, envMapIntensity: 0.8 }),
    'timber-freecad': profile('FreeCAD grey', 0xcccccc, 0x191919, { roughness: 0.55, edgeOpacity: 1, reflectionOpacity: 0, edgeWidth: 1.2 }),
    'accessory-freecad': profile('FreeCAD accessory', 0xb0b02a, 0x191919, { roughness: 0.55, edgeOpacity: 1, reflectionOpacity: 0, edgeWidth: 1.2 }),
    'timber-blender': profile('Blender solid', 0xb4b4b4, 0x101010, { roughness: 0.8, edgeOpacity: 0.35, reflectionOpacity: 0, edgeWidth: 0.7, envMapIntensity: 0.5 }),
    'accessory-blender': profile('Blender accessory', 0xe08a3c, 0x101010, { roughness: 0.8, edgeOpacity: 0.35, reflectionOpacity: 0, edgeWidth: 0.7, envMapIntensity: 0.5 }),
    'timber-sketchup': profile('SketchUp white', 0xf4f2ea, 0x101010, { roughness: 1, edgeOpacity: 1, reflectionOpacity: 0, edgeWidth: 1.3, overshoot: 2 }),
    'accessory-sketchup': profile('SketchUp accessory', 0x8fa5c4, 0x101010, { roughness: 1, edgeOpacity: 1, reflectionOpacity: 0, edgeWidth: 1.3 }),
});

function rgba(rgb, alpha) {
    return `rgba(${rgb}, ${alpha})`;
}

/**
 * Return every UI token of a theme from a few colours. `surface`, `control` and `accentRgb` are
 * 'r, g, b'; `alpha` is how opaque the panels are.
 */
function uiTokens({ mode = 'light', surface, control, border, text, title, dim, accent, accentRgb, top, bottom, alpha = 0.86 }) {
    const dark = mode === 'dark';
    const errors = dark
        ? { overlayErrorBg: 'rgba(80, 26, 34, 0.78)', broken: '#ff8a80', error: '#ff9a9a', errorHover: '#ffb0b0', errorActive: '#f07a7a', errorFg: '#1c0f10', tagSlice: '#d0a8f0', tagMaterial: '#e2c07c' }
        : {};
    return {
        mode, bgTop: top, bgBottom: bottom,
        panelBg: rgba(surface, alpha), panelBorder: border,
        text, title, dim, accent, mesh: accent, edge: text, strong: title, hint: dim,
        overlayBg: rgba(surface, 0.55),
        debugAccent: accent,
        controlBg: rgba(control, 0.7), controlBgStrong: rgba(control, 0.94),
        controlBgSolid: `rgb(${control})`, controlBgSolidHover: `rgb(${control})`,
        panelHeaderBg: rgba(surface, 0.7), tableHeadBg: rgba(surface, 0.96),
        rowBorder: rgba(accentRgb, 0.28), rowIndex: dim, inputBg: rgba(control, 0.85),
        layersBg: rgba(surface, 0.6), layersCollapsedBg: rgba(surface, 0.6), layersHeaderBg: rgba(surface, 0.45),
        chipBg: rgba(control, 0.92), tagMember: accent, tagGeneric: dim,
        ...errors,
        controlBgHover: rgba(accentRgb, 0.25),
        controlBorder: rgba(accentRgb, 0.3), controlBorderStrong: rgba(accentRgb, 0.55),
        rowHoverBg: rgba(accentRgb, 0.13), inputBorder: rgba(accentRgb, 0.32),
        accentSoft: rgba(accentRgb, 0.1), accentMid: rgba(accentRgb, 0.2), accentStrong: rgba(accentRgb, 0.32),
        accentBorder: rgba(accentRgb, 0.3), accentBorderStrong: rgba(accentRgb, 0.75),
        layersHoverBg: rgba(accentRgb, 0.2), layersSelectedBg: rgba(accentRgb, 0.34),
    };
}

function theme(name, { top, bottom, timber, accessory, ui, ...more }) {
    return {
        label: name, labelKey: `viewer.themes.${name}`,
        gradientTop: top, gradientBottom: bottom,
        timberProfileId: timber, accessoryProfileId: accessory,
        ui: uiTokens({ top, bottom, ...ui }),
        ...more,
    };
}

const linear = (...stops) => ({ kind: 'linear', stops });
const glow = (x, y, radius, color) => ({ kind: 'glow', x, y, radius, color });
const grain = (alpha, scale = 1) => ({ kind: 'grain', alpha, scale });
const mottle = (color, alpha, size = 90) => ({ kind: 'mottle', color, alpha, size });
const fibers = (color, count, length, alpha) => ({ kind: 'fibers', color, count, length, alpha });
const wood = (light, dark, contrast = 1, scale = 1) => ({ kind: 'wood', light, dark, contrast, scale });
const vignette = (color, alpha) => ({ kind: 'vignette', color, alpha });

// Directions are world ones, z up. `lamps` are bright panels: where they are, their size and brightness.
const STUDIO = {
    sky: '#f4f6fa', horizon: '#c4c9d2', ground: '#6a6d74',
    lamps: [{ at: [0, 0, 9], size: [9, 9], brightness: 3.5 }, { at: [-9, -5, 4], size: [3, 10], brightness: 4 }, { at: [9, -4, 3], size: [2, 8], brightness: 2.5 }],
};

// Lit paper: the shoji theme's view and sidebar.
const WASHI = [linear('#f6ead2', '#ecd9b6'), glow(0.6, 0.36, 0.85, '255, 252, 240'), mottle('255, 255, 250', 0.35, 46), mottle('170, 130, 70', 0.06, 120), fibers('255, 255, 252', 700, 56, 0.34), fibers('150, 115, 65', 150, 44, 0.1), grain(0.03)];

export const GALLERY_THEMES = {
    // Paper
    drafting: theme('drafting', {
        top: '#f7f4ec', bottom: '#efeae0', timber: 'timber-drafting', accessory: 'accessory-drafting',
        backdrop: [linear('#f8f5ee', '#f1ede3'), mottle('150, 130, 95', 0.05), fibers('120, 105, 80', 240, 26, 0.06), grain(0.045)],
        lights: { ambient: 0.8, sun: 0.4, fill: 0.14, fillColor: 0xffffff },
        ui: { surface: '254, 253, 248', control: '255, 254, 250', border: '#dcd7ca', text: '#23211d', title: '#111111', dim: '#77726a', accent: '#3d55a8', accentRgb: '61, 85, 168', alpha: 0.95 },
        panelTexture: [grain(0.03)],
    }),
    pencil: theme('pencil', {
        top: '#d8bd94', bottom: '#c9ab7f', timber: 'timber-pencil', accessory: 'accessory-drafting', texture: 'hatch',
        backdrop: [linear('#d9bf97', '#cbae83'), mottle('90, 60, 25', 0.12, 60), fibers('80, 52, 24', 900, 16, 0.16), fibers('255, 240, 210', 500, 14, 0.16), grain(0.09), vignette('70, 42, 15', 0.22)],
        lights: { ambient: 0.58, sun: 0.6, fill: 0.1, fillColor: 0xffffff },
        ui: { surface: '232, 212, 178', control: '246, 232, 206', border: '#b3946a', text: '#33271a', title: '#1f160c', dim: '#75603f', accent: '#8a4b28', accentRgb: '138, 75, 40' },
        panelTexture: [fibers('80, 52, 24', 500, 14, 0.12), grain(0.06)],
    }),
    cyanotype: theme('cyanotype', {
        top: '#174a85', bottom: '#0f3666', timber: 'timber-cyanotype', accessory: 'accessory-cyanotype',
        backdrop: [linear('#1a4f8c', '#0f3869'), mottle('150, 200, 245', 0.14, 130), mottle('3, 20, 50', 0.2, 70), fibers('200, 225, 250', 260, 24, 0.06), grain(0.07), vignette('2, 14, 40', 0.4)],
        lights: { ambient: 0.62, sun: 0.4, fill: 0.16 },
        ui: { mode: 'dark', surface: '15, 48, 92', control: '26, 68, 120', border: '#4a7fb8', text: '#e2eefb', title: '#ffffff', dim: '#a6c4e4', accent: '#9fd0ff', accentRgb: '140, 195, 250' },
        panelTexture: [mottle('150, 200, 245', 0.1, 70), grain(0.05)],
    }),
    // Wood
    shoji: theme('shoji', {
        top: '#fff9ea', bottom: '#f0dfc0', timber: 'timber-hinoki', accessory: 'accessory-brass', texture: 'hinoki',
        backdrop: WASHI,
        lights: { ambient: 0.76, sun: 0.56, fill: 0.3, sunColor: 0xfff2d8, fillColor: 0xfff6e6 },
        ui: { surface: '250, 239, 214', control: '255, 250, 238', border: '#b98e5c', text: '#46331f', title: '#5e3d1d', dim: '#80684a', accent: '#b0783c', accentRgb: '176, 120, 60', alpha: 1 },
        panelTexture: WASHI,
    }),
    hinokiBoard: theme('hinokiBoard', {
        top: '#ecd4a6', bottom: '#dfc08a', timber: 'timber-keyaki', accessory: 'accessory-brass', texture: 'walnut',
        backdrop: [wood('#efdab0', '#c99f63', 0.95, 1.5), grain(0.035), glow(0.5, 0.4, 0.9, '255, 246, 222'), vignette('110, 70, 25', 0.25)],
        lights: { ambient: 0.72, sun: 0.62, fill: 0.28, sunColor: 0xfff0da, fillColor: 0xffead0 },
        ui: { surface: '88, 55, 32', control: '116, 76, 46', border: '#a67a4e', text: '#f8ead2', title: '#ffe2b4', dim: '#d8bc97', accent: '#f0b870', accentRgb: '240, 184, 112', mode: 'dark', alpha: 1 },
        panelTexture: [wood('#6d4528', '#4a2c18', 1), grain(0.04)],
    }),
    woodblock: theme('woodblock', {
        top: '#27497e', bottom: '#f3e2c0', timber: 'timber-woodblock', accessory: 'accessory-woodblock', texture: 'woodcut',
        backdrop: [linear('#1f3f76', '#7f9fb6', '#f0dfba', '#f4e6c8', '#e8a27c'), mottle('255, 250, 235', 0.16, 34), fibers('255, 248, 230', 320, 40, 0.12), grain(0.07)],
        lights: { ambient: 0.8, sun: 0.36, fill: 0.1, fillColor: 0xffffff },
        ui: { surface: '246, 234, 206', control: '254, 246, 226', border: '#c3a878', text: '#20304f', title: '#1a2c58', dim: '#6a6a66', accent: '#b53a2a', accentRgb: '181, 58, 42', alpha: 0.95 },
        panelTexture: [mottle('150, 110, 55', 0.07, 50), fibers('150, 110, 60', 120, 40, 0.1), grain(0.05)],
    }),
    yakisugi: theme('yakisugi', {
        top: '#17130f', bottom: '#3a2015', timber: 'timber-yakisugi', accessory: 'accessory-brass', texture: 'yakisugi',
        backdrop: [linear('#14110f', '#1d1613', '#3d2116'), glow(0.5, 1.1, 0.8, '230, 100, 30'), mottle('0, 0, 0', 0.3, 90), grain(0.06)],
        lights: { ambient: 0.5, sun: 0.9, fill: 0.5, sunColor: 0xffe2c4, fillColor: 0xff8a4a },
        ui: { mode: 'dark', surface: '28, 22, 19', control: '54, 42, 35', border: '#5c4232', text: '#f0e2d4', title: '#ffb27a', dim: '#b8a08c', accent: '#ff8a44', accentRgb: '255, 138, 68', alpha: 1 },
        panelTexture: [wood('#2c221c', '#120e0c', 1.2), grain(0.06)],
    }),
    // Playful
    toy: theme('toy', {
        top: '#6cc8f4', bottom: '#fff0c4', timber: 'timber-toy', accessory: 'accessory-toy',
        backdrop: [linear('#58bdf0', '#a8e0f6', '#fff1c8'), glow(0.82, 0.16, 0.4, '255, 250, 190'), grain(0.015)],
        environment: { sky: '#d8f0ff', horizon: '#ffffff', ground: '#ffd9a0', lamps: [{ at: [-5, -6, 8], size: [6, 6], brightness: 5 }, { at: [8, 3, 5], size: [3, 6], brightness: 3 }] },
        lights: { ambient: 0.62, sun: 0.6, fill: 0.2, sunColor: 0xfff4dc },
        ui: { surface: '255, 251, 238', control: '255, 255, 255', border: '#ffc94d', text: '#4a3a5c', title: '#4a3a7c', dim: '#85759a', accent: '#e8483a', accentRgb: '232, 72, 58', alpha: 0.94 },
    }),
    clay: theme('clay', {
        top: '#f3dfe6', bottom: '#dcd6f0', timber: 'timber-clay', accessory: 'accessory-toy', texture: 'clay',
        backdrop: [linear('#f6e4dc', '#e2d9f0'), glow(0.2, 0.25, 0.6, '255, 214, 200'), glow(0.85, 0.75, 0.65, '190, 205, 250'), glow(0.8, 0.1, 0.5, '255, 240, 205'), grain(0.02)],
        environment: { sky: '#fff6f0', horizon: '#f4e6ee', ground: '#d8c8d8', lamps: [{ at: [0, 0, 9], size: [12, 12], brightness: 1.6 }] },
        lights: { ambient: 0.66, sun: 0.55, fill: 0.3, sunColor: 0xfff0e4, fillColor: 0xd8d4ff },
        ui: { surface: '255, 250, 250', control: '255, 255, 255', border: '#e6d3dc', text: '#5a4a58', title: '#8a5a78', dim: '#94808f', accent: '#c07a9a', accentRgb: '192, 122, 154', alpha: 0.84 },
    }),
    // Shiny
    chrome: theme('chrome', {
        top: '#0a0d14', bottom: '#2c3a4e', timber: 'timber-chrome', accessory: 'accessory-chrome', texture: 'brushed',
        backdrop: [linear('#07090e', '#121a27', '#33465e'), glow(0.5, 0.95, 0.65, '70, 150, 200'), { kind: 'streaks', color: '190, 220, 255', alpha: 0.05 }, grain(0.03)],
        environment: { sky: '#8fa4bd', horizon: '#c8e0f6', ground: '#1c2630', lamps: [{ at: [0, 4, 9], size: [5, 16], brightness: 6 }, { at: [5, -4, 8], size: [2, 10], brightness: 8 }, { at: [-9, -2, 3], size: [1.5, 12], brightness: 7, color: '#8fe8ff' }, { at: [8, 6, 2], size: [2, 10], brightness: 5, color: '#ffc890' }, { at: [2, -9, 4], size: [10, 1.5], brightness: 5 }] },
        lights: { ambient: 0.15, sun: 0.5, fill: 0.4, fillColor: 0x58c8ff },
        ui: { mode: 'dark', surface: '14, 19, 28', control: '30, 40, 56', border: '#3d5670', text: '#dbe8f5', title: '#7fe6ff', dim: '#8ea4bc', accent: '#35d0ff', accentRgb: '53, 208, 255' },
        panelTexture: [{ kind: 'streaks', color: '190, 220, 255', alpha: 0.05 }],
    }),
    iridescent: theme('iridescent', {
        top: '#e9e4ff', bottom: '#ffe6f2', timber: 'timber-holo', accessory: 'accessory-chrome',
        backdrop: [linear('#efeaff', '#f4f6ff'), glow(0.12, 0.2, 0.6, '170, 215, 255'), glow(0.88, 0.18, 0.55, '255, 190, 235'), glow(0.75, 0.9, 0.6, '190, 255, 225'), glow(0.2, 0.9, 0.55, '255, 232, 180'), grain(0.02)],
        environment: { sky: '#b8d0ff', horizon: '#ffc4ec', ground: '#b4f4d8', lamps: [{ at: [0, 0, 9], size: [6, 6], brightness: 3 }, { at: [-8, 4, 2], size: [3, 8], brightness: 2.5, color: '#ff9ad8' }, { at: [8, 2, 2], size: [3, 8], brightness: 2.5, color: '#8ad0ff' }, { at: [0, -8, 1], size: [8, 3], brightness: 2.2, color: '#ffe08a' }] },
        lights: { ambient: 0.2, sun: 0.4, fill: 0.2 },
        ui: { surface: '252, 250, 255', control: '255, 255, 255', border: '#d8ccf0', text: '#453d66', title: '#6a48c0', dim: '#847c9e', accent: '#8a63e0', accentRgb: '138, 99, 224', alpha: 0.72 },
    }),
    synthwave: theme('synthwave', {
        top: '#150a30', bottom: '#e0407e', timber: 'timber-neon', accessory: 'accessory-neon',
        backdrop: [linear('#0f0726', '#2c0f52', '#7d1f74', '#e2487a'), { kind: 'sun', x: 0.5, y: 0.56, radius: 0.32, top: '#ffe36a', bottom: '#ff3c98' }, linear('rgba(20, 6, 44, 0)', 'rgba(20, 6, 44, 0)', 'rgba(16, 5, 38, 0.8)'), grain(0.04)],
        environment: { sky: '#2a1060', horizon: '#ff3c98', ground: '#0a0420', lamps: [{ at: [-9, 0, 3], size: [1.5, 12], brightness: 5, color: '#20e8ff' }, { at: [9, 0, 3], size: [1.5, 12], brightness: 5, color: '#ff40b0' }] },
        lights: { ambient: 0.4, sun: 0.4, fill: 0.5, sunColor: 0xd0a8ff, fillColor: 0xff50b0 },
        ui: { mode: 'dark', surface: '24, 10, 48', control: '48, 22, 84', border: '#6c2f90', text: '#f2e4ff', title: '#ff7ac6', dim: '#b69ad0', accent: '#28e8ff', accentRgb: '40, 232, 255' },
    }),
    // After other 3D apps
    fusion: theme('fusion', {
        top: '#e9edf1', bottom: '#aab4bf', timber: 'timber-fusion', accessory: 'accessory-fusion',
        backdrop: [linear('#f4f6f8', '#dde3e9', '#b9c3cd'), grain(0.012)],
        environment: STUDIO,
        lights: { ambient: 0.46, sun: 0.5, fill: 0.24 },
        ui: { surface: '245, 245, 245', control: '255, 255, 255', border: '#c9cdd1', text: '#3c3f43', title: '#1f2429', dim: '#757b82', accent: '#0696d7', accentRgb: '6, 150, 215', alpha: 0.97 },
    }),
    freecad: theme('freecad', {
        top: '#33336a', bottom: '#8f97c2', timber: 'timber-freecad', accessory: 'accessory-freecad',
        backdrop: [linear('#333366', '#62669a', '#9398c0')],
        lights: { ambient: 0.64, sun: 0.5, fill: 0.2, fillColor: 0xffffff },
        ui: { surface: '239, 240, 241', control: '252, 252, 252', border: '#b8babd', text: '#232629', title: '#1d3a5f', dim: '#6a6f74', accent: '#3d8ec9', accentRgb: '61, 142, 201', alpha: 0.98 },
    }),
    blender: theme('blender', {
        top: '#3d3d3d', bottom: '#303030', timber: 'timber-blender', accessory: 'accessory-blender',
        backdrop: [linear('#404040', '#303030'), glow(0.5, 0.45, 0.8, '78, 78, 78')],
        environment: { sky: '#e8e8ee', horizon: '#8a8a8e', ground: '#2c2c30', lamps: [{ at: [-5, -7, 8], size: [7, 7], brightness: 2.4 }] },
        lights: { ambient: 0.34, sun: 0.5, fill: 0.2 },
        ui: { mode: 'dark', surface: '48, 48, 48', control: '84, 84, 84', border: '#1e1e1e', text: '#e0e0e0', title: '#ffffff', dim: '#a6a6a6', accent: '#4f86d8', accentRgb: '71, 114, 179', alpha: 0.97 },
    }),
    sketchup: theme('sketchup', {
        top: '#a9cbe6', bottom: '#c9cfb4', timber: 'timber-sketchup', accessory: 'accessory-sketchup',
        backdrop: [linear('#8fbce2', '#cfe3f0', '#f3f6f2', '#d9dcc6', '#c3c9ab')],
        lights: { ambient: 0.78, sun: 0.4, fill: 0.16, fillColor: 0xc8d8f0 },
        ui: { surface: '250, 250, 248', control: '255, 255, 255', border: '#cdd1d4', text: '#2f3337', title: '#1c2a38', dim: '#6d747a', accent: '#d2362c', accentRgb: '210, 54, 44', alpha: 0.96 },
    }),
};
