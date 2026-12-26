const fs = require('fs');
const os = require('os');
const path = require('path');
const { kumikiSourceTool } = require('../agent/kumiki-source-tool');

// An installed kumiki: the package, with its example frames inside it (kumiki/patterns).
function installedKumiki() {
    const site = fs.mkdtempSync(path.join(os.tmpdir(), 'kumiki-source-'));
    const files = {
        'kumiki/__init__.py': 'from .rule import *\n',
        'kumiki/rule.py': Array.from({ length: 30 }, (_, i) => `line_${i + 1} = ${i + 1}`).join('\n'),
        'kumiki/csg/__init__.py': '',
        'kumiki/csg/cutcsg.py': 'def cut_scarf():\n    pass\n',
        'kumiki/patterns/structures/shed.py': 'from kumiki import *\n# a scarf in a shed\n',
        'kumiki/docs/agent_usage_instructions.md': '# How to write frames\nUse a scarf.\n',
        'kumiki/__pycache__/rule.cpython-313.pyc': 'x',
        'kumiki_designs/__init__.py': '',
        'kumiki_designs/examples/structures/oscarshed.py': 'from kumiki import *\n# a shed on mudsills\n',
        'secret.txt': 'not kumiki',
    };
    for (const [file, content] of Object.entries(files)) {
        fs.mkdirSync(path.dirname(path.join(site, file)), { recursive: true });
        fs.writeFileSync(path.join(site, file), content);
    }
    return { source: path.join(site, 'kumiki'), examples: path.join(site, 'kumiki', 'patterns'), docs: path.join(site, 'kumiki', 'docs'),
        designs: path.join(site, 'kumiki_designs', 'examples') };
}

const folders = installedKumiki();
const tool = kumikiSourceTool({ docs: () => folders.docs, source: () => folders.source, examples: () => folders.examples });
const run = async (args) => (await tool.run(args))[0].text;

describe('kumiki_source', () => {
    test('with nothing asked, lists the docs first, then the library and the examples, each file once', async () => {
        const listed = (await run({})).split('\n');
        expect(listed[0]).toBe('docs/agent_usage_instructions.md: How to write kumiki frames: the rules to follow. Read it first.');
        expect(listed.some((line) => line.startsWith('kumiki/docs'))).toBe(false);
        expect(listed).toEqual(expect.arrayContaining(['kumiki/rule.py (30 lines)', 'kumiki/csg/cutcsg.py (3 lines)',
            'examples/structures/shed.py (3 lines)']));
        expect(listed.some((line) => line.startsWith('kumiki/patterns'))).toBe(false);
        expect(listed.some((line) => line.includes('__pycache__'))).toBe(false);
    });

    test('reads a file by path or module name, a page at a time, saying where to read on', async () => {
        const page = await run({ path: 'kumiki.rule', offset: 10, limit: 2 });
        expect(page).toBe('kumiki/rule.py\n10\tline_10 = 10\n11\tline_11 = 11\n(30 lines in all; read on from line 12)');
        expect(await run({ path: 'kumiki/rule.py' })).toContain('30\tline_30 = 30');
        expect(await run({ path: 'examples/structures/shed.py' })).toContain('2\t# a scarf in a shed');
    });

    test('a package or folder is listed', async () => {
        expect(await run({ path: 'kumiki.csg' })).toContain('kumiki/csg/cutcsg.py (3 lines)');
        expect(await run({ path: 'examples/structures' })).toBe('examples/structures/shed.py (3 lines)');
    });

    test('searches the library and the examples, or one folder', async () => {
        expect((await run({ search: 'scarf' })).split('\n')).toEqual([
            'docs/agent_usage_instructions.md:2: Use a scarf.',
            'kumiki/csg/cutcsg.py:1: def cut_scarf():',
            'examples/structures/shed.py:2: # a scarf in a shed',
        ]);
        expect(await run({ search: 'scarf', path: 'examples' })).toBe('examples/structures/shed.py:2: # a scarf in a shed');
        expect(await run({ search: 'no such thing' })).toBe('No matches.');
        // In one file, by path or module name, as an agent asks for it.
        expect(await run({ search: 'cut_|line_3\\b', path: 'kumiki/csg/cutcsg.py' })).toBe('kumiki/csg/cutcsg.py:1: def cut_scarf():');
        expect(await run({ search: 'line_3\\b', path: 'kumiki.rule' })).toBe('kumiki/rule.py:3: line_3 = 3');
    });

    test('waits for kumiki to be looked for', async () => {
        let source = null;
        const looked = async () => { await new Promise(setImmediate); source = folders.source; };
        const waiting = kumikiSourceTool({ docs: () => folders.docs, source: () => source, looked, examples: () => null });
        expect((await waiting.run({ path: 'kumiki/rule.py', search: 'line_3\\b' }))[0].text).toBe('kumiki/rule.py:3: line_3 = 3');
    });

    describe('with kumiki-designs installed', () => {
        const withDesigns = kumikiSourceTool({ docs: () => folders.docs, source: () => folders.source, examples: () => folders.examples,
            designs: () => folders.designs });
        const ask = async (args) => (await withDesigns.run(args))[0].text;

        test('lists, reads and searches its designs under designs/', async () => {
            const listed = (await ask({})).split('\n');
            expect(listed).toContain('designs/structures/oscarshed.py (3 lines)');
            expect(listed.some((line) => line.includes("isn't installed"))).toBe(false);
            expect(await ask({ path: 'designs' })).toBe('designs/structures/oscarshed.py (3 lines)');
            expect(await ask({ path: 'designs/structures/oscarshed.py' })).toContain('2\t# a shed on mudsills');
            expect(await ask({ search: 'mudsills' })).toBe('designs/structures/oscarshed.py:2: # a shed on mudsills');
        });

        test('reads a design by the path or link the docs give', async () => {
            const link = 'https://github.com/minimapletinytools/kumiki-designs/blob/main/kumiki_designs/examples/structures/oscarshed.py';
            for (const wanted of ['kumiki_designs/examples/structures/oscarshed.py', link]) {
                expect(await ask({ path: wanted })).toMatch(/^designs\/structures\/oscarshed\.py\n/);
            }
            expect(await ask({ path: 'kumiki_designs/examples' })).toBe('designs/structures/oscarshed.py (3 lines)');
        });

        test('reads nothing outside the designs', async () => {
            await expect(ask({ path: 'designs/../__init__.py' })).rejects.toThrow("outside kumiki's docs, source and examples");
        });
    });

    test('without kumiki-designs, says how to install it', async () => {
        expect((await run({})).split('\n').pop()).toMatch(/^designs\/: kumiki-designs .* isn't installed in this project/);
        for (const wanted of ['designs', 'designs/structures/oscarshed.py', 'kumiki_designs/examples/structures/oscarshed.py']) {
            await expect(run({ path: wanted })).rejects.toThrow('pip install kumiki-designs');
        }
        await expect(run({ search: 'shed', path: 'designs' })).rejects.toThrow("isn't installed in this project");
        // With no kumiki either, the listing is the docs alone.
        const docsOnly = kumikiSourceTool({ docs: () => folders.docs, source: () => null, examples: () => null });
        expect((await docsOnly.run({}))[0].text).not.toContain('kumiki-designs');
    });

    test('reads nothing outside kumiki, and says when kumiki is not found', async () => {
        await expect(run({ path: 'kumiki/../secret.txt' })).rejects.toThrow("outside kumiki's docs, source and examples");
        await expect(run({ search: 'kumiki', path: '../' })).rejects.toThrow("outside kumiki's docs, source and examples");
        await expect(run({ path: 'kumiki/nope.py' })).rejects.toThrow("isn't in kumiki's docs, source or examples");
        await expect(run({ search: 'x', path: 'kumiki/nope.py' })).rejects.toThrow("isn't in kumiki's docs, source or examples");
        const docsOnly = kumikiSourceTool({ docs: () => folders.docs, source: () => null, examples: () => null });
        for (const wanted of ['kumiki/rule.py', 'kumiki.rule', 'kumiki']) {
            await expect(docsOnly.run({ path: wanted, search: 'line' })).rejects.toThrow("kumiki isn't found yet");
        }
        const none = kumikiSourceTool({ source: () => null, examples: () => null });
        await expect(none.run({})).rejects.toThrow("kumiki isn't found yet");
    });
});
