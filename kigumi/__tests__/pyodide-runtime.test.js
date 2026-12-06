const state = require('../hosts/pyodide/worker/shims/runtime');
const runtime = require('../hosts/pyodide/worker/python-runtime');

/** A pool that records what it is asked. */
function fakePool() {
  const pool = { runners: [], commands: [], sent: [], killed: [] };
  pool.runner = jest.fn((args, child) => { pool.runners.push({ args, child }); return pool.runners.length; });
  pool.command = jest.fn((args, cwd, child) => { pool.commands.push({ args, cwd, child }); return 100 + pool.commands.length; });
  pool.send = jest.fn((id, line) => pool.sent.push([id, line]));
  pool.kill = jest.fn((id) => pool.killed.push(id));
  return pool;
}

beforeEach(() => jest.useFakeTimers());
afterEach(() => { state.pool = null; jest.useRealTimers(); });

test('cancelling a queued command never reaches Python, and rejects execFile', () => {
  state.pool = fakePool();
  const callback = jest.fn();
  runtime.execFile('pyodide', ['-c', 'print(1)'], {}, callback).kill();
  jest.runAllTimers();
  expect(state.pool.command).not.toHaveBeenCalled();
  expect(callback).toHaveBeenCalledWith(expect.any(Error), '', '');
  expect(runtime.canInstallPackages).toBe(false);
});

test('a command\'s output and exit code come back from its worker', () => {
  state.pool = fakePool();
  const callback = jest.fn();
  runtime.execFile('pyodide', ['-c', 'print(1)'], { cwd: '/p' }, callback);
  jest.runAllTimers();
  const { args, cwd, child } = state.pool.commands[0];
  expect([args, cwd]).toEqual([['-c', 'print(1)'], '/p']);
  child.stdout.emit('data', '1\n');
  child.finish(0);
  expect(callback).toHaveBeenCalledWith(null, '1\n', '');
});

test('a runner\'s stdin goes to its worker a line at a time, lines written before it starts included', () => {
  state.pool = fakePool();
  const runner = runtime.spawnRunner('pyodide', ['renamed-runner.py', 'frame.py']);
  runner.stdin.write('{"id":1}\n{"id"');
  jest.runAllTimers();
  runner.stdin.write(':2}\n');
  expect(state.pool.runners[0].args).toEqual(['renamed-runner.py', 'frame.py']);
  expect(state.pool.sent).toEqual([[1, '{"id":1}'], [1, '{"id":2}']]);
});

test('killing a runner ends it in the pool and settles once', () => {
  state.pool = fakePool();
  const runner = runtime.spawnRunner('pyodide', ['runner.py']);
  jest.runAllTimers();
  const close = jest.fn();
  runner.on('close', close);
  expect(runner.kill()).toBe(true);
  expect(runner.kill()).toBe(false);
  expect(state.pool.killed).toEqual([1]);
  expect(close).toHaveBeenCalledTimes(1);
  expect(runner.stdin.write('ignored\n')).toBe(false);
});

test('native commands cannot silently execute as Python', () => {
  state.pool = fakePool();
  const callback = jest.fn();
  runtime.execFile('uv', ['pip', 'install', 'package'], {}, callback);
  jest.runAllTimers();
  expect(callback).toHaveBeenCalledWith(expect.objectContaining({ message: 'Unsupported interpreter: uv' }), '', '');
  expect(state.pool.command).not.toHaveBeenCalled();
});
