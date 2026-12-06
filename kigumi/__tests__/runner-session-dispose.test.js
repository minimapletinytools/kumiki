const { PythonRunnerSession, SHUTDOWN_WAIT_MS } = require('../runner-session');

/** A session over a fake runner process that answers shutdown only if `answers`. */
function session(answers) {
  const one = Object.create(PythonRunnerSession.prototype);
  Object.assign(one, { requestId: 1, pending: new Map(), channel: { appendLine: jest.fn() }, failed: false });
  const process = {
    killed: false,
    exitCode: null,
    kill: jest.fn(() => { process.killed = true; }),
    stdin: { write: (line) => { if (answers) one.pending.get(JSON.parse(line).id).resolve({}); } },
  };
  one.process = process;
  one.startPromise = Promise.resolve();
  one.start = () => Promise.resolve();
  return { one, process };
}

test('dispose kills a runner that does not answer shutdown in time', async () => {
  jest.useFakeTimers();
  const { one, process } = session(false);
  const disposed = one.dispose();
  await Promise.resolve();
  jest.advanceTimersByTime(SHUTDOWN_WAIT_MS);
  await disposed;
  expect(process.kill).toHaveBeenCalledTimes(1);
  expect(one.process).toBeNull();
  jest.useRealTimers();
});

test('dispose does not wait once the runner answers shutdown', async () => {
  const { one, process } = session(true);
  await one.dispose();
  expect(one.process).toBeNull();
  expect(process.kill).toHaveBeenCalledTimes(1);
});
