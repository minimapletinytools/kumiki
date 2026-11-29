/**
 * What a theme's backdrop and panels are painted with, and the environment its shiny members reflect.
 *
 * A layer is `{ kind, ... }` as in theme-gallery.js; layers paint in order onto a 2D canvas.
 */

// The same texture every time it is painted.
function random(seed) {
    let state = seed >>> 0;
    return () => {
        state = (state + 0x6d2b79f5) >>> 0;
        let t = Math.imul(state ^ (state >>> 15), 1 | state);
        t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
        return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
}

function newCanvas(width, height) {
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    return canvas;
}

function hexToRgb(hex) {
    const value = parseInt(hex.slice(1), 16);
    return [value >> 16, (value >> 8) & 255, value & 255];
}

/** Return a smooth pseudo-random value in 0..1 at (x, y). */
function smoothNoise(x, y) {
    const at = (ix, iy) => {
        let h = Math.imul(ix, 374761393) + Math.imul(iy, 668265263);
        h = Math.imul(h ^ (h >>> 13), 1274126177);
        return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
    };
    const ix = Math.floor(x), iy = Math.floor(y);
    const u = (x - ix) ** 2 * (3 - 2 * (x - ix)), v = (y - iy) ** 2 * (3 - 2 * (y - iy));
    const top = at(ix, iy) * (1 - u) + at(ix + 1, iy) * u;
    const bottom = at(ix, iy + 1) * (1 - u) + at(ix + 1, iy + 1) * u;
    return top * (1 - v) + bottom * v;
}

// A tile of black and white specks.
let grainTile = null;
function grainPattern(ctx) {
    if (!grainTile) {
        grainTile = newCanvas(256, 256);
        const tileCtx = grainTile.getContext('2d');
        const image = tileCtx.createImageData(256, 256);
        const next = random(7);
        for (let i = 0; i < image.data.length; i += 4) {
            const value = next() < 0.5 ? 0 : 255;
            image.data[i] = image.data[i + 1] = image.data[i + 2] = value;
            image.data[i + 3] = next() * 255;
        }
        tileCtx.putImageData(image, 0, 0);
    }
    return ctx.createPattern(grainTile, 'repeat');
}

const PAINTERS = {
    linear(ctx, w, h, { stops }) {
        const gradient = ctx.createLinearGradient(0, 0, 0, h);
        stops.forEach((color, i) => gradient.addColorStop(i / (stops.length - 1), color));
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, w, h);
    },
    glow(ctx, w, h, { x, y, radius, color }) {
        const gradient = ctx.createRadialGradient(x * w, y * h, 0, x * w, y * h, radius * Math.max(w, h));
        for (let i = 0; i <= 6; i++) {
            gradient.addColorStop(i / 6, `rgba(${color}, ${(0.85 * (1 - i / 6) ** 2).toFixed(3)})`);
        }
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, w, h);
    },
    vignette(ctx, w, h, { color, alpha }) {
        const gradient = ctx.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.35, w / 2, h / 2, Math.hypot(w, h) * 0.58);
        gradient.addColorStop(0, `rgba(${color}, 0)`);
        gradient.addColorStop(1, `rgba(${color}, ${alpha})`);
        ctx.fillStyle = gradient;
        ctx.fillRect(0, 0, w, h);
    },
    grain(ctx, w, h, { alpha, scale }) {
        ctx.save();
        ctx.globalAlpha = alpha;
        ctx.scale(scale, scale);
        ctx.fillStyle = grainPattern(ctx);
        ctx.fillRect(0, 0, w / scale, h / scale);
        ctx.restore();
    },
    // Soft uneven patches, `size` pixels across.
    mottle(ctx, w, h, { color, alpha, size }) {
        const patch = newCanvas(Math.ceil(w / 8), Math.ceil(h / 8));
        const patchCtx = patch.getContext('2d');
        const image = patchCtx.createImageData(patch.width, patch.height);
        const rgb = color.split(',').map(Number);
        for (let y = 0; y < patch.height; y++) {
            for (let x = 0; x < patch.width; x++) {
                const px = x * 8 / size, py = y * 8 / size;
                const value = 0.6 * smoothNoise(px, py) + 0.4 * smoothNoise(px * 2.7 + 31, py * 2.7 + 17);
                const i = (y * patch.width + x) * 4;
                image.data[i] = rgb[0]; image.data[i + 1] = rgb[1]; image.data[i + 2] = rgb[2];
                image.data[i + 3] = 255 * alpha * Math.max(0, Math.min(1, (value - 0.3) * 2));
            }
        }
        patchCtx.putImageData(image, 0, 0);
        ctx.imageSmoothingEnabled = true;
        ctx.drawImage(patch, 0, 0, w, h);
    },
    // Curved paper fibers; `count` is for a megapixel.
    fibers(ctx, w, h, { color, count, length, alpha }) {
        const next = random(count + length);
        ctx.lineCap = 'round';
        const total = Math.round(count * w * h / 1e6);
        for (let i = 0; i < total; i++) {
            const x = next() * w, y = next() * h, angle = next() * Math.PI * 2;
            const reach = length * (0.4 + next());
            const bend = angle + (next() - 0.5) * 1.6;
            ctx.strokeStyle = `rgba(${color}, ${(alpha * (0.3 + 0.7 * next())).toFixed(3)})`;
            ctx.lineWidth = 0.4 + next() * 0.9;
            ctx.beginPath();
            ctx.moveTo(x, y);
            ctx.quadraticCurveTo(x + Math.cos(angle) * reach / 2, y + Math.sin(angle) * reach / 2,
                x + Math.cos(angle) * reach / 2 + Math.cos(bend) * reach / 2, y + Math.sin(angle) * reach / 2 + Math.sin(bend) * reach / 2);
            ctx.stroke();
        }
    },
    // One wide plainsawn board, its grain running across.
    wood(ctx, w, h, { light, dark, contrast, scale }) {
        const image = ctx.createImageData(w, h);
        const a = hexToRgb(light), b = hexToRgb(dark);
        for (let y = 0; y < h; y++) {
            for (let x = 0; x < w; x++) {
                const px = x / scale, py = y / scale;
                const bend = 70 * (smoothNoise(px / 520, py / 190) - 0.5) + 9 * smoothNoise(px / 160, py / 34);
                const phase = (py + bend) / 17 + 1.6 * smoothNoise(px / 700 + 9, py / 60);
                const ring = phase - Math.floor(phase);
                const late = ring < 0.9 ? (ring / 0.9) ** 5 : 1 - (ring - 0.9) / 0.1;
                const fiber = smoothNoise(px / 38, py * 0.9) - 0.5;
                const mix = Math.max(0, Math.min(1, contrast * (0.6 * late + 0.34 * fiber + 0.14)));
                const i = (y * w + x) * 4;
                for (let c = 0; c < 3; c++) image.data[i + c] = a[c] + (b[c] - a[c]) * mix;
                image.data[i + 3] = 255;
            }
        }
        ctx.putImageData(image, 0, 0);
    },
    // Fine horizontal brushing.
    streaks(ctx, w, h, { color, alpha }) {
        const next = random(11);
        for (let y = 0; y < h; y++) {
            ctx.fillStyle = `rgba(${color}, ${(alpha * next()).toFixed(3)})`;
            ctx.fillRect(0, y, w, 1);
        }
    },
    // A low sun cut by widening bands.
    sun(ctx, w, h, { x, y, radius, top, bottom }) {
        const r = radius * h, cx = x * w, cy = y * h;
        const disc = newCanvas(Math.ceil(2 * r), Math.ceil(2 * r));
        const discCtx = disc.getContext('2d');
        const gradient = discCtx.createLinearGradient(0, 0, 0, 2 * r);
        gradient.addColorStop(0, top);
        gradient.addColorStop(1, bottom);
        discCtx.fillStyle = gradient;
        discCtx.beginPath();
        discCtx.arc(r, r, r, 0, Math.PI * 2);
        discCtx.fill();
        for (let i = 0; i < 7; i++) {
            discCtx.clearRect(0, r * (1.0 + i * 0.14), 2 * r, r * (0.015 + i * 0.013));
        }
        ctx.drawImage(disc, cx - r, cy - r);
    },
};

export function paintLayers(ctx, width, height, layers) {
    for (const layer of layers) {
        PAINTERS[layer.kind](ctx, width, height, layer);
    }
}

export function paintedCanvas(width, height, layers) {
    const canvas = newCanvas(Math.max(1, Math.round(width)), Math.max(1, Math.round(height)));
    paintLayers(canvas.getContext('2d'), canvas.width, canvas.height, layers);
    return canvas;
}

/**
 * Return a render target whose texture is what shiny members reflect: a sky, horizon and ground (z up)
 * with bright lamps. The caller disposes it.
 */
export function buildEnvironment(THREE, renderer, { sky, horizon, ground, lamps }) {
    const scene = new THREE.Scene();
    const owned = [];
    const add = (geometry, material) => {
        owned.push(geometry, material);
        const mesh = new THREE.Mesh(geometry, material);
        scene.add(mesh);
        return mesh;
    };
    const linear = (color) => new THREE.Color(color).convertSRGBToLinear();

    const dome = new THREE.SphereGeometry(20, 32, 32);
    const positions = dome.attributes.position;
    const colors = new Float32Array(positions.count * 3);
    for (let i = 0; i < positions.count; i++) {
        const up = positions.getZ(i) / 20;
        linear(horizon).lerp(linear(up > 0 ? sky : ground), Math.min(1, Math.abs(up) * 1.6)).toArray(colors, i * 3);
    }
    dome.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    add(dome, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide }));

    for (const { at, size, brightness, color = '#ffffff' } of lamps) {
        const lamp = add(new THREE.PlaneGeometry(size[0], size[1]),
            new THREE.MeshBasicMaterial({ color: linear(color).multiplyScalar(brightness), side: THREE.DoubleSide }));
        lamp.position.set(...at);
        // A lamp overhead looks straight down, so it needs another up direction.
        lamp.up.set(...(Math.hypot(at[0], at[1]) < 0.01 ? [0, 1, 0] : [0, 0, 1]));
        lamp.lookAt(0, 0, 0);
    }

    const generator = new THREE.PMREMGenerator(renderer);
    const target = generator.fromScene(scene, 0.01, 0.1, 100);
    generator.dispose();
    for (const one of owned) one.dispose();
    return target;
}
