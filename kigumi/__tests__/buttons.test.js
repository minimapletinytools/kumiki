const fs = require('fs');
const path = require('path');

const WEBVIEW = path.join(__dirname, '..', 'webview');

// Every page of ours, so that its buttons show being hovered and pressed. Last, over each page's own.
test.each(['viewer.html', 'sidebar/sidebar.html', 'shell/shell.html', 'shell/log.html', 'shell/keyboard-shortcuts.html',
    'agent/agent.html', 'editor/editor.html'])('%s loads the buttons\' stylesheet, last', (page) => {
    const links = [...fs.readFileSync(path.join(WEBVIEW, page), 'utf8').matchAll(/rel="stylesheet"[^>]* href="([^"]+)"/g)].map((match) => match[1]);
    expect(links[links.length - 1]).toMatch(/buttons\.css$|__STYLES_BUTTONS_CSS_URI__/);
});
