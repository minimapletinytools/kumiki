const { createWebUpdateCheck } = require('../hosts/pyodide/worker/web-update');

function checker(currentVersion, deployed) {
  const changes = [];
  const check = createWebUpdateCheck({
    currentVersion,
    versionUrl: 'https://kumiki.build/try/version.json',
    fetchJson: jest.fn(async () => (deployed instanceof Error ? Promise.reject(deployed) : { version: deployed })),
    onChange: (version) => changes.push(version),
  });
  return { check, changes };
}

test('a newer deployed release is available, once', async () => {
  const { check, changes } = checker('0.9.15', '0.9.16');
  await check.check();
  await check.check();
  expect(check.available).toBe('0.9.16');
  expect(changes).toEqual(['0.9.16']);
});

test('the same or an older release is not offered', async () => {
  for (const deployed of ['0.9.15', '0.9.14']) {
    const { check, changes } = checker('0.9.15', deployed);
    await check.check();
    expect(check.available).toBeNull();
    expect(changes).toEqual([]);
  }
});

test('a local build never checks, and a failed check offers nothing', async () => {
  const dev = checker('999.0.0', '0.9.16');
  await dev.check.check();
  expect(dev.check.available).toBeNull();
  const offline = checker('0.9.15', new Error('offline'));
  await offline.check.check();
  expect(offline.check.available).toBeNull();
});

test('checkSoon checks again only after a minute', async () => {
  let time = 0;
  const fetchJson = jest.fn(async () => ({ version: '0.9.15' }));
  const check = createWebUpdateCheck({ currentVersion: '0.9.15', versionUrl: 'u', fetchJson, now: () => time });
  await check.checkSoon();
  time = 30 * 1000;
  await check.checkSoon();
  expect(fetchJson).toHaveBeenCalledTimes(1);
  time = 61 * 1000;
  await check.checkSoon();
  expect(fetchJson).toHaveBeenCalledTimes(2);
});
