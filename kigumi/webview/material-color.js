// The colour a member is shown in because of what it is made of. A wood tints the theme's timber colour; any other
// material shows its own.

// The wood a theme's timber colour stands for: a wood of this colour leaves the theme's colour as it is.
// The same value as REFERENCE_WOOD_COLOR in kumiki/materials.py.
const REFERENCE_WOOD = 0xdeb887;

/** Return a colour channel (0-255, as it looks) as linear light, 0-1. */
function linearChannel(byte) {
    const value = byte / 255;
    return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
}

/**
 * Return the colour a member is shown in: `themeColor` when it has no material colour, else what its material makes it.
 * `material` is {color: "#rrggbb", wood}. `themeColor`, `timberColor` (the theme's colour for timber, which a wood
 * tints) and the result are 0xrrggbb in linear light, as the renderer takes a material's colour.
 */
function materialColor(themeColor, timberColor, material) {
    if (!material || typeof material.color !== 'string' || !/^#[0-9a-fA-F]{6}$/.test(material.color)) {
        return themeColor;
    }
    const own = parseInt(material.color.slice(1), 16);
    let shown = 0;
    for (const shift of [16, 8, 0]) {
        const light = linearChannel((own >> shift) & 0xff);
        const channel = material.wood
            ? ((timberColor >> shift) & 0xff) * light / linearChannel((REFERENCE_WOOD >> shift) & 0xff)
            : 255 * light;
        shown |= Math.min(255, Math.round(channel)) << shift;
    }
    return shown;
}

export { REFERENCE_WOOD, materialColor };
