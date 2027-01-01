/**
 * Tools for the project Kigumi has open: list recent ones, open one, make a new one, close it.
 * agent/agent.js adds them for a host that can switch projects (the standalone app). Switching
 * closes the old project's tabs and views; the agent's conversation carries on.
 */

const { z } = require('zod');

const text = (value) => [{ type: 'text', text: typeof value === 'string' ? value : JSON.stringify(value, null, 2) }];

/**
 * @param {object} projects
 * @param {() => string|null} projects.current  the project folder open, or null
 * @param {() => string[]} projects.recent  recently opened project folders, newest first
 * @param {(folder: string) => Promise<void>} projects.open  open an existing folder (throws if it isn't one)
 * @param {(folder: string) => Promise<void>} projects.create  make a new project folder, open it and set it up
 * @param {() => Promise<string>} projects.openDefault  open the default project, making it if need be; resolves what to call it
 * @param {() => Promise<void>} projects.close  close the project, leaving none open
 * @param {boolean} [projects.byName]  projects are named, not folders (the browser, which keeps them itself)
 */
function createProjectTools(projects) {
    const folder = (what) => z.string().describe(projects.byName ? `${what} Its name.` : `${what} An absolute path.`);
    return [
        {
            name: 'list_projects',
            title: 'List projects',
            description: 'The project folder open in Kigumi, if any, and the ones opened recently.',
            shape: {},
            effect: 'read',
            run: async () => text({ open: projects.current(), recent: projects.recent() }),
        },
        {
            name: 'open_project',
            title: 'Open a project',
            description: 'Open an existing project folder in Kigumi, in place of the one open: its tabs and '
                + 'views close. Only when the user asks to switch projects. But with no project open, when what the user '
                + 'asked for needs one (such as fixing a shared frame), give default: true to open their default project, '
                + 'made the first time, without asking them for one; tell them you did.',
            shape: {
                folder: folder('The project folder.').optional(),
                default: z.boolean().optional().describe('Open the user\'s default project instead of a folder. Only with no project open.'),
            },
            effect: 'edit',
            run: async ({ folder: target, default: openDefault = false }) => {
                if (openDefault) {
                    if (target) throw new Error('Give a folder or default, not both.');
                    if (projects.current()) throw new Error(`${projects.current()} is open already: work in it. The default project is for when none is.`);
                    const opened = await projects.openDefault();
                    return text(`Opened the default project, ${opened}. File paths are now relative to it.`);
                }
                if (!target) throw new Error('Give the folder to open, or default: true.');
                await projects.open(target);
                return text(`Opened ${target}. File paths are now relative to it.`);
            },
        },
        {
            name: 'new_project',
            title: 'Make a project',
            description: 'Make a new project (its venv, kumiki and a starter frame) and open it in Kigumi. A folder '
                + 'that does not exist yet is made; setting up an existing one overwrites nothing. Only when the '
                + 'user asks for a new project.',
            shape: { folder: projects.byName ? folder('The new project.') : folder('Where the new project goes, e.g. ~/Documents/shed written out in full.') },
            effect: 'edit',
            run: async ({ folder: target }) => {
                await projects.create(target);
                return text(`Made and opened a project in ${target}, with my_cute_frame.py to start from.`);
            },
        },
        {
            name: 'close_project',
            title: 'Close the project',
            description: 'Close the project open in Kigumi, leaving none open. Only when the user asks.',
            shape: {},
            effect: 'edit',
            run: async () => {
                await projects.close();
                return text('Closed the project; none is open now.');
            },
        },
    ];
}

module.exports = { createProjectTools };
