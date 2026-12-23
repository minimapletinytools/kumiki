/**
 * Plays a shot in the Kigumi app and saves each frame's picture. Run inside the app as its test
 * script (see app_backend.py), with the job's path in KIGUMI_SHOT_JOB.
 *
 * The job: { framePath, paramsPath, outDir, size: [w, h], theme, colors, jointFaces, gap, ease, pause, lift, fill,
 * center, radius, frames: [{ file, assembly, theta, phi, up, zoom, params, opacity }] }. Lengths are metres, angles
 * radians. `colors` are "#rrggbb", one a timber in the frame's order, begun again when they run out.
 * `jointFaces` turns on the app's "shade joint faces" display option, which tints what the joints cut.
 */

const fs = require('fs');
const path = require('path');

const VIEW = 'document.querySelector("#slot-center iframe:not([hidden])")';
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function waitFor(check, what, timeoutMs = 60000) {
    const deadline = Date.now() + timeoutMs;
    for (;;) {
        const value = await check();
        if (value) return value;
        if (Date.now() > deadline) throw new Error(`Timed out waiting for ${what}`);
        await sleep(100);
    }
}

// Runs in the view's page. Defines what the driver calls for each frame.
function installInPage(job) {
    const view = document.querySelector('#slot-center iframe:not([hidden])');
    const doc = view.contentDocument;
    const app = doc.querySelector('kigumi-app');
    const eases = {
        linear: (t) => t,
        smooth: (t) => t * t * (3 - 2 * t),
        snap: (t) => (t < 0.5 ? 8 * t ** 4 : 1 - 8 * (1 - t) ** 4),
    };
    const ease = eases[job.ease];

    const turn = (axis, angle) => {
        const length = Math.hypot(axis[0], axis[1], axis[2]);
        const s = Math.sin(angle / 2) / length;
        return [axis[0] * s, axis[1] * s, axis[2] * s, Math.cos(angle / 2)];
    };
    const multiply = (a, b) => [
        a[3] * b[0] + a[0] * b[3] + a[1] * b[2] - a[2] * b[1],
        a[3] * b[1] - a[0] * b[2] + a[1] * b[3] + a[2] * b[0],
        a[3] * b[2] + a[0] * b[1] - a[1] * b[0] + a[2] * b[3],
        a[3] * b[3] - a[0] * b[0] - a[1] * b[1] - a[2] * b[2],
    ];
    const rotate = (q, v) => {
        const [x, y, z, w] = q;
        const tx = 2 * (y * v[2] - z * v[1]);
        const ty = 2 * (z * v[0] - x * v[2]);
        const tz = 2 * (x * v[1] - y * v[0]);
        return [v[0] + w * tx + (y * tz - z * ty), v[1] + w * ty + (z * tx - x * tz), v[2] + w * tz + (x * ty - y * tx)];
    };

    // Each moved member's turn and shift, `assembly` (0 to 1) of the way through the frame's steps.
    const placements = (assembly) => {
        const steps = (app.assemblyData && app.assemblyData.steps) || [];
        const placed = new Map();
        const scrub = Math.min(Math.max(assembly, 0), 1) * steps.length;
        // A peg, wedge or tusk that left in an earlier step stays where it went, as in svg_backend.py.
        const gone = new Set();
        for (let index = 0; index < steps.length; index += 1) {
            const fraction = ease(Math.min(Math.max(scrub - index, 0) / (1 - job.pause), 1));
            if (fraction <= 0) break;
            for (const move of steps[index].movements) {
                if (gone.has(move.memberKey) && (app.memberMetadataByKey.get(move.memberKey) || {}).type === 'accessory') continue;
                const at = placed.get(move.memberKey) || { q: [0, 0, 0, 1], shift: [0, 0, 0] };
                if (move.rotation) {
                    const q = turn(move.rotation.axisDirection, move.rotation.angle * fraction);
                    const pivot = move.rotation.axisPosition;
                    const turned = rotate(q, at.shift.map((value, axis) => value - pivot[axis]));
                    // A point p of the member is at q p + shift, so the pivot stays where it is.
                    placed.set(move.memberKey, { q: multiply(q, at.q), shift: turned.map((value, axis) => value + pivot[axis]) });
                } else {
                    const reach = (move.distance + (move.exact ? 0 : job.gap)) * fraction;
                    placed.set(move.memberKey, { q: at.q, shift: at.shift.map((value, axis) => value + move.direction[axis] * reach) });
                }
            }
            steps[index].movements.forEach((move) => gone.add(move.memberKey));
        }
        return placed;
    };

    // An sRGB "#rrggbb" as the linear red, green and blue a material's colour holds.
    const linear = (hex) => [1, 3, 5].map((at) => {
        const value = parseInt(hex.slice(at, at + 2), 16) / 255;
        return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    // Gives each timber its colour of the job's. The app sets a member's colour again when it rebuilds.
    const paint = () => {
        if (!job.colors || !job.colors.length) return;
        ((app.layers && app.layers.timbers) || []).forEach(({ key }, index) => {
            const bundle = app.sceneManager.get(key);
            const [r, g, b] = linear(job.colors[index % job.colors.length]);
            for (const part of [bundle && bundle.mesh, bundle && bundle.reflection]) {
                if (part && part.material && part.material.color) part.material.color.setRGB(r, g, b);
            }
        });
    };

    const globs = new Map();
    const matches = (glob, name) => {
        if (!globs.has(glob)) {
            globs.set(glob, new RegExp(`^${glob.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '.*').replace(/\?/g, '.')}$`));
        }
        return globs.get(glob).test(name);
    };
    // Shows each member as opaque as `opacity` says: 1 where it says nothing, gone at 0. It is by glob of
    // a member's name, the last that matches; "accessories" is every peg, wedge and the like.
    const fade = (opacity) => {
        const wanted = Object.entries(opacity || {});
        for (const [key, bundle] of app.sceneManager.entries()) {
            const about = app.memberMetadataByKey.get(key) || {};
            let value = 1;
            for (const [glob, given] of wanted) {
                if ((glob === 'accessories' && about.type === 'accessory') || matches(glob, about.name || '')) value = given;
            }
            for (const part of [bundle.mesh, bundle.edges, bundle.reflection]) {
                if (!part) continue;
                // Hidden here, so shown again here: whether it shows otherwise is the app's to say.
                if (value <= 0 && part.visible) {
                    part.visible = false;
                    part.userData.shotHid = true;
                } else if (value > 0 && part.userData.shotHid) {
                    part.visible = true;
                    part.userData.shotHid = false;
                }
                const material = part.material;
                if (!material || material.opacity === undefined) continue;
                // The app sets a material's opacity again when it rebuilds or restyles: that is the one to fade from.
                if (material.opacity !== material.userData.shotOpacity) {
                    material.userData.wasOpacity = material.opacity;
                    material.userData.wasTransparent = material.transparent;
                }
                material.opacity = material.userData.shotOpacity = material.userData.wasOpacity * value;
                material.transparent = value < 1 || material.userData.wasTransparent;
            }
        }
    };

    view.contentWindow.__shot = {
        ready() {
            const timbers = (app.layers && app.layers.timbers) || [];
            return timbers.length > 0 && timbers.every(({ key }) => app.sceneManager.has(key)) && !app.assemblySolving;
        },
        steps: () => ((app.assemblyData && app.assemblyData.steps) || []).length,
        // Marks what is shown now, so `rebuilt` can tell when a refresh has replaced it.
        markStale() {
            if (app.assemblyData) app.assemblyData.stale = true;
        },
        rebuilt: () => !!app.assemblyData && !app.assemblyData.stale,
        setUp() {
            if (job.theme) app.setTheme(job.theme);
            if (job.jointFaces) app.setJointRenderMode('shadeJointFaces');
            app.setShowNavigationHint(false);
            app.setCenterGizmoEnabled(false);
            app.setScaleRulerEnabled(false);
            // The picture is the canvas's own pixels: size the viewport so they are the job's.
            const viewport = app.renderRoot.querySelector('#viewport');
            const ratio = view.contentWindow.devicePixelRatio || 1;
            Object.assign(viewport.style, {
                position: 'fixed', left: '0', top: '0', zIndex: '1000',
                width: `${job.size[0] / ratio}px`, height: `${job.size[1] / ratio}px`, flex: 'none',
            });
        },
        size() {
            const canvas = app.renderRoot.querySelector('#c');
            return [canvas.width, canvas.height];
        },
        draw(frame) {
            const camera = app.perspectiveCamera;
            const half = (camera.fov * Math.PI / 180) / 2;
            const narrow = Math.min(half, Math.atan(Math.tan(half) * (camera.aspect || 1)));
            const distance = job.radius / job.fill / frame.zoom / Math.sin(narrow);
            // Looking below the subject puts it above the picture's middle.
            const drop = job.lift * 2 * distance * Math.tan(half);
            app.cameraController.applyStatePayload({
                mode: 'standard',
                orbitCenter: { x: job.center[0] - frame.up[0] * drop, y: job.center[1] - frame.up[1] * drop, z: job.center[2] - frame.up[2] * drop },
                orbit: { theta: frame.theta, phi: frame.phi, distance },
                up: { x: 0, y: 0, z: 1 },
            });
            app.updateCamera();
            const placed = placements(frame.assembly);
            for (const [key, bundle] of app.sceneManager.entries()) {
                const at = placed.get(key) || { q: [0, 0, 0, 1], shift: [0, 0, 0] };
                for (const object of [bundle.mesh, bundle.edges]) {
                    if (object) {
                        object.position.set(at.shift[0], at.shift[1], at.shift[2]);
                        object.quaternion.set(at.q[0], at.q[1], at.q[2], at.q[3]);
                    }
                }
                // The reflection is the member mirrored in the ground: it moves and turns the other way up.
                if (bundle.reflection) {
                    bundle.reflection.position.set(at.shift[0], at.shift[1], app.groundZ * 2 - 0.001 - at.shift[2]);
                    bundle.reflection.quaternion.set(-at.q[0], -at.q[1], at.q[2], at.q[3]);
                    bundle.reflection.scale.set(1, 1, -1);
                }
            }
            // A rebuilt frame comes back in the app's own theme.
            if (job.theme && app.activeTheme !== job.theme) app.setTheme(job.theme);
            app.applyDerivedVisuals();
            paint();
            fade(frame.opacity);
            app.renderViewports();
            return app.renderRoot.querySelector('#c').toDataURL('image/png');
        },
    };
    return true;
}

module.exports = async function playShot(app) {
    const job = JSON.parse(fs.readFileSync(process.env.KIGUMI_SHOT_JOB, 'utf8'));
    const inShell = (script) => app.window().webContents.executeJavaScript(script);
    const shot = (call) => inShell(`${VIEW}.contentWindow.__shot.${call}`);
    app.settings.set('viewer.assemblyPreview', true);
    app.settings.set('app.checkForUpdates', false);
    fs.mkdirSync(job.outDir, { recursive: true });

    let params = null;
    const build = async (next) => {
        params = JSON.stringify(next);
        fs.writeFileSync(job.paramsPath, params);
        if (await inShell(`!!(${VIEW} && ${VIEW}.contentWindow.__shot)`)) {
            await shot('markStale()');
            await app.runAppCommand('kigumi.automationRefreshSession', { filePath: job.framePath });
            // The steps arrive last. A frame with none never sends them: go on after a wait.
            await waitFor(() => shot('rebuilt()'), 'the rebuilt frame', 10000).catch(() => null);
        } else {
            await app.runAppCommand('kigumi.openFrameFromSidebar', job.framePath);
            await waitFor(() => inShell(`!!(${VIEW} && ${VIEW}.contentDocument && ${VIEW}.contentDocument.querySelector('kigumi-app canvas, canvas'))`), 'the view');
            await waitFor(() => inShell(`(${installInPage.toString()})(${JSON.stringify({ ...job, frames: undefined })})`).catch(() => false), 'the viewer');
            await shot('setUp()');
            // The canvas takes its new size a moment later: a frame drawn before then is the old size.
            await waitFor(async () => (await shot('size()')).join() === job.size.join(), 'the view to take its size', 10000).catch(() => null);
        }
        await waitFor(() => shot('ready()'), 'the frame to be drawn', 600000);
        await waitFor(async () => (await shot('steps()')) > 0 || !job.frames.some((frame) => frame.assembly > 0), 'the assembly steps');
    };

    const started = Date.now();
    try {
        for (const [index, frame] of job.frames.entries()) {
            if (JSON.stringify(frame.params) !== params) await build(frame.params);
            const picture = await shot(`draw(${JSON.stringify(frame)})`);
            fs.writeFileSync(path.join(job.outDir, frame.file), Buffer.from(picture.split(',')[1], 'base64'));
            if (index % 60 === 0) console.log(`  frame ${index} of ${job.frames.length}`);
        }
    } catch (error) {
        // What the app said while it failed: a frame that does not build says why here.
        console.error(app.logLines().slice(-40).join('\n'));
        throw error;
    }
    const size = await shot('size()');
    console.log(`drew ${job.frames.length} frames at ${size[0]}x${size[1]} in ${((Date.now() - started) / 1000).toFixed(1)} s`);
    return true;
};
