// Turn SVG files into PNGs beside them. Usage: node rasterize.cjs <folder holding node_modules/sharp> <svg>...
const { createRequire } = require('module');
const os = require('os');
const path = require('path');

const [from, ...files] = process.argv.slice(2);
const sharp = createRequire(path.join(from, 'package.json'))('sharp');

(async () => {
    const queue = files.slice();
    const work = async () => {
        for (let file = queue.shift(); file; file = queue.shift()) {
            await sharp(file).png({ compressionLevel: 3 }).toFile(file.replace(/\.svg$/, '.png'));
        }
    };
    await Promise.all(Array.from({ length: os.cpus().length }, work));
})().catch((error) => {
    console.error(error);
    process.exit(1);
});
