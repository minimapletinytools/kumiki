/**
 * Exported files as one browser download: a single file as it is, several as a .zip.
 */

const { makeZip } = require('./page/zip');

/**
 * Return the download for `files` ([{ name, bytes }]): { name, bytes }. Several files are zipped as
 * `<archive>.zip`. Throws when it would be over `maxBytes`.
 */
function exportDownload(files, archive, maxBytes) {
    const size = files.reduce((sum, file) => sum + file.bytes.length, 0);
    if (size > maxBytes) {
        throw new Error(`The export is too large to download (${Math.round(size / 1048576)} MB).`);
    }
    if (files.length === 1) {
        return { name: files[0].name, bytes: files[0].bytes };
    }
    return { name: `${archive}.zip`, bytes: makeZip(Object.fromEntries(files.map((file) => [file.name, file.bytes]))) };
}

module.exports = { exportDownload };
