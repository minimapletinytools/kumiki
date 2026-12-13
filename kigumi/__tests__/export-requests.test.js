// A view's export requests (export-requests.js).
const fs = require('fs');
const os = require('os');
const path = require('path');
const { setHost } = require('../host');
const { deliveryNames, exportDirectory, exportFormats, exportMember, exportView, pushCadqueryStatus } = require('../export-requests');

/** A host that records what it shows, with `extra` on top. */
function host(extra = {}) {
    const shown = [];
    setHost({ locale: 'en', showMessage: async (level, text) => { shown.push({ level, text }); }, ...extra });
    return shown;
}

/** A session in a temporary project whose runner writes the files a real export would. */
function session({ fail = [] } = {}) {
    const projectRoot = fs.mkdtempSync(path.join(os.tmpdir(), 'kigumi-export-'));
    const requests = [];
    return {
        projectRoot,
        filePath: path.join(projectRoot, 'my shed.py'),
        slotName: 'frame',
        requests,
        log: jest.fn(),
        channel: { show: jest.fn() },
        ensureRunnerSession: async () => {},
        runnerSession: {
            slotRequest: async (command, _slot, payload) => {
                requests.push({ command, ...payload });
                if (fail.includes(payload.format)) throw new Error(`no ${payload.format} here`);
                const names = command === 'export_member' ? [`${payload.memberKey.split('#')[0]}.${payload.format}`]
                    : [`_combined.${payload.format}`, ...(payload.includeIndividuals ? [`post.${payload.format}`] : [])];
                const files = names.map((name) => path.join(payload.outputDir, name));
                for (const file of files) fs.writeFileSync(file, 'solid');
                return { files };
            },
        },
    };
}

test("exports go in kigumi_exports/<the frame's file name>, made safe for a folder name", () => {
    expect(exportDirectory({ projectRoot: '/p', filePath: '/p/sheds/my shed!.py' })).toBe('/p/kigumi_exports/my_shed');
    expect(exportDirectory({ projectRoot: '/p', filePath: '/p/___.py' })).toBe('/p/kigumi_exports/frame');
});

test('handed over, the whole frame is named after the frame and a member after both', () => {
    expect(deliveryNames('my_shed', ['/x/_combined.stl', '/x/post.stl'])).toEqual([
        { path: '/x/_combined.stl', name: 'my_shed.stl' },
        { path: '/x/post.stl', name: 'my_shed-post.stl' },
    ]);
});

test('the view is told whether STEP export can run, unless it closed while that was being asked', async () => {
    host();
    const view = { postMessage: jest.fn(() => Promise.resolve(true)) };
    const open = { panel: view, log: jest.fn(), runnerSession: { isCadqueryOcpInstalled: async () => true } };
    await pushCadqueryStatus(open);
    expect(view.postMessage).toHaveBeenCalledWith({ type: 'dependencyStatus', payload: { cadqueryOcpInstalled: true, stepExportOffered: true } });

    const closing = { panel: view, log: jest.fn(), runnerSession: { isCadqueryOcpInstalled: async () => { closing.panel = null; return false; } } };
    await expect(pushCadqueryStatus(closing)).resolves.toBeUndefined();
    expect(view.postMessage).toHaveBeenCalledTimes(1);
});

test('a host without STEP says so to the view, and drops it from an export', async () => {
    const shown = host({ stepExport: false });
    const view = { postMessage: jest.fn(() => Promise.resolve(true)) };
    await pushCadqueryStatus({ panel: view, log: jest.fn(), runnerSession: { isCadqueryOcpInstalled: async () => false } });
    expect(view.postMessage.mock.calls[0][0].payload.stepExportOffered).toBe(false);

    const one = session();
    await exportFormats(one, { formats: ['stl', 'step'] });
    expect(one.requests.map((request) => request.format)).toEqual(['stl']);
    await expect(exportView(one, { formats: ['step'] })).rejects.toThrow(/STEP export is not available/);
    expect(shown.filter((message) => message.level === 'error')).toEqual([]);
});

test('on the desktop an export stays in the project, and the user is told where', async () => {
    const shown = host();
    const one = session();
    await exportFormats(one, { formats: ['stl'] });
    expect(fs.existsSync(path.join(exportDirectory(one), '_combined.stl'))).toBe(true);
    expect(shown).toEqual([{ level: 'info', text: `Kigumi exported 1 file(s) across STL to ${exportDirectory(one)}` }]);
});

test('where the host hands exports over, every file goes in one hand-over and the user is told its name', async () => {
    const handed = [];
    const shown = host({ deliverExport: async (files, name) => { handed.push({ files, name }); return `${name}.zip`; } });
    const one = session();
    await exportFormats(one, { formats: ['stl', 'obj'], includeIndividuals: true });
    expect(handed).toHaveLength(1);
    expect(handed[0].name).toBe('my_shed');
    expect(handed[0].files.map((file) => file.name)).toEqual(['my_shed.stl', 'my_shed-post.stl', 'my_shed.obj', 'my_shed-post.obj']);
    expect(shown).toEqual([{ level: 'info', text: 'Downloaded my_shed.zip' }]);

    await exportMember(one, { memberKey: 'post#0', format: 'stl' });
    expect(handed[1].files.map((file) => file.name)).toEqual(['my_shed-post.stl']);
});

test('a format that fails is reported, and the others still export', async () => {
    const shown = host();
    const one = session({ fail: ['obj'] });
    await exportFormats(one, { formats: ['stl', 'obj'] });
    expect(shown.map((message) => message.level)).toEqual(['error', 'warning']);
    expect(shown[1].text).toMatch(/exported 1 file\(s\).*Failed: OBJ/);
});

describe('exportView, for the agent', () => {
    test('resolves to the files written, without telling the user', async () => {
        const shown = host();
        const one = session();
        const result = await exportView(one, { formats: ['stl'], clearance: 0.0002, scale: 0.5 });
        expect(result).toEqual({ files: [path.join(exportDirectory(one), '_combined.stl')], outputDir: exportDirectory(one), downloaded: null });
        expect(one.requests[0]).toMatchObject({ command: 'export_frame', format: 'stl', includeCombined: true, includeIndividuals: false,
            clearance: 0.0002, scale: 0.5 });
        expect(shown).toEqual([]);
    });

    test('exports one member, and resolves to the download where the host hands it over', async () => {
        host({ deliverExport: async (files) => files[0].name });
        const one = session();
        const result = await exportView(one, { formats: ['stl'], member: 'post#0' });
        expect(one.requests[0]).toMatchObject({ command: 'export_member', memberKey: 'post#0' });
        expect(result.downloaded).toBe('my_shed-post.stl');
    });

    test('throws for a format it has not, a member in a mesh-only format, and a runner failure', async () => {
        host();
        await expect(exportView(session(), { formats: ['dxf'] })).rejects.toThrow(/Unknown export format: dxf/);
        await expect(exportView(session(), { formats: ['obj'], member: 'post#0' })).rejects.toThrow(/STL or STEP only/);
        await expect(exportView(session({ fail: ['stl'] }), { formats: ['stl'] })).rejects.toThrow(/STL export failed: no stl here/);
    });
});
