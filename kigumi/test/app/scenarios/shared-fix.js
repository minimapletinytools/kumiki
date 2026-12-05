// A shared frame that fails to load with no project open: its error offers to ask an agent, telling it the
// frame is shared and to copy it into the default project; the agent's tools then do that. Sets up real
// environments (the library's and the default project's), so it needs the network.

const fs = require('fs');
const http = require('http');
const path = require('path');
const { createProjectTools } = require('../../../agent/project-tools');
const { createSharedTools } = require('../../../agent/shared-tools');
const { getKigumiVersion, getKumikiMinimumVersion } = require('../../../python-env');

const ID = 'TestBrokenSharedFrame1';
const SHA = 'e'.repeat(64);

module.exports = {
    name: 'shared-fix',
    async run({ check, inShell, waitFor, runAppCommand, switchProject, agentProjects, settings, viewDoc, capture, sleep, REPO }) {
        // Made with a kumiki this Kigumi works with, so the failure is the frame's and not its age.
        const text = 'from kumiki import *\n\n\ndef build_frame():\n    raise NameError("rafter is not defined")\n';
        const manifest = { id: ID, title: 'Broken shed', entry: 'broken_shed.py', kumikiVersion: getKumikiMinimumVersion(), kigumiVersion: getKigumiVersion(),
            createdAt: '2026-11-15T00:00:00.000Z', role: 'view', files: [{ path: 'broken_shed.py', sha256: SHA, size: text.length }] };
        const server = http.createServer((request, response) => {
            if (request.url === `/publishes/${ID}`) response.end(JSON.stringify(manifest));
            else if (request.url === `/publishes/${ID}/files/${SHA}`) response.end(text);
            else { response.statusCode = 404; response.end('{}'); }
        });
        await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
        const errorShown = () => waitFor(() => inShell(`(() => {
            const doc = ${viewDoc}; const overlay = doc && doc.querySelector('#loading-overlay.error.visible');
            if (!overlay || !overlay.textContent.includes('rafter')) return null;
            const ask = doc.getElementById('ask-agent-btn');
            return { text: doc.getElementById('error-context-text').textContent, ask: ask && ask.textContent };
        })()`), { timeoutMs: 180000 }).catch(() => null);
        const tool = (tools, name) => tools.find((one) => one.name === name);
        let folder = null;
        try {
            await switchProject(null);
            await waitFor(() => settings.get('app.workspaceFolder') === null, { timeoutMs: 15000 });
            await runAppCommand('kigumi.testSetPublishBackend', `http://127.0.0.1:${server.address().port}`);
            // Opening it reports that it didn't build.
            await runAppCommand('kigumi.openPublish', ID).catch(() => null);
            const shown = await errorShown();
            check('a shared frame that fails to load offers to have the agent debug it, though it is read-only',
                shown && /failed to load/.test(shown.text) && /debug/.test(shown.ask || ''), JSON.stringify(shown));
            await inShell(`${viewDoc}.getElementById('ask-agent-btn').click()`);
            const draft = await waitFor(() => inShell(`(() => { const doc = document.querySelector('#slot-right iframe')?.contentDocument;
                const input = doc && doc.getElementById('prompt-input'); return input && input.value.includes('${ID}') && input.value; })()`),
            { timeoutMs: 15000 }).catch(() => null);
            check('the agent is told it is shared, and to copy it into the default project, none being open',
                Boolean(draft) && /read-only/.test(draft) && /default: true/.test(draft) && /copy_shared_to_project/.test(draft), String(draft).slice(0, 400));
            await capture('shared-fix-asked');

            const shared = createSharedTools({ run: runAppCommand, root: () => agentProjects().current() });
            const refused = await tool(shared, 'copy_shared_to_project').run({ id: ID }).then(() => null, (error) => error.message);
            check('copying with no project open says to open the default one', /open_project with default: true/.test(refused || ''), refused);
            const projects = createProjectTools(agentProjects());
            const opened = (await tool(projects, 'open_project').run({ default: true }))[0].text;
            folder = agentProjects().current();
            check('open_project opens the default project, set up, in the app\'s data', folder && path.basename(folder) === 'Default Project'
                && opened.includes(folder) && !folder.startsWith(REPO) && fs.existsSync(path.join(folder, '.venv')) && fs.existsSync(path.join(folder, '.kigumi', 'kigumi.yaml')), opened);
            const copied = (await tool(shared, 'copy_shared_to_project').run({ id: ID }).catch((error) => [{ text: error.message }]))[0].text;
            check('the frame is copied into it, where it can be changed', fs.readFileSync(path.join(folder, 'broken_shed.py'), 'utf8') === text && /^Copied to broken_shed\.py/.test(copied), copied);
            fs.copyFileSync(path.join(REPO, 'patterns', 'structures', 'my_cute_frame.py'), path.join(folder, 'broken_shed.py'));
            await runAppCommand('kigumi.openFrameFromSidebar', path.join(folder, 'broken_shed.py')).catch(() => null);
            const fixed = await waitFor(() => inShell(`(() => { const app = ${viewDoc}.querySelector('kigumi-app');
                return app && app.viewState.phase === 'ready' && app._lastGeometryData && app._lastGeometryData.meshes.length; })()`), { timeoutMs: 120000 }).catch(() => null);
            check('and, fixed, the copy loads', fixed > 0, String(fixed));
            await capture('shared-fix-fixed');

            await switchProject(null);
            await tool(projects, 'open_project').run({ default: true });
            check('the next time, the same default project opens', agentProjects().current() === folder && fs.existsSync(path.join(folder, 'broken_shed.py')));
        } finally {
            await runAppCommand('kigumi.removePublish', { data: { publishId: ID } }).catch(() => null);
            server.close();
            await switchProject(REPO);
            await sleep(500);
        }
    },
};
