const { REFERENCE_WOOD, tintByWood } = require('../webview/wood-tint.js');

describe('tinting a theme colour by a wood', () => {
    test('the reference wood leaves the theme colour as it is', () => {
        expect(tintByWood(0xcbb898, '#deb887')).toBe(0xcbb898);
        expect(REFERENCE_WOOD).toBe(0xdeb887);
    });

    test('a darker wood darkens each channel in proportion to its light', () => {
        // In linear light 0x5c/0xde, 0x40/0xb8 and 0x33/0x87 are 0.1465, 0.1070 and 0.1366.
        expect(tintByWood(0xcbb898, '#5c4033')).toBe(0x1e1415);
    });

    test('a channel brighter than the reference stops at full', () => {
        expect(tintByWood(0xf0f0f0, '#ffffff')).toBe(0xffffff);
    });

    test('no wood, or one that is not #rrggbb, leaves the theme colour as it is', () => {
        expect(tintByWood(0xcbb898, undefined)).toBe(0xcbb898);
        expect(tintByWood(0xcbb898, 'oak')).toBe(0xcbb898);
    });
});
