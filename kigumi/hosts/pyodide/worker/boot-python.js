/**
 * Starting Pyodide, for the core's worker (main.js: its file system only) and for each Python worker
 * (python-worker.js: kumiki and its packages too).
 */

const PYODIDE_URL = 'https://cdn.jsdelivr.net/pyodide/v0.28.3/full/';
const MANIFOLD_URL = 'https://cdn.jsdelivr.net/npm/manifold-3d@3.5.4/manifold.js';
// kumiki's dependencies: Pyodide's own, and trimesh (pure Python) from PyPI.
const PYODIDE_PACKAGES = ['numpy', 'sympy', 'lxml', 'networkx', 'scipy', 'typing-extensions', 'micropip'];
const PYPI_PACKAGES = ['trimesh==4.11.3'];

const HOME = '/home/pyodide';
const DATA = `${HOME}/kigumi`;
const PROJECTS = `${HOME}/projects`;

const dirname = (file) => file.replace(/\/[^/]*$/, '') || '/';

/** Load Pyodide, with Kigumi's runtime files (runner.py, templates, docs) written into its files. */
async function bootPyodide(base) {
    const { loadPyodide } = await import(/* webpackIgnore: true */ `${PYODIDE_URL}pyodide.mjs`);
    const py = await loadPyodide({ indexURL: PYODIDE_URL, env: { HOME } });
    const files = await (await fetch(`${base}/kigumi-files.json`)).json();
    for (const [file, text] of Object.entries(files)) {
        py.FS.mkdirTree(dirname(file));
        py.FS.writeFile(file, text);
    }
    for (const dir of [DATA, PROJECTS]) py.FS.mkdirTree(dir);
    return { py, files };
}

/** kumiki's files, unpacked from its wheel without its packages: for the core, which reads them. */
async function unpackKumiki(py, base) {
    const manifest = await (await fetch(`${base}/manifest.json`)).json();
    const sitePackages = py.runPython('import site; site.getsitepackages()[0]');
    // kumiki, then the example designs' wheels built with the site.
    for (const name of [manifest.wheel, ...(manifest.extraWheels || [])]) {
        py.unpackArchive(await (await fetch(`${base}/${name}`)).arrayBuffer(), 'wheel', { extractDir: sitePackages });
    }
}

/** Load Pyodide with kumiki, its packages and Manifold. `status(text, step, detail)` reports progress. */
async function bootPython(base, status = () => {}) {
    status('Loading Python…', 0);
    const { py, files } = await bootPyodide(base);
    status('Loading kumiki’s packages…', 1);
    await py.loadPackage(PYODIDE_PACKAGES, {
        messageCallback: (message) => {
            if (/^Loaded /.test(message)) status(null, 1, String(message).replace(/\s+from\s.*$/, ''));
        },
    });
    status(null, 1, `Installing ${PYPI_PACKAGES.join(', ')}`);
    await py.pyimport('micropip').install(PYPI_PACKAGES);
    status('Loading kumiki…', 2, '');
    const manifest = await (await fetch(`${base}/manifest.json`)).json();
    const wheels = [manifest.wheel, ...(manifest.extraWheels || [])].map((name) => `${base}/${name}`);
    await py.runPythonAsync(`import micropip\nawait micropip.install(${JSON.stringify(wheels)}, deps=False)`);
    const Manifold = (await import(/* webpackIgnore: true */ MANIFOLD_URL)).default;
    const wasm = await Manifold();
    wasm.setup();
    py.registerJsModule('_manifold_wasm', { Manifold: wasm.Manifold, Mesh: wasm.Mesh });
    const sitePackages = py.runPython('import site; site.getsitepackages()[0]');
    py.FS.writeFile(`${sitePackages}/manifold3d.py`, files['/python/manifold3d.py']);
    py.FS.writeFile(`${sitePackages}/kigumi_pyodide.py`, files['/python/kigumi_pyodide.py']);
    return py;
}

module.exports = { bootPyodide, bootPython, unpackKumiki, HOME, DATA, PROJECTS };
