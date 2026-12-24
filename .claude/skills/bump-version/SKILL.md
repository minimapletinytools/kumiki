---
name: bump-version
description: Bump version for kumiki and/or kigumi, commit to main, create release tags, and push.
metadata:
  internal: true
---
<!-- 🧑🧑🧑🧑🧑🤖 -->

# Bump Version Skill

Use this skill when asked to bump version(s) for kumiki and/or kigumi and publish git tags.

## Defaults

- Target: both projects unless user specifies one.
- Bump type: `patch` unless user specifies `minor` or `major`.
- Branch: `main`.
- Tag format:
  - kumiki: `kumiki-v<version>`
  - kigumi: `kigumi-v<version>`

## Version coupling rule

**kumiki and kigumi must share the same major.minor version at all times.**
kigumi enforces this at runtime and will refuse to start if they diverge.

- Patch bumps (`0.3.1`, `0.3.2`, …) are independent — only bump the project that changed.
- **Minor (or major) bumps must always bump both projects together to the same major.minor.**
  This is required whenever kumiki introduces a breaking API change that kigumi depends on.
- When the user says "breaking change" or asks for a `minor`/`major` bump, always target `both`.
- When a kigumi patch needs something added in a kumiki patch, set `kumikiMinimum` in `kigumi/package.json` to that kumiki version (release kumiki first). kigumi upgrades an older kumiki in the same major.minor on open. Drop the field on a minor bump.

## Inputs

- `target`: `kumiki`, `kigumi`, or `both`
- `bump`: `patch` | `minor` | `major` (default `patch`)
- `explicit_version`: optional exact version string (e.g. `0.3.0`) — when set, skip the bump arithmetic and write this version directly. Requires `target=both` if used for a minor/major sync.

## Mandatory behavior

1. Ensure clean working tree before bumping:
   - `git status --porcelain`
   - If dirty, stop and ask user how to proceed. One way that leaves their checkout alone:
     release from a clean worktree of `origin/main` (`git worktree add --detach <dir> origin/main`),
     then push its commit with `git push origin HEAD:main`.
2. Sync local `main`:
   - `git checkout main`
   - `git pull --ff-only`
3. Apply requested bump.
4. If `minor`/`major`: update hardcoded kumiki version fixtures in kigumi tests (see below).
5. Run the pre-release checks (see below). Every bump, every target. If one fails, stop and
   tell the user; do not tag.
6. Update `CHANGELOG.md` (see below).
7. Commit on `main`.
8. Create tag(s).
9. Push commit and tag(s) to origin.

## Exact bump logic

If `explicit_version` is provided, use it directly instead of running bump arithmetic.

### kumiki

Files to update:

- `pyproject.toml` field `project.version`
- `kumiki/__init__.py` field `__version__`

Suggested command:

```bash
python3 - <<'PY'
import re
from pathlib import Path

bump = "patch"          # replace at runtime, or set new = "X.Y.Z" directly
explicit = ""           # replace with explicit_version if provided

pyproject = Path("pyproject.toml")
text = pyproject.read_text(encoding="utf-8")
m = re.search(r'(?m)^version = "([^"]+)"$', text)
current = m.group(1)
if explicit:
    new = explicit
else:
    major, minor, patch = map(int, current.split("."))
    if bump == "major":
        major, minor, patch = major + 1, 0, 0
    elif bump == "minor":
        minor, patch = minor + 1, 0
    else:
        patch += 1
    new = f"{major}.{minor}.{patch}"
text = re.sub(r'(?m)^version = "[^"]+"$', f'version = "{new}"', text, count=1)
pyproject.write_text(text, encoding="utf-8")

init_py = Path("kumiki/__init__.py")
init_text = init_py.read_text(encoding="utf-8")
init_text = re.sub(r'(?m)^__version__\s*=\s*"[^"]+"$', f'__version__ = "{new}"', init_text, count=1)
init_py.write_text(init_text, encoding="utf-8")
print(new)
PY
```

Tag: `kumiki-v<new_version>`

### kigumi

File to update:

- `kigumi/package.json` field `version`

Suggested command:

```bash
node - <<'NODE'
const fs = require('fs');
const p = 'kigumi/package.json';
const bump = 'patch'; // replace at runtime
const explicit = '';   // replace with explicit_version if provided
const pkg = JSON.parse(fs.readFileSync(p, 'utf8'));
let newVersion;
if (explicit) {
  newVersion = explicit;
} else {
  let [major, minor, patch] = pkg.version.split('.').map(Number);
  if (bump === 'major') {
    major += 1; minor = 0; patch = 0;
  } else if (bump === 'minor') {
    minor += 1; patch = 0;
  } else {
    patch += 1;
  }
  newVersion = `${major}.${minor}.${patch}`;
}
pkg.version = newVersion;
fs.writeFileSync(p, `${JSON.stringify(pkg, null, 2)}\n`, 'utf8');
console.log(pkg.version);
NODE
```

Tag: `kigumi-v<new_version>`

## Pre-release checks

Each of these has let a broken release out before.

1. **Python 3.13 venv.** kigumi builds user venvs with 3.13 (`VENV_PYTHON_VERSION` in
   `kigumi/python-toolchain.js`), and `.python-version` pins dev to the same. Confirm
   `.venv/bin/python --version` says 3.13; `uv sync --group dev` rebuilds it if not. kumiki
   0.7.0 shipped unimportable on 3.11+ because dev and CI were on 3.10.
2. **Both test suites, locally:**
   ```bash
   .venv/bin/python -m pytest -q tests
   cd kigumi && npm run test:unit
   ```
   The kigumi runner tests need the repo-root `.venv`; without it they time out rather than
   fail clearly. The kigumi suite includes the check that the starter frame copy in
   `project-initializer.js` matches `patterns/structures/my_cute_frame.py` -- kigumi 0.7.0 wrote
   a stale copy into every new project. If it fails, regenerate the copy from the pattern file.
3. **Import the built wheel** (kumiki releases), from outside the checkout so the source tree
   is not what gets imported:
   ```bash
   rm -rf dist && uv build -q
   WHEEL=$(ls "$PWD"/dist/*.whl); cd "$(mktemp -d)"
   for py in 3.10 3.13; do
     uv run --isolated --no-project --python "$py" --with "$WHEEL" python -c "import kumiki"
   done
   ```
4. **Patch bumps: the new kigumi must run on every kumiki it accepts.** A patch release of
   kigumi accepts `kumiki~=X.Y.0`, upgrading to `kumikiMinimum` when it is set, so its
   `runner.py` must not import anything the oldest kumiki it runs on lacks: `kumikiMinimum`'s
   tag if set, else `kumiki-vX.Y.0`. Check every `from kumiki... import` in `kigumi/runner.py`,
   including the ones inside functions, against `git archive <that tag> kumiki`. If names are
   missing, release kumiki too (a patch, if what's missing was added in this `X.Y`) and set
   `kumikiMinimum` to it; tell the user why kumiki is in the release. kigumi 0.9.13 needed this:
   its runner imported `kumiki.drawings.xray` and others not yet in any kumiki release.
5. **CI on `main` is green** for the commit being released: `gh run list --branch main --limit 5`.
   Name any failure that already existed before this release rather than blocking on it.

## Minor/major bumps: update hardcoded version fixtures in kigumi tests

**When bumping `minor` or `major` (i.e. the shared major.minor changes), kigumi's
`installOrUpdateKumiki` version-coupling check will reject any test fixture that hardcodes a
kumiki version from the *old* major.minor line.** This has caused CI failures before (kigumi
0.4.0 release: tests mocked a `python -c ... m.version("kumiki")` response of `0.3.2`/`0.3.0`,
which failed the coupling check against the new `0.4` line).

Before committing, on any `minor`/`major` bump, grep for the **old** major.minor line across
the whole test directory — not just near the mock:

```bash
OLD="0.5"   # the major.minor being replaced
grep -rn "\b${OLD}\.[0-9]\+" kigumi/__tests__/
```

Do NOT use `grep "m\.version(\"kumiki\")" -A3` on its own. That was the instruction here
until the 0.6.0 release, and it finds only half of what needs changing: the mocked
`createMockChildProcess({ stdoutText: '<version>\n' })` responses that follow a
`snippet.includes('m.version("kumiki")')` check. The **assertions** on those same versions sit
further down the same test, well outside a 3-line window —

```js
expect(initResult.kumikiVersion).toBe('0.5.0');     // ~8 lines below the mock
expect(updateResult.kumikiVersion).toBe('0.5.1');   // ~19 lines below
```

— so the mocks get bumped, the expectations do not, and the suite fails. Grepping the old
major.minor catches both, and anything else keyed to it.

Any version whose major.minor doesn't match the **new** kumiki version must move to the new
line (e.g. `0.3.2` → `0.4.0`), preserving relative ordering where a test asserts an upgrade
from one version to a later one (e.g. `0.5.0` → `0.5.1` becomes `0.6.0` → `0.6.1`, not both the
same value — the test is specifically checking that an upgrade path works, and collapsing them
makes it pass while testing nothing).

This has bitten twice: the 0.4.0 release (mocked `0.3.2`/`0.3.0` failed the coupling check
against the new `0.4` line) and the 0.6.0 release (mocks updated, assertions missed). Both were
caught by the mandated test run below rather than by the grep, which is the point of running it.

After editing, run the kigumi unit tests locally before committing:

```bash
cd kigumi && npm run test:unit
```

This check is a no-op (nothing to change) for patch-only bumps, since patch bumps don't change
the major.minor line the coupling check keys off of.

## Updating CHANGELOG.md

`CHANGELOG.md` follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). One shared
changelog covers both projects; each release entry has `### kumiki` / `### kigumi`
subsections (omit whichever project wasn't part of this release).

1. Find the baseline to diff from — the most recent existing tag of either project:
   ```bash
   git tag --list 'kumiki-v*' 'kigumi-v*' --sort=-creatordate | head -1
   ```
2. Review what changed since that tag, scoped to each project's directory:
   ```bash
   git log --oneline <last_tag>..HEAD -- kumiki/ tests/ patterns/
   git log --oneline <last_tag>..HEAD -- kigumi/
   ```
3. Read the current `[Unreleased]` section in `CHANGELOG.md`. The user may have already hand-written
   entries there for important changes — do not duplicate anything already listed. Summarize only
   what's *not* already covered.
4. Write a **concise** summary using Keep a Changelog subheadings as needed (`Added`, `Changed`,
   `Fixed`, `Removed`, `Deprecated`, `Security`). It's fine to omit minor/internal changes — capture
   the major points: new features, notable fixes, and especially breaking changes.
   - **Breaking changes are mandatory to document.** For any breaking API change, add a short
     migration note (old call → new call, or what to rename/replace) directly under the entry.
5. Rewrite `CHANGELOG.md`:
   - Move the (now-filled-in) `[Unreleased]` content into a new dated section: `## [X.Y.Z] - YYYY-MM-DD`
     (use today's date). If both projects bumped to different versions in a patch-only release,
     title the section after whichever bump is the "headline" one, or use both, e.g.
     `## [kumiki 0.3.7 / kigumi 0.3.6] - YYYY-MM-DD` — use judgment; most releases bump both to the
     same version and a single version number in the header is fine.
   - Insert a fresh, empty `## [Unreleased]` section above it (just the heading, no subheadings —
     add those only when something is actually added there).

## Commit and tag

Single commit message when both are bumped:

- `Release kumiki vX.Y.Z and kigumi vA.B.C`

Single-target messages:

- `Release kumiki vX.Y.Z`
- `Release kigumi vA.B.C`

Commands:

```bash
git add pyproject.toml kumiki/__init__.py kigumi/package.json CHANGELOG.md
# also add kigumi/__tests__/project-initializer.test.js (or wherever fixtures were updated) if this was a minor/major bump
git commit -m "<message>"
git tag -a "kumiki-vX.Y.Z" -m "Release kumiki vX.Y.Z"
git tag -a "kigumi-vA.B.C" -m "Release kigumi vA.B.C"
git push origin main
git push origin <tag1> <tag2>
```

Only create/push relevant tag(s) for selected targets.

## Validation

- `git show --name-only --stat HEAD`
- `git tag --list 'kumiki-v*' 'kigumi-v*' --sort=-creatordate | head`

Do not trigger publishing in this skill. Pushing the tags is sufficient — `release.yml` triggers automatically on tag push and routes jobs by tag prefix (kumiki-v* → kumiki jobs, kigumi-v* → kigumi jobs). Do NOT manually dispatch the workflow after pushing tags; doing so duplicates the publish step and causes a failure.
