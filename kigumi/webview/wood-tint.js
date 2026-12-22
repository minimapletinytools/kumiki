// A timber's wood tints the theme's timber colour; the wood's own colour is never shown as it is.

// The wood a theme's timber colour stands for: a wood of this colour leaves the theme's colour as it is.
// The same value as REFERENCE_WOOD_RRGGBB in kumiki/wooddatabase.py.
const REFERENCE_WOOD = 0xdeb887;

/** Return a colour channel (0-255, as it looks) as linear light, 0-1. */
function linearChannel(byte) {
    const value = byte / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
}

/**
 * Return `themeColor` tinted by a wood's "#rrggbb": each channel scaled by the wood's light over the reference wood's.
 * `themeColor` and the result are 0xrrggbb in linear light, as the renderer takes a material's colour.
 */
function tintByWood(themeColor, woodColor) {
    if (typeof woodColor !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(woodColor)) {
        return themeColor;
    }
    const wood = parseInt(woodColor.slice(1), 16);
    let tinted = 0;
    for (const shift of [16, 8, 0]) {
        const ratio = linearChannel((wood >> shift) & 0xff) / linearChannel((REFERENCE_WOOD >> shift) & 0xff);
        tinted |= Math.min(255, Math.round(((themeColor >> shift) & 0xff) * ratio)) << shift;
    }
    return tinted;
}

export { REFERENCE_WOOD, tintByWood };
