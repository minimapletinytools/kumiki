/**
 * A view's exports (frame or member, as STL, 3MF, OBJ or STEP) and the cadquery-ocp install STEP
 * needs, run for the view's session (frame-view-session.js): its runner, page, log and output.
 */

const path = require('path');
const fs = require('fs');
const { getHost } = require('./host');
const { createTranslator } = require('./i18n');
const { extractRunnerErrorDetails } = require('./runner-errors');

const t = (key, params) => createTranslator(getHost().locale)(key, params);

const FORMATS = ['stl', '3mf', 'obj', 'step'];

/** Returns the name a session's exports carry: its file's name, made safe for a file name. */
function exportName(session) {
    const baseName = path.basename(session.filePath, path.extname(session.filePath));
    return (baseName || 'frame')
        .replace(/[^a-zA-Z0-9._-]+/g, '_')
        .replace(/^_+|_+$/g, '') || 'frame';
}

/** Returns where a session's exports go: kigumi_exports/<file name> in the project. */
function exportDirectory(session) {
    return path.join(session.projectRoot, 'kigumi_exports', exportName(session));
}

/** A request's print clearance, in metres: a positive number, else 0. */
function clearanceOf(message) {
    const clearance = Number(message && message.clearance);
    return Number.isFinite(clearance) && clearance > 0 ? clearance : 0;
}

/** A request's export scale: a positive ratio, else 1. */
function scaleOf(message) {
    const scale = Number(message && message.scale);
    return Number.isFinite(scale) && scale > 0 ? scale : 1;
}

/** Whether the host's Python can export STEP at all (see host.js `stepExport`). */
function stepExportOffered() {
    return getHost().stepExport !== false;
}

/**
 * Returns what exported `files` are called outside their folder, as [{ path, name }]: the whole
 * frame's file (_combined.<format>) is `<frame>.<format>`, a member's is `<frame>-<its file name>`.
 */
function deliveryNames(frameName, files) {
    return files.map((file) => {
        const base = path.basename(file);
        return { path: file, name: base.startsWith('_combined.') ? `${frameName}${path.extname(base)}` : `${frameName}-${base}` };
    });
}

/**
 * Hands exported `files` to the user where the host does that itself (the browser downloads them).
 * Resolves to the download's file name, or null where the files stay in the project.
 */
async function deliver(session, files) {
    const delivery = getHost().deliverExport;
    if (!delivery || files.length === 0) {
        return null;
    }
    return delivery(deliveryNames(exportName(session), files), exportName(session));
}

/** Runs one runner export command; resolves to the files it wrote, and throws the runner's error. */
async function runExport(session, command, payload) {
    await session.ensureRunnerSession();
    const outputDir = exportDirectory(session);
    fs.mkdirSync(outputDir, { recursive: true });
    const result = await session.runnerSession.slotRequest(command, session.slotName, { ...payload, outputDir });
    return Array.isArray(result && result.files) ? result.files : [];
}

/** What to add to a failed export's message: how to install what the format needs. */
function installHint(format, message) {
    if (format === 'step' && message.includes('cadquery-ocp')) return ' Install STEP support with: pip install cadquery-ocp';
    if (format === '3mf' && message.includes('3MF export requires')) return ' Install 3MF support with: pip install lxml networkx';
    return '';
}

/**
 * Exports a view's frame, or one `member` of it (a member key), in `formats`, without telling the
 * user: for a caller that reports the result itself (the agent's export tool).
 *
 * Resolves to { files, outputDir, downloaded }: `downloaded` is the download's name where the host
 * hands exports over itself, else null and `files` are where they were written. Throws when a
 * format fails, or isn't one the host or a member export has.
 */
async function exportView(session, { formats = ['stl'], member = null, includeCombined = true, includeIndividuals = false,
    includeAccessories = true, clearance = 0, scale = 1 } = {}) {
    const wanted = [...new Set(formats.map((format) => String(format).toLowerCase()))];
    const unknown = wanted.find((format) => !FORMATS.includes(format));
    if (unknown || wanted.length === 0) {
        throw new Error(`Unknown export format: ${unknown || '(none)'}. Use ${FORMATS.join(', ')}.`);
    }
    if (wanted.includes('step') && !stepExportOffered()) {
        throw new Error('STEP export is not available here. Export STL, 3MF or OBJ, or use the desktop app for STEP.');
    }
    if (member && wanted.some((format) => format !== 'stl' && format !== 'step')) {
        throw new Error('One timber exports as STL or STEP only.');
    }
    if (!session.runnerSession) {
        throw new Error('The view has no runner.');
    }
    const files = [];
    for (const format of wanted) {
        try {
            files.push(...await runExport(session, member ? 'export_member' : 'export_frame', member
                ? { memberKey: member, format, clearance, scale }
                : { format, includeCombined: Boolean(includeCombined), includeIndividuals: Boolean(includeIndividuals),
                    includeAccessories: Boolean(includeAccessories), clearance, scale }));
        } catch (error) {
            const details = extractRunnerErrorDetails(error);
            throw new Error(`${format.toUpperCase()} export failed: ${details.message}${installHint(format, details.message)}`);
        }
    }
    session.log(`[export] Wrote ${files.length} file(s) to ${exportDirectory(session)}`);
    return { files, outputDir: exportDirectory(session), downloaded: await deliver(session, files) };
}

/** Says an export failed, offering the log. */
async function reportFailure(session, text) {
    session.log(`[export] ${text}`, 'error');
    const openOutputAction = t('message.action.openKigumiOutput');
    const choice = await getHost().showMessage('error', `Kigumi ${text}`, openOutputAction);
    if (choice === openOutputAction) {
        session.channel.show(true);
    }
}

/** Exports the frame in every format a view's export request asks for, and says how it went. */
async function exportFormats(session, message) {
    const formatsRaw = Array.isArray(message && message.formats) ? message.formats : [];
    const formats = [...new Set(formatsRaw
        .map((entry) => (typeof entry === 'string' ? entry.toLowerCase() : ''))
        .filter((entry) => FORMATS.includes(entry) && (entry !== 'step' || stepExportOffered())))];

    if (formats.length === 0) {
        void getHost().showMessage('warning', t('message.selectExportFormat'));
        return;
    }

    const includeCombined = message.includeCombined !== false;
    const includeIndividuals = message.includeIndividuals === true;
    const includeAccessories = message.includeAccessories !== false;

    if (!includeCombined && !includeIndividuals) {
        void getHost().showMessage('warning', t('message.enableExportMode'));
        return;
    }
    if (!session.runnerSession) {
        return;
    }

    const files = [];
    const failedFormats = [];
    for (const format of formats) {
        try {
            files.push(...await runExport(session, 'export_frame', {
                format, includeCombined, includeIndividuals, includeAccessories,
                clearance: clearanceOf(message), scale: scaleOf(message),
            }));
        } catch (error) {
            const details = extractRunnerErrorDetails(error);
            failedFormats.push(format.toUpperCase());
            void reportFailure(session, `${format.toUpperCase()} export failed: ${details.message}${installHint(format, details.message)}`);
        }
    }

    const downloaded = await deliver(session, files);
    const formatLabel = formats.map((entry) => entry.toUpperCase()).join(', ');
    const summary = downloaded
        ? `Downloaded ${downloaded}`
        : `Kigumi exported ${files.length} file(s) across ${formatLabel} to ${exportDirectory(session)}`;
    session.log(`[export] ${summary}`);
    if (failedFormats.length > 0) {
        void getHost().showMessage('warning', `${summary}. Failed: ${failedFormats.join(', ')}`);
    } else {
        void getHost().showMessage('info', summary);
    }
}

/** Exports one member (a view's context menu), as STL or STEP. */
async function exportMember(session, message) {
    const memberKey = (message && typeof message.memberKey === 'string') ? message.memberKey : '';
    const format = (message && typeof message.format === 'string') ? message.format.toLowerCase() : '';

    // memberKey/format always come from the context-menu UI (hardcoded 'stl'/'step'
    // buttons plus whichever member was right-clicked), so a malformed message here
    // indicates a webview bug, not a user mistake -- log rather than prompt.
    if (!memberKey || (format !== 'stl' && format !== 'step') || (format === 'step' && !stepExportOffered())) {
        session.log(`[export] requestExportMember ignored malformed message: ${JSON.stringify(message)}`, 'warn');
        return;
    }
    if (!session.runnerSession) {
        return;
    }

    const formatLabel = format.toUpperCase();
    try {
        const writtenFiles = await runExport(session, 'export_member', {
            memberKey, format, clearance: clearanceOf(message), scale: scaleOf(message),
        });
        const downloaded = await deliver(session, writtenFiles);
        const outputDir = exportDirectory(session);
        const summary = downloaded
            ? `Downloaded ${downloaded}`
            : `Kigumi exported ${formatLabel} for '${memberKey}' to ${writtenFiles[0] || outputDir}`;
        session.log(`[export] ${summary}`);
        void getHost().showMessage('info', summary);
        return { format, memberKey, writtenFiles, outputDir };
    } catch (error) {
        const details = extractRunnerErrorDetails(error);
        await reportFailure(session, `${formatLabel} export of '${memberKey}' failed: ${details.message}${installHint(format, details.message)}`);
        throw error;
    }
}

/** Tells the view whether cadquery-ocp (STEP export) is installed. */
async function pushCadqueryStatus(session) {
    if (!session.panel || !session.runnerSession) {
        return;
    }

    let installed = false;
    try {
        installed = await session.runnerSession.isCadqueryOcpInstalled();
    } catch (error) {
        session.log(`[export] Failed to detect cadquery-ocp: ${error.message || error}`, 'warn');
    }
    // Closed while asking.
    if (!session.panel || session.isDisposed) {
        return;
    }

    session.panel.postMessage({
        type: 'dependencyStatus',
        payload: {
            cadqueryOcpInstalled: installed,
            stepExportOffered: stepExportOffered(),
        },
    }).catch((error) => {
        session.log(`[webview] Failed to post dependency status: ${error.message || error}`, 'warn');
    });
}

/** Installs cadquery-ocp, restarting the runner the session owns so it can import it. */
async function installCadqueryOcp(session) {
    if (!session.runnerSession) {
        return;
    }

    postCadqueryInstallStatus(session, true);
    try {
        await session.runnerSession.installCadqueryOcp();

        if (session.ownsRunner) {
            await session.runnerSession.dispose();
            session.runnerSession = null;
            await session.ensureRunnerSession();
        } else {
            session.log('[export] cadquery-ocp installed. Restart the main Kigumi viewer session if STEP export was attempted before install.');
        }

        await pushCadqueryStatus(session);
        void getHost().showMessage('info', t('message.cadqueryInstalled'));
    } catch (error) {
        const details = extractRunnerErrorDetails(error);
        session.log(`[export] cadquery-ocp install failed: ${details.message}`, 'error');
        const openOutputAction = t('message.action.openKigumiOutput');
        const choice = await getHost().showMessage(
            'error',
            `Failed to install cadquery-ocp: ${details.message}`,
            openOutputAction
        );
        if (choice === openOutputAction) {
            session.channel.show(true);
        }
    } finally {
        postCadqueryInstallStatus(session, false);
    }
}

function postCadqueryInstallStatus(session, isInstalling) {
    if (!session.panel) {
        return;
    }

    session.panel.postMessage({
        type: 'dependencyInstallStatus',
        payload: {
            installingCadqueryOcp: Boolean(isInstalling),
        },
    }).catch((error) => {
        session.log(`[webview] Failed to post dependency install status: ${error.message || error}`, 'warn');
    });
}

module.exports = { exportDirectory, exportName, deliveryNames, deliver, exportView, exportFormats, exportMember, pushCadqueryStatus, installCadqueryOcp };
