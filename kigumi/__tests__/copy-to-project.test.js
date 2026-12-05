const fs = require('fs');
const os = require('os');
const path = require('path');
const { copyFrameToProject } = require('../copy-to-project');

function project(files) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-copy-'));
  for (const [name, text] of Object.entries(files)) {
    fs.mkdirSync(path.dirname(path.join(root, name)), { recursive: true });
    fs.writeFileSync(path.join(root, name), text);
  }
  return root;
}

test('a frame is copied with its measurements and parameters, renamed on a clash, and what it uses is listed', async () => {
  const from = project({
    'frame.py': 'from kumiki import *\nfrom helpers import post\nleg = "assets/leg.stl"\n',
    'helpers.py': 'post = 1\n',
    'assets/leg.stl': 'solid\n',
    '.kigumi/drawings/frame.json': '{"m": 1}',
    'frame.parameters.json': '{"k": 2}',
  });
  const to = project({ 'frame.py': '# theirs\n' });

  const { copied, leftBehind } = await copyFrameToProject(path.join(from, 'frame.py'), from, to);

  expect(path.relative(to, copied)).toBe('frame_1.py');
  expect(fs.readFileSync(path.join(to, 'frame.py'), 'utf8')).toBe('# theirs\n');
  expect(fs.readFileSync(path.join(to, '.kigumi/drawings/frame_1.json'), 'utf8')).toBe('{"m": 1}');
  expect(fs.readFileSync(path.join(to, 'frame_1.parameters.json'), 'utf8')).toBe('{"k": 2}');
  expect(leftBehind.map((one) => one.name).sort()).toEqual(['assets/leg.stl', 'helpers']);
  expect(fs.existsSync(path.join(from, 'frame.py'))).toBe(true);
});

test('copying into something that is not a folder is refused', async () => {
  const from = project({ 'frame.py': 'from kumiki import *\n' });
  await expect(copyFrameToProject(path.join(from, 'frame.py'), from, path.join(from, 'nowhere'))).rejects.toThrow(/not a folder/);
});
