"""Read and check the joint fact sheets in joints/, and write their table, joints/INDEX.md.

Run with python -m tools.joint_sheets to rewrite the table. joints/README.md says what a sheet holds.
"""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
SHEETS = ROOT / "joints"
INDEX = SHEETS / "INDEX.md"
NOT_SHEETS = {"README", "INDEX"}

TAGS = {"japanese", "western", "chinese", "furniture", "timber framing"}
VISUAL_TRAITS = {
    "no exposed end grain",
    "minimal exposed end grain",
    "minimal cuts on 2 adjacent faces",
    "minimal cuts on 1 face",
}
RATINGS = {"none", "low", "mid", "high"}
AXES = {"one", "both"}
# Loads rated with a rating alone, and loads rated with a rating and how many axes it holds on.
RESISTS = ("tension", "compression", "twist")
RESISTS_BY_AXIS = ("shear", "bending")
FIELDS = {"names", "tags", "common_usages", "resists", "visual_traits", "related"}


def sheet_ids():
    """Return the id of every sheet, sorted."""
    return sorted(path.stem for path in SHEETS.glob("*.md") if path.stem not in NOT_SHEETS)


def read_sheet(joint_id):
    """Return (fields, body) of a sheet: its front matter as a dict, and the Markdown after it."""
    text = (SHEETS / f"{joint_id}.md").read_text()
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not match:
        return {}, text
    return yaml.safe_load(match.group(1)) or {}, match.group(2)


def title(joint_id):
    """Return the sheet's heading: the joint's name in the language it comes from."""
    found = re.search(r"^# (.+)$", read_sheet(joint_id)[1], re.M)
    return found.group(1) if found else joint_id


def japanese_name(joint_id):
    """Return {"romaji", "kanji"} for the first Japanese name of a joint tagged japanese, else None."""
    fields, _body = read_sheet(joint_id)
    names = (fields.get("names") or {}).get("ja") or []
    if "japanese" not in (fields.get("tags") or []) or not names:
        return None
    return {"romaji": names[0]["romanized"], "kanji": names[0].get("native")}


def check():
    """Return a line for each thing wrong in a sheet's front matter."""
    problems = []
    ids = set(sheet_ids())
    for joint_id in sorted(ids):
        try:
            fields, _body = read_sheet(joint_id)
        except yaml.YAMLError as error:
            problems.append(f"{joint_id}: front matter is not YAML: {error}")
            continue
        for missing in sorted(FIELDS - set(fields)):
            problems.append(f"{joint_id}: no {missing} in the front matter")
        for extra in sorted(set(fields) - FIELDS):
            problems.append(f"{joint_id}: unknown field {extra}")
        for language, names in (fields.get("names") or {}).items():
            for name in names or []:
                # A name not in Latin script is written as its romanization and its native spelling.
                if not isinstance(name, str) and not (isinstance(name, dict) and name.get("romanized") and set(name) <= {"romanized", "native"}):
                    problems.append(f"{joint_id}: names.{language} entry {name!r} is neither text nor {{romanized, native}}")
        for tag in sorted(set(fields.get("tags") or []) - TAGS):
            problems.append(f"{joint_id}: tag {tag!r} is not in TAGS (tools/joint_sheets.py)")
        for trait in sorted(set(fields.get("visual_traits") or []) - VISUAL_TRAITS):
            problems.append(f"{joint_id}: visual trait {trait!r} is not in VISUAL_TRAITS (tools/joint_sheets.py)")
        resists = fields.get("resists") or {}
        for extra in sorted(set(resists) - set(RESISTS) - set(RESISTS_BY_AXIS)):
            problems.append(f"{joint_id}: resists.{extra} is not a load")
        for load in RESISTS:
            if resists.get(load) not in RATINGS | {None}:
                problems.append(f"{joint_id}: resists.{load} is {resists[load]!r}, not one of {sorted(RATINGS)}")
        for load in RESISTS_BY_AXIS:
            by_axis = resists.get(load) or {}
            if by_axis.get("rating") not in RATINGS | {None}:
                problems.append(f"{joint_id}: resists.{load}.rating is {by_axis['rating']!r}, not one of {sorted(RATINGS)}")
            if by_axis.get("axes") not in AXES | {None}:
                problems.append(f"{joint_id}: resists.{load}.axes is {by_axis['axes']!r}, not one of {sorted(AXES)}")
        for other in fields.get("related") or []:
            if other not in ids:
                problems.append(f"{joint_id}: related joint {other} has no sheet")
    return problems


def _other_names(fields):
    """Return every name in the front matter as one line, grouped by language."""
    groups = []
    for language, names in (fields.get("names") or {}).items():
        shown = [name if isinstance(name, str) else " ".join(filter(None, (name["romanized"], name.get("native")))) for name in names or []]
        if shown:
            groups.append(f"{language}: " + ", ".join(shown))
    return "; ".join(groups)


def _resists(fields):
    """Return the rated loads as one line, e.g. "tension high, shear mid (both)"."""
    resists = fields.get("resists") or {}
    parts = [f"{load} {resists[load]}" for load in RESISTS if resists.get(load)]
    for load in RESISTS_BY_AXIS:
        by_axis = resists.get(load) or {}
        if by_axis.get("rating"):
            parts.append(f"{load} {by_axis['rating']}" + (f" ({by_axis['axes']})" if by_axis.get("axes") else ""))
    return ", ".join(parts)


def index():
    """Return the text of joints/INDEX.md: one table row per sheet."""
    from tools.render_joint_catalog import ENTRIES

    entries = {entry.id: entry for entry in ENTRIES}
    rows = [
        "<!-- 🤖🤖🤖🤖🤖🤖 -->",
        "# Joints",
        "",
        "Written by `python -m tools.joint_sheets` from the sheets in this folder; edit a sheet, not this table.",
        "",
        "| Joint | Other names | Arrangement | Family | Tags | Common usages | Resists | Visual traits | Related | Stories |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for joint_id in sheet_ids():
        fields, body = read_sheet(joint_id)
        entry = entries.get(joint_id)
        cells = [
            f"[{title(joint_id)}]({joint_id}.md)",
            _other_names(fields),
            entry.arrangement if entry else "",
            f"{entry.family} ({entry.kind})" if entry else "",
            ", ".join(fields.get("tags") or []),
            ", ".join(fields.get("common_usages") or []),
            _resists(fields),
            ", ".join(fields.get("visual_traits") or []),
            ", ".join(f"[{other}]({other}.md)" for other in fields.get("related") or []),
            ", ".join(re.findall(r"^## Story: (.+)$", body, re.M)),
        ]
        rows.append("| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |")
    return "\n".join(rows) + "\n"


if __name__ == "__main__":
    INDEX.write_text(index())
    print(f"wrote {INDEX.relative_to(ROOT)}")
