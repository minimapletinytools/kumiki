/**
 * Prompts made in the views for an agent connected over MCP: kept until it asks for them, as the server
 * cannot call an agent. The agent listens by calling wait_for_prompt again and again.
 */

const { z } = require('zod');
const { promptAbout } = require('./prompt-content');

/** The most prompts kept; past that the oldest go. */
const MAX_WAITING = 20;
/** The longest one call waits: under the 60 s some clients give a tool. */
const MAX_WAIT_SECONDS = 50;
/** How long after its last call an agent still counts as listening, between one call and the next. */
const LISTENING_MS = 5 * 60 * 1000;

function createPromptQueue({ now = () => Date.now() } = {}) {
    let prompts = [];
    const waiters = new Set();
    const listeners = new Set();
    let lastAsked = null;
    const notify = () => { for (const listener of [...listeners]) listener(); };

    return {
        /** Add a prompt: what the user wrote, and what they had selected, in words. */
        push({ text, context }) {
            prompts = [...prompts, { text, context }].slice(-MAX_WAITING);
            const [waiter] = waiters;
            if (waiter) waiter();
            notify();
        },

        /**
         * The prompts waiting, oldest first, taken off the queue; with none, those that come within
         * `waitMs`, or []. One whose `signal` aborts takes nothing.
         */
        async take(waitMs, signal = null) {
            lastAsked = now();
            notify();
            if (!prompts.length && waitMs > 0 && !(signal && signal.aborted)) {
                await new Promise((resolve) => {
                    const done = () => {
                        clearTimeout(timer);
                        waiters.delete(done);
                        if (signal) signal.removeEventListener('abort', done);
                        resolve();
                    };
                    const timer = setTimeout(done, waitMs);
                    waiters.add(done);
                    if (signal) signal.addEventListener('abort', done);
                });
            }
            lastAsked = now();
            const taken = signal && signal.aborted ? [] : prompts.splice(0);
            notify();
            return taken;
        },

        state() {
            return { waiting: prompts.length, listening: waiters.size > 0 || (lastAsked !== null && now() - lastAsked < LISTENING_MS) };
        },

        onChange(listener) {
            listeners.add(listener);
            return { dispose: () => listeners.delete(listener) };
        },
    };
}

/** The tool an agent listens with. `enabled` is whether the user sends prompts to it. */
function waitForPromptTool(queue, { enabled }) {
    const say = (words) => [{ type: 'text', text: words }];
    return {
        name: 'wait_for_prompt',
        description: 'Wait for the user to prompt you from Kigumi: they select something in a view and write what they want '
            + 'done with it. Use it when the user asks you to listen to Kigumi. Returns what they wrote with what they had '
            + 'selected; do that, then call this again, and keep on until the user tells you to stop. With nothing yet it '
            + 'says so: call it again.',
        shape: {
            wait_seconds: z.number().min(0).max(MAX_WAIT_SECONDS).optional().describe(`How long to wait. Defaults to ${MAX_WAIT_SECONDS}.`),
        },
        effect: 'read',
        run: async ({ wait_seconds: seconds = MAX_WAIT_SECONDS }, { signal = null } = {}) => {
            if (!enabled()) {
                return say('The user is not sending prompts here. They can turn it on in Kigumi: the agent panel\'s '
                    + 'MCP settings, "Send prompts made in the view to this agent".');
            }
            const taken = await queue.take(seconds * 1000, signal);
            return say(taken.length
                ? taken.map(({ text, context }) => promptAbout(text, context)).join('\n\n---\n\n')
                : 'No prompt yet. Call wait_for_prompt again to keep listening.');
        },
    };
}

module.exports = { createPromptQueue, waitForPromptTool, MAX_WAIT_SECONDS };
