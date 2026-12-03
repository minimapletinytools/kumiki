<!-- 🤖🤖🤖🤖🤖🤖 -->
# Browser: finishing in a second Python worker (2026-12-02)

## The problem

In the browser version, a frame with slow finishing routines (an older `cat_corner_cot`, whose drawings
come from `with_auto_drawings`) shows, and then the view stops answering for 30 s or more: the page
scrolls and hovers, but anything that needs Python does nothing until the routines are done.

Why: Pyodide has no threads. `kigumi_pyodide.py`'s `_Threads` stands in for `threading`, queueing a
job's work to run right after the reply that started it (`RunnerSession.run_jobs`). The viewer asks for
`run_finishing` once the frame is shown, so the job runs in the one Python every later request needs.
On the desktop the job is a real thread and requests are answered between its steps.

The old cat_corner_cot (`18bd83f2^`), natively: the frame is shown at 2.8 s, and the finishing job takes
another 52 s through the runner (16 s calling the routines directly). Pyodide is slower still.

## The plan

A second Python worker runs the finishing routines; the main worker keeps answering, and takes the
drawings when they come.

1. The first time a frame has finishing work, the main Python worker starts a finishing worker (a
   nested Web Worker booting Pyodide as `bootPython` does), or reuses the idle one.
2. It sends the frame's file, the project files it imports, and its kiwari values.
3. The finishing worker builds the frame, runs `frame.finishing`, forwards progress as `job_progress`,
   and sends back the drawings, pickled as below.
4. The main worker unpickles them between requests, adds them to the slot's frame as `_run_finishing`
   does, and emits `job_result`.
5. A reload or a kiwari change terminates the finishing worker and starts again: cancelling is ending the
   worker, which a job in a single worker can't do.

### Passing the drawings back

A frame takes only drawings of its own objects: `Frame._check_drawings_are_of_this_frame` refuses a
timber that is an equal copy, and a measurement's feature must be on one of the frame's nodes. So plain
pickling fails.

What works: both workers build the same file, so their frames match object for object. Number every
kumiki object reachable from `frame.cut_timbers` and the accessories, walking dataclass fields, lists,
tuples and dicts in order (never sets). The finishing worker pickles the drawings with a
`persistent_id` that writes such an object as its number. The main worker's `persistent_load` turns the
number into its own object.

Tried natively on the old cat_corner_cot: 8,402 objects numbered, 27 drawings in 119 KB, 0.01 s each
way. The main build's `Frame` accepted them, and `get_drawings` and `get_drawing_lines` answered exactly
as with drawings made in place.

### When the builds differ

A frame using random numbers, the time, or anything else outside its file builds differently, and the
numbers stop matching. Check that each number's object has the same type, and send a count. On a
mismatch fall back to running the job in the main worker, as now.

## Costs

- A second Pyodide: a couple of hundred MB and a few seconds to boot. Boot it only for a frame with
  finishing work, and keep it for the next.
- The frame is built twice.
- Drawings arrive a little later than now, while the view stays usable.

## Not chosen

- **Run all frame work in one other worker**: the queue moves with it. Actions need the frame, so they
  still wait behind the job.
- **Swap workers when finishing is done** (the second worker becomes the main one): no references
  cross, but whatever the first worker took in meanwhile (unsaved measurement edits, an accessory a tool
  added, a parameter change) must be handed over or replayed, and a miss loses user work quietly.
- **Run the job in pieces between requests**: each piece still blocks, and the runner is re-entered
  mid-job.
- **Run finishing only when drawings are opened**: opening drawings still freezes.
