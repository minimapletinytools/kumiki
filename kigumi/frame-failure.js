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

/** What is asked of an agent: { text } to show, and { full } to send. */
function failurePrompt({ kind, file, details, builtWith = null, installed = null }) {
    const text = kind === 'outdated'
        ? `${file} was written with an older version of kumiki${builtWith ? ` (${builtWith})` : ''} and fails to load. Please update it${installed ? ` to kumiki ${installed}` : ''}.`
        : `${file} fails to load. Please debug it.`;
    const help = kind === 'outdated'
        ? 'Check the current API rather than guessing: kumiki may have renamed, moved or removed what the file uses. Keep the design as it is.\n\n' : '';
    const error = `${details.type ? `${details.type}: ` : ''}${details.message}`;
    const traceback = details.traceback ? `\n\n${details.traceback.slice(-MAX_TRACEBACK_CHARS)}` : '';
    return { text, full: `${text}\n\n${help}The error:\n\n${error}${traceback}` };
}

module.exports = { failureKind, failurePrompt, MAX_TRACEBACK_CHARS };
