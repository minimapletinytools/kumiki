const fs = require('fs');
const path = require('path');
const { DrawingOverlays, drawnFacing, screenDashShaders } = require('../webview/drawing-overlays');

const vector = (x, y, z) => ({ x, y, z, dot: (o) => x * o.x + y * o.y + z * o.z });

describe('which of a drawing\'s planes are drawn', () => {
    const look = vector(0, 0, -1);

    test('edge-on, and turned off square, but never face-on', () => {
        expect(drawnFacing(vector(1, 0, 0), look)).toBe(true);
        expect(drawnFacing(vector(Math.SQRT1_2, 0, Math.SQRT1_2), look)).toBe(true);
        expect(drawnFacing(vector(0, 0, 1), look)).toBe(false);
    });

    test('only in a drawing, only as its options say, and it says whether the id pass is needed', () => {
        const overlays = Object.create(DrawingOverlays.prototype);
        overlays._look = look;
        const camera = { getWorldDirection: () => look };
        const line = (option, normal) => ({ option, normal, object: { visible: true } });
        const face = line('showDrawingPerfectFaces', vector(1, 0, 0));
        const center = line('showDrawingCenterplanes', vector(0, 0, 1));
        const bundles = [{ drawingLines: [face, center] }, {}];

        expect(overlays.showFor(bundles, camera, {
            inDrawing: true, options: { showDrawingPerfectFaces: true, showDrawingCenterplanes: true } })).toBe(true);
        expect([face.object.visible, center.object.visible]).toEqual([true, false]);  // the centerplane is face-on

        expect(overlays.showFor(bundles, camera, {
            inDrawing: true, options: { showDrawingPerfectFaces: false, showDrawingCenterplanes: true } })).toBe(false);
        expect(overlays.showFor(bundles, camera, {
            inDrawing: false, options: { showDrawingPerfectFaces: true, showDrawingCenterplanes: true } })).toBe(false);
    });

    test('where measured, only a line a dimension in the view goes to', () => {
        const overlays = Object.create(DrawingOverlays.prototype);
        overlays._look = look;
        const camera = { getWorldDirection: () => look };
        const line = (measuredAs) => ({ option: 'showDrawingPerfectFaces', normal: vector(1, 0, 0), measuredAs,
            object: { visible: false } });
        const front = line('post#0|ptw.front'), back = line('post#0|ptw.back');
        const bundles = [{ drawingLines: [front, back] }];
        const options = { showDrawingPerfectFaces: 'measured' };

        overlays.showFor(bundles, camera, { inDrawing: true, options, measured: new Set(['post#0|ptw.front']) });
        expect([front.object.visible, back.object.visible]).toEqual([true, false]);
        overlays.showFor(bundles, camera, { inDrawing: true, options: { showDrawingPerfectFaces: 'on' }, measured: new Set() });
        expect([front.object.visible, back.object.visible]).toEqual([true, true]);
        overlays.showFor(bundles, camera, { inDrawing: true, options: { showDrawingPerfectFaces: 'off' },
            measured: new Set(['post#0|ptw.front']) });
        expect([front.object.visible, back.object.visible]).toEqual([false, false]);
    });
});

describe('dashes measured on screen', () => {
    // The vendored LineMaterial's shaders, as its file holds them.
    const vendored = fs.readFileSync(path.join(__dirname, '..', 'webview', 'vendor', 'LineMaterial.js'), 'utf8');
    const shader = (name) => {
        const from = vendored.slice(vendored.indexOf(`${name}: \``) + name.length + 3);
        return from.slice(0, from.indexOf('`'));
    };
    const shaders = { vertexShader: shader('vertexShader'), fragmentShader: shader('fragmentShader') };

    test('the square dash along the world length is replaced by round dashes in pixels', () => {
        const { vertexShader, fragmentShader } = screenDashShaders(shaders, 8, 46);
        expect(fragmentShader).not.toContain('> dashSize ) discard');
        expect(fragmentShader).toContain('float dashPeriod = 54.00;');
        expect(fragmentShader).toContain('max( 4.00 - vDashRadius, 0.0 )');
        expect(fragmentShader).not.toContain('vLineDistance + dashOffset');
        expect(fragmentShader.indexOf('varying float vDashAlong;')).toBeLessThan(fragmentShader.indexOf('void main() {'));
    });

    test('a vertex is placed along its line on screen, from the object\'s origin, one way round', () => {
        const { vertexShader } = screenDashShaders(shaders);
        expect(vertexShader.indexOf('varying float vDashAlong;')).toBeLessThan(vertexShader.indexOf('void main() {'));
        const after = vertexShader.slice(vertexShader.indexOf('gl_Position = clip;'));
        expect(after).toContain('( ndcEnd - ndcStart ) * resolution');
        expect(after).toContain('vDashAlong = dot( dashHere, dashRun );');
        expect(after).toContain('if ( ( abs( dashRun.x ) >= abs( dashRun.y ) ? dashRun.x : dashRun.y ) < 0.0 ) dashRun = - dashRun;');
    });

    test('a shader with no dash test to replace is refused, not drawn square', () => {
        expect(() => screenDashShaders({ vertexShader: 'void main() {}', fragmentShader: 'void main() {}' })).toThrow(/no dash test/);
    });
});

describe('a reference face\'s outline', () => {
    class Geometry { setPositions(positions) { this.positions = positions; } }
    class Line { constructor(geometry, material) { this.geometry = geometry; this.material = material; } }
    const THREE = {
        LineSegmentsGeometry: Geometry,
        LineSegments2: Line,
        Vector3: class { constructor(x, y, z) { Object.assign(this, vector(x, y, z)); } },
    };
    const overlays = Object.create(DrawingOverlays.prototype);
    overlays.THREE = THREE;
    overlays.memberIds = null;
    overlays.materials = { reference: { clone: () => ({ uniforms: { diffuse: { value: null }, resolution: {} } }), uniforms: { resolution: {} } } };

    // A unit square on z = 0 in two triangles, and one triangle standing off it.
    const vertices = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1];
    const indices = [0, 1, 2, 0, 2, 3, 0, 1, 4];

    test('is its edges that only one of its triangles has', () => {
        const [line, ...rest] = overlays.referenceOutlinesFor(vertices, indices, [{ normal: [0, 0, 1], offset: 0, color: '#cfdfec' }], 'post#0');

        expect(rest).toEqual([]);
        expect(line.object.geometry.positions.length).toBe(4 * 6);  // the square's sides, not its diagonal
        expect(line.option).toBe('highlightReferenceEdges');
    });

    test('is drawn face-on too, as the reference edges are', () => {
        const [line] = overlays.referenceOutlinesFor(vertices, indices, [{ normal: [0, 0, 1], offset: 0, color: '#9cc' }], 'post#0');
        line.object.visible = false;
        overlays._look = vector(0, 0, -1);
        const camera = { getWorldDirection: () => overlays._look };

        expect(overlays.showFor([{ drawingLines: [line] }], camera, { inDrawing: true, options: { highlightReferenceEdges: true } })).toBe(true);
        expect(overlays.showFor([{ drawingLines: [line] }], camera, { inDrawing: true, options: { highlightReferenceEdges: false } })).toBe(false);
    });
});

