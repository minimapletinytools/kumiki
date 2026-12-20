"""Write a local page for reviewing the joints page's pictures, and read the comments it exports.

Run with python -m tools.joint_feedback_page. Writes build/joint-feedback/index.html: every joint's pictures in
one sheet, then each joint with its signature, a keep / modify / delete choice and a notes box. A joint whose
measurements are locked in shows 🦇 beside its name. Comments are kept
in the browser as they are typed, and can be copied or exported as JSON.

--only <id>... shows just those joints; --open opens the page; --read <file> prints an exported file as a to-do list.
"""

import argparse
import json
import os
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "website/src/data/joints.json"
STRINGS = ROOT / "website/src/i18n/en.json"
ASSETS = ROOT / "docs/assets"
SHEETS = ROOT / ".claude/skills/joint-doc-gen/joints"
OUT = ROOT / "build/joint-feedback/index.html"
SITE = "https://kumiki.build/joints/"
DECISIONS = ("keep", "modify", "delete")

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Joint review</title>
<style>
  :root { --ink: #2b2a26; --soft: #6d6a61; --rule: #d1c8b8; --paper: #f3f1ea; --keep: #4d8a5b; --modify: #c58a1c; --delete: #b8472f; }
  * { box-sizing: border-box; }
  body { margin: 0; font: 15px/1.5 system-ui, sans-serif; color: var(--ink); background: #fbfaf6; }
  header { position: sticky; top: 0; z-index: 2; display: flex; flex-wrap: wrap; gap: .6rem; align-items: center;
           padding: .6rem 1.2rem; background: var(--paper); border-bottom: 1px solid var(--rule); }
  header h1 { margin: 0 auto 0 0; font-size: 1.05rem; }
  button, .file { font: inherit; padding: .3rem .7rem; border: 1px solid var(--rule); border-radius: 4px; background: white; cursor: pointer; }
  .file input { display: none; }
  main { padding: 1.2rem; max-width: 1500px; margin: 0 auto; }
  h2 { margin: 2rem 0 .8rem; font-size: 1.1rem; }
  .sheet { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: .6rem; }
  .sheet a { display: block; padding: .35rem; border: 2px solid var(--rule); border-radius: 4px; background: white; color: inherit; text-decoration: none; font-size: .8rem; }
  .sheet .thumbs { display: grid; grid-template-columns: 1fr 1fr; gap: 2px; }
  .sheet img { display: block; width: 100%; aspect-ratio: 4 / 3; object-fit: contain; background: var(--paper); }
  .sheet img.wide { grid-column: 1 / -1; aspect-ratio: 2 / 1; }
  [data-decision="keep"] { border-color: var(--keep) !important; }
  [data-decision="modify"] { border-color: var(--modify) !important; }
  [data-decision="delete"] { border-color: var(--delete) !important; }
  .joint { margin-top: 2.5rem; padding: 1rem; border: 2px solid var(--rule); border-radius: 6px; background: white; scroll-margin-top: 4rem; }
  .joint h3 { margin: 0 0 .2rem; font-size: 1.15rem; }
  .joint .meta { color: var(--soft); font-size: .85rem; }
  .joint .meta a { margin-right: .8rem; }
  .cols { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); gap: 1rem; margin-top: .8rem; }
  .renders { display: grid; grid-template-columns: 1fr 1fr; gap: .5rem; }
  .cols img { display: block; width: 100%; height: auto; border: 1px solid var(--rule); }
  .diagram { margin-top: .5rem; }
  pre { margin: 0 0 .8rem; padding: .7rem; overflow-x: auto; background: var(--paper); border: 1px solid var(--rule); font-size: .78rem; line-height: 1.45; }
  .choice label { margin-right: 1rem; }
  textarea { display: block; width: 100%; min-height: 9rem; margin-top: .6rem; padding: .5rem; font: inherit; border: 1px solid var(--rule); border-radius: 4px; }
  @media (max-width: 900px) { .cols { grid-template-columns: 1fr; } }
</style>
</head>
<body>
<header>
  <h1>Joint review <span id="count"></span></h1>
  <button id="copy">Copy comments</button>
  <button id="export">Export JSON</button>
  <label class="file">Import JSON<input id="import" type="file" accept="application/json"></label>
  <button id="clear">Clear all</button>
</header>
<main>
  <h2>All joints</h2>
  <div class="sheet" id="sheet"></div>
  <div id="joints"></div>
</main>
<script id="data" type="application/json">__DATA__</script>
<script>
const joints = JSON.parse(document.getElementById('data').textContent);
const KEY = 'kumiki.joint-feedback';
const DECISIONS = ['keep', 'modify', 'delete'];
let saved = {};
try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (_error) {}

const el = (tag, attrs = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
  node.append(...children);
  return node;
};
const image = (src, alt, cls) => el('img', { src, alt, loading: 'lazy', ...(cls ? { class: cls } : {}) });
const entry = (id) => (saved[id] ||= { decision: '', notes: '' });

function refresh(id) {
  const decision = entry(id).decision;
  for (const node of document.querySelectorAll(`[data-joint="${id}"]`)) node.dataset.decision = decision;
  const reviewed = joints.filter((joint) => entry(joint.id).decision).length;
  document.getElementById('count').textContent = `· ${reviewed} of ${joints.length} reviewed`;
}
function store(id) {
  try { localStorage.setItem(KEY, JSON.stringify(saved)); } catch (_error) {}
  refresh(id);
}
function comments() {
  return {
    exported_at: new Date().toISOString(),
    joints: joints.map((joint) => ({ id: joint.id, name: joint.name, function: joint.function, ...entry(joint.id) })),
  };
}

for (const joint of joints) {
  const thumbs = el('span', { class: 'thumbs' }, image(joint.assembled, 'put together'));
  if (joint.exploded) thumbs.append(image(joint.exploded, 'taken apart'));
  if (joint.diagram) thumbs.append(image(joint.diagram, 'diagram', 'wide'));
  document.getElementById('sheet').append(el('a', { href: `#${joint.id}`, 'data-joint': joint.id }, thumbs, joint.name));

  const renders = el('div', { class: 'renders' }, image(joint.assembled, 'put together'));
  if (joint.exploded) renders.append(image(joint.exploded, 'taken apart'));
  const pictures = el('div', {}, renders);
  if (joint.diagram) pictures.append(el('div', { class: 'diagram' }, image(joint.diagram, 'diagram')));

  const notes = el('textarea', { placeholder: 'Notes' });
  notes.value = entry(joint.id).notes;
  notes.addEventListener('input', () => { entry(joint.id).notes = notes.value; store(joint.id); });
  const choice = el('div', { class: 'choice' });
  for (const decision of DECISIONS) {
    const radio = el('input', { type: 'radio', name: `decision-${joint.id}`, value: decision });
    radio.checked = entry(joint.id).decision === decision;
    radio.addEventListener('change', () => { entry(joint.id).decision = decision; store(joint.id); });
    choice.append(el('label', {}, radio, ` ${decision}`));
  }
  const link = (href, text) => el('a', { href, target: '_blank', rel: 'noopener' }, text);
  document.getElementById('joints').append(el('section', { class: 'joint', id: joint.id, 'data-joint': joint.id },
    el('h3', {}, joint.locked ? `${joint.name} 🦇` : joint.name),
    el('div', { class: 'meta' }, `${joint.id} · ${joint.family} · ${joint.arrangement} · ${joint.kind} `,
      link(joint.page, 'page'), link(joint.api, 'API'), link(joint.source, 'source')),
    el('div', { class: 'cols' }, pictures, el('div', {}, el('pre', {}, joint.signature), choice, notes))));
  refresh(joint.id);
}

document.getElementById('copy').addEventListener('click', async (event) => {
  const text = JSON.stringify(comments(), null, 2);
  try {
    await navigator.clipboard.writeText(text);
  } catch (_error) {
    // Pages opened from a file may not have the clipboard API.
    const box = el('textarea');
    box.value = text;
    document.body.append(box);
    box.select();
    document.execCommand('copy');
    box.remove();
  }
  event.target.textContent = 'Copied';
  setTimeout(() => { event.target.textContent = 'Copy comments'; }, 1500);
});
document.getElementById('export').addEventListener('click', () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(comments(), null, 2)], { type: 'application/json' }));
  el('a', { href: url, download: 'joint-feedback.json' }).click();
  URL.revokeObjectURL(url);
});
document.getElementById('import').addEventListener('change', async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  for (const one of JSON.parse(await file.text()).joints) saved[one.id] = { decision: one.decision || '', notes: one.notes || '' };
  localStorage.setItem(KEY, JSON.stringify(saved));
  location.reload();
});
document.getElementById('clear').addEventListener('click', () => {
  if (!confirm('Clear every choice and note?')) return;
  localStorage.removeItem(KEY);
  location.reload();
});
</script>
</body>
</html>
"""


def joints_for_page(out, only=()):
    """Return each joint's record with its name and the paths of its pictures from `out`'s folder."""
    records = json.loads(MANIFEST.read_text())
    unknown = set(only) - {record["id"] for record in records}
    if unknown:
        raise SystemExit(f"no joint {sorted(unknown)} in {MANIFEST.relative_to(ROOT)}")
    names = json.loads(STRINGS.read_text())["joints"]["drawingTitles"]

    def sheet(joint_id):
        path = SHEETS / f"{joint_id}.md"
        return path.read_text() if path.exists() else ""

    def picture(relative):
        path = ASSETS / relative
        return Path(os.path.relpath(path, out.parent)).as_posix() if path.exists() else None

    return [{
        **record,
        "name": names.get(record["id"], record["id"]),
        "page": f"{SITE}{record['id']}/",
        "assembled": picture(f"joint-renders/{record['id']}-assembled.svg"),
        "exploded": picture(f"joint-renders/{record['id']}-exploded.svg") if record["exploded"] else None,
        "diagram": picture(f"joint-drawings/{record['id']}.svg"),
        "locked": "🦇" in sheet(record["id"]),
    } for record in records if not only or record["id"] in only]


def write_page(out=OUT, only=()):
    """Write the review page to `out` and return how many joints it shows."""
    joints = joints_for_page(out, only)
    out.parent.mkdir(parents=True, exist_ok=True)
    # "</" would end the script element the data sits in.
    data = json.dumps(joints, ensure_ascii=False).replace("</", "<\\/")
    out.write_text(PAGE.replace("__DATA__", data), encoding="utf-8")
    return len(joints)


def todo_lines(exported):
    """Return an exported comments file as lines: joints to modify, then to delete, then other notes, then counts."""
    joints = exported["joints"]
    lines = []
    for decision, heading in (("modify", "Modify"), ("delete", "Delete"), ("", "Notes without a choice"), ("keep", "Keep, with notes")):
        chosen = [joint for joint in joints if joint.get("decision", "") == decision
                  and (decision in ("modify", "delete") or joint.get("notes", "").strip())]
        if not chosen:
            continue
        lines.append(f"## {heading}")
        for joint in chosen:
            lines.append(f"- {joint['name']} ({joint['id']}, `{joint['function']}`)")
            lines.extend(f"    {line}" for line in joint.get("notes", "").strip().splitlines())
        lines.append("")
    counts = {decision: sum(joint.get("decision") == decision for joint in joints) for decision in DECISIONS}
    unreviewed = len(joints) - sum(counts.values())
    lines.append(", ".join(f"{count} {decision}" for decision, count in counts.items()) + f", {unreviewed} not reviewed")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", nargs="+", default=(), metavar="ID", help="show just these joints")
    parser.add_argument("--out", type=Path, default=OUT, help="where to write the page")
    parser.add_argument("--open", action="store_true", help="open the page in the browser")
    parser.add_argument("--read", type=Path, metavar="FILE", help="print an exported comments file as a to-do list")
    args = parser.parse_args()
    if args.read:
        print("\n".join(todo_lines(json.loads(args.read.read_text()))))
        return
    out = args.out.resolve()
    count = write_page(out, args.only)
    print(f"{count} joints: {out}")
    if args.open:
        webbrowser.open(out.as_uri())


if __name__ == "__main__":
    sys.exit(main())
