const fs = require('fs');
const path = require('path');
const { ABOUT_PARAGRAPHS, ABOUT_LINKS, aboutInfo } = require('../app-shell/about');

const KIGUMI = path.join(__dirname, '..');

test("the About window's text is the website's About page, as written there", () => {
    const website = JSON.parse(fs.readFileSync(path.join(KIGUMI, '..', 'website', 'src', 'i18n', 'en.json'), 'utf8'));
    expect([...ABOUT_PARAGRAPHS]).toEqual(website.about.paragraphs);
});

test('it links to GitHub, Discord and GitHub Discussions, and ends with the version and the licences', () => {
    const about = aboutInfo('1.2.3', ['On a test']);
    expect(ABOUT_LINKS.map((link) => link.label)).toEqual(['GitHub', 'Discord', 'GitHub Discussions']);
    expect(ABOUT_LINKS.every((link) => link.url.startsWith('https://'))).toBe(true);
    expect(about).toMatchObject({ version: '1.2.3', details: ['On a test'] });
    expect(about.copyright).toMatch(/MPL-2\.0.*Elastic License 2\.0/);
    expect(fs.readFileSync(path.join(KIGUMI, 'LICENSE'), 'utf8')).toMatch(/Elastic License 2\.0/);
});

test('the shell page has the About window, and its button before the update and layout buttons', () => {
    const shell = fs.readFileSync(path.join(KIGUMI, 'webview', 'shell', 'shell.html'), 'utf8');
    const at = (id) => shell.indexOf(`id="${id}"`);
    for (const id of ['about', 'about-title', 'about-text', 'about-links', 'about-details', 'about-close', 'titlebar-logo']) {
        expect(at(id)).toBeGreaterThan(-1);
    }
    expect(at('show-about')).toBeLessThan(at('update-available'));
    expect(at('update-available')).toBeLessThan(at('toggle-left'));
});
