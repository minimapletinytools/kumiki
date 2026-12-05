// The About window: opened from the title bar's ? button and from the Kigumi menu, with the website's
// About text, links to the community, and the version and licences at the bottom.

const { Menu } = require('electron');

module.exports = {
    name: 'about',
    async run({ check, inShell, waitFor, capture }) {
        const shown = () => inShell(`(() => {
            const about = document.getElementById('about');
            if (about.hidden) return null;
            return { title: document.getElementById('about-title').textContent, text: document.getElementById('about-text').textContent,
                links: [...document.querySelectorAll('#about-links a')].map((a) => a.textContent),
                details: document.getElementById('about-details').textContent };
        })()`);
        const order = await inShell(`[...document.querySelectorAll('.titlebar-actions button')].map((button) => button.id)`);
        check('the ? button comes before the update, side bar, panel and agent buttons',
            order.join(',') === 'show-about,update-available,toggle-left,toggle-bottom,toggle-right', order.join(','));
        check('the app has no logo in the corner, where the window buttons are', await inShell(`document.getElementById('titlebar-logo').hidden`));

        await inShell(`document.getElementById('show-about').click()`);
        const about = await waitFor(shown, { timeoutMs: 5000 }).catch(() => null);
        check('? opens About: the About page\'s text, links to GitHub, Discord and GitHub Discussions, then the version and licences',
            about && /^Kigumi \d+\.\d+\.\d+$/.test(about.title) && /Japanese carpentry/.test(about.text) && /free and open source/.test(about.text)
                && about.links.join(',') === 'GitHub,Discord,GitHub Discussions'
                && /Electron \d+/.test(about.details) && /MPL-2\.0.*Elastic License 2\.0/.test(about.details), JSON.stringify(about));
        await capture('about');
        await inShell(`document.getElementById('about-close').click()`);
        check('Close closes it', (await shown()) === null);

        const items = (menu) => (menu ? menu.items.flatMap((item) => [item, ...items(item.submenu)]) : []);
        items(Menu.getApplicationMenu()).find((item) => item.label === 'About Kigumi').click();
        const fromMenu = await waitFor(shown, { timeoutMs: 5000 }).catch(() => null);
        check('About Kigumi in the menu opens the same window', Boolean(fromMenu), JSON.stringify(fromMenu));
        await inShell(`document.getElementById('about-close').click()`);
    },
};
