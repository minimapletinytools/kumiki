<!-- 🤖🤖🤖🤖🤖🤖 -->
# Kumiki skill

Teaches a coding agent to design woodworking and timber frames with
[kumiki](https://kumiki.build), an open-source Python CAD library with dozens of parametric joints:
mortise and tenon, dovetails, laps, scarfs and Japanese joints such as kanawa tsugi.

Ask for a shed, a workbench, a table or a single joint. The agent writes a short Python script and
gives back a picture, a cut list, and STL, OBJ, 3MF or STEP files.

## What it runs

The skill is one file of instructions, [SKILL.md](SKILL.md). It has no hooks, scripts or servers, and
it sends nothing anywhere.

Following it, the agent:

- makes a Python virtual environment (`.venv`) in your project folder, and nowhere else;
- installs [`kumiki`](https://pypi.org/project/kumiki/) from PyPI into it, with matplotlib for
  pictures. kumiki is the open-source library this skill is about, published from
  [this repository](https://github.com/minimapletinytools/kumiki) by the same maintainer;
- reads the documentation that ships inside that package, so it matches the installed version;
- writes and runs design scripts in your project.

Two more packages are installed only if you ask for what they give: `cadquery-ocp` for STEP files,
and [`kumiki-designs`](https://pypi.org/project/kumiki-designs/) for more example designs.

## Licence

GPL-3.0-only, the same as [kumiki](https://github.com/minimapletinytools/kumiki).
