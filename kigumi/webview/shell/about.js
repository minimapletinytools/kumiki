// The About window: what Kumiki is, links to its community, and the version and licence. Its
// contents come from the core (app-shell/about.js) as `state.about`; its markup is in shell.html.

const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
}

/** A paragraph of the website's About page: text, with its <strong> kept and nothing else. */
function paragraph(html) {
    const parsed = new DOMParser().parseFromString(`<p>${html}</p>`, 'text/html').body.firstChild;
    const element = el('p');
    for (const node of parsed.childNodes) {
        element.append(node.nodeName === 'STRONG' ? el('strong', '', node.textContent) : document.createTextNode(node.textContent));
    }
    return element;
}

/** Wire the About window; returns what shows it. */
export function setupAbout() {
    let opener = null;

    function close() {
        if ($('about').hidden) return;
        $('about').hidden = true;
        if (opener && opener.isConnected) opener.focus();
        opener = null;
    }

    function show(about) {
        if (!about) return;
        opener = document.activeElement;
        $('about-title').textContent = `Kigumi ${about.version}`;
        $('about-text').replaceChildren(...about.paragraphs.map(paragraph));
        $('about-links').replaceChildren(...about.links.map((link) => {
            const anchor = el('a', '', link.label);
            Object.assign(anchor, { href: link.url, target: '_blank', rel: 'noopener noreferrer' });
            return anchor;
        }));
        $('about-details').replaceChildren(...[...about.details, about.copyright].map((line) => el('p', '', line)));
        $('about').hidden = false;
        $('about-close').focus();
    }

    $('about-close').addEventListener('click', close);
    $('about').addEventListener('mousedown', (event) => {
        if (event.target === $('about')) close();
    });
    $('about').addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
            event.preventDefault();
            event.stopPropagation();
            close();
        }
    });

    return { show };
}
