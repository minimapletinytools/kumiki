"""The code in the README, the website's llms.txt files and the kumiki skill runs, and names only current functions."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import kumiki
import kumiki.kigumi_at_home

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "website" / "public"
DOCS = [ROOT / "README.md", PUBLIC / "llms.txt", PUBLIC / "llms-full.txt",
        ROOT / "skills" / "kumiki" / "SKILL.md"]
# A script is a block that imports kumiki and builds a Frame, with nothing left out.
SCRIPTS = [
    pytest.param(block, id=f"{doc.name}-{index}")
    for doc in DOCS
    for index, block in enumerate(re.findall(r"^```python\n(.*?)^```", doc.read_text(encoding="utf-8"), re.S | re.M))
    if "from kumiki import *" in block and "Frame.from_joints" in block
    and "create_" in block and "..." not in block
]


@pytest.mark.parametrize("script", SCRIPTS)
def test_scripts_run_without_deprecated_calls(script, tmp_path):
    frames = re.findall(r"^@frame\ndef (\w+)", script, re.M)
    code = script + "".join(f"\nassert {name}().cut_timbers\n" for name in frames)
    path = tmp_path / "script.py"
    path.write_text(code, encoding="utf-8")
    run = subprocess.run([sys.executable, str(path)], cwd=tmp_path, capture_output=True, text=True,
                         env={**os.environ, "PYTHONPATH": str(ROOT)})
    assert run.returncode == 0, run.stderr
    assert "DeprecationWarning" not in run.stderr


@pytest.mark.parametrize("doc", DOCS, ids=lambda doc: doc.name)
def test_functions_named_are_current(doc):
    names = set(re.findall(r"(?<![\w.])((?:cut|create|join|attach|export|render)_\w*[a-z])\b(?!\*)", doc.read_text(encoding="utf-8")))
    for name in names:
        function = getattr(kumiki, name, None) or getattr(kumiki.kigumi_at_home, name, None)
        assert function is not None, f"{name} is not in kumiki"
        # `deprecated` also marks the function an old name wraps, so only the wrapper counts.
        assert not (hasattr(function, "__wrapped__") and hasattr(function, "__deprecated__")), f"{name} is deprecated"


def test_both_llms_txt_are_the_same():
    assert (PUBLIC / "llms.txt").read_bytes() == (PUBLIC / ".well-known" / "llms.txt").read_bytes()
