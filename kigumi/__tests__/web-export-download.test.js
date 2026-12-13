// Exported files as one browser download (hosts/pyodide/export-download.js).
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { exportDownload } = require('../hosts/pyodide/export-download');

const bytes = (text) => new Uint8Array(Buffer.from(text));

test('one file downloads as it is, under its own name', () => {
    const download = exportDownload([{ name: 'shed.stl', bytes: bytes('solid') }], 'shed', 1000);
    expect(download.name).toBe('shed.stl');
    expect(Buffer.from(download.bytes).toString()).toBe('solid');
});

test('several files download as one zip, with binary contents kept', () => {
    const binary = new Uint8Array([0, 255, 128, 10, 13]);
    const download = exportDownload([{ name: 'shed.stl', bytes: binary }, { name: 'shed-post.stl', bytes: bytes('solid post') }], 'shed', 1000);
    expect(download.name).toBe('shed.zip');
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-export-zip-'));
    fs.writeFileSync(path.join(dir, 'out.zip'), download.bytes);
    execFileSync('unzip', ['-q', 'out.zip'], { cwd: dir });
    expect(new Uint8Array(fs.readFileSync(path.join(dir, 'shed.stl')))).toEqual(binary);
    expect(fs.readFileSync(path.join(dir, 'shed-post.stl'), 'utf8')).toBe('solid post');
});

test('an export over the limit is refused', () => {
    expect(() => exportDownload([{ name: 'a.stl', bytes: new Uint8Array(600) }, { name: 'b.stl', bytes: new Uint8Array(600) }], 'shed', 1000))
        .toThrow(/too large to download/);
});
