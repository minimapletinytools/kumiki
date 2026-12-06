// The core worker's Pyodide (its files), and the Python workers' pool (python-pool.js). Set at start-up.
const runtime = { py: null, pool: null };
module.exports = runtime;
