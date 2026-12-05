// Copying a frame from the open project into another one: the frame file, renamed on a clash, with
// its saved measurements and parameter values. What it uses from its project besides those
// (modules it imports, files it reads) stays behind, and is listed so the user can copy it.
const fs = require('fs');
const path = require('path');
const { findLocalDependencies } = require('./publishes');
const { duplicateFrameToWorkspace } = require('./pattern-source-utils');

/** Where runner.py keeps a frame's measurements and its parameter values, beside `filePath`. */
function companionsOf(filePath) {
    const dir = path.dirname(filePath);
    const stem = path.basename(filePath, '.py');
    return {
        measurements: path.join(dir, '.kigumi', 'drawings', `${stem}.json`),
        parameters: path.join(dir, `${stem}.parameters.json`),
    };
}

/**
 * Copy `filePath` (in `projectRoot`) to the top of `targetRoot`.
 * @returns {Promise<{copied: string, leftBehind: {kind: 'import'|'file', name: string}[]}>}
 */
async function copyFrameToProject(filePath, projectRoot, targetRoot) {
    if (!fs.existsSync(targetRoot) || !fs.statSync(targetRoot).isDirectory()) {
        throw new Error(`${targetRoot} is not a folder.`);
    }
    const leftBehind = findLocalDependencies(filePath, projectRoot);
    const copied = await duplicateFrameToWorkspace(filePath, targetRoot);
    const from = companionsOf(filePath);
    const to = companionsOf(copied);
    for (const kind of Object.keys(from)) {
        if (fs.existsSync(from[kind])) {
            fs.mkdirSync(path.dirname(to[kind]), { recursive: true });
            fs.copyFileSync(from[kind], to[kind]);
        }
    }
    return { copied, leftBehind };
}

module.exports = { copyFrameToProject };
