const fs = require('fs');
const os = require('os');
const path = require('path');
const { createLibrary } = require('../library');

test('the library has the designs once kumiki_designs is in its venv', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-library-'));
  try {
    const library = createLibrary({ root });
    expect(library.hasDesigns()).toBe(false);

    const sitePackages = path.join(root, '.venv', 'lib', 'python3.13', 'site-packages');
    fs.mkdirSync(path.join(sitePackages, 'kumiki'), { recursive: true });
    expect(library.hasDesigns()).toBe(false);

    fs.mkdirSync(path.join(sitePackages, 'kumiki_designs'));
    expect(library.hasDesigns()).toBe(true);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
