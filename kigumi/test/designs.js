/**
 * Where kumiki-designs' design files are, for tests that open one: KUMIKI_DESIGNS, a checkout's
 * kumiki_designs/examples folder, else where the repo's .venv has the package installed.
 */

const { execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const REPO = path.resolve(__dirname, '..', '..');

function designsFolder() {
    if (process.env.KUMIKI_DESIGNS) return process.env.KUMIKI_DESIGNS;
    const python = [path.join(REPO, '.venv', 'bin', 'python'), path.join(REPO, '.venv', 'Scripts', 'python.exe')]
        .find((candidate) => fs.existsSync(candidate));
    if (!python) throw new Error('kumiki-designs is not found: set KUMIKI_DESIGNS, or create the repo\'s .venv (uv sync).');
    return execFileSync(python, ['-c', 'import kumiki_designs; print(kumiki_designs.EXAMPLES)'], { encoding: 'utf8' }).trim();
}

/** The path of a design file, e.g. design('structures', 'tinyhouse120.py'). */
const design = (...parts) => path.join(designsFolder(), ...parts);

module.exports = { design };
