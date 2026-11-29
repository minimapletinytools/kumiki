/**
 * The kumiki version each of a project's frames last loaded with, in .kigumi/frame-versions.json: what a
 * frame that no longer loads was written for.
 */

const fs = require('fs');
const path = require('path');

const fileOf = (projectRoot) => path.join(projectRoot, '.kigumi', 'frame-versions.json');

function readAll(projectRoot) {
    try {
        const parsed = JSON.parse(fs.readFileSync(fileOf(projectRoot), 'utf8'));
        return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
    } catch (_error) {
        return {};
    }
}

/** The frame's path in the project with forward slashes, or null if it is outside it. */
function keyOf(projectRoot, filePath) {
    const relative = path.relative(projectRoot, filePath);
    return !relative || relative.startsWith('..') || path.isAbsolute(relative) ? null : relative.split(path.sep).join('/');
}

/** The version `filePath` last loaded with, or null. */
function frameVersion(projectRoot, filePath) {
    const version = readAll(projectRoot)[keyOf(projectRoot, filePath)];
    return typeof version === 'string' ? version : null;
}

/** Record that `filePath` is for `version`. Written only when that is news. */
function setFrameVersion(projectRoot, filePath, version) {
    const key = keyOf(projectRoot, filePath);
    if (!key || !version) return;
    const all = readAll(projectRoot);
    if (all[key] === version) return;
    const sorted = Object.fromEntries(Object.entries({ ...all, [key]: version }).sort(([a], [b]) => (a < b ? -1 : 1)));
    fs.mkdirSync(path.dirname(fileOf(projectRoot)), { recursive: true });
    fs.writeFileSync(fileOf(projectRoot), `${JSON.stringify(sorted, null, 2)}\n`, 'utf8');
}

module.exports = { frameVersion, setFrameVersion };
