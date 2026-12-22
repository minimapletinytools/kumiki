const { REFERENCE_WOOD, materialColor } = require('../webview/material-color.js');

const THEME = 0xcbb898;
const wood = (color) => ({ color, wood: true });

describe('the colour a material gives a member', () => {
    test('the reference wood leaves the timber colour as it is', () => {
        expect(materialColor(THEME, THEME, wood('#deb887'))).toBe(THEME);
        expect(REFERENCE_WOOD).toBe(0xdeb887);
    });

    test('a darker wood darkens each channel in proportion to its light', () => {
        // In linear light 0x5c/0xde, 0x40/0xb8 and 0x33/0x87 are 0.1465, 0.1070 and 0.1366.
        expect(materialColor(THEME, THEME, wood('#5c4033'))).toBe(0x1e1415);
    });

    test('a channel brighter than the reference stops at full', () => {
        expect(materialColor(0xf0f0f0, 0xf0f0f0, wood('#ffffff'))).toBe(0xffffff);
    });

    test('a wooden accessory tints the timber colour, not its own', () => {
        expect(materialColor(0x123456, THEME, wood('#deb887'))).toBe(THEME);
    });

    test('any other material shows its own colour whatever the theme', () => {
        // 0x80 as it looks is 0x37 in linear light.
        expect(materialColor(THEME, THEME, { color: '#80ff00', wood: false })).toBe(0x37ff00);
    });

    test('no material, or a colour that is not #rrggbb, leaves the theme colour as it is', () => {
        expect(materialColor(THEME, THEME, undefined)).toBe(THEME);
        expect(materialColor(THEME, THEME, wood('oak'))).toBe(THEME);
    });
});
