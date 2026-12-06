/**
 * PythonRunnerSession — Manages a long-lived Python runner process via stdio.
 * The runner handles loading examples, reloading on edits, and returning frame data.
 */

const pythonRuntime = require('./python-runtime');
const { spawnRunner } = pythonRuntime;
const path = require('path');
const fs = require('fs');
const { resolveProjectEnvironment } = require('./project-root');
const { getHost } = require('./host');
const {
    runCommand: spawnProcess,
    getVenvPythonCandidates,
    getKigumiVersion,
    getKumikiMinimumVersion,
    isOlderVersion,
    isLocalDevKigumiVersion,
    kumikiCompatiblePipSpec,
    getMissingDependencies,
} = require('./python-env');
const { ensureProjectVenv, pipInstall } = require('./python-toolchain');
const { PROJECT_DOCS_DIR, syncProjectDocsIfStale } = require('./project-docs');

const ENV_SETUP_CACHE = new Map();
// How long dispose waits for the runner to answer shutdown before killing it: one busy in a long
// job (a browser runner can't answer until the job ends) is killed rather than waited on.
const SHUTDOWN_WAIT_MS = 2000;

class PythonRunnerSession {
    constructor(filePath, context, channel) {
        this.filePath = filePath;
        this.context = context;
        this.channel = channel;
        this.process = null;
        this.stdoutBuffer = '';
        this.requestId = 1;
        this.pending = new Map();
        this.startPromise = null;
        this.ready = false;
        this.onMilestone = null;
        // What the runner and the frame print (stderr; stdout is the protocol), else to the channel.
        this.onOutput = null;
        const env = this.resolveEnvironment(filePath);
        this.projectRoot = env.projectRoot;
        this.isLocalDev = env.isLocalDev;
        this.runnerScriptPath = path.join(context.extensionPath, 'runner.py');
    }


    resolveEnvironment(filePath) {
        const workspaceRoot = getHost().workspaceRoots().find((root) => fs.existsSync(root)) || null;

        const resolved = resolveProjectEnvironment({
            filePath,
            workspaceRoot,
            createMarkerIfMissing: true,
        });

        return {
            projectRoot: resolved.projectRoot,
            isLocalDev: resolved.isLocalDev,
        };
    }


    isAlive() {
        // One that could not load its file is on its way out, though its process has yet to exit.
        return this.process && !this.failed && !this.process.killed && this.process.exitCode === null;
    }

    getConfiguredPythonFromProjectYaml() {
        if (!this.projectRoot) {
            return null;
        }
        const yamlPath = path.join(this.projectRoot, '.kigumi', 'kigumi.yaml');
        if (!fs.existsSync(yamlPath)) {
            return null;
        }
        try {
            const text = fs.readFileSync(yamlPath, 'utf8');
            const match = text.match(/^python_path:\s*['\"]?(.+?)['\"]?\s*$/m);
            if (!match || !match[1]) {
                return null;
            }
            const pythonPath = match[1].trim();
            if (pythonPath && pythonRuntime.isPythonAvailable(pythonPath)) {
                return pythonPath;
            }
        } catch (error) {
            this.channel.appendLine(`[env] Failed reading .kigumi/kigumi.yaml: ${error.message}`, 'warn');
        }
        return null;
    }

    getPythonCommand() {
        const configuredPython = this.getConfiguredPythonFromProjectYaml();
        if (configuredPython) {
            return configuredPython;
        }

        // Workspace folders first, then the project root derived from the file.
        const searchRoots = [...getHost().workspaceRoots()];
        if (this.projectRoot) {
            searchRoots.push(this.projectRoot);
        }

        for (const root of searchRoots) {
            for (const candidate of getVenvPythonCandidates(root)) {
                if (pythonRuntime.isPythonAvailable(candidate)) {
                    return candidate;
                }
            }
        }

        return 'python3';
    }

    runCommand(command, args, options = {}) {
        return spawnProcess(command, args, {
            cwd: options.cwd || this.projectRoot,
            env: options.env,
        });
    }

    async getMissingViewerDependencies(pythonCmd) {
        // Default required list includes "kumiki" (see python-env.js).
        return getMissingDependencies(pythonCmd, { cwd: this.projectRoot });
    }

    async isCadqueryOcpInstalled() {
        await this.ensurePythonEnvironment();
        const pythonCmd = this.getPythonCommand();
        const snippet = [
            'import importlib.util',
            'has_ocp = importlib.util.find_spec("OCP") is not None',
            'print("1" if has_ocp else "0")',
        ].join('; ');
        const { stdout } = await this.runCommand(pythonCmd, ['-c', snippet]);
        return stdout.trim() === '1';
    }

    async installCadqueryOcp() {
        await this.ensurePythonEnvironment();
        const pythonCmd = this.getPythonCommand();
        this.channel.appendLine('[env] Installing cadquery-ocp for STEP export...');
        await pipInstall(this.projectRoot, pythonCmd, ['cadquery-ocp']);
        this.channel.appendLine('[env] cadquery-ocp installation finished.');
    }

    yamlQuote(value) {
        return `'${String(value).replace(/'/g, "''")}'`;
    }

    writeProjectYaml(pythonCmd, metadata) {
        if (!this.projectRoot) {
            return;
        }
        const kumikiDir = path.join(this.projectRoot, '.kigumi');
        fs.mkdirSync(kumikiDir, { recursive: true });

        const lines = [
            'schema_version: 1',
            `project_root: ${this.yamlQuote(this.projectRoot)}`,
            `python_path: ${this.yamlQuote(pythonCmd)}`,
            `venv_path: ${this.yamlQuote(path.join(this.projectRoot, '.venv'))}`,
            `local_dev: ${this.isLocalDev ? 'true' : 'false'}`,
            `last_setup_at: ${this.yamlQuote(new Date().toISOString())}`,
            `created_venv: ${metadata.createdVenv ? 'true' : 'false'}`,
            `installed_viewer_deps: ${metadata.installedViewerDeps ? 'true' : 'false'}`,
        ];
        if (metadata.missingBefore.length > 0) {
            lines.push('missing_before_setup:');
            for (const pkg of metadata.missingBefore) {
                lines.push(`  - ${pkg}`);
            }
        }

        fs.writeFileSync(path.join(kumikiDir, 'kigumi.yaml'), `${lines.join('\n')}\n`, 'utf8');
    }

    async ensurePythonEnvironment() {
        if (!this.projectRoot) {
            return;
        }

        const cacheKey = this.projectRoot;
        if (ENV_SETUP_CACHE.has(cacheKey)) {
            return ENV_SETUP_CACHE.get(cacheKey);
        }

        const setupPromise = this.ensurePythonEnvironmentInternal()
            .catch((error) => {
                ENV_SETUP_CACHE.delete(cacheKey);
                throw error;
            });
        ENV_SETUP_CACHE.set(cacheKey, setupPromise);
        return setupPromise;
    }

    async ensurePythonEnvironmentInternal() {
        fs.mkdirSync(path.join(this.projectRoot, '.kigumi'), { recursive: true });
        if (pythonRuntime.managedEnvironment) {
            await this.checkKumikiVersionCompatibility(this.getPythonCommand());
            return;
        }
        const { createdVenv } = await ensureProjectVenv(this.projectRoot);

        const pythonCmd = this.getPythonCommand();
        const missingBefore = await this.getMissingViewerDependencies(pythonCmd);

        let installedViewerDeps = false;
        if (missingBefore.length > 0) {
            this.channel.appendLine(`[env] Missing viewer deps: ${missingBefore.join(', ')}; installing...`);
            if (this.isLocalDev && fs.existsSync(path.join(this.projectRoot, 'pyproject.toml'))) {
                await pipInstall(this.projectRoot, pythonCmd, ['-e', this.projectRoot]);
            } else {
                const extensionPath = this.context.extensionPath;
                const spec = kumikiCompatiblePipSpec(getKigumiVersion(extensionPath), getKumikiMinimumVersion(extensionPath));
                this.channel.appendLine(`[env] Installing ${spec}`);
                await pipInstall(this.projectRoot, pythonCmd, [spec]);
            }
            installedViewerDeps = true;
        }

        await this.checkKumikiVersionCompatibility(pythonCmd);
        await this.syncProjectDocsIfManaged(pythonCmd);

        this.writeProjectYaml(pythonCmd, {
            createdVenv,
            installedViewerDeps,
            missingBefore,
        });
    }

    /** Re-copy .kigumi/docs/ if Kigumi manages docs here and they came from another kumiki version. */
    async syncProjectDocsIfManaged(pythonCmd) {
        if (this.isLocalDev || !fs.existsSync(path.join(this.projectRoot, PROJECT_DOCS_DIR))) {
            return;
        }
        try {
            const { stdout } = await this.runCommand(pythonCmd, [
                '-c', 'import importlib.metadata as m; print(m.version("kumiki"))',
            ]);
            const kumikiVersion = stdout.trim();
            const synced = await syncProjectDocsIfStale(this.projectRoot, pythonCmd, kumikiVersion);
            if (synced) {
                this.channel.appendLine(`[env] Updated ${PROJECT_DOCS_DIR} for kumiki ${kumikiVersion} from ${synced.source}`);
            }
        } catch (error) {
            this.channel.appendLine(`[env] Could not update ${PROJECT_DOCS_DIR}: ${error.message}`, 'warn');
        }
    }

    async checkKumikiVersionCompatibility(pythonCmd) {
        const kigummiVersion = getKigumiVersion(this.context.extensionPath);
        const [kigummiMajor, kigummiMinor] = kigummiVersion.split('.').map(Number);
        if (isLocalDevKigumiVersion(kigummiVersion)) {
            this.channel.appendLine(`[env] Local dev kigumi build (${kigummiVersion}), skipping kumiki version check`);
            return;
        }

        let kumikiVersion;
        try {
            const { stdout } = await this.runCommand(pythonCmd, [
                '-c', 'import kumiki; print(kumiki.__version__)',
            ]);
            kumikiVersion = stdout.trim();
            this.kumikiVersion = kumikiVersion;
        } catch (error) {
            this.channel.appendLine(`[env] Could not read kumiki version: ${error.message}`, 'warn');
            return;
        }

        const [kumikiMajor, kumikiMinor] = kumikiVersion.split('.').map(Number);
        if (kumikiMajor === kigummiMajor && kumikiMinor === kigummiMinor) {
            const minimum = getKumikiMinimumVersion(this.context.extensionPath);
            if (isOlderVersion(kumikiVersion, minimum)) {
                await this.upgradeKumikiTo(pythonCmd, kigummiVersion, minimum, kumikiVersion);
                return;
            }
            this.channel.appendLine(`[env] kumiki ${kumikiVersion} is compatible with kigumi ${kigummiVersion}`, 'debug');
            return;
        }

        const kumikiNewer = kumikiMajor > kigummiMajor || (kumikiMajor === kigummiMajor && kumikiMinor > kigummiMinor);
        const advice = kumikiNewer
            ? `Please upgrade the Kigumi extension to a version compatible with kumiki ${kumikiVersion}.`
            : `Please upgrade kumiki: run \`pip install -U kumiki\` in your project's virtual environment.`;
        throw Object.assign(new Error(
            `kumiki version mismatch: kigumi ${kigummiVersion} requires kumiki ${kigummiMajor}.${kigummiMinor}.x, ` +
            `but found kumiki ${kumikiVersion}. ${advice}`
        ), { kumikiMismatch: { installed: kumikiVersion, newer: kumikiNewer } });
    }

    /** Upgrade kumiki within kigumi's major.minor when it is older than this kigumi needs. */
    async upgradeKumikiTo(pythonCmd, kigumiVersion, minimum, installed) {
        const spec = kumikiCompatiblePipSpec(kigumiVersion, minimum);
        this.channel.appendLine(`[env] kumiki ${installed} is older than kigumi ${kigumiVersion} needs (${minimum}); installing ${spec}`);
        try {
            await pipInstall(this.projectRoot, pythonCmd, ['--upgrade', spec]);
        } catch (error) {
            throw Object.assign(new Error(
                `kigumi ${kigumiVersion} needs kumiki ${minimum} or newer, but found ${installed} and could not upgrade it: ${error.message}. ` +
                `Run \`pip install -U "${spec}"\` in your project's virtual environment.`
            ), { kumikiMismatch: { installed, newer: false } });
        }
        this.kumikiVersion = null;
    }

    start() {
        if (this.startPromise) {
            return this.startPromise;
        }

        this.startResolved = false;
        this.failed = false;
        this.startPromise = (async () => {
            await this.ensurePythonEnvironment();

            return new Promise((resolve, reject) => {
                const pythonCmd = this.getPythonCommand();
                this.channel.appendLine(`Starting runner: ${pythonCmd} ${this.runnerScriptPath} ${this.filePath}`);

                const runnerArgs = [this.runnerScriptPath, this.filePath, this.projectRoot || ''];
                this.process = spawnRunner(pythonCmd, runnerArgs, {
                    cwd: this.projectRoot,
                    stdio: ['pipe', 'pipe', 'pipe'],
                    env: { ...process.env, KIGUMI_VERSION: getKigumiVersion() },
                });

                this.process.stdout.on('data', (chunk) => {
                    this.handleStdout(chunk, resolve, reject);
                });

                this.process.stderr.on('data', (chunk) => {
                    if (typeof this.onOutput === 'function') this.onOutput(chunk.toString());
                    else this.channel.append(chunk.toString());
                });

                this.process.on('error', (error) => {
                    this.rejectAllPending(error);
                    reject(error);
                });

                // 'close', not 'exit': it comes after the last of stdout, such as the answer to shutdown.
                this.process.on('close', (code, signal) => {
                    this.ready = false;
                    const error = new Error(`Runner exited (code=${code}, signal=${signal})`);
                    this.rejectAllPending(error);
                    if (!this.startResolved) {
                        reject(error);
                    }
                    this.startPromise = null;
                    this.process = null;
                });
            });
        })().catch((error) => {
            this.startPromise = null;
            throw error;
        });

        return this.startPromise;
    }

    handleStdout(chunk, resolveStart, rejectStart) {
        this.stdoutBuffer += chunk.toString();

        let newlineIndex = this.stdoutBuffer.indexOf('\n');
        while (newlineIndex >= 0) {
            const line = this.stdoutBuffer.slice(0, newlineIndex).trim();
            this.stdoutBuffer = this.stdoutBuffer.slice(newlineIndex + 1);

            if (line) {
                this.handleProtocolLine(line, resolveStart, rejectStart);
            }

            newlineIndex = this.stdoutBuffer.indexOf('\n');
        }
    }

    handleProtocolLine(line, resolveStart, rejectStart) {
        let message;
        try {
            message = JSON.parse(line);
        } catch (error) {
            this.channel.appendLine(`Protocol parse error: ${error.message}`, 'error');
            this.channel.appendLine(`Raw stdout: ${line}`, 'error');
            return;
        }

        if (message.type === 'ready') {
            this.ready = true;
            this.startResolved = true;
            resolveStart(message);
            return;
        }

        if (message.type === 'fatal_error') {
            const error = this.createRunnerError(message.error, 'Runner fatal error');
            this.channel.appendLine(`Runner fatal error: ${this.extractErrorMessage(message.error)}`, 'error');
            this.startResolved = true;
            this.failed = true;
            rejectStart(error);
            return;
        }

        if (message.type === 'milestone') {
            if (typeof this.onMilestone === 'function') {
                this.onMilestone(message);
            }
            return;
        }

        if (typeof message.type === 'string' && message.type.startsWith('job_')) {
            if (typeof this.onJobEvent === 'function') {
                this.onJobEvent(message);
            }
            return;
        }

        if (Object.prototype.hasOwnProperty.call(message, 'id')) {
            const pending = this.pending.get(message.id);
            if (!pending) {
                this.channel.appendLine(`No pending request for response id ${message.id}`, 'warn');
                return;
            }

            this.pending.delete(message.id);
            if (message.ok) {
                pending.resolve(message.result);
            } else {
                pending.reject(this.createRunnerError(message.error, `Runner command '${message.command || 'unknown'}' failed`));
            }
            return;
        }

        this.channel.appendLine(`Unhandled protocol message: ${line}`, 'warn');
    }

    extractErrorMessage(errorPayload) {
        if (!errorPayload) {
            return 'Unknown runner error';
        }
        if (typeof errorPayload === 'string') {
            return errorPayload;
        }
        if (typeof errorPayload.message === 'string') {
            return errorPayload.message;
        }
        return JSON.stringify(errorPayload);
    }

    createRunnerError(errorPayload, prefix = 'Runner error') {
        const message = this.extractErrorMessage(errorPayload);
        const error = new Error(`${prefix}: ${message}`);
        error.runnerError = errorPayload || null;
        error.runnerTraceback = errorPayload && typeof errorPayload.traceback === 'string'
            ? errorPayload.traceback
            : null;
        error.runnerErrorType = errorPayload && typeof errorPayload.type === 'string'
            ? errorPayload.type
            : null;
        return error;
    }

    async request(command, payload = {}) {
        await this.start();

        const id = this.requestId;
        this.requestId += 1;

        const request = { id, command, payload };
        const serialized = JSON.stringify(request) + '\n';

        return new Promise((resolve, reject) => {
            this.pending.set(id, { resolve, reject });
            this.process.stdin.write(serialized, (error) => {
                if (!error) {
                    return;
                }
                this.pending.delete(id);
                reject(error);
            });
        });
    }

    /**
     * Send a slot-scoped request.  Merges {slot} into the payload automatically.
     */
    async slotRequest(command, slot, payload = {}) {
        return this.request(command, { ...payload, slot });
    }

    async dispose() {
        if (!this.process) {
            return;
        }

        try {
            if (this.isAlive()) {
                let timer;
                const late = new Promise((resolve) => { timer = setTimeout(resolve, SHUTDOWN_WAIT_MS); });
                await Promise.race([this.request('shutdown'), late]).finally(() => clearTimeout(timer));
            }
        } catch (error) {
            this.channel.appendLine(`Runner shutdown request failed: ${error.message}`, 'warn');
        }

        if (this.process && !this.process.killed && this.process.exitCode === null) {
            this.process.kill();
        }

        this.rejectAllPending(new Error('Runner session disposed'));
        this.process = null;
        this.startPromise = null;
        this.ready = false;
    }

    rejectAllPending(error) {
        for (const pending of this.pending.values()) {
            pending.reject(error);
        }
        this.pending.clear();
    }
}

module.exports = { PythonRunnerSession, SHUTDOWN_WAIT_MS };
