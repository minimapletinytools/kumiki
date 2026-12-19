<!-- 🤖🤖🤖🤖🤖🤖 -->
# Assembly plans

How a frame comes apart is authored in code as a list of stages, the way drawings are. The solver
is a tool for writing and checking that list, not the thing that decides it. The requirements this
answers are in [assemblysystem.md](../assemblysystem.md).

Status: the first version is built (`kumiki/assembly.py`). What it leaves out is listed at the end.

## The two halves

| | Says | Authored by | Lives on |
|---|---|---|---|
| Joint assembly | How one joint can come apart | the joint's cut function | the `Joint` |
| Assembly plan | Which members leave, in what order | the frame's author, or an agent | the `Frame` |

Vectors are never stored. Every build solves each stage again from the joints, so a plan keeps
working as the frame changes. Only manual overrides are written as numbers.

## Joint assembly

A joint answers three questions. The solver holds one opaque state per joint and asks again after
every move.

```python
class JointAssembly(Protocol):
    reference: str                                  # the member whose local frame the motions are in
    def start(self) -> State: ...
    def moves_at(self, state: State) -> Sequence[AssemblyMove]: ...
    def after(self, state: State, move: AssemblyMove) -> State: ...
```

A move is one member moving against the rest of the joint:

```python
AssemblyMove(mover="tenon", axes=(AssemblyMotion.slide_along(pull_local, tenon_length),), leaves=True)
```

- `mover` is the joint's own key for a member: a cutting's key or an accessory's.
- `axes` is a tuple so a move can one day span several axes (a diagonal when neither axis alone
  works). The first version allows exactly one. Several moves from the same state are independent
  choices.
- `leaves` says the mover is out of the joint at full travel.
- `runs_free` says the mover may go any amount that way and the joint stays as it is: a piece that
  may turn in place.

`AssemblyMotion` is one class for a slide, a turn and a screw: an axis, a distance along it and an angle
about it, both reached at full travel. Full travel is where the joint must be asked again. Motions
are in the reference member's local frame, so they follow the joint when its timbers are moved.

### Three ways to answer

1. **Flat freedoms** (`FreedomAssembly`). What every joint authors today: `assembly_freedom` on each
   cutting and accessory, with a suborder that puts locking accessories first. Its state is the set
   of members that have left. Nothing in the joint functions had to change. A turn a joint permits
   but is never freed by (`freed_after_angle=None`) becomes a `runs_free` move.
2. **An authored table** (`StatedAssembly`). Named states, each listing the steps out of it. This is
   how a multi-step joint is written, and how one pull unlocks a different move than another:

   ```python
   StatedAssembly(reference="timber1", states={
       "assembled": [StatedStep("key",     AssemblyMotion.slide_along(key_out, depth),     to="loose",  leaves=True)],
       "loose":     [StatedStep("timber2", AssemblyMotion.slide_along(along,   key_width), to="closed")],
       "closed":    [StatedStep("timber2", AssemblyMotion.slide_along(across,  depth),     to="apart",  leaves=True)],
   })
   ```
   `assembly_in_slides(reference_key, reference, mover_key, slides, accessories)` (`kumiki.timber`) writes
   that table for the usual case: the accessories leave, then one timber makes several slides in
   turn, given in world space. These joint functions use it: the blind housed dovetail (yose ari),
   the nuki joint, and the three keyed scarfs (kanawa, kakushi kanawa, hakosen).
3. **A computed answer.** Any object with the three methods, for example one that asks the geometry
   how far a piece can go. Not built; the interface is there for puzzle boxes.

Dependencies between joints need no extra machinery. A member can move only if every joint it shares
with something that stays allows that motion in its current state, and moving a piece changes the
state of every joint it is in.

## Assembly plan

```python
frame.with_assembly_beta([
    AssemblyStage("rafters", members=rafters),
    AssemblyStage("bents",   members=[AssemblyUnit(bent_1), AssemblyUnit(bent_2)]),
    AssemblyStage("posts",   members=frame.timbers_tagged("post"), moves=[AssemblyMotion.slide_along(create_v3(0, 0, -1), 0)]),
])
```

Stages are in disassembly order. A stage is given the timbers that leave in it by reference: the
timbers themselves, or lists of them nested to any depth. A name is refused. The frame looks
timbers and joints up for a plan written away from the variables:

| `Frame` method | Returns |
|---|---|
| `timbers_matching(*globs)` | timbers by ticket path |
| `timbers_tagged(*tags)` | timbers by tag |
| `joints_matching(*globs)` | joints by name or joint type |
| `joints_of(timbers)` | joints that cut any of them |
| `joints_between(timbers, others)` | joints that cut one of each |

A timber is known by its ticket, so a reference still holds after the timber has been cut.
`with_assembly_beta` refuses a plan that names a timber or joint the frame does not have.

- `members`: each one leaves on its own.
- `AssemblyUnit(timbers)` among `members`: one rigid set, which moves as a whole and stays joined
  within itself. A plain list is never a unit: it is flattened.
- `moves`: slides and turns written by hand, in world coordinates, in place of solved ones. See
  below.
- A timber that has already left is skipped, so a late `frame.timbers_matching("*")` means
  "everything left".

### Moves written by hand

A stage's `moves` are taken by every unit in it. An `AssemblyUnit` gives one set of
timbers its own. `override` says how far they are checked:

| `AssemblyOverride` | The joints holding the unit |
|---|---|
| `GUIDE` (the default) | All must allow each move. The moves only choose the way, for example which branch of a joint. |
| `PERSUADE` | Those given in `joints` are not asked, as if the moves were their freedoms, and are parted afterwards. The rest must allow each move. |
| `UNCHECKED` | None is asked. The unit goes as written and is out of every joint. |

```python
AssemblyStage("back rafters", members=back_rafters,
              moves=[AssemblyMotion.slide_along(off_the_seats, feet(2))],
              override=AssemblyOverride.PERSUADE,
              joints=frame.joints_between(back_rafters, front_rafters))
```

A slide of no distance goes as far as the joints ask. One shorter than a joint asks stops the
unit part way. One that goes past where a step that does not leave ends is a problem. If none of
the joints given holds the unit, that is a problem too.

Written moves need not take the unit out. They are made, and the rest of the way out is solved
from there, by the unit itself or after other timbers of the stage have moved.

To change what one joint allows for every plan, give the joint itself an assembly:
`joint.with_assembly_beta(StatedAssembly(...))`.

### Solving a stage

Everything outside the stage that has not left yet stays put. For each unit, in the stage's order:

1. Accessories that lock its joints leave first, whenever a joint offers them. One drawn out the
   way the unit then slides goes on ahead of it, or the unit would run into it.
2. Search for the shortest list of slides and turns that separates the unit from everything that
   stays. One is allowed when every joint still holding the unit offers it: the same direction for
   a slide, the same axis line for a turn. A slide goes to the first place a step that does not
   leave ends. A joint asking for a longer slide is left part way along it, and until that slide
   is finished it offers nothing else: a board half off a sliding dovetail cannot lift. A turn is
   not stopped part way. A leaving step may travel further.
3. If there is no such list, the stage has a problem naming the joint and what is on its other side.

Units of one stage that share no joint move at the same time. Ones that do share a joint move one
after another, unless they take the same path.

### Unlocking moves: timbers take turns

When no unit can leave, the solver looks for moves after which one can. Each is a move of one of
the stage's units, or of a timber on the other side of a joint holding one. Every joint holding
the mover must allow it, and the mover must still be joined to something afterwards. A mover
outside the stage moves and stays; one in the stage is solved on later from where it stopped.

The search is breadth first over lists of such moves, fewest first, so a move that leads nowhere is
given up for another. It stops at `_MAX_UNLOCKING_MOVES` moves in a row or `_MAX_UNLOCKING_SEARCHED`
frames looked at. A count, not a clock, so a frame solves the same way every time.

The coffee table's top is the example (`patterns/structures/japanese_coffee_table.py`): each board
slides 2 inches off its yose ari, still on the middle rafter's dovetail; the outer rafters can then
drop out; the boards then slide the rest of the way off the middle rafter.

`hidden_structures/actually_kumiki/luban_lock_2.py` is the example: 'x' turns a quarter about its
cylinder, which lets 'y' slide out. Its X-Y joint is an authored table, since the turn does not part
the two.

### Moving several at once

When that fails too, the solver looks for one motion of all the units left in the stage
together. Each unit gets its own velocity, and every joint between two of them, or between one and
what stays, must either part along a way it allows or not move at all. It tries, in order:

1. Every unit straight out from their common middle at one speed.
2. Every joint parting at the same speed, then each in proportion to how far it has to go.
3. Any speeds that part every joint.
4. Speeds that part as many joints as they can. Units left joined move as one, and the stage goes
   round again: some can now leave on their own, or another motion parts the rest.

The first that works is used, so the motion is as even as the joints allow. A reciprocal ring and
the six-piece Luban lock both come apart at step 1.

### Even motion

- **One distance per stage.** Each unit's last slide is stretched to the longest in the stage, and to the stage's `min_travel`. An `AssemblyUnit` with its own `min_travel` takes that alone.
  `uniform=False` turns that off.
- **One clock per stage.** Everything in a step starts and stops together.
- **Nothing left to push against.** When a stage holds every member still standing, its motion is
  re-centred so the group spreads evenly instead of one member staying fixed.

### No plan, and a proposed one

A frame is taken apart only if it asks: one `with_assembly_beta` was never called on has no
disassembly at all. `frame.with_assembly_beta()` with no stages asks for a proposed plan: round
after round, every member that can leave against all the others forms the next stage, the largest
staying put while another can go. The last two part from each other evenly. It is marked as proposed, and is also where an agent starts.

## An example

`patterns/structures/tinyhouse120.py` is taken apart in 16 stages: the roof timber by timber, then the front
and back walls slid out whole, away from each other by the same distance, and taken apart. One stage is written by hand: the rafter pairs' peak joint only declares slides in the
roof's plane, so that joint is replaced while the rafters' seats are still checked.

![The tiny house part way through an earlier plan, with only the front wall slid out](assembly-plan-tinyhouse.png)

## Working on a plan

- `solve_frame_assembly(frame)`: the whole timeline, with every problem and warning.
- `try_stage(frame, stage)`: one stage against the frame as built, without writing it: each unit's
  path, or what blocks it.
- `propose_stages(...)`: the proposed plan as stages to edit. Its stages hold timber keys
  (`ticket.kumiki_id`), which last only for one run: print the timbers' paths to write them down.

An agent's loop: pick a group, try it, read the blockers, fix the group, write the stage, move on.

## Left out of the first version

- Moves with several axes. A joint that allows several directions is held to the one it starts along.
- A motion at once through joints that need more than one move, or by turning: only slides that
  leave are used.
- Screws: a move that turns and slides at once is skipped with a warning.
- An unlocking move of several timbers at once, and stopping a turn part way.
- A move that changes no joint: a unit cannot turn freely first to line up a later slide.
- Computed joint assemblies, and pieces that block each other with no joint between them.
- Collision checking of the paths.
- Agent tools in Kigumi for `try_stage`; today that is a Python call.
- Tables on the rest of the joint functions: only those that need more than one move author one.
