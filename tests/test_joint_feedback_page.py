import json

from tools.joint_feedback_page import MANIFEST, todo_lines, write_page


def test_page_shows_every_joint_with_its_pictures(tmp_path):
    out = tmp_path / "review" / "index.html"
    count = write_page(out)
    assert count == len(json.loads(MANIFEST.read_text()))
    page = out.read_text(encoding="utf-8")
    data = json.loads(page.split('<script id="data" type="application/json">')[1].split("</script>")[0].replace("<\\/", "</"))
    for joint in data:
        assert (out.parent / joint["assembled"]).exists()
        assert joint["diagram"] is None or (out.parent / joint["diagram"]).exists()


def test_todo_lists_joints_to_change_with_their_notes():
    lines = todo_lines({"joints": [
        {"id": "cog", "name": "Cog", "function": "cut_cog", "decision": "modify", "notes": "turn it\nmore"},
        {"id": "nuki", "name": "Nuki", "function": "cut_nuki", "decision": "keep", "notes": ""},
        {"id": "lap", "name": "Lap", "function": "cut_lap", "decision": "", "notes": ""},
    ]})
    assert lines == ["## Modify", "- Cog (cog, `cut_cog`)", "    turn it", "    more", "", "1 keep, 1 modify, 0 delete, 1 not reviewed"]
