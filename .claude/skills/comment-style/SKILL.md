---
name: comment-style
description: Style rules for code comments, docstrings, commit messages, and READMEs. Use whenever writing or editing code that contains comments, or writing any documentation, in any language.
metadata:
  internal: true
---

# Commenting and documentation style

Write comments the way you would explain the line to a colleague looking over
your shoulder: say what the code does, in plain order, with the code as the
actor.

## Say what the code does, not what is true of the system

The most common failure is the comment phrased as a law about some abstract
thing, in the passive voice, with nobody doing anything.

| Indirect | Direct |
| --- | --- |
| A rule that answers `Snag` is not asked again with the same pins. | Skip rules that already returned `Snag` for these pins. |
| Entries older than the TTL are considered stale. | Drop entries older than the TTL. |
| The buffer is guaranteed to be non-empty at this point. | `fill()` above always writes at least one byte. |
| Retries are not performed for 4xx responses. | Don't retry 4xx: the request itself is wrong. |
| It should be noted that the lock must be held. | Caller must hold `mu`. |

To convert an indirect comment:

1. **Find the actor.** Usually it is this code ("skip", "drop", "retry") or the
   caller ("caller must..."). Make it the subject. Start with an imperative
   verb when the actor is the code.
2. **Name the action that happens**, not the thing that doesn't. "Skip X"
   rather than "X is not processed". Keep a negative only when the surprise
   is the absence ("Don't retry 4xx").
3. **Be specific to this spot.** "these pins", "`fill()` above", rather than
   "a rule", "the system", "at this point".
4. **Add the reason if it is not obvious**, after a colon or dash, in a few
   words. If there is no reason worth giving and the code already says the
   what, delete the comment.

## State the fact, don't lead the reader to it

In prose documentation, say what the things are and what happens, in one
sentence. Don't build up to it by re-explaining a neighbouring concept,
giving a term a voice, or deriving the outcome from an abstract property.

Indirect:

> A snag says "not this way" and the engine looks for another way. The
> following say nothing about the path, so they end the edit: no input is
> pinned and no other route is tried.

Direct:

> The following failures are not snags and immediately end the unravel as a
> failure:

What went wrong in the first version, and what to do instead:

- **It re-explains a term defined elsewhere** (what a snag is) to set up a
  contrast. Use the term and move on; link to its definition if needed.
- **It personifies.** Concepts don't "say" things. Write "X is a Y" or
  "X causes Y".
- **It makes the reader infer the category.** "Say nothing about the path"
  is a riddle whose answer is "are not snags". Write the answer.
- **It states the outcome by its mechanics** ("no input is pinned and no
  other route is tried") instead of naming it ("end the unravel as a
  failure"). Name the outcome; give mechanics only if the reader needs them
  and can't get them from the outcome's own definition.
- **A sentence introducing a list** says what the items are and what they
  have in common, then ends in a colon. Nothing else.

## Don't compress prose into shorthand

Direct does not mean telegraphic. Documentation is read by someone who does
not already know the answer, so write full sentences that could be understood
on their own.

Illegible:

> ## 3. What it is on a sheet: sheet_shape
>
> Looking along a view, a point is a point; a line is a point seen end-on,
> otherwise a line; a plane is a line seen edge-on, otherwise an area (nothing
> to draw as a line or measure to). One tolerance, `SQUARE_TO_VIEW`. Picking,
> projection for measuring, spans, auto-dimensioning and visibility all ask it.

Legible:

> ## 3. `sheet_shape`: the shape an entity has in a view
>
> `sheet_shape` returns the 2D shape that a 3D entity projects to in a view:
>
> | Entity | Shape in the view |
> | --- | --- |
> | point | point |
> | line | point if the line is end-on to the view, otherwise line |
> | plane | line if the plane is edge-on to the view, otherwise area |
>
> An area cannot be drawn as a line or measured to. A line counts as end-on,
> and a plane as edge-on, when it is within `SQUARE_TO_VIEW` of the view
> direction. Picking, projection for measuring, spans, auto-dimensioning and
> visibility all call `sheet_shape` instead of deciding this themselves.

Rules:

- **Open by saying what the thing is**: its kind (function, type, file), what
  it takes, and what it returns or does. Cases and details come after.
- **Headings name their subject.** No pronouns ("What it is...") and no
  teasers; put the identifier and a plain description in the heading.
- **Cases go in a table or list**, one per row, not in a chain of semicolons
  with "otherwise" repeated.
- **Every sentence has a subject and a verb.** "One tolerance,
  `SQUARE_TO_VIEW`." names a constant without saying what it decides.
- **Every pronoun has one possible referent.** If "it" could mean two things,
  repeat the name.
- **No parenthetical asides carrying real content.** If the consequence
  matters, give it its own sentence and say what it applies to.
- **Use the literal verb.** Callers "call" a function; they don't "ask" it.

## Definition comments say what the thing is

A comment on a class, type alias, constant or field is a full sentence whose
subject is the thing being defined. Don't open with "Whether...", "How...",
"What...", "Where..." or "Used to...": those describe a value or a use and
leave out what kind of thing this is.

Indirect:

```python
# Whether a flat face is on the finished surface of its timber's tree: (face, root) -> bool.
FaceTest = Callable[[FeatureHandle[FaceFeature], CutCSG], bool]
```

Direct:

```python
# A function that takes a flat face and the root of its timber's cut tree,
# and returns True if the face is on the finished surface.
FaceTest = Callable[[FeatureHandle[FaceFeature], CutCSG], bool]
```

- **Start with the kind of thing**: "A function that...", "A handle to...",
  "The maximum number of...". For a boolean, "True if...", not "Whether...".
- **Name the parameters inside the sentence** ("takes a flat face and the
  root of...") instead of appending a second mini-signature like
  `(face, root) -> bool`. The type is already on the next line; the comment
  adds what each argument means.
- **Say what the return value means** ("returns True if..."), including which
  way round a boolean goes.
- **Unpack stacked possessives and "of" chains** ("the finished surface of
  its timber's tree") into who owns what.

## Assume the reader has no context

The reader has the file open and nothing else. They did not see the
conversation, the task description, the review, the bug report or the earlier
versions of the code that led to this comment.

- **Never refer to the conversation or the work that produced the code.**
  No "as discussed", "the new approach", "the fix", "per the request",
  "the other option", "unlike before", "the case you mentioned". If the
  reader needs the reason, state the reason itself.
- **Don't use names that only existed in the conversation**: nicknames for an
  approach, labels like "option B" or "the fast path" that no identifier or
  document defines. Use names that appear in the code, or describe the thing.
- **Don't contrast with something the reader cannot see.** "Now sorted by
  date" and "no longer cached" compare against code that is gone. Say what
  the code does.
- **Neighbouring code may be assumed, but sparingly.** The reader can see the
  same function and probably the same file. Anything further away (another
  module, a caller, a config value, a domain term) gets a few words of
  explanation or a pointer to where it is defined.
- **When unsure, repeat the context briefly.** A redundant clause costs the
  reader a second; a missing one can cost them an hour.

Test: would someone who opens this file a year from now, with no access to
this session, understand the comment?

## Mark who wrote a Markdown file

Start every Markdown documentation file with an HTML comment of six emojis
that shows how much of the file a human wrote and how much an agent wrote.
Put the comment on the first line, or directly after the front matter if the
file has front matter.

| Who wrote the file | First line |
| --- | --- |
| An agent wrote all of it | `<!-- 🤖🤖🤖🤖🤖🤖 -->` |
| A human wrote all of it | `<!-- 🧑🧑🧑🧑🧑🧑 -->` |
| Both, mostly the human | `<!-- 🧑🧑🧑🧑🤖🤖 -->` |
| Both, mostly the agent | `<!-- 🧑🤖🤖🤖🤖🤖 -->` |

- **Always write six emojis, 🧑 first and 🤖 after.** The number of each is
  the rough share of the text that each wrote: three and three means about
  half each.
- **A file you create gets six 🤖.**
- **When you edit a file that already has a mark, move the mark by the share
  you changed.** A few added sentences in a long human-written file leave the
  mark alone; rewriting a third of it turns two 🧑 into 🤖. Never add 🧑
  yourself: only the human claims text as theirs.
- **Keep a mark the human set.** If the human changed the mark, they have
  judged the share themselves; don't recompute it.
- **When a file has no mark and you don't know who wrote it, ask** instead of
  guessing. Use `git log` on the file first if the history shows the authors.
- **Code that generates Markdown writes the mark too**, as six 🤖.

## Other rules

- Use the vocabulary of the code. If the function is `ask(rule, pins)`, write
  "ask", not "query" or "consult". Do not introduce a metaphor the code
  does not use.
- Use the active voice, in comments and in prose documentation alike. Name
  who or what does the action: "the engine reports X", not "X is reported".
  Use the passive only when the actor is truly unknown or irrelevant.
- No preamble: drop "Note that", "It is important to", "This function",
  "Here we", "Basically".
- No hedging: drop "should", "may", "essentially" unless the uncertainty is
  real, in which case say what is uncertain.
- Don't restate the code (`i += 1  // increment i`). Comment on why, on
  what is surprising, or on what the caller must know.
- Don't narrate the edit ("now uses a map instead of a list", "fixed the
  bug where..."). That belongs in the commit message. Comments describe the
  code as it is.
- Docstrings: first line is an imperative summary of what the function does
  for its caller ("Return the cheapest listing, or `None` if all are
  expired."). Then only the things a caller cannot guess: units, ownership,
  errors, side effects.
- Inline code comments: one line where possible, and an imperative fragment
  ("Skip expired entries.") is fine. This does not apply to prose
  documentation, which uses full sentences (see above).

## Before finishing

Reread each comment you wrote. If its subject is "a/an/the <noun>" followed by
"is/are/will be/can be <verb>ed", rewrite it using the steps above.
