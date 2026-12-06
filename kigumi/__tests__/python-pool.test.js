const { PythonPool, IDLE_MS } = require('../hosts/pyodide/worker/python-pool');

/** A worker that records its messages; `reply` plays what it sends back. */
function fakeWorker() {
  const worker = { messages: [], terminated: false };
  worker.postMessage = (message) => worker.messages.push(message);
  worker.terminate = () => { worker.terminated = true; };
  worker.reply = (message) => worker.onmessage({ data: message });
  worker.work = () => worker.messages.filter((one) => one.type !== 'files');
  return worker;
}

/** Files in memory, as the fs shim's calls the pool uses. */
function memoryFs(files = {}) {
  const fs = {
    files,
    statSync: (target) => {
      if (target in files) return { isDirectory: () => false };
      return Object.keys(files).some((one) => one.startsWith(`${target}/`)) ? { isDirectory: () => true } : undefined;
    },
    readdirSync: (target) => [...new Set(Object.keys(files).filter((one) => one.startsWith(`${target}/`))
      .map((one) => one.slice(target.length + 1).split('/')[0]))],
    readFileSync: (target) => Buffer.from(files[target]),
    writeFileSync: (target, data) => { files[target] = Buffer.from(data).toString(); pool.noteChange(target); },
    mkdirSync: () => {},
    rmSync: (target) => { delete files[target]; pool.noteChange(target); },
  };
  let pool;
  fs.attach = (one) => { pool = one; };
  return fs;
}

function makePool(options = {}) {
  const workers = [];
  const fs = memoryFs(options.files);
  const pool = new PythonPool({ createWorker: () => { const one = fakeWorker(); workers.push(one); return one; }, fs, max: 2, ...options });
  fs.attach(pool);
  return { pool, workers, fs };
}

const child = () => ({ stdout: { emit: jest.fn() }, stderr: { emit: jest.fn() }, finish: jest.fn(), fail: jest.fn() });

afterEach(() => jest.useRealTimers());

test('a runner goes to the first worker while it is free, and to a spare while it is busy', () => {
  const { pool, workers } = makePool();
  pool.runner(['runner.py', 'a.py'], child());
  expect(workers).toHaveLength(1);
  expect(workers[0].work()).toEqual([{ type: 'runner', id: 1, args: ['runner.py', 'a.py'] }]);
  // The first is still busy with it: the next one starts a spare.
  pool.runner(['runner.py', 'b.py'], child());
  expect(workers).toHaveLength(2);
  expect(workers[1].work()[0]).toMatchObject({ type: 'runner', id: 2 });
  // Both done: the first is picked again.
  workers[0].reply({ type: 'done', id: 1 });
  workers[1].reply({ type: 'done', id: 2 });
  pool.runner(['runner.py', 'c.py'], child());
  expect(workers[0].work()).toHaveLength(2);
});

test('work waits behind a command in a started worker, rather than start a spare; not behind a runner', () => {
  const { pool, workers } = makePool();
  workers[0].reply({ type: 'ready' });
  pool.command(['librarian_cli.py'], '/p', child());
  pool.command(['discover.py'], '/p', child());
  expect(workers).toHaveLength(1);
  pool.runner(['runner.py', 'a.py'], child());
  expect(workers[0].work().map((one) => one.type)).toEqual(['command', 'command', 'runner']);
  workers[0].reply({ type: 'done', id: 1 });
  workers[0].reply({ type: 'done', id: 2 });
  pool.command(['librarian_cli.py'], '/p', child());
  expect(workers).toHaveLength(2);
  expect(workers[1].work()[0]).toMatchObject({ type: 'command' });
});

test('a runner\'s requests stay in its worker', () => {
  const { pool, workers } = makePool();
  const id = pool.runner(['runner.py', 'a.py'], child());
  pool.runner(['runner.py', 'b.py'], child());
  pool.send(id, '{"id":1}');
  expect(workers[0].work()[1]).toEqual({ type: 'line', id, line: '{"id":1}' });
  expect(workers[1].work()).toHaveLength(1);
});

test('at most `max` workers: past that, the least busy takes it', () => {
  const { pool, workers } = makePool();
  pool.runner(['runner.py', 'a.py'], child());
  pool.send(1, 'x');
  pool.runner(['runner.py', 'b.py'], child());
  pool.runner(['runner.py', 'c.py'], child());
  expect(workers).toHaveLength(2);
  expect(workers[1].work().map((one) => one.id)).toEqual([2, 3]);
});

test('ending the last runner of a busy worker ends the worker; one left keeps a worker ready', () => {
  const { pool, workers } = makePool();
  const busy = child();
  const id = pool.runner(['runner.py', 'slow.py'], busy);
  pool.kill(id);
  expect(workers[0].terminated).toBe(true);
  expect(workers).toHaveLength(2);
  expect(pool.workers).toEqual([expect.objectContaining({ name: 2 })]);
});

test('a busy worker with another runner alive in it is kept, and told to end the one', () => {
  const { pool, workers } = makePool();
  const first = pool.runner(['runner.py', 'a.py'], child());
  workers[0].reply({ type: 'done', id: first });
  const second = pool.runner(['runner.py', 'b.py'], child());
  pool.kill(second);
  expect(workers[0].terminated).toBe(false);
  expect(workers[0].messages.at(-1)).toEqual({ type: 'kill', id: second });
});

test('an idle spare is ended after a while; the first worker is kept', () => {
  jest.useFakeTimers();
  const { pool, workers } = makePool();
  const a = pool.runner(['runner.py', 'a.py'], child());
  const b = pool.runner(['runner.py', 'b.py'], child());
  workers[0].reply({ type: 'done', id: a });
  workers[1].reply({ type: 'done', id: b });
  pool.kill(a);
  pool.kill(b);
  jest.advanceTimersByTime(IDLE_MS);
  expect(workers[0].terminated).toBe(false);
  expect(workers[1].terminated).toBe(true);
});

test('the core\'s file changes go to a worker before its next request, once', () => {
  const { pool, workers, fs } = makePool({ files: { '/home/pyodide/projects/p/a.py': 'one' } });
  pool.noteChange('/home/pyodide/projects/p/a.py');
  const id = pool.runner(['runner.py', 'a.py'], child());
  const [files] = workers[0].messages;
  expect(files.type).toBe('files');
  expect(files.changes.map((one) => [one.path, Buffer.from(one.data).toString()])).toEqual([['/home/pyodide/projects/p/a.py', 'one']]);
  pool.send(id, 'x');
  expect(workers[0].messages.filter((one) => one.type === 'files')).toHaveLength(1);
  delete fs.files['/home/pyodide/projects/p/a.py'];
  pool.noteChange('/home/pyodide/projects/p/a.py');
  pool.send(id, 'y');
  expect(workers[0].messages.at(-2)).toEqual({ type: 'files', changes: [{ path: '/home/pyodide/projects/p/a.py', data: null }] });
});

test('what a worker\'s Python writes reaches the core and the other workers, not back to it', () => {
  const { pool, workers, fs } = makePool();
  const a = pool.runner(['runner.py', 'a.py'], child());
  pool.runner(['runner.py', 'b.py'], child());
  workers[0].reply({ type: 'files', changes: [{ path: '/home/pyodide/projects/p/out.json', data: Buffer.from('{}') }] });
  expect(fs.files['/home/pyodide/projects/p/out.json']).toBe('{}');
  workers[0].reply({ type: 'done', id: a });
  pool.send(a, 'x');
  expect(workers[0].messages.filter((one) => one.type === 'files')).toHaveLength(0);
  pool.send(2, 'y');
  expect(workers[1].messages.filter((one) => one.type === 'files').map((one) => one.changes[0].path))
    .toEqual(['/home/pyodide/projects/p/out.json']);
});

test('output goes to the runner it is for, and an exit ends it', () => {
  const { pool, workers } = makePool();
  const one = child();
  const id = pool.runner(['runner.py', 'a.py'], one);
  workers[0].reply({ type: 'out', id, stream: 'stdout', text: '{"type":"ready"}\n' });
  workers[0].reply({ type: 'exit', id, code: 1 });
  expect(one.stdout.emit).toHaveBeenCalledWith('data', '{"type":"ready"}\n');
  expect(one.finish).toHaveBeenCalledWith(1);
});

test('the first worker\'s start-up is reported, and its failure fails what waits on it', async () => {
  const onStatus = jest.fn();
  const { pool, workers } = makePool({ onStatus });
  const one = child();
  pool.runner(['runner.py', 'a.py'], one);
  workers[0].reply({ type: 'status', text: 'Loading Python…', step: 0 });
  expect(onStatus).toHaveBeenCalledWith('Loading Python…', 0, undefined);
  workers[0].reply({ type: 'failed', message: 'no network' });
  expect(one.fail).toHaveBeenCalledWith(expect.objectContaining({ message: 'Python failed to start: no network' }));
  await expect(pool.ready()).rejects.toThrow('no network');
});
