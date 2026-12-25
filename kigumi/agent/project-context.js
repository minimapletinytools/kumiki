const { createProjectFiles } = require('./project-files');
const { findKumikiSource, findKumikiDesigns, kumikiExamples, projectPython } = require('./kumiki-source');
const { pythonKumikiApi } = require('./kumiki-api');
const { kumikiDocsFolder } = require('./kumiki-docs');
const { loadSystemPrompt } = require('./system-prompt');
const { viewHost } = require('./agent');

/** Return agent hosts bound to the currently open project. */
function createProjectContext({ root, panels, run, projects }) {
    let source = null;
    let designs = null;
    let sourceFor;
    let finding = Promise.resolve();
    function knownSource() {
        const asked = root();
        if (sourceFor !== asked) {
            sourceFor = asked;
            source = null;
            designs = null;
            finding = Promise.all([findKumikiSource(asked), findKumikiDesigns(asked)]).then(([folder, designsFolder]) => {
                if (sourceFor === asked) [source, designs] = [folder, designsFolder];
            });
        }
        return source;
    }
    /** Resolves once the open project's kumiki and kumiki-designs have been looked for. */
    async function kumikiLooked() {
        knownSource();
        await finding;
    }
    const livePanels = new Proxy({}, {
        get(_target, key) {
            if (key === 'then') return undefined;
            const current = panels();
            if (!current) return typeof key === 'string'
                ? () => { throw new Error('No project is open.'); } : undefined;
            const value = current[key];
            return typeof value === 'function' ? value.bind(current) : value;
        },
    });
    return function agentHost() {
        knownSource();
        return viewHost({
            panels: livePanels, run,
            files: createProjectFiles({ root, readOnly: () => [source, kumikiExamples(source), designs].filter(Boolean) }),
            workspaceFolders: () => root() ? [root()] : [],
            kumikiApi: pythonKumikiApi({ python: () => projectPython(root()), cwd: root }),
            kumikiSource: knownSource,
            kumikiLooked,
            kumikiExamples: () => kumikiExamples(knownSource()),
            kumikiDesigns: () => {
                knownSource();
                return designs;
            },
            kumikiDocs: () => kumikiDocsFolder(knownSource(), root()),
            systemPrompt: loadSystemPrompt(),
            projects: projects(),
            // Both hosts that use this (the app and the browser) can open share links.
            sharing: true,
        });
    };
}

module.exports = { createProjectContext };
