/**
 * "Prompt here": a robot button beside what is selected, which opens a box for a request to the agent
 * panel about it. Where the button goes is worked out by placeButton; PromptHere is the button and box.
 */

/** The button's side, how far it stands off the selection, and how close it may come to the view's edge, in pixels. */
export const BUTTON_SIZE = 26;
const STAND_OFF = 6;
const MARGIN = 6;

/** Return the box around `points` ({x, y}), as {left, top, right, bottom}, or null with none. */
export function extentsOf(points) {
    let box = null;
    for (const { x, y } of points) {
        if (!Number.isFinite(x) || !Number.isFinite(y)) continue;
        if (!box) box = { left: x, top: y, right: x, bottom: y };
        else {
            box.left = Math.min(box.left, x);
            box.top = Math.min(box.top, y);
            box.right = Math.max(box.right, x);
            box.bottom = Math.max(box.bottom, y);
        }
    }
    return box;
}

/**
 * Return the button's place at each corner of `extents`: {corner, x, y, cx, cy}, its top left and the
 * corner itself. Extents running out of the view are cut to it first, so each place is in the view.
 */
export function cornerPlaces(extents, view, size = BUTTON_SIZE) {
    const within = (value, low, high) => Math.max(low, Math.min(Math.max(low, high), value));
    const left = within(extents.left, 0, view.width);
    const right = within(extents.right, 0, view.width);
    const top = within(extents.top, 0, view.height);
    const bottom = within(extents.bottom, 0, view.height);
    return [['topLeft', left, top], ['topRight', right, top], ['bottomLeft', left, bottom], ['bottomRight', right, bottom]]
        .map(([corner, cx, cy]) => ({
            corner, cx, cy,
            x: within(corner.endsWith('Left') ? cx - STAND_OFF - size : cx + STAND_OFF, MARGIN, view.width - MARGIN - size),
            y: within(corner.startsWith('top') ? cy - STAND_OFF - size : cy + STAND_OFF, MARGIN, view.height - MARGIN - size),
        }));
}

/**
 * Return the corner of `extents` the button goes at, as cornerPlaces gives it, or null when the
 * selection is out of view: the one nearest `clicked` of those that cover nothing, else of those that
 * cover the least. `covering(place)` is how much a place covers, 0 for nothing.
 */
export function placeButton({ extents, view, clicked, covering }) {
    if (!extents || extents.right < 0 || extents.bottom < 0 || extents.left > view.width || extents.top > view.height) {
        return null;
    }
    const distance = (place) => Math.hypot(place.cx - clicked.x, place.cy - clicked.y);
    let best = null;
    for (const place of cornerPlaces(extents, view).sort((a, b) => distance(a) - distance(b))) {
        const covered = covering(place);
        if (covered === 0) return place;
        if (!best || covered < best.covered) best = { place, covered };
    }
    return best.place;
}

/** Return where a box of `size` opened at the button goes, kept in the view. */
export function placeBox(button, size, view) {
    const within = (value, room) => Math.max(MARGIN, Math.min(Math.max(MARGIN, room - MARGIN), value));
    return { x: within(button.x, view.width - size.width), y: within(button.y, view.height - size.height) };
}

export class PromptHere {
    /**
     * @param {HTMLElement} view  what the button and box are placed in
     * @param {object} options
     * @param {(key: string) => string} options.t
     * @param {() => {label: string, selection: object}} options.about  what is selected now
     * @param {(request: {text: string, selection: object, label: string}) => void} options.send
     * @param {(request: {text: string, selection: object}) => void} options.copy  copy it as a prompt for another agent
     */
    constructor(view, { t, about, send, copy }) {
        this.view = view;
        this.about = about;
        this.send = send;
        this.copy = copy;
        this.t = t;
        this.place = null;

        this.button = document.createElement('button');
        this.button.type = 'button';
        this.button.id = 'prompt-here-btn';
        this.button.textContent = '🤖';
        this.button.title = t('viewer.promptHere.title');
        this.button.setAttribute('aria-label', t('viewer.promptHere.title'));
        this.button.hidden = true;
        this.button.addEventListener('click', () => this.open());

        this.box = document.createElement('form');
        this.box.id = 'prompt-here-box';
        this.box.hidden = true;
        this.label = document.createElement('div');
        this.label.className = 'prompt-here-label';
        this.closeButton = document.createElement('button');
        this.closeButton.type = 'button';
        this.closeButton.className = 'prompt-here-close';
        this.closeButton.textContent = '×';
        this.closeButton.title = t('viewer.promptHere.close');
        this.closeButton.setAttribute('aria-label', t('viewer.promptHere.close'));
        this.closeButton.addEventListener('click', () => this.close());
        this.input = document.createElement('textarea');
        this.input.rows = 2;
        this.input.placeholder = t('viewer.promptHere.placeholder');
        this.sendButton = document.createElement('button');
        this.sendButton.type = 'submit';
        this.sendButton.textContent = t('viewer.promptHere.send');
        this.copyButton = document.createElement('button');
        this.copyButton.type = 'button';
        this.copyButton.className = 'prompt-here-copy';
        this.copyButton.textContent = t('viewer.promptHere.copy');
        this.copyButton.title = t('viewer.promptHere.copyTitle');
        this.copyButton.addEventListener('click', () => this.copyPrompt());
        const actions = document.createElement('div');
        actions.className = 'prompt-here-actions';
        actions.append(this.sendButton, this.copyButton);
        this.box.append(this.label, this.closeButton, this.input, actions);
        this.box.addEventListener('submit', (event) => {
            event.preventDefault();
            this.submit();
        });
        this.input.addEventListener('keydown', (event) => {
            // The view's own keys (delete, undo, escape) are not for what is typed here.
            event.stopPropagation();
            if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
                event.preventDefault();
                this.submit();
            } else if (event.key === 'Escape') {
                event.preventDefault();
                this.close();
            }
        });
        view.append(this.button, this.box);
    }

    get isOpen() {
        return !this.box.hidden;
    }

    /** Put the button at `place` ({x, y}), or take it away with null. */
    showAt(place) {
        this.place = place;
        this.button.hidden = !place || this.isOpen;
        if (place) this.button.style.transform = `translate(${Math.round(place.x)}px, ${Math.round(place.y)}px)`;
    }

    /** Open the box where the button is, about what is selected now. */
    open() {
        if (!this.place) return;
        this.asked = this.about();
        this.label.textContent = this.asked.label;
        this.label.title = this.asked.label;
        this.box.hidden = false;
        this.button.hidden = true;
        const at = placeBox(this.place, { width: this.box.offsetWidth, height: this.box.offsetHeight },
            { width: this.view.offsetWidth, height: this.view.offsetHeight });
        this.box.style.transform = `translate(${Math.round(at.x)}px, ${Math.round(at.y)}px)`;
        this.input.focus();
    }

    close() {
        this.box.hidden = true;
        this.input.value = '';
        this.asked = null;
        this.showAt(this.place);
    }

    /** What is selected changed: an empty box goes; one being written keeps what it is about. */
    selectionChanged() {
        if (this.isOpen && !this.input.value.trim()) this.close();
    }

    /** Copy what is typed, with what it is about, for an agent outside Kigumi. The box stays open. */
    copyPrompt() {
        const text = this.input.value.trim();
        if (!text || !this.asked) return;
        this.copy({ text, selection: this.asked.selection });
        this.copyButton.textContent = this.t('viewer.promptHere.copied');
        clearTimeout(this._copiedTimer);
        this._copiedTimer = setTimeout(() => { this.copyButton.textContent = this.t('viewer.promptHere.copy'); }, 1500);
        this.input.focus();
    }

    submit() {
        const text = this.input.value.trim();
        if (!text || !this.asked) return;
        const { selection, label } = this.asked;
        this.close();
        this.send({ text, selection, label });
    }
}
