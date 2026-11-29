/**
 * Shared Python-environment helpers.
 *
 * Framework-neutral (no `vscode` import) utilities for locating a project's
 * virtual-environment interpreter, spawning subprocesses, and checking Kumiki
 * version/dependency state. Previously these were duplicated across
 * runner-session.js, project-initializer.js, discovery-adapter.js, and
 * frame-scanner.js.
 */

const { spawn, getVenvPythonCandidates } = require('./python-runtime');
const path = require('path');
const fs = require('fs');

// Viewer runtime dependencies probed via importlib.find_spec. Callers pass
// their own `required` list where it differs: the runner session includes
// "kumiki" (it verifies kumiki is importable), while the project initializer
// omits it (it installs kumiki separately and checks the rest).
const VIEWER_RUNTIME_DEPENDENCIES = ['kumiki', 'sympy', 'numpy', 'trimesh', 'manifold3d'];

function readKigumiPackage(extensionPath) {
    return JSON.parse(fs.readFileSync(path.join(extensionPath, 'package.json'), 'utf8'));
}

function getKigumiVersion(extensionPath = __dirname) {
    return readKigumiPackage(extensionPath).version;
}

// The oldest kumiki this kigumi runs with: package.json's `kumikiMinimum`, else its own major.minor.0.
// Raise it in a patch release when kigumi starts needing something a kumiki patch added.
function getKumikiMinimumVersion(extensionPath = __dirname) {
    const pkg = readKigumiPackage(extensionPath);
    if (pkg.kumikiMinimum) {
        return pkg.kumikiMinimum;
    }
    const [major, minor] = pkg.version.split('.').map(Number);
    return `${major}.${minor}.0`;
}

// Whether version a is older than b, comparing major.minor.patch numerically.
function isOlderVersion(a, b) {
    const pa = a.split('.').map((part) => parseInt(part, 10) || 0);
    const pb = b.split('.').map((part) => parseInt(part, 10) || 0);
    for (let i = 0; i < 3; i++) {
        if ((pa[i] || 0) !== (pb[i] || 0)) {
            return (pa[i] || 0) < (pb[i] || 0);
        }
    }
    return false;
}

/** How kumiki `version` compares with those `kigumiVersion` works with: 'older', 'newer' or 'fits'. A local dev build takes any. */
function kumikiFit(version, kigumiVersion = getKigumiVersion(), minimum = getKumikiMinimumVersion()) {
    if (isLocalDevKigumiVersion(kigumiVersion)) return 'fits';
    if (isOlderVersion(version, minimum)) return 'older';
    const [major, minor] = version.split('.').map(Number);
    const [ourMajor, ourMinor] = kigumiVersion.split('.').map(Number);
    return major > ourMajor || (major === ourMajor && minor > ourMinor) ? 'newer' : 'fits';
}

// A local dev build of kigumi, which install.sh stamps 999.0.0. It matches no released kumiki.
function isLocalDevKigumiVersion(kigumiVersion) {
    const [major, minor] = kigumiVersion.split('.').map(Number);
    return major >= 999 || minor >= 999;
}

// pip ~= spec for kumiki from the minimum up, within kigumi's major.minor.
// e.g. minimum 0.3.2 → "kumiki~=0.3.2" (pip ~= means >=0.3.2, <0.4.0)
// A local dev build takes the latest kumiki.
function kumikiCompatiblePipSpec(kigumiVersion = getKigumiVersion(), minimum = null) {
    if (isLocalDevKigumiVersion(kigumiVersion)) {
        return 'kumiki';
    }
    const [major, minor] = kigumiVersion.split('.').map(Number);
    return `kumiki~=${minimum || `${major}.${minor}.0`}`;
}

// Candidate paths to a project virtual-environment interpreter, most-preferred
// first. Callers that also accept a system interpreter append their own
// fallback command names (e.g. 'python3').
// The preferred (first) virtual-environment interpreter path for a project.
function getVenvPython(root) {
    return getVenvPythonCandidates(root)[0];
}

// Spawn a command, buffering stdout/stderr. Resolves { stdout, stderr } on
// exit code 0, rejects with an Error whose message contains "Command failed"
// otherwise.
function runCommand(command, args, options = {}) {
    return new Promise((resolve, reject) => {
        const child = spawn(command, args, {
            cwd: options.cwd,
            env: options.env || process.env,
            stdio: ['ignore', 'pipe', 'pipe'],
        });

        let stdout = '';
        let stderr = '';

        child.stdout.on('data', (chunk) => { stdout += chunk.toString(); });
        child.stderr.on('data', (chunk) => { stderr += chunk.toString(); });
        child.on('error', reject);
        child.on('close', (code) => {
            if (code === 0) {
                resolve({ stdout, stderr });
                return;
            }
            reject(new Error(`Command failed (${command} ${args.join(' ')}), exit=${code}, stderr=${stderr.trim()}`));
        });
    });
}

// Returns the subset of `required` packages that are not importable under
// `python`. Defaults to VIEWER_RUNTIME_DEPENDENCIES.
async function getMissingDependencies(python, options = {}) {
    const required = options.required || VIEWER_RUNTIME_DEPENDENCIES;
    const snippet = [
        'import importlib.util',
        `required = [${required.map((name) => JSON.stringify(name)).join(', ')}]`,
        'missing = [name for name in required if importlib.util.find_spec(name) is None]',
        'print("\\n".join(missing))',
    ].join('; ');
    const { stdout } = await runCommand(python, ['-c', snippet], { cwd: options.cwd });
    return stdout
        .split('\n')
        .map((line) => line.trim())
        .filter((line) => line.length > 0);
}

module.exports = {
    VIEWER_RUNTIME_DEPENDENCIES,
    getKigumiVersion,
    getKumikiMinimumVersion,
    isOlderVersion,
    kumikiFit,
    isLocalDevKigumiVersion,
    kumikiCompatiblePipSpec,
    getVenvPythonCandidates,
    getVenvPython,
    runCommand,
    getMissingDependencies,
};
