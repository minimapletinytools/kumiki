// The textures a timber can be drawn with, each numbered as the shader's TIMBER_GRAIN.
export const TIMBER_TEXTURES = Object.freeze({
    none: 0, rings: 1, hinoki: 2, sugi: 3, walnut: 4, yakisugi: 5, woodcut: 6, hatch: 7, clay: 8, brushed: 9, workshop: 10,
});

// How strongly every timber's texture shows, 0 to 1.
const strength = { value: 1 };
export function setTimberTextureStrength(value) {
    strength.value = value;
}

const NOISE = `
float grainHash(vec3 p) {
    p = fract(p * 0.3183099 + vec3(0.11, 0.17, 0.13));
    p *= 17.0;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
}
float grainNoise(vec3 x) {
    vec3 i = floor(x), f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(grainHash(i), grainHash(i + vec3(1, 0, 0)), f.x),
                   mix(grainHash(i + vec3(0, 1, 0)), grainHash(i + vec3(1, 1, 0)), f.x), f.y),
               mix(mix(grainHash(i + vec3(0, 0, 1)), grainHash(i + vec3(1, 0, 1)), f.x),
                   mix(grainHash(i + vec3(0, 1, 1)), grainHash(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
// How much detail of wavelength 1 in v survives at this zoom, 1 to 0.
float grainDetail(float v) { return 1.0 - smoothstep(0.25, 0.8, fwidth(v)); }
#if TIMBER_GRAIN == 10
// How many times to enlarge a pattern at this zoom (a power of two), and how far to blend to the next.
vec2 grainZoomed(float pixel) {
    float level = clamp(log2(max(pixel, 1e-4)), 0.0, 3.0);
    return vec2(exp2(floor(level)), smoothstep(0.0, 1.0, fract(level)));
}
// Marks 0 to 1, spaced out by scale (doubling it keeps every other one): dots, and lines along z.
float grainDots(vec2 at, float scale) {
    vec2 cell = at / (10.0 * scale);
    cell = vec2(cell.x + cell.y, cell.x - cell.y) * 0.70711;
    float d = length(fract(cell + 0.5) - 0.5);
    float soft = max(fwidth(cell.x) + fwidth(cell.y), 0.02);
    return 1.0 - smoothstep(0.2 - soft * 0.5, 0.2 + soft * 0.5, d);
}
float grainWave(float across, float along, float scale) {
    float phase = (across + 2.2 * sin(along / 26.0)) / (8.0 * scale);
    float line = abs(fract(phase) - 0.5) * 2.0;
    float soft = max(fwidth(phase), 0.05);
    return smoothstep(0.72 - soft, 0.72 + soft, line);
}
// Cardboard's mottle and flecks, about -0.5 to 0.5.
float grainBoard(vec3 at) {
    return 0.6 * grainNoise(at * 0.45) + 0.4 * grainNoise(at * 0.12) - 0.5;
}
#endif
`;

// Each multiplies diffuseColor. p is in millimetres, timber-local: z along the length.
const SURFACES = `
#if TIMBER_GRAIN > 0
    vec3 p = grainPosition * 1000.0;
    float z = p.z + 430.0 * grainOffset;
    vec3 tint = vec3(1.0);
#if TIMBER_GRAIN == 1
    // Slice the same nested growth rings on every face, including joint cheeks and end grain.
    vec2 heart = vec2(22.0 + 28.0 * grainOffset + 5.0 * sin(z * 0.013),
                      35.0 + 16.0 * grainOffset + 4.0 * sin(z * 0.009));
    float radius = length((p.xy - heart) * vec2(0.89, 1.0));
    float phase = radius / 3.6 + 0.30 * sin(radius * 0.23) + 0.13 * sin(z * 0.017 + p.x * 0.07);
    float distanceToRing = abs(fract(phase + 0.5) - 0.5);
    float pixelWidth = max(fwidth(phase), 0.001);
    float ring = 1.0 - smoothstep(0.025, 0.12 + pixelWidth * 0.45, distanceToRing);
    ring = mix(ring, 0.15, smoothstep(0.20, 0.80, pixelWidth));
    float band = 0.5 + 0.5 * cos(6.28318 * phase) * (1.0 - smoothstep(0.2, 0.8, pixelWidth));
    tint = mix(vec3(1.0), vec3(0.64, 0.47, 0.34), 0.52 * ring + 0.10 * band);
#elif TIMBER_GRAIN == 2 || TIMBER_GRAIN == 3 || TIMBER_GRAIN == 5
    // Softwood: pale earlywood darkening into a thin latewood line. Hinoki's heart is far off, so its
    // faces are straight-grained; sugi's is near, which gives cathedrals.
#if TIMBER_GRAIN == 2
    vec2 heart = vec2(-190.0 - 60.0 * grainOffset, 120.0 * grainOffset - 60.0);
    float ringWidth = 5.0;
#define WANDER 9.0
#else
    vec2 heart = vec2(14.0 - 60.0 * grainOffset, 30.0 + 22.0 * grainOffset);
    float ringWidth = 8.5;
#define WANDER 34.0
#endif
    vec2 wander = vec2(grainNoise(vec3(z * 0.0042, 3.0, 9.0)), grainNoise(vec3(z * 0.0036, 8.0, 2.0))) - 0.5;
    float radius = length(p.xy - heart - wander * WANDER);
    float phase = radius / ringWidth + 0.035 * WANDER * grainNoise(vec3(p.xy * 0.02, z * 0.0025));
    float ring = fract(phase);
    float late = ring < 0.82 ? pow(ring / 0.82, 4.0) : 1.0 - (ring - 0.82) / 0.18;
    late = mix(0.25, late, grainDetail(phase));
    float fiber = (grainNoise(vec3(p.xy * 1.1, z * 0.035)) - 0.5) * grainDetail(p.x * 1.1 + p.y * 1.1);
    float broad = grainNoise(vec3(p.xy * 0.025, z * 0.003)) - 0.5;
#if TIMBER_GRAIN == 2
    tint = mix(vec3(1.04), vec3(0.80, 0.62, 0.46), 0.42 * late + 0.20 * fiber + 0.22 * broad);
#elif TIMBER_GRAIN == 3
    tint = mix(vec3(1.05), vec3(0.50, 0.30, 0.20), 0.85 * late + 0.22 * fiber + 0.25 * broad);
#else
    // Charred: cracked across and along the grain, the latewood standing proud and grey.
    vec3 cell = vec3(p.xy * 0.085, z * 0.015) + 0.25 * grainNoise(vec3(p.xy * 0.09, z * 0.02));
    vec3 base = floor(cell);
    float near = 9.0, second = 9.0;
    for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) for (int k = -1; k <= 1; k++) {
        vec3 corner = base + vec3(float(i), float(j), float(k));
        vec3 seed = corner + vec3(grainHash(corner), grainHash(corner + 11.0), grainHash(corner + 23.0));
        float d = length(seed - cell);
        if (d < near) { second = near; near = d; } else if (d < second) { second = d; }
    }
    float crack = 1.0 - smoothstep(0.02, 0.10, second - near);
    float scale = 0.10 + 0.26 * late + 0.10 * broad + 0.08 * (1.0 - near);
    tint = mix(vec3(scale) * vec3(1.0, 1.02, 1.08), vec3(0.015), crack);
    tint += vec3(0.16, 0.06, 0.02) * smoothstep(0.62, 0.9, grainNoise(vec3(p.xy * 0.02, z * 0.004)));
#endif
#elif TIMBER_GRAIN == 4
    // Dark flowing figure with open pores.
    vec3 q = vec3(p.xy * 0.030, z * 0.0028);
    float flow = grainNoise(q) + 0.5 * grainNoise(q * 2.3 + 4.0);
    float phase = flow * 7.0 + p.x * 0.05 + p.y * 0.07;
    float figure = 0.5 + 0.5 * sin(6.28318 * phase) * grainDetail(phase);
    float fiber = grainNoise(vec3(p.xy * 0.9, z * 0.02));
    float pore = smoothstep(0.74, 0.86, grainNoise(vec3(p.xy * 1.6, z * 0.06))) * grainDetail(p.x * 1.6 + p.y * 1.6);
    tint = mix(vec3(1.18, 1.14, 1.08), vec3(0.44, 0.34, 0.28), 0.62 * figure + 0.28 * (fiber - 0.5) + 0.1);
    tint *= 1.0 - 0.45 * pore;
#elif TIMBER_GRAIN == 6
    // Carved lines in the edge colour's indigo, swelling and breaking off.
    vec2 heart = vec2(18.0 - 50.0 * grainOffset, 34.0 + 18.0 * grainOffset);
    vec2 wander = vec2(grainNoise(vec3(z * 0.006, 3.0, 9.0)), grainNoise(vec3(z * 0.005, 8.0, 2.0))) - 0.5;
    float radius = length(p.xy - heart - wander * 46.0);
    float phase = radius / 13.0 + 0.7 * grainNoise(vec3(p.xy * 0.03, z * 0.004));
    float swell = 0.20 * grainNoise(vec3(p.xy * 0.05, z * 0.010)) - 0.015;
    float line = abs(fract(phase) - 0.5);
    float soft = max(fwidth(phase), 0.01);
    float carved = 1.0 - smoothstep(swell - soft, swell + soft, line);
    carved = mix(0.15, carved, grainDetail(phase));
    float ink = 0.94 + 0.12 * grainNoise(p * 0.12);
    tint = mix(vec3(ink), vec3(0.16, 0.13, 0.24), 0.85 * carved);
#elif TIMBER_GRAIN == 8
    float lump = grainNoise(p * 0.035) + 0.5 * grainNoise(p * 0.11);
    float print = (grainNoise(p * 0.7) - 0.5) * grainDetail(p.x * 0.7 + p.y * 0.7 + p.z * 0.7);
    tint = vec3(1.0 + 0.16 * (lump - 0.75) + 0.07 * print);
#elif TIMBER_GRAIN == 9
    float streak = grainNoise(vec3(p.xy * 2.2, z * 0.006)) * grainDetail(p.x * 2.2 + p.y * 2.2) + 0.5 * grainNoise(vec3(p.xy * 0.3, z * 0.002));
    tint = vec3(0.84 + 0.22 * streak);
#elif TIMBER_GRAIN == 10
    // A diagram of grain on cardboard: dots on end faces, the same wavy lines along every other face.
    vec3 facing = abs(grainNormal);
    bool endFace = facing.z > 0.6;
    float across = facing.x > facing.y ? p.y : p.x;
    float pixel = max(length(dFdx(p)), length(dFdy(p)));
    vec2 figure = grainZoomed(pixel * 0.7);
    float near = endFace ? grainDots(p.xy, figure.x) : grainWave(across, p.z, figure.x);
    float far = endFace ? grainDots(p.xy, figure.x * 2.0) : grainWave(across, p.z, figure.x * 2.0);
    float mark = mix(near, far, figure.y) * (1.0 - smoothstep(12.0, 30.0, pixel));
    vec2 card = grainZoomed(pixel);
    float board = mix(grainBoard(p / card.x), grainBoard(p / (card.x * 2.0)), card.y);
    tint = mix(vec3(1.0), vec3(0.80, 0.74, 0.68), (endFace ? 0.34 : 0.22) * mark);
    tint *= 1.0 + 0.05 * board;
#endif
    diffuseColor.rgb *= mix(vec3(1.0), tint, grainStrength);
#endif
`;

// Pencil strokes over the lit colour, denser where it is darker; their spacing holds as the view zooms.
const HATCH = `
#if TIMBER_GRAIN == 7
    {
        vec3 h = grainPosition * 1000.0;
        float tone = dot(gl_FragColor.rgb, vec3(0.3, 0.59, 0.11));
        float wobble = 1.6 * grainNoise(h * 0.03);
        vec2 along = vec2(h.x + h.y * 1.1 + h.z * 0.8, h.x * 1.1 - h.y + h.z * 0.75);
        for (int layer = 0; layer < 2; layer++) {
            float s = layer == 0 ? along.x : along.y;
            float spacing = exp2(ceil(log2(max(fwidth(s), 1e-4) * 5.0)));
            float v = s / spacing + wobble;
            float stroke = abs(fract(v) - 0.5) * 2.0;
            float dark = layer == 0 ? smoothstep(0.92, 0.45, tone) : smoothstep(0.66, 0.35, tone);
            float pressure = 0.55 + 0.45 * grainNoise(vec3(h.xy * 0.05, h.z * 0.05 + float(layer) * 7.0));
            float mark = smoothstep(1.0 - 0.75 * dark, 1.0 - 0.75 * dark + 0.3, stroke) * dark * pressure;
            gl_FragColor.rgb = mix(gl_FragColor.rgb, vec3(0.17, 0.15, 0.14), 0.62 * mark * grainStrength);
        }
        float tooth = grainNoise(vec3(gl_FragCoord.xy * 0.7, 0.0)) - 0.5;
        gl_FragColor.rgb += 0.06 * tooth * grainStrength;
    }
#endif
`;

// Mesh vertices arrive in world coordinates before the viewer moves a member for disassembly.
export function prepareTimberGrain(material, timberToWorld, memberKey) {
    const worldToTimber = new THREE.Matrix4().set(...timberToWorld).invert();
    let seed = 0;
    for (const char of memberKey) seed = (Math.imul(seed, 31) + char.charCodeAt(0)) >>> 0;
    const phaseOffset = (seed % 1021) / 1021;
    material.userData.hasTimberGrain = true;
    material.onBeforeCompile = shader => {
        if (!material.defines.TIMBER_GRAIN) return;
        shader.uniforms.worldToTimber = { value: worldToTimber };
        shader.vertexShader = 'uniform mat4 worldToTimber;\nvarying vec3 grainPosition;\nvarying vec3 grainNormal;\n' + shader.vertexShader;
        shader.vertexShader = shader.vertexShader.replace('#include <begin_vertex>',
            '#include <begin_vertex>\ngrainPosition = (worldToTimber * vec4(position, 1.0)).xyz;'
            + '\ngrainNormal = mat3(worldToTimber) * normal;');
        shader.uniforms.grainOffset = { value: phaseOffset };
        shader.uniforms.grainStrength = strength;
        shader.fragmentShader = 'uniform float grainOffset;\nuniform float grainStrength;\nvarying vec3 grainPosition;\nvarying vec3 grainNormal;\n'
            + NOISE + shader.fragmentShader;
        shader.fragmentShader = shader.fragmentShader
            .replace('#include <color_fragment>', `#include <color_fragment>\n${SURFACES}`)
            .replace('#include <dithering_fragment>', `#include <dithering_fragment>\n${HATCH}`);
    };
}

/** Draw `material` with the texture named `style`, a key of TIMBER_TEXTURES. */
export function showTimberGrain(material, style) {
    const number = TIMBER_TEXTURES[style] || 0;
    if (!material.userData.hasTimberGrain || (material.defines.TIMBER_GRAIN || 0) === number) return;
    if (number) material.defines.TIMBER_GRAIN = number;
    else delete material.defines.TIMBER_GRAIN;
    material.needsUpdate = true;
}
