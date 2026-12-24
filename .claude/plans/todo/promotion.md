<!-- 🤖🤖🤖🤖🤖🤖 -->
# Promotion plan

Someone looking for a way to design woodworking or a timber frame should find kumiki, and so should
their agent. Agents should see it as a Python library they can use directly, with no app.

## Where it stands (December 2026)

One web search for each kind of query:

| Query | Kumiki |
|---|---|
| Python library for timber frame joinery | First |
| Programmatic CAD for woodworking | Near the top |
| Design a shed or pergola with AI | Not found |
| Design a table or workbench with AI | Not found |
| Woodworking with Claude or ChatGPT | Not found |
| Free software to design a cabin | Not found |
| Kanawa tsugi 3D model | Not found |

## Now

### 1. Agent skill
`skills/kumiki/`, installed with `npx skills add minimapletinytools/kumiki`, or in Claude Code with
`/plugin install kumiki --marketplace minimapletinytools/kumiki`. Merging to main publishes it.

- [x] First version
- [ ] Install it once with `npx skills add`, which is how skills.sh comes to list it
- [ ] Try it again with a fresh agent and three requests: a workbench, a garden shed, a Japanese joint
- [ ] Add a manifest, README and icon for Anthropic's plugin directory. The name can't change afterwards, and the icon is only read the first time
- [ ] Submit it to the directory, from the maintainer's account
- [ ] Look at the other skill directories

### 2. Cut lists
- [x] `create_rough_cut_list`: rough sizes, with lengths that include tenons
- [ ] Decide what comes next: trimming allowance, pegs and wedges, board feet, fitting pieces to stock lengths, CSV
- [ ] Show it in Kigumi
- [ ] A cut list page on the website

### 3. Printable joints
Free models on Printables and MakerWorld, each linking to its code and its page on kumiki.build.

- [ ] Pick the first five. Suggested: kanawa tsugi, gooseneck, half-blind dovetail, keyed mitered lap, tusked tenon
- [ ] Export each with print clearance, at `scale=1000`
- [ ] Test print for fit
- [ ] Pictures and descriptions, then upload from the maintainer's account

## Pinned

### 4. Woodworking benchmark for AI
About 20 prompts, such as "a pegged workbench", each built with kumiki, CadQuery and OpenSCAD, then
scored. Publish the results even where kumiki loses.

- Prompts and scoring go on Hugging Face as a dataset. Its leaderboards are in beta, and you ask to be added
- The results table goes on kumiki.build, and the two link to each other
- To decide: how to score. Does it run, do parts overlap, do the joints fit, does it match the request?

### 5. Design gallery
50 to 100 designs, each with its prompt, picture, code and downloads. It gets its own repo, which the
maintainer will make.

### 6. Other tools' formats
Export to Fusion and FreeCAD files, then a guide for each.

## Later

- **Launch post** (Show HN and woodworking forums). The story: an agent designed it, and someone built it. Best after the skill is listed.
- **Pages for the searches where kumiki is missing** in the table above.
- **Ask lists of woodworking software to include kumiki.**

## Decided against

- **A standalone MCP server.** Agents use the library directly.
- **Fake reviews, mass-posted comments, or hidden text aimed at AI.**

## Is it working?

Repeat the searches above each month, and ask Claude, ChatGPT and Gemini the same questions with no
mention of kumiki. Also note PyPI downloads, GitHub stars and skill installs.

| Date | Searches that find kumiki | GitHub stars |
|---|---|---|
| Dec 2026 | 2 of 7 | 26 |

## Open questions

- Thicker default pegs? `use_peg=True` gives 0.22" in a 4x4, and it is the first thing the skill's example shows.
- Should STL export write millimeters by default? It writes meters now, so a slicer opens a 4 ft beam at about 1.2 mm.
