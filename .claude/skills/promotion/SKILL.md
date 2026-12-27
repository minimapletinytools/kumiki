---
name: promotion
description: where kumiki is listed and promoted, what each place shows, and how to submit or update it. Use when promoting kumiki, changing its tagline, topics or keywords, or adding a listing.
metadata:
  internal: true
---
<!-- 🤖🤖🤖🤖🤖🤖 -->

# Promotion

Every place kumiki is listed, what it shows there, and how to change it. The plan and its reasons are
in `.claude/plans/todo/promotion.md`; this file is the register.

## Rules

- Submitting to someone else's site or repo goes out under the maintainer's name. Show the exact text
  first and wait for a yes.
- The maintainer's own prose (README, About page, site copy) is theirs: propose wording, don't apply it.
- Facts to keep the same everywhere: licence GPL-3.0-only; Python 3.10 or newer; exports STL, OBJ, 3MF
  and STEP; Kigumi runs on macOS, Windows, VS Code, Cursor and the browser.
- Search terms to work in: woodworking CAD, timber framing CAD, timber frame design software,
  parametric joinery, open-source. Write "Kumiki CAD" where the bare name could mean the puzzles.
- The kumiki library has no MCP server, so don't list one as a feature of kumiki. The Kigumi app has
  one, and that is what goes in MCP registries.
- No fake reviews, mass-posted comments, or text hidden for AI.
- When a listing changes, update its row here, with the date.

## What we control

| Place | What it shows | Where it comes from | How to change |
|---|---|---|---|
| GitHub repo | Description, website, 20 topics | Repo settings | `gh repo edit --description`, `--add-topic`, `--remove-topic`. 20 topics is the limit |
| PyPI `kumiki` | Summary, keywords, classifiers, README | `pyproject.toml`, `README.md` | Changes with the next release (`bump-version` skill) |
| PyPI `kumiki-designs` | The same | The `kumiki-designs` repo | Tag `v<version>` there |
| VS Code Marketplace, Open VSX | Name, description, keywords, README | `kigumi/package.json`, `kigumi/README.md` | Next Kigumi release |
| kumiki.build titles and descriptions | Page titles, meta descriptions, guides | `website/src/i18n/en.json`, `ja.json` | Push to main deploys |
| kumiki.build structured data | WebSite, SoftwareApplication, SoftwareSourceCode, FAQ | `website/src/layouts/Layout.astro` | Push to main deploys |
| kumiki.build for agents | `llms.txt`, `llms-full.txt` | `website/public/` | Push to main deploys |
| kumiki.build sitemap | Pages and guides | `website/public/sitemap.xml`; joints are generated | Add a `<url>` for each new page, in both languages |
| Guides | One page per search we want to win | `guides.items` in the i18n files, `website/src/views/GuideDetail.astro` | Add the slug in both `[slug].astro` files, `Guides.astro`, `GuideDetail.astro` and the sitemap |
| Agent skill | `skills/kumiki/SKILL.md` | The repo | Merging to main publishes it. Raise `version` in `skills/kumiki/.claude-plugin/plugin.json` with every change to the skill: plugin users get the change only then |
| Claude Code marketplace | Plugin `kumiki` | `.claude-plugin/marketplace.json` | Merging to main publishes it |
| YouTube shorts | Playlist `PLWKU1B561fyM` | `shorts` skill | The maintainer uploads |
| Community | GitHub Discussions, Discord | | |

GitHub topics as of 2026-12-27: `woodworking` `woodwork` `woodworking-cad` `woodworking-software`
`timber-framing` `timber-frame` `timber-frame-design` `carpentry` `joinery` `japanese-joinery`
`furniture-design` `cad` `cad-software` `parametric-cad` `code-cad` `3d-modeling` `ai-agents`
`agent-skills` `programmatic-cad` `python`.

## Listings on other sites

| Place | Status | What we submit | How |
|---|---|---|---|
| skills.sh | Listed 2026-12-27, at `skills.sh/minimapletinytools/kumiki` | Nothing: it reads `skills/kumiki/SKILL.md` | It lists a repo once someone runs `npx skills add minimapletinytools/kumiki`. Installs set the rank |
| Anthropic plugin directory | Not submitted. Files are in PR #439 | `skills/kumiki/`: `.claude-plugin/plugin.json`, `README.md`, `icon.png` | The maintainer, on a paid Claude plan: claude.ai/directory/manage → Submit new → Plugin bundle, path `skills/kumiki`. Check first with `claude plugin validate ./skills/kumiki --profile directory --strict`. The name can't change afterwards. Bump `version` in `plugin.json` to ship a changed skill |
| `mlightcad/awesome-cad` | Drafted, not sent | An entry under "Code-Driven / Scriptable CAD", in the format of its Contributing section | Pull request. It prefers projects over 100 stars |
| `mlightcad/awesome-cad-agent` | Drafted, not sent | An entry under "CAD Agent Skills", leading with the skill and its install line | Pull request |
| `shvyac/awesome-cad-cae` | Drafted, not sent | An entry under "CAD kernels & scripting", in `README.md` and `README.ja.md` | Pull request |
| Official MCP Registry (registry.modelcontextprotocol.io) | Not submitted | Kigumi's MCP server, as the `server.json` below: metadata only, since the server runs inside the app and has no package or public URL | The maintainer: `mcp-publisher login github`, then `mcp-publisher publish`. The GitHub login owns the `io.github.minimapletinytools/` names |
| Glama (glama.ai/mcp/servers) | Not submitted | The repo | "Add Server" on its directory page. Not checked further |
| `punkpeye/awesome-mcp-servers` | Not submitted | One line under "Architecture & Design", marked as a local service | Pull request. It asks for a link to the Glama listing, so Glama comes first |
| Google Search Console | Verified for kumiki.build | Sitemap | The maintainer's account |
| Printables, MakerWorld | Planned | Printable joint models, each linking to its code and its page on kumiki.build | The maintainer uploads |
| Hugging Face | Pinned | Woodworking benchmark prompts and scoring, as a dataset | |
| Show HN, woodworking forums | Later, after the skill is listed | The story: an agent designed it, and someone built it | The maintainer posts |

## Decided against

- `Tzenoglio10/awesome-woodwork`: it has never merged a pull request.
- A standalone MCP server for the kumiki library: agents use the library directly.
- mcp.so: it charges for a listing.
- MCPB bundles: the format launches a command and has no way to point at the app's local server.

## Entry text

The entry for `mlightcad/awesome-cad`. Reuse its facts for the other lists, in each list's format.

```markdown
#### Kumiki [![GitHub Stars](https://img.shields.io/github/stars/minimapletinytools/kumiki?style=social)](https://github.com/minimapletinytools/kumiki)

<https://github.com/minimapletinytools/kumiki>
Website: <https://kumiki.build>

A Python programmatic CAD library for **timber framing and woodworking**, where the building blocks are timbers and parametric joints rather than generic solids.

**Key Features**

-   Dozens of parametric joints: mortise and tenon, dovetails, laps, scarfs and Japanese joinery
-   Mesh-based CSG (Manifold); exports STL, OBJ, 3MF and STEP
-   Cut lists, dimensioned shop drawings and a solved assembly order
-   Kigumi viewer for macOS, Windows, VS Code and the browser
-   Agent skill for AI coding agents
-   GPL-3.0
```

The `server.json` for the official MCP Registry. `version` is Kigumi's; `description` may be at most
100 characters.

```json
{
  "$schema": "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json",
  "name": "io.github.minimapletinytools/kigumi",
  "description": "Kigumi, a timber framing CAD app: agents build, view and measure kumiki designs in it.",
  "repository": { "url": "https://github.com/minimapletinytools/kumiki", "source": "github" },
  "version": "0.9.25",
  "websiteUrl": "https://github.com/minimapletinytools/kumiki#connecting-your-agent-to-the-kigumi-mcp"
}
```

## Is it working?

Each month, repeat the searches in the plan's table and ask Claude, ChatGPT and Gemini the same
questions with no mention of kumiki. Note PyPI downloads, GitHub stars and the skill's installs on
skills.sh in the plan.
