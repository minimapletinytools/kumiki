/** What the shell's About window says (webview/shell/about.js), the same in the app and the browser. */

// The website's About page, as written there (website/src/i18n/en.json, about.paragraphs).
const ABOUT_PARAGRAPHS = Object.freeze([
    "Like many others, I went headfirst into Japanese carpentry during COVID. I've also been designing games and software with some intensity for decades. Kumiki is the combined inspiration of my hobbies.",
    "Commercial CAD software carries a hefty price tag and leaves plenty to be desired for woodworking. Clunky interfaces with limited parametric features aren't ideal for representing repeating patterns of joints that follow systematic geometric rules.",
    "When I originally created Kumiki, I figured few people would be willing to write <strong>CODE</strong> to make their <strong>DESIGNS</strong>, even with Kumiki designed to be as simple and accessible as it is. By the time I released it, though, the agentic coding ship had sailed. I won't say much about that, except that it has, as a matter of fact, made Kumiki more &mdash; not less &mdash; accessible as a CAD program.",
    'I hope you enjoy using it as much as I enjoy making it. Kumiki is free and open source!',
]);

const ABOUT_LINKS = Object.freeze([
    { label: 'GitHub', url: 'https://github.com/minimapletinytools/kumiki' },
    { label: 'Discord', url: 'https://discord.gg/D6qsgvmXEt' },
    { label: 'GitHub Discussions', url: 'https://github.com/minimapletinytools/kumiki/discussions' },
]);

const ABOUT_COPYRIGHT = '© 2026 minimaple. Kumiki is under the MPL-2.0 and Kigumi is under the Elastic License 2.0.';

/**
 * The About window's contents, for the shell's state.
 *
 * @param {string} version  Kigumi's
 * @param {string[]} [details]  lines under the version: what it runs on
 */
function aboutInfo(version, details = []) {
    return { version, paragraphs: ABOUT_PARAGRAPHS, links: ABOUT_LINKS, details, copyright: ABOUT_COPYRIGHT };
}

module.exports = { ABOUT_PARAGRAPHS, ABOUT_LINKS, ABOUT_COPYRIGHT, aboutInfo };
