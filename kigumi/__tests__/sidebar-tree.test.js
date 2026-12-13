const { visibleRows, highlightParts, collapseAll, keyAction } = require('../webview/sidebar/sidebar-tree');

const TREE = [
  {
    key: 'frames', label: 'Frames', expanded: true, children: [
      { key: 'shed', label: 'shed.py', action: { command: 'open' } },
      { key: 'stool', label: 'stool.py', action: { command: 'open' } },
    ],
  },
  {
    key: 'patterns', label: 'Patterns', expanded: false, children: [
      {
        key: 'book', label: 'book', description: '2 patterns', children: [
          { key: 'lap', label: 'half_lap', action: { command: 'open' } },
          { key: 'bridle', label: 'bridle', action: { command: 'open' } },
        ],
      },
    ],
  },
];

const keys = (rows) => rows.map((row) => row.node.key);

describe('visibleRows', () => {
  test('follows each container default until overridden', () => {
    expect(keys(visibleRows(TREE))).toEqual(['frames', 'shed', 'stool', 'patterns']);

    const overrides = new Map([['frames', false], ['patterns', true]]);
    expect(keys(visibleRows(TREE, { overrides }))).toEqual(['frames', 'patterns', 'book']);
  });

  test('a filter shows matches with their ancestors, expanded', () => {
    const rows = visibleRows(TREE, { filter: 'LAP' });

    expect(keys(rows)).toEqual(['patterns', 'book', 'lap']);
    expect(rows.map((row) => row.depth)).toEqual([0, 1, 2]);
    expect(rows[0].isExpanded).toBe(true);
  });

  test('a filter also matches descriptions', () => {
    expect(keys(visibleRows(TREE, { filter: '2 patterns' }))).toEqual(['patterns', 'book']);
  });

  describe('what a filter finds', () => {
    const scarf = { key: 'scarf', label: 'Blind dadoed and rebated scarf',
      search: 'splice/blind_dadoed_and_rebated_scarf_joint 隠し金輪継ぎ kakushi_kanawa_tsugi_patterns main' };
    const tenon = { key: 'tenon', label: 'Mortise and tenon', description: 'Basic joints', search: 'basic_joints/mortise_and_tenon 枘差し' };
    const found = (filter) => keys(visibleRows([scarf, tenon], { filter }));

    test('a row by its path, its file, its name in another language and its tags, as well as its label', () => {
      expect(found('dadoed_and_rebated')).toEqual(['scarf']);
      expect(found('kakushi')).toEqual(['scarf']);
      expect(found('金輪')).toEqual(['scarf']);
      expect(found('main')).toEqual(['scarf']);
      expect(found('basic')).toEqual(['tenon']);
    });

    test('every word must be found, in any order, whatever separates the words of a name', () => {
      expect(found('scarf blind')).toEqual(['scarf']);
      expect(found('mortise tenon')).toEqual(['tenon']);
      expect(found('mortise-and-tenon')).toEqual(['tenon']);
      expect(found('scarf tenon')).toEqual([]);
    });

    test('the first letters of words in a row', () => {
      expect(found('kkt')).toEqual(['scarf']);
      expect(found('mat')).toEqual(['tenon']);
    });

    test('a word of four letters or more with one typo, and no shorter one', () => {
      expect(found('mortice')).toEqual(['tenon']);
      expect(found('tennon')).toEqual(['tenon']);
      expect(found('scraf')).toEqual(['scarf']);
      expect(found('kanwa')).toEqual(['scarf']);
      expect(found('tin')).toEqual([]);
      expect(found('mortxxe')).toEqual([]);
    });
  });

  test('a filter that matches nothing shows nothing', () => {
    expect(visibleRows(TREE, { filter: 'zzz' })).toEqual([]);
  });
});

test('highlightParts splits around the first match, ignoring case', () => {
  expect(highlightParts('half_lap', 'LAP')).toEqual(['half_', 'lap', '']);
  expect(highlightParts('shed', '')).toEqual(['shed', '', '']);
  // The first word written in the label; a row found another way has nothing lit.
  expect(highlightParts('Blind scarf', 'kakushi scarf')).toEqual(['Blind ', 'scarf', '']);
  expect(highlightParts('Blind scarf', 'kkt')).toEqual(['Blind scarf', '', '']);
});

test('collapseAll closes every container, nested ones included', () => {
  const overrides = collapseAll(TREE);
  expect([...overrides.entries()]).toEqual([['frames', false], ['patterns', false], ['book', false]]);
});

describe('keyAction', () => {
  const rows = visibleRows(TREE);

  test('arrows move, clamped at the ends', () => {
    expect(keyAction(rows, 'frames', 'ArrowDown')).toEqual({ focus: 'shed' });
    expect(keyAction(rows, 'frames', 'ArrowUp')).toEqual({ focus: 'frames' });
    expect(keyAction(rows, 'patterns', 'End')).toEqual({ focus: 'patterns' });
    expect(keyAction(rows, null, 'ArrowDown')).toEqual({ focus: 'frames' });
  });

  test('right expands a closed container, then steps into it', () => {
    expect(keyAction(rows, 'patterns', 'ArrowRight')).toEqual({ toggle: 'patterns' });
    expect(keyAction(rows, 'frames', 'ArrowRight')).toEqual({ focus: 'shed' });
  });

  test('left collapses an open container, or goes to the parent', () => {
    expect(keyAction(rows, 'frames', 'ArrowLeft')).toEqual({ toggle: 'frames' });
    expect(keyAction(rows, 'stool', 'ArrowLeft')).toEqual({ focus: 'frames' });
  });

  test('enter runs a row with an action and toggles a plain container', () => {
    expect(keyAction(rows, 'shed', 'Enter')).toEqual({ run: 'shed' });
    expect(keyAction(rows, 'frames', 'Enter')).toEqual({ toggle: 'frames' });
  });
});
