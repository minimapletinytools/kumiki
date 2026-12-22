"""Check that every joint on the website's joints page is complete.

Run with python -m tools.check_joint_docs. Each joint needs its entry in tools/render_joint_catalog.py, its record
in website/src/data/joints.json, its renders and diagram under docs/assets/, its name and description in
website/src/i18n/en.json and ja.json, and its fact sheet in joints/, with joints/INDEX.md written from the sheets. Exits 1 on any problem; notes don't fail it.
"""

import json
import subprocess
import sys

from tools import joint_sheets
from tools.render_joint_catalog import ENTRIES, MANIFEST, RENDERS, ROOT, describe

DRAWINGS = ROOT / "docs/assets/joint-drawings"
I18N = ROOT / "website/src/i18n"


def published_ids():
    """Return the ids in origin/main's manifest, or an empty set when git can't say."""
    shown = subprocess.run(["git", "show", f"origin/main:{MANIFEST.relative_to(ROOT).as_posix()}"],
                           cwd=ROOT, capture_output=True, text=True)
    return {record["id"] for record in json.loads(shown.stdout)} if shown.returncode == 0 else set()


def check():
    """Return (problems, notes) as lists of lines."""
    problems, notes = [], []
    records = {record["id"]: record for record in json.loads(MANIFEST.read_text())}
    entries = {entry.id: entry for entry in ENTRIES}
    for missing in sorted(set(entries) - set(records)):
        problems.append(f"{missing}: in ENTRIES but not in joints.json; run python -m tools.render_joint_catalog --only {missing}")
    for extra in sorted(set(records) - set(entries)):
        problems.append(f"{extra}: in joints.json but not in ENTRIES")

    expected_renders = set()
    for joint_id, record in records.items():
        expected_renders.add(f"{joint_id}-assembled.svg")
        if record["exploded"]:
            expected_renders.add(f"{joint_id}-exploded.svg")
        if not (DRAWINGS / f"{joint_id}.svg").exists():
            problems.append(f"{joint_id}: no diagram docs/assets/joint-drawings/{joint_id}.svg")
    found_renders = {path.name for path in RENDERS.glob("*.svg")}
    for missing in sorted(expected_renders - found_renders):
        problems.append(f"{missing}: render missing from docs/assets/joint-renders/")
    for extra in sorted(found_renders - expected_renders):
        problems.append(f"{extra}: render of no joint in joints.json")
    for extra in sorted({path.stem for path in DRAWINGS.glob("*.svg")} - set(records)):
        problems.append(f"{extra}: diagram of no joint in joints.json")

    for joint_id in sorted(entries):
        sheet = joint_sheets.sheet_for_page(joint_id)
        if sheet is None:
            problems.append(f"{joint_id}: no fact sheet in joints/ lists it under pages")
        elif entries[joint_id].function not in (joint_sheets.read_sheet(sheet)[0].get("methods") or []):
            problems.append(f"{joint_id}: joints/{sheet}.md doesn't list {entries[joint_id].function}, the function on its page, under methods")
    for sheet in joint_sheets.sheet_ids():
        pages = joint_sheets.read_sheet(sheet)[0].get("pages") or []
        for extra in sorted(set(pages) - set(entries)):
            problems.append(f"{sheet}: page {extra} is not in ENTRIES")
        if not pages:
            notes.append(f"{sheet}: fact sheet of a joint with no page")
    problems.extend(joint_sheets.check())
    if not joint_sheets.INDEX.exists() or joint_sheets.INDEX.read_text() != joint_sheets.index():
        problems.append("joints/INDEX.md is out of date; run python -m tools.joint_sheets")

    for language in ("en", "ja"):
        joints = json.loads((I18N / f"{language}.json").read_text())["joints"]
        catalog = joints["catalog"]
        for joint_id, record in records.items():
            if not joints["drawingTitles"].get(joint_id):
                problems.append(f"{joint_id}: no name in {language}.json (joints.drawingTitles)")
            if not catalog["descriptions"].get(joint_id):
                problems.append(f"{joint_id}: no description in {language}.json (joints.catalog.descriptions)")
            if record["family"] not in catalog["families"]:
                problems.append(f"{joint_id}: family {record['family']} not in {language}.json (joints.catalog.families)")
            if record["arrangement"] not in catalog["arrangements"]:
                problems.append(f"{joint_id}: arrangement {record['arrangement']} not in {language}.json (joints.catalog.arrangements)")

    for joint_id in sorted(set(entries) & set(records)):
        record = records[joint_id]
        try:
            current = describe(entries[joint_id], record["exploded"])
        except (ValueError, AttributeError) as error:
            problems.append(f"{joint_id}: {error}")
            continue
        for key in current:
            if current[key] == record.get(key):
                continue
            line = f"{joint_id}: {key} in joints.json is out of date; run python -m tools.render_joint_catalog --only {joint_id}"
            # A source link's line number moves with any edit above the function.
            (notes if key == "source" else problems).append(line)

    for gone in sorted(published_ids() - set(records)):
        notes.append(f"{gone}: on origin/main but not here; its page and /joints/img/{gone}-*.jpg addresses will stop working")
    return problems, notes


def main():
    problems, notes = check()
    for line in notes:
        print(f"note: {line}")
    for line in problems:
        print(f"problem: {line}")
    print(f"{len(problems)} problem(s), {len(notes)} note(s)")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
