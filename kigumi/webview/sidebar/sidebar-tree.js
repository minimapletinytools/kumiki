// Pure helpers for the sidebar tree: which rows show, filtering, and
// keyboard movement. No DOM, so jest covers them directly.
function isContainer(node) {
    return Array.isArray(node.children);
}

// `overrides` maps key → expanded for rows the user toggled; other
// containers use the model's default.
function isExpanded(node, overrides) {
    return overrides.has(node.key) ? overrides.get(node.key) : node.expanded === true;
}

/** Lower case, with the separators of file and pattern names as spaces. */
function normalized(text) {
    return String(text || '').toLowerCase().replace(/[_\-/.:]+/g, ' ').replace(/\s+/g, ' ').trim();
}

/** Whether `a` and `b` differ by at most one typo: a letter changed, added, dropped, or two swapped. */
function oneTypoApart(a, b) {
    if (Math.abs(a.length - b.length) > 1) return false;
    let i = 0;
    while (i < a.length && i < b.length && a[i] === b[i]) i++;
    const restA = a.slice(i);
    const restB = b.slice(i);
    return restA.slice(1) === restB.slice(1) || restA.slice(1) === restB || restA === restB.slice(1)
        || (restA.length > 1 && restB.length > 1 && restA[0] === restB[1] && restA[1] === restB[0] && restA.slice(2) === restB.slice(2));
}

/**
 * Whether one word of a search is found in `text` (normalized): as it is written, as the first
 * letters of words in a row ("kkt" in "kakushi kanawa tsugi"), or, from four letters, as the start
 * of a word with one typo.
 */
function wordMatches(text, word) {
    if (text.includes(word)) return true;
    const words = text.split(' ');
    if (word.length > 1 && words.map((one) => one[0]).join('').includes(word)) return true;
    if (word.length < 4) return false;
    return words.some((one) => [word.length - 1, word.length, word.length + 1]
        .some((length) => length <= one.length && oneTypoApart(one.slice(0, length), word)));
}

/** A search as its words, normalized. Every one must be found for a row to match. */
function searchWords(filter) {
    return normalized(filter).split(' ').filter(Boolean);
}

/** Whether a row matches: in its label, its description, or `search`, the other things it is known by. */
function matches(node, words) {
    const text = normalized(`${node.label || ''} ${node.description || ''} ${node.search || ''}`);
    return words.every((word) => wordMatches(text, word));
}

/**
 * The rows to draw, in order: { node, depth, parentKey, isContainer,
 * isExpanded }. With a filter, a row shows when it or a descendant matches,
 * and containers holding a match are expanded.
 */
function visibleRows(tree, { overrides = new Map(), filter = '' } = {}) {
    const words = searchWords(filter);
    const rows = [];

    function walk(nodes, depth, parentKey) {
        for (const node of nodes) {
            const container = isContainer(node);
            if (words.length === 0) {
                const expanded = container && isExpanded(node, overrides);
                rows.push({ node, depth, parentKey, isContainer: container, isExpanded: expanded });
                if (expanded) {
                    walk(node.children, depth + 1, node.key);
                }
                continue;
            }
            const descendantMatches = container && node.children.some((child) => subtreeMatches(child, words));
            if (!matches(node, words) && !descendantMatches) {
                continue;
            }
            const expanded = container && (descendantMatches || isExpanded(node, overrides));
            rows.push({ node, depth, parentKey, isContainer: container, isExpanded: expanded });
            if (expanded) {
                walk(descendantMatches ? node.children.filter((child) => subtreeMatches(child, words)) : node.children, depth + 1, node.key);
            }
        }
    }

    walk(tree, 0, null);
    return rows;
}

function subtreeMatches(node, words) {
    return matches(node, words)
        || (isContainer(node) && node.children.some((child) => subtreeMatches(child, words)));
}

/** `label` split around the first word of the filter written in it: [before, match, after]. */
function highlightParts(label, filter) {
    const text = String(label || '');
    const lower = text.toLowerCase();
    for (const word of String(filter || '').toLowerCase().split(/\s+/).filter(Boolean)) {
        const at = lower.indexOf(word);
        if (at !== -1) {
            return [text.slice(0, at), text.slice(at, at + word.length), text.slice(at + word.length)];
        }
    }
    return [text, '', ''];
}

/** Overrides that collapse every container in the tree. */
function collapseAll(tree) {
    const overrides = new Map();
    (function walk(nodes) {
        for (const node of nodes) {
            if (isContainer(node)) {
                overrides.set(node.key, false);
                walk(node.children);
            }
        }
    })(tree);
    return overrides;
}

/**
 * What a key press does to the focused row: { focus } to move, { toggle }
 * to expand/collapse, { run } to activate, or null.
 */
function keyAction(rows, focusedKey, key) {
    if (rows.length === 0) {
        return null;
    }
    const index = rows.findIndex((row) => row.node.key === focusedKey);
    const row = index === -1 ? null : rows[index];
    const at = (i) => ({ focus: rows[Math.max(0, Math.min(rows.length - 1, i))].node.key });

    switch (key) {
        case 'ArrowDown':
            return at(index === -1 ? 0 : index + 1);
        case 'ArrowUp':
            return at(index === -1 ? 0 : index - 1);
        case 'Home':
            return at(0);
        case 'End':
            return at(rows.length - 1);
        case 'ArrowRight':
            if (!row || !row.isContainer) return null;
            return row.isExpanded ? at(index + 1) : { toggle: row.node.key };
        case 'ArrowLeft':
            if (!row) return null;
            if (row.isContainer && row.isExpanded) return { toggle: row.node.key };
            return row.parentKey ? { focus: row.parentKey } : null;
        case 'Enter':
        case ' ':
            if (!row) return null;
            return row.node.action ? { run: row.node.key } : (row.isContainer ? { toggle: row.node.key } : null);
        default:
            return null;
    }
}

const KigumiSidebarTree = { visibleRows, highlightParts, collapseAll, keyAction, isExpanded };

export { visibleRows, highlightParts, collapseAll, keyAction, isExpanded };
