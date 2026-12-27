<!-- 🤖🤖🤖🤖🤖🤖 -->
# Kumiki skill

Teaches a coding agent to design woodworking and timber frames with
[kumiki](https://kumiki.build), an open-source Python CAD library with dozens of parametric joints:
mortise and tenon, dovetails, laps, scarfs and Japanese joints such as kanawa tsugi.

Ask for a shed, a workbench, a table or a single joint. The agent writes a short Python script and
gives back a picture, a cut list, and STL, OBJ, 3MF or STEP files.

## Install

```bash
npx skills add minimapletinytools/kumiki
```

In Claude Code:

```
/plugin marketplace add minimapletinytools/kumiki
/plugin install kumiki@kumiki
```

## What it runs

The skill is one file of instructions, [SKILL.md](SKILL.md). It has no hooks, scripts or servers.
Following it, the agent makes a Python virtual environment in your project and installs `kumiki`
from PyPI (Python 3.10 or newer), then writes and runs design scripts there.

## Licence

GPL-3.0-only, the same as [kumiki](https://github.com/minimapletinytools/kumiki).
