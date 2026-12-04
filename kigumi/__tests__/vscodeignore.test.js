// The extension must not require a file .vscodeignore leaves out of the package: it fails to
// activate, and the sidebar spins forever.
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');

function ignoredFiles() {
    return new Set(fs.readFileSync(path.join(ROOT, '.vscodeignore'), 'utf8')
        .split('\n')
        .map((line) => line.trim())
        .filter((line) => line && !line.startsWith('#') && !line.includes('*'))
        .map((line) => path.join(ROOT, line)));
}

/** Every file extension.js reaches through relative requires, eager or not. */
function reachable(entry) {
    const seen = new Set();
    const visit = (file) => {
        if (seen.has(file)) return;
        seen.add(file);
        const source = fs.readFileSync(file, 'utf8');
        for (const match of source.matchAll(/require\('(\.[^']+)'\)/g)) {
            let resolved;
            try {
                resolved = require.resolve(path.resolve(path.dirname(file), match[1]));
            } catch (_error) {
                continue;
            }
            if (resolved.endsWith('.js')) visit(resolved);
        }
    };
    visit(entry);
    return seen;
}

test('nothing the extension requires is left out of its package', () => {
    const ignored = ignoredFiles();
    const left = [...reachable(path.join(ROOT, 'extension.js'))]
        .filter((file) => ignored.has(file))
        .map((file) => path.relative(ROOT, file));
    expect(left).toEqual([]);
});
