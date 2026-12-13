// What colours a member's faces: joint faces shaded apart from the stock, and
// faces adjacent to reference edges tinted. Pure and DOM-free.

// Multiplies the member's own colour, so joint faces read as cut wood in every theme.
const JOINT_FACE_TINT = Object.freeze([0.62, 0.72, 0.9]);

/**
 * Return a colour for each corner of each triangle, flat r, g, b in 0..1 and white where
 * untinted, or null when no face is tinted.
 *
 * `vertices` and `indices` are the mesh, in the world. `jointFaces` are triangle indices,
 * shaded with `jointTint` when given. `planes` are { normal, offset, rgb }: triangles lying
 * on one take its rgb.
 */
function faceColors({ vertices, indices, jointFaces = [], jointTint = null, planes = [] }) {
    const shaded = jointTint ? jointFaces : [];
    if (!shaded.length && !planes.length) return null;
    const colors = new Float32Array(indices.length * 3).fill(1);
    const paint = (triangle, rgb) => {
        for (let corner = triangle * 3; corner < triangle * 3 + 3; corner++) colors.set(rgb, corner * 3);
    };
    for (const triangle of shaded) {
        if (triangle * 3 < indices.length) paint(triangle, jointTint);
    }
    for (const { normal, offset, rgb } of planes) {
        const onFace = (vertex) => {
            const i = 3 * vertex;
            return Math.abs(vertices[i] * normal[0] + vertices[i + 1] * normal[1]
                + vertices[i + 2] * normal[2] - offset) < 1e-7;
        };
        for (let i = 0; i < indices.length; i += 3) {
            if (onFace(indices[i]) && onFace(indices[i + 1]) && onFace(indices[i + 2])) paint(i / 3, rgb);
        }
    }
    return colors;
}

const FaceColors = { JOINT_FACE_TINT, faceColors };

export { FaceColors };
