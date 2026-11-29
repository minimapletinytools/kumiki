/** Why a frame that failed to load may have, for its error screen, and what to ask an agent about it. */

/** The most of a traceback an agent is given: its end, where it went wrong. */
const MAX_TRACEBACK_CHARS = 4000;

/**
 * 'agent': an agent made the last edit. 'outdated': the frame or the project's kumiki is for an older kumiki
 * than this Kigumi works with. 'broken': anything else. Null when nothing in the frame would help: the
 * project's kumiki is newer than this Kigumi.
 *
 * @param {object} options
 * @param {{newer: boolean}|null} options.mismatch  the project's kumiki is not one this Kigumi works with
 * @param {boolean} options.agentEdited
 * @param {'older'|'newer'|'fits'} options.builtWithFit  how the version the frame last loaded with compares
 */
function failureKind({ mismatch, agentEdited, builtWithFit }) {
    // The frame was never run, so no edit of it is to blame.
    if (mismatch) return mismatch.newer ? null : 'outdated';
    if (agentEdited) return 'agent';
    return builtWithFit === 'older' ? 'outdated' : 'broken';
}

/**
 * What is asked of an agent: { text } to show, and { full } to send. `shared` is { id, title } for a shared
 * frame, which is fixed in a copy; `projectOpen`, whether there is a project to copy it into.
 */
function failurePrompt({ kind, file, details, builtWith = null, installed = null, shared = null, projectOpen = true }) {
    const what = shared ? `The shared frame "${shared.title}"` : file;
    const text = kind === 'outdated'
        ? `${what} was written with an older version of kumiki${builtWith ? ` (${builtWith})` : ''} and fails to load. Please update it${installed ? ` to kumiki ${installed}` : ''}.`
        : `${what} fails to load. Please debug it.`;
    const copying = shared ? `This is a shared frame (id ${shared.id}, ${file}): it is read-only and cannot be fixed where it is. `
        + `${projectOpen ? 'Copy it into the open project' : 'No project is open: open the default project (open_project with default: true), then copy it in'} `
        + 'with copy_shared_to_project, fix the copy, and tell the user where it is.\n\n' : '';
    const help = kind === 'outdated'
        ? 'Check the current API rather than guessing: kumiki may have renamed, moved or removed what the file uses. Keep the design as it is.\n\n' : '';
    const error = `${details.type ? `${details.type}: ` : ''}${details.message}`;
    const traceback = details.traceback ? `\n\n${details.traceback.slice(-MAX_TRACEBACK_CHARS)}` : '';
    return { text, full: `${text}\n\n${copying}${help}The error:\n\n${error}${traceback}` };
}

module.exports = { failureKind, failurePrompt, MAX_TRACEBACK_CHARS };
