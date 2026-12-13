const { FaceColors } = require('../webview/face-colors');

const { faceColors, JOINT_FACE_TINT } = FaceColors;

// Two triangles: one in the plane z = 0, one in the plane z = 1.
const vertices = [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1, 0, 1, 0, 1, 1];
const indices = [0, 1, 2, 3, 4, 5];
const corners = (colors, triangle) => Array.from(colors.slice(triangle * 9, triangle * 9 + 9));
const repeated = (rgb) => [...rgb, ...rgb, ...rgb];

describe('faceColors', () => {
    test('is null when nothing is tinted', () => {
        expect(faceColors({ vertices, indices })).toBeNull();
        expect(faceColors({ vertices, indices, jointFaces: [1] })).toBeNull();
    });

    test('shades the joint faces and leaves the rest white', () => {
        const colors = faceColors({ vertices, indices, jointFaces: [1], jointTint: JOINT_FACE_TINT });
        expect(corners(colors, 0)).toEqual(repeated([1, 1, 1]));
        expect(corners(colors, 1)).toEqual(repeated(Array.from(new Float32Array(JOINT_FACE_TINT))));
    });

    test('tints the triangles lying on a plane', () => {
        const colors = faceColors({ vertices, indices, planes: [{ normal: [0, 0, 1], offset: 0, rgb: [0.5, 0.25, 0] }] });
        expect(corners(colors, 0)).toEqual(repeated([0.5, 0.25, 0]));
        expect(corners(colors, 1)).toEqual(repeated([1, 1, 1]));
    });

    test('ignores a joint face the mesh does not have', () => {
        const colors = faceColors({ vertices, indices, jointFaces: [0, 7], jointTint: JOINT_FACE_TINT });
        expect(colors.length).toBe(18);
        expect(corners(colors, 1)).toEqual(repeated([1, 1, 1]));
    });
});
