// A frame that fails to load: what its error says of why, and asking an agent about it. Broken, it offers
// to ask, which with no key fills the agent's box and offers signing in; last edited by an agent, it only
// says so; for an older kumiki, it offers an update. Fixed, it loads.

const fs = require('fs');
const path = require('path');
const { noteAgentEdit } = require('../../../agent/agent-edits');
const { setFrameVersion } = require('../../../frame-versions');

module.exports = {
    name: 'load-error',
    async run({ check, inShell, waitFor, capture, settings, runAppCommand, viewDoc, REPO, sleep }) {
        const file = path.join(REPO, 'patterns', 'structures', '_load_error_frame.py');
        const versions = path.join(REPO, '.kigumi', 'frame-versions.json');
        const before = fs.existsSync(versions) ? fs.readFileSync(versions, 'utf8') : null;
        // Names of different lengths: Python takes a file of the same size and second to be unchanged.
        const broken = (name) => `from kumiki import *\n\n\ndef build_frame():\n    raise NameError("${name} is not defined")\n`;
        const shown = (name) => waitFor(() => inShell(`(() => {
            const doc = ${viewDoc}; const overlay = doc.querySelector('#loading-overlay.error.visible');
            if (!overlay || !overlay.textContent.includes('${name}')) return null;
            const text = doc.getElementById('error-context-text'); const ask = doc.getElementById('ask-agent-btn');
            return { text: text && text.textContent, ask: ask && ask.textContent };
        })()`), { timeoutMs: 60000 }).catch(() => null);
        const agentBox = 'document.querySelector("#slot-right iframe")?.contentDocument';
        try {
            fs.writeFileSync(file, broken('brace'));
            await runAppCommand('kigumi.openFrameFromSidebar', file).catch(() => null);
            const first = await shown('brace');
            check('a frame that fails to load offers to have the agent debug it', first && /failed to load/.test(first.text) && /debug/.test(first.ask), JSON.stringify(first));
            await capture('load-error-broken');
            await inShell(`${viewDoc}.getElementById('ask-agent-btn').click()`);
            const asked = await waitFor(() => inShell(`(() => { const doc = ${agentBox}; const input = doc && doc.getElementById('prompt-input');
                return input && input.value.includes('_load_error_frame.py') && { text: input.value, signIn: !doc.getElementById('prompt-sign-in').hidden }; })()`),
            { timeoutMs: 15000 }).catch(() => null);
            check('asked with no way to ask yet, the prompt is in the agent\'s box, with signing in offered',
                asked && asked.text.includes('brace is not defined') && asked.signIn, JSON.stringify(asked).slice(0, 300));
            await sleep(300);
            await capture('load-error-asked');

            settings.set('agent.enabled', false);
            const unasked = await waitFor(() => inShell(`!${viewDoc}.getElementById('ask-agent-btn')`), { timeoutMs: 5000 }).catch(() => false);
            check('with no agent to ask, there is no button, and it still says what happened',
                unasked === true && await inShell(`Boolean(${viewDoc}.getElementById('error-context-text'))`));
            settings.set('agent.enabled', true);

            const again = () => runAppCommand('kigumi.openFrameFromSidebar', file).catch(() => null);
            fs.writeFileSync(file, broken('girt'));
            noteAgentEdit(file);
            await again();
            const agents = await shown('girt');
            check('last edited by an agent, it says so and offers nothing', agents && /agent may have made a mistake/.test(agents.text) && !agents.ask, JSON.stringify(agents));

            setFrameVersion(REPO, file, '0.8.0');
            fs.writeFileSync(file, broken('threshold'));
            await again();
            const outdated = await shown('threshold');
            check('last loaded with a kumiki older than this Kigumi works with, it offers an update',
                outdated && /older version of kumiki/.test(outdated.text) && /update/.test(outdated.ask), JSON.stringify(outdated));
            await capture('load-error-outdated');

            fs.copyFileSync(path.join(REPO, 'patterns', 'structures', 'my_cute_frame.py'), file);
            await again();
            const loaded = await waitFor(() => inShell(`(() => { const app = ${viewDoc}.querySelector('kigumi-app'); return app.viewState.phase === 'ready' && app._lastGeometryData && app._lastGeometryData.meshes.length; })()`),
                { timeoutMs: 60000 }).catch(() => null);
            const version = JSON.parse(fs.readFileSync(versions, 'utf8'))['patterns/structures/_load_error_frame.py'];
            check('fixed, it loads, and is then for the kumiki it loaded with', Boolean(loaded) && Boolean(version) && version !== '0.8.0', `${loaded} ${version}`);
        } finally {
            fs.rmSync(file, { force: true });
            if (before === null) fs.rmSync(versions, { force: true });
            else fs.writeFileSync(versions, before);
        }
    },
};
