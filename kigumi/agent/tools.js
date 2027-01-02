/**
 * Kigumi's view tools: the panels open, what they show, and each view's camera, log, picture and export.
 * agent/agent.js adds them to the agent's tools and the MCP server's.
 *
 * Each tool is { name, title, description, shape, effect, run }, where `title` is its name for people, `shape` is a zod raw shape
 * (both SDKs take one), `effect` is what running it does (agent/permissions.js), and `run(args)`
 * resolves to MCP content: [{ type: 'text', text }] or an image.
 */

const { z } = require('zod');

const text = (value) => [{ type: 'text', text: typeof value === 'string' ? value : JSON.stringify(value, null, 2) }];

/**
 * @param {object} options
 * @param {ReturnType<typeof import('./panel-directory').createPanelDirectory>} options.panels
 * @param {(commandId: string, args?: object) => Promise<any>} options.run  an app command
 * @param {() => string[]} [options.workspaceFolders]  the folders open, the project first
 * @param {(file: string) => string} [options.resolve]  a file the agent names as an absolute path,
 *     throwing for one it may not use (agent/project-files.js resolve)
 * @param {boolean} [options.workspaceTool]  offer get_workspace_folder (not where list_projects says it)
 */
function createKigumiTools({ panels, run, workspaceFolders = () => [], resolve = (file) => file, workspaceTool = true }) {
    const panelId = z.string().optional()
        .describe('A panel id from describe_panel. Defaults to the active panel, or the active view.');

    /** The automation commands pick a view by file, or by slot for a pattern. */
    function viewOptions(id) {
        const session = panels.viewSession(id);
        if (!session) {
            throw new Error(id ? `No open view with id ${id}` : 'No view is open. Open a frame file with check_frame.');
        }
        return session.patternName
            ? { slotName: session.slotName, filePath: session.filePath }
            : { filePath: session.filePath };
    }

    return [
        ...(workspaceTool ? [{
            name: 'get_workspace_folder',
            title: 'Get the project folder',
            description: 'The project folder open in Kigumi: where its frame files and patterns are, and '
                + 'what the file paths the other tools give are relative to.',
            shape: {},
            effect: 'read',
            run: async () => {
                const folders = workspaceFolders();
                return text({ workspaceFolder: folders[0] || null, workspaceFolders: folders });
            },
        }] : []),
        {
            name: 'describe_panel',
            title: 'List open panels',
            description: 'Every open Kigumi panel (3D views, code editors, the log) and the file each shows, '
                + 'which is active, and what one panel shows and what is selected in it. For a view: the frame, '
                + 'whether it is in 3D or a drawing, and the selected timbers (sizes, positions in metres, tags) '
                + 'or the focused feature with the reference that finds it in code. For an editor: the file and '
                + 'the selected text.',
            shape: { panel_id: panelId },
            effect: 'read',
            run: async ({ panel_id: id }) => {
                const active = panels.active();
                const described = await panels.describe(id);
                return text({
                    active: active ? active.id : null,
                    panels: panels.list(),
                    panel: described || { error: 'No such panel, and no panel is active.' },
                });
            },
        },
        {
            name: 'get_selection_history',
            title: 'Get recent selections',
            description: 'What the user selected in the views lately, newest first (the last 20 at most): '
                + 'when, in which view and file, and the timbers or feature selected, as describe_panel gives '
                + 'them. Use it when the user refers to something they selected earlier. Give file_path to '
                + 'get only that file\'s selections.',
            shape: {
                limit: z.number().int().min(1).max(20).optional().describe('How many, newest first. Defaults to 20.'),
                file_path: z.string().optional().describe('Only selections in this frame file: relative to the project folder, or absolute inside it.'),
            },
            effect: 'read',
            run: async ({ limit, file_path: filePath }) => text({
                selections: panels.recentSelections(limit || 20, filePath ? resolve(filePath) : undefined),
            }),
        },
        {
            name: 'read_view_log',
            title: 'Read a view\'s log',
            description: "A view's log: what the Python runner printed building the frame, including errors "
                + 'and tracebacks.',
            shape: {
                panel_id: panelId,
                min_level: z.enum(['debug', 'info', 'warning', 'error']).optional(),
                contains: z.string().optional().describe('Only entries containing this text.'),
            },
            effect: 'read',
            run: async ({ panel_id: id, min_level: minLevel, contains }) => text(await run(
                'kigumi.automationReadSessionLogs', { ...viewOptions(id), minLevel, contains },
            )),
        },
        {
            name: 'camera',
            title: 'Move the camera',
            description: "A view's camera: where it looks from and at. Give a state (as this returns it, changed "
                + 'as wanted) to move the camera there.',
            shape: {
                panel_id: panelId,
                set: z.record(z.string(), z.unknown()).optional().describe('A camera state to move to, as this tool returns it.'),
            },
            effect: 'ui',
            run: async ({ panel_id: id, set }) => {
                const options = viewOptions(id);
                if (set) await run('kigumi.automationSetCameraState', { ...options, cameraState: set });
                return text(await run('kigumi.automationGetCameraState', options));
            },
        },
        {
            name: 'screenshot',
            title: 'Take a picture of a view',
            description: 'A picture of a view as it is drawn now, to look at the model.',
            shape: { panel_id: panelId },
            effect: 'read',
            run: async ({ panel_id: id }) => {
                const result = await run('kigumi.captureScreenshot', { ...viewOptions(id), includeData: true });
                return [
                    { type: 'image', data: result.data, mimeType: 'image/png' },
                    ...text({ screenshotPath: result.screenshotPath, filePath: result.filePath }),
                ];
            },
        },
        {
            name: 'export',
            title: 'Export a model',
            description: "Export a view's frame as 3D files, to print or to open in CAD: STL (the default), 3MF, OBJ "
                + 'or STEP. The whole frame is one file; `individual` adds a file per timber, and `timber` exports '
                + 'that timber alone (STL or STEP). In the desktop app the files are written under kigumi_exports/ '
                + 'in the project, and this returns their paths. In the browser they are downloaded (several as one '
                + '.zip), and this returns the download\'s name; STEP is not available there.',
            shape: {
                panel_id: panelId,
                format: z.enum(['stl', '3mf', 'obj', 'step']).optional().describe('Defaults to stl.'),
                timber: z.string().optional().describe("Export only this timber, by its name as describe_frame gives it."),
                individual: z.boolean().optional().describe('Also write a file for each timber. Defaults to false.'),
                accessories: z.boolean().optional().describe('Include pegs, wedges and other accessories. Defaults to true.'),
                clearance_mm: z.number().min(0).optional()
                    .describe('For 3D printing (STL and 3MF): move mating faces back by this much so printed parts fit.'),
                scale: z.number().positive().optional().describe('Scale the model, e.g. 0.1 for a tenth-size print. Defaults to 1.'),
            },
            effect: 'ui',
            run: async ({ panel_id: id, format, timber, individual, accessories, clearance_mm: clearance, scale }) => text(await run(
                'kigumi.automationExport', {
                    ...viewOptions(id), format: format || 'stl', timber, individual: individual === true,
                    accessories: accessories !== false, clearance: (clearance || 0) / 1000, scale: scale || 1,
                },
            )),
        },
    ];
}

module.exports = { createKigumiTools };
