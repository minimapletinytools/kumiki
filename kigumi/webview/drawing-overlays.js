// The lines only a drawing's views draw over its timbers.
//
// Each perfect face the rough stock has no face for (ptw.*), dashed, and each centerplane, dashed
// in its own colour -- both planes the runner sends cropped to the cut timber (perfectFaces and
// centerplanes, asked for once a drawing shows the member), so a perfect face ends at a shoulder and a tenon, being the
// timber's own, gets none. They lie inside their timber, so each is clipped to it with the member
// id pass (member-id-buffer.js): hidden by another timber in front, never by its own faces.
//
// And each reference face's outline, solid light blue, so a reference face seen edge-on still
// shows which edges are its (with the reference edges' option).
//
// Hovering or selecting one of those planes lights it through the usual highlight, from the
// outline the runner sends for it (highlightEdgeSegments); nothing here.

// The line's width, in pixels.
const LINE_WIDTH_PX = 2;
// A dash, round ends and all, and the gap after it, in pixels: measured on screen, so the dashing
// looks the same at any zoom and on a line at any slant.
const DASH_PX = 8;
const GAP_PX = 46;
const XRAY_WIDTH_PX = 1.4;
const PERFECT_FACE_COLOR = 0x2f6fd0;
const CENTERPLANE_COLOR = 0xd0582f;
// Every reference face's outline: lighter than a reference edge's blue, to tell the two apart.
const REFERENCE_FACE_COLOR = 0x8dbde3;
// How square to the view a plane may be and still be drawn: seen face-on, it is not.
const FACE_ON_DOT = 1 - 1e-3;

// LineMaterial's dash test, which cuts the line into rectangles along the line's world length.
const SQUARE_DASH = 'if ( mod( vLineDistance + dashOffset, dashSize + gapSize ) > dashSize ) discard; // todo - FIX';
const VERTEX_END = 'gl_Position = clip;';
const MAIN = 'void main() {';

// Where a vertex is along its line on screen, in the pixels `resolution` and `linewidth` count:
// from where the object's origin lands, along the line's direction on screen taken one fixed way
// round. Segments on one line, and a plane's front and back edges drawn over each other, so dash
// in step; the dashes stay on the work as it pans.
const DASH_VERTEX = `
            vec2 dashRun = ( ndcEnd - ndcStart ) * resolution;
            dashRun = length( dashRun ) > 0.0 ? normalize( dashRun ) : vec2( 1.0, 0.0 );
            if ( ( abs( dashRun.x ) >= abs( dashRun.y ) ? dashRun.x : dashRun.y ) < 0.0 ) dashRun = - dashRun;
            vec4 dashOrigin = projectionMatrix * modelViewMatrix * vec4( 0.0, 0.0, 0.0, 1.0 );
            vec2 dashHere = 0.5 * resolution * ( clip.xy / clip.w - dashOrigin.xy / dashOrigin.w );
            vDashAlong = dot( dashHere, dashRun );
            vDashRadius = 0.5 * linewidth;`;

// Round-ended dashes, from that: across the line from vUv.x (-1 to 1 edge to edge).
const dashFragment = (dashPx, gapPx) => `
            float dashPeriod = ${(dashPx + gapPx).toFixed(2)};
            float dashAt = mod( vDashAlong + 0.5 * dashPeriod, dashPeriod ) - 0.5 * dashPeriod;
            float dashBeyond = max( abs( dashAt ) - max( ${(dashPx / 2).toFixed(2)} - vDashRadius, 0.0 ), 0.0 );
            vec2 dashOff = vec2( dashBeyond, vUv.x * vDashRadius );
            if ( dot( dashOff, dashOff ) > vDashRadius * vDashRadius ) discard;`;

const DASH_VARYINGS = 'varying float vDashAlong;\n\t\tvarying float vDashRadius;\n\t\t';

/**
 * A dashed LineMaterial's shaders, dashing on screen: round-ended dashes `dashPx` long with
 * `gapPx` between, in the line's own pixels, whatever the zoom or the line's slant.
 */
function screenDashShaders({ vertexShader, fragmentShader }, dashPx = DASH_PX, gapPx = GAP_PX) {
    if (!fragmentShader.includes(SQUARE_DASH) || !vertexShader.includes(VERTEX_END)) {
        throw new Error('drawing-overlays: the line shader has no dash test to replace');
    }
    return {
        vertexShader: vertexShader.replace(MAIN, DASH_VARYINGS + MAIN).replace(VERTEX_END, VERTEX_END + DASH_VERTEX),
        fragmentShader: fragmentShader.replace(MAIN, DASH_VARYINGS + MAIN).replace(SQUARE_DASH, dashFragment(dashPx, gapPx)),
    };
}

/** Make a LineMaterial dash on screen (screenDashShaders). */
function dashOnScreen(material, dashPx = DASH_PX, gapPx = GAP_PX) {
    // This LineMaterial dashes only with the define set; `dashed` alone does nothing.
    material.defines.USE_DASH = '';
    Object.assign(material, screenDashShaders(material, dashPx, gapPx));
    return material;
}

/**
 * Whether a plane's outline is drawn, looking along `look`: never seen face-on, where it would
 * only retrace the faces around it. Seen edge-on it is a line; in a view turned off square, the
 * planes draw as a wireframe of the perfect timber within. (Edge-on only, they all vanished at the
 * first touch of a drag, which turns a drawing's camera.)
 */
function drawnFacing(normal, look) {
    return Math.abs(normal.dot(look)) < FACE_ON_DOT;
}

class DrawingOverlays {
    /**
     * @param {object} options
     * @param {object} options.THREE
     * @param {object|null} options.memberIds a MemberIdBuffer, to clip each member's lines by
     * @param {object} options.resolution the renderer's resolution now (LineMaterial needs it)
     */
    constructor({ THREE, memberIds, resolution }) {
        this.THREE = THREE;
        this.memberIds = memberIds;
        const dashed = (color, linewidth = LINE_WIDTH_PX) => dashOnScreen(new THREE.LineMaterial({
            color,
            linewidth,
            resolution,
            dashed: true,
            // Inside the rough stock, so drawn through it; the id pass hides what should be.
            depthTest: false,
        }));
        // What every member's lines are copied from.
        this.materials = { perfect: dashed(PERFECT_FACE_COLOR), centerplane: dashed(CENTERPLANE_COLOR) };
        const xray = dashed(0x554b60, XRAY_WIDTH_PX);
        xray.transparent = true;
        xray.depthWrite = false;
        this.materials.xray = xray;
        this.materials.reference = new THREE.LineMaterial({
            color: REFERENCE_FACE_COLOR, linewidth: LINE_WIDTH_PX, resolution, depthTest: false });
        this._look = new THREE.Vector3();
    }

    /**
     * A member's lines, from what the runner sends for it: [{ object, normal, option }], `option` naming the
     * display option that shows them. Parent each `object` under the member's edges, so it
     * follows the member's visibility and offset.
     */
    linesFor(sent, memberKey) {
        const THREE = this.THREE;
        const lines = [];
        const add = (plane, shared, option) => {
            const geometry = new THREE.LineSegmentsGeometry();
            geometry.setPositions(plane.positions);
            const object = new THREE.LineSegments2(geometry, this._memberMaterial(shared, memberKey));
            // The dashed shader still reads each segment's distances; dashing on screen doesn't use them.
            object.computeLineDistances();
            object.renderOrder = option === 'drawingXray' ? 9 : 11;
            object.visible = false;
            lines.push({ object, normal: new THREE.Vector3(...plane.normal), option, memberKey,
                measuredAs: plane.feature ? memberKey + '|' + plane.feature : null });
        };
        for (const face of sent.perfectFaces || []) {
            add(face, this.materials.perfect, 'showDrawingPerfectFaces');
        }
        for (const centerplane of sent.centerplanes || []) {
            add(centerplane, this.materials.centerplane, 'showDrawingCenterplanes');
        }
        for (const outline of sent.xrayLines || []) {
            add(outline, this.materials.xray, 'drawingXray');
        }
        return lines;
    }

    /**
     * The outline of each of a member's reference faces, as lines like linesFor's: the edges of
     * the triangles lying on the face's plane that only one of them has. `vertices` and `indices`
     * are the member's mesh, in the world; `planes` its referenceFacePlanes.
     */
    referenceOutlinesFor(vertices, indices, planes, memberKey) {
        const THREE = this.THREE;
        const lines = [];
        const key = (vertex) => [0, 1, 2].map((axis) => vertices[3 * vertex + axis].toFixed(6)).join(',');
        for (const { normal, offset } of planes || []) {
            const onFace = (vertex) => Math.abs(vertices[3 * vertex] * normal[0] + vertices[3 * vertex + 1] * normal[1]
                + vertices[3 * vertex + 2] * normal[2] - offset) < 1e-7;
            const edges = new Map();
            for (let i = 0; i < indices.length; i += 3) {
                const corners = [indices[i], indices[i + 1], indices[i + 2]];
                if (!corners.every(onFace)) continue;
                for (let side = 0; side < 3; side++) {
                    const ends = [corners[side], corners[(side + 1) % 3]];
                    const id = ends.map(key).sort().join('|');
                    const seen = edges.get(id);
                    edges.set(id, seen ? { ends, count: seen.count + 1 } : { ends, count: 1 });
                }
            }
            const positions = [];
            for (const { ends, count } of edges.values()) {
                if (count !== 1) continue;
                for (const vertex of ends) positions.push(vertices[3 * vertex], vertices[3 * vertex + 1], vertices[3 * vertex + 2]);
            }
            if (!positions.length) continue;
            const geometry = new THREE.LineSegmentsGeometry();
            geometry.setPositions(positions);
            const object = new THREE.LineSegments2(geometry, this._memberMaterial(this.materials.reference, memberKey));
            object.renderOrder = 11;
            object.visible = false;
            lines.push({ object, normal: new THREE.Vector3(...normal), option: 'highlightReferenceEdges', memberKey,
                measuredAs: null, anyFacing: true });
        }
        return lines;
    }

    /**
     * Show or hide every member's lines for one viewport, before it is drawn. `options` answers
     * each line's display option by name: 'off', 'on', or 'measured' to show only the lines whose
     * `memberKey|feature` is in `measured`, what the viewport's dimensions go to. Returns whether any
     * is shown -- and so whether the viewport needs its member id pass.
     */
    showFor(bundles, camera, { inDrawing, options, xrayMembers, measured }) {
        const look = camera.getWorldDirection(this._look);
        let any = false;
        const wanted = (line) => {
            const mode = options[line.option];
            return mode === 'on' || mode === true || (mode === 'measured' && Boolean(measured?.has(line.measuredAs)));
        };
        for (const bundle of bundles) {
            for (const line of bundle.drawingLines || []) {
                line.object.visible = inDrawing && (line.option === 'drawingXray'
                    ? Boolean(camera.isOrthographicCamera && xrayMembers?.has(line.memberKey)
                        && line.normal.dot(look) < -1 + 1e-8)
                    : wanted(line) && (line.anyFacing || drawnFacing(line.normal, look)));
                any = any || line.object.visible;
            }
        }
        return any;
    }

    /** Keep the lines' pixel width in step with the canvas: every member's copy shares this. */
    setResolution(resolution) {
        for (const material of Object.values(this.materials)) {
            material.resolution = resolution;
        }
    }

    /**
     * A member's own copy of a shared material, clipped to it. Its resolution is the shared one,
     * so setResolution reaches every copy.
     */
    _memberMaterial(shared, memberKey) {
        const material = shared.clone();
        material.uniforms.resolution = shared.uniforms.resolution;
        return this.memberIds ? this.memberIds.clipLineMaterial(material, memberKey) : material;
    }
}

const KigumiDrawingOverlays = { DrawingOverlays, drawnFacing, screenDashShaders, dashOnScreen, FACE_ON_DOT };

export { DrawingOverlays, drawnFacing, screenDashShaders, dashOnScreen, REFERENCE_FACE_COLOR, FACE_ON_DOT };
