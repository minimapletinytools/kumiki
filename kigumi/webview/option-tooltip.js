/**
 * Hover tooltips for the options panel: an option whose label key `k` has a `k.tooltip` string
 * shows it on hover. Fixed to the window, so the sidebar's scroll box doesn't clip it.
 */

let bubble = null;

function bubbleElement() {
    if (!bubble) {
        bubble = document.createElement('div');
        bubble.className = 'option-tooltip';
        bubble.setAttribute('role', 'tooltip');
        document.body.appendChild(bubble);
    }
    return bubble;
}

/** The text for `data-tooltip` on an option labelled by `key`, or undefined when it has none. */
export function optionTooltip(t, key) {
    const tooltipKey = `${key}.tooltip`;
    const text = t(tooltipKey);
    return text === tooltipKey ? undefined : text;
}

/** Shows the tooltip of the `[data-tooltip]` element the event is in, below it. */
export function showOptionTooltip(event) {
    const target = event.target && event.target.closest ? event.target.closest('[data-tooltip]') : null;
    if (!target) {
        hideOptionTooltip();
        return;
    }
    const element = bubbleElement();
    element.textContent = target.getAttribute('data-tooltip');
    element.style.display = 'block';
    const anchor = target.getBoundingClientRect();
    const size = element.getBoundingClientRect();
    const margin = 6;
    const left = Math.min(Math.max(margin, anchor.left), window.innerWidth - size.width - margin);
    const below = anchor.bottom + 4;
    const top = below + size.height + margin > window.innerHeight ? anchor.top - size.height - 4 : below;
    element.style.left = `${left}px`;
    element.style.top = `${Math.max(margin, top)}px`;
}

export function hideOptionTooltip() {
    if (bubble) {
        bubble.style.display = 'none';
    }
}
