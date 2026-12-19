"""
Tests for the assembly solver: joint assemblies, stages, and the plan proposed when there is none.
"""

from fnmatch import fnmatchcase

import pytest

from kumiki.assembly import (
    AssemblyFreedom,
    AssemblyJoint,
    AssemblyMember,
    AssemblyMotion,
    AssemblyMove,
    AssemblyStage,
    AssemblyOverride,
    AssemblyUnit,
    FreedomAssembly,
    StatedAssembly,
    StatedStep,
    propose_stages,
    reference_keys,
    solve_assembly,
    try_stage,
)
from kumiki.rule import Matrix, create_v3

X, Y, Z = create_v3(1, 0, 0), create_v3(0, 1, 0), create_v3(0, 0, 1)


def member(key, name, accessory=False, **more):
    return AssemblyMember(key=key, name=name, position=create_v3(key, 0, 0), is_accessory=accessory, **more)


def pull(reference, **ways):
    """A joint whose members each leave in one move: key=(direction, distance) or a list of them."""
    return FreedomAssembly(reference=reference, freedoms={
        key: tuple(AssemblyMotion.slide_along(direction, distance)
                   for direction, distance in (way if isinstance(way, list) else [way]))
        for key, way in ways.items()
    })


def moves(solution):
    """Return every step as (stage name, {member key: (direction, distance)})."""
    return [(step.name, {m.member_key: (tuple(round(float(x), 6) for x in m.direction), round(float(m.distance), 6))
                         for m in step.movements}) for step in solution.steps]


def direction(move):
    return tuple(round(float(x)) for x in move.direction)


def pick(members, *patterns):
    """Return the members whose name matches one of the glob `patterns`."""
    return [m for m in members if any(fnmatchcase(m.name, pattern) for pattern in patterns)]


def taken(stage, members):
    """Return the names of the members a proposed stage takes."""
    return [m.name for m in members if m.key in stage.member_keys()]


def post_and_beam(tenon=0.1):
    """A beam (2) tenoned down into a post (1): the beam lifts out."""
    return [member(1, "post", size=2), member(2, "beam", size=1)], [
        AssemblyJoint("tenon", {"post": 1, "beam": 2}, pull("post", beam=(Z, tenon)))]


# 🐪
def test_a_member_leaves_along_the_way_its_joint_allows():
    members, joints = post_and_beam()
    solution = solve_assembly(members, joints, [AssemblyStage("beam", members=pick(members, "beam"))])
    assert not solution.problems and not solution.warnings and not solution.proposed
    assert moves(solution) == [("beam", {2: ((0, 0, 1), 0.1)})]


def test_the_member_that_stays_can_be_the_one_the_joint_names():
    """The joint says the beam lifts; staging the post moves the post the other way."""
    members, joints = post_and_beam()
    solution = solve_assembly(members, joints, [AssemblyStage("post", members=pick(members, "post"))])
    assert moves(solution) == [("post", {1: ((0, 0, -1), 0.1)})]


def test_a_member_held_two_ways_cannot_leave_and_the_problem_names_what_holds_it():
    members = [member(1, "sill"), member(2, "stud"), member(3, "plate")]
    joints = [AssemblyJoint("foot", {"sill": 1, "stud": 2}, pull("sill", stud=(Z, 0.1))),
              AssemblyJoint("head", {"plate": 3, "stud": 2}, pull("plate", stud=(-Z, 0.1)))]
    solution = solve_assembly(members, joints, [AssemblyStage("studs", members=pick(members, "stud")),
                                                AssemblyStage("plate", members=pick(members, "plate"))])
    problem = solution.problems[0]
    assert problem.stage == "studs" and "stud cannot leave" in problem.message
    assert any("joint 'head' with plate (stage 'plate')" in line and "(0, 0, -1)" in line for line in problem.diagnostics)
    assert any("joint 'foot' with sill (in no later stage)" in line for line in problem.diagnostics)
    # In the right order both go.
    solution = solve_assembly(members, joints, [AssemblyStage("plate", members=pick(members, "plate")),
                                                AssemblyStage("studs", members=pick(members, "stud"))])
    assert not solution.problems
    assert moves(solution) == [("plate", {3: ((0, 0, 1), 0.1)}), ("studs", {2: ((0, 0, 1), 0.1)})]


def test_locking_accessories_leave_first():
    members = [member(1, "post"), member(2, "beam"), member(9, "peg", accessory=True)]
    assembly = FreedomAssembly(reference="post", suborders={"peg": -1}, freedoms={
        "beam": (AssemblyMotion.slide_along(Z, 0.1),), "peg": (AssemblyMotion.slide_along(Y, 0.2),)})
    joints = [AssemblyJoint("tenon", {"post": 1, "beam": 2, "peg": 9}, assembly)]
    solution = solve_assembly(members, joints, [AssemblyStage("beam", members=pick(members, "beam"))])
    assert moves(solution) == [("beam", {9: ((0, 1, 0), 0.2)}), ("beam", {2: ((0, 0, 1), 0.1)})]
    assert [step.substep for step in solution.steps] == [1, 2]


def test_an_accessory_popped_the_way_its_timber_then_goes_keeps_ahead_of_it():
    """A wedge drawn out along the tenon, which then withdraws the same way: left behind, it would be run into."""
    members = [member(1, "post", size=9), member(2, "beam"), member(9, "wedge", accessory=True)]
    assembly = FreedomAssembly(reference="post", suborders={"wedge": -1}, freedoms={
        "beam": (AssemblyMotion.slide_along(Y, 0.1),), "wedge": (AssemblyMotion.slide_along(Y, 0.2),)})
    joints = [AssemblyJoint("tenon", {"post": 1, "beam": 2, "wedge": 9}, assembly)]
    solution = solve_assembly(members, joints, [AssemblyStage("beam", members=[2])])
    out = ((0, 1, 0), 0.1)
    assert moves(solution) == [("beam", {9: ((0, 1, 0), 0.2)}), ("beam", {2: out, 9: out})]


def test_an_accessory_its_joint_says_nothing_of_rides_with_its_timber():
    members, joints = post_and_beam()
    members.append(member(9, "spline", accessory=True, rides_with=2))
    solution = solve_assembly(members, joints, [AssemblyStage("beam", members=pick(members, "beam"))])
    assert moves(solution) == [("beam", {2: ((0, 0, 1), 0.1), 9: ((0, 0, 1), 0.1)})]


def rafters():
    """Three rafters on a plate, seated to different depths."""
    members = [member(1, "plate"), member(2, "rafter 1"), member(3, "rafter 2"), member(4, "rafter 3")]
    joints = [AssemblyJoint(f"seat {i}", {"plate": 1, "rafter": 1 + i}, pull("plate", rafter=(Z, depth)))
              for i, depth in ((1, 0.05), (2, 0.08), (3, 0.02))]
    return members, joints


# 🐪
def test_every_member_of_a_stage_travels_the_stages_longest_distance():
    members, joints = rafters()
    solution = solve_assembly(members, joints, [AssemblyStage("rafters", members=pick(members, "rafter *"))])
    assert moves(solution) == [("rafters", {2: ((0, 0, 1), 0.08), 3: ((0, 0, 1), 0.08), 4: ((0, 0, 1), 0.08)})]
    uneven = solve_assembly(members, joints, [AssemblyStage("rafters", members=pick(members, "rafter *"), uniform=False)])
    assert moves(uneven) == [("rafters", {2: ((0, 0, 1), 0.05), 3: ((0, 0, 1), 0.08), 4: ((0, 0, 1), 0.02)})]
    spaced = solve_assembly(members, joints, [AssemblyStage("rafters", members=pick(members, "rafter *"), min_travel=0.5)])
    assert {distance for _, by in moves(spaced) for _, distance in by.values()} == {0.5}
    # One unit with its own least travel goes that far; the others still share the longest.
    one, others = pick(members, "rafter *")[0], pick(members, "rafter *")[1:]
    mixed = solve_assembly(members, joints, [AssemblyStage(
        "rafters", members=[others, AssemblyUnit(one, min_travel=0.3)])])
    assert moves(mixed) == [("rafters", {2: ((0, 0, 1), 0.3), 3: ((0, 0, 1), 0.08), 4: ((0, 0, 1), 0.08)})]


def wall():
    """Two posts (1, 2) with a girt (3) tenoned between them, each post tenoned down into a sill (4)."""
    members = [member(1, "left post"), member(2, "right post"), member(3, "girt"), member(4, "sill", size=9)]
    joints = [
        AssemblyJoint("girt left", {"post": 1, "girt": 3}, pull("post", girt=(X, 0.1))),
        AssemblyJoint("girt right", {"post": 2, "girt": 3}, pull("post", girt=(-X, 0.1))),
        AssemblyJoint("foot left", {"sill": 4, "post": 1}, pull("sill", post=(Z, 0.1))),
        AssemblyJoint("foot right", {"sill": 4, "post": 2}, pull("sill", post=(Z, 0.1))),
    ]
    return members, joints


# 🐪
def test_a_unit_leaves_whole_and_is_taken_apart_afterwards():
    members, joints = wall()
    alone = solve_assembly(members, joints, [AssemblyStage("girt", members=pick(members, "girt"))])
    assert "girt cannot leave" in alone.problems[0].message
    solution = solve_assembly(members, joints, [
        AssemblyStage("wall", members=AssemblyUnit(pick(members, "* post", "girt"))),
        AssemblyStage("posts", members=pick(members, "* post")),
    ])
    assert not solution.problems and not solution.warnings
    assert moves(solution) == [
        ("wall", {1: ((0, 0, 1), 0.1), 2: ((0, 0, 1), 0.1), 3: ((0, 0, 1), 0.1)}),
        # Each post leaves the girt its own way, by the same distance.
        ("posts", {1: ((-1, 0, 0), 0.1), 2: ((1, 0, 0), 0.1)}),
    ]


def test_units_that_share_a_joint_go_one_after_another_unless_they_take_the_same_path():
    members = [member(1, "base", size=9), member(2, "a"), member(3, "b")]
    joints = [AssemblyJoint("a on base", {"base": 1, "a": 2}, pull("base", a=(Z, 0.1))),
              AssemblyJoint("b on base", {"base": 1, "b": 3}, pull("base", b=(X, 0.1))),
              AssemblyJoint("a to b", {"a": 2, "b": 3}, pull("a", b=[(X, 0.1), (-Z, 0.1)]))]
    solution = solve_assembly(members, joints, [AssemblyStage("both", members=pick(members, "a", "b"))])
    assert not solution.problems
    assert [sorted(by) for _, by in moves(solution)] == [[2], [3]]
    together = [member(1, "base", size=9), member(2, "a"), member(3, "b")]
    joints = [AssemblyJoint("a on base", {"base": 1, "a": 2}, pull("base", a=(Z, 0.1))),
              AssemblyJoint("b on base", {"base": 1, "b": 3}, pull("base", b=(Z, 0.1))),
              AssemblyJoint("a to b", {"a": 2, "b": 3}, pull("a", b=[(Z, 0.1), (-Z, 0.1)]))]
    solution = solve_assembly(together, joints, [AssemblyStage("both", members=pick(members, "a", "b"))])
    assert [sorted(by) for _, by in moves(solution)] == [[2, 3]]


def test_a_stage_with_nothing_to_push_against_spreads_evenly():
    members = [member(1, "a"), member(2, "b")]
    joints = [AssemblyJoint("splice", {"a": 1, "b": 2}, pull("a", b=(X, 0.2)))]
    solution = solve_assembly(members, joints, [AssemblyStage("both", members=pick(members, "a", "b"))])
    assert moves(solution) == [("both", {1: ((-1, 0, 0), 0.1), 2: ((1, 0, 0), 0.1)})]


def kanawa():
    """A keyed scarf: the key comes out, timber 2 closes the gap, then lifts off."""
    members = [member(1, "timber1", size=2), member(2, "timber2"), member(9, "key", accessory=True)]
    assembly = StatedAssembly(reference="timber1", states={
        "assembled": [StatedStep("key", AssemblyMotion.slide_along(Y, 0.3), to="loose", leaves=True)],
        "loose": [StatedStep("timber2", AssemblyMotion.slide_along(-X, 0.02), to="closed")],
        "closed": [StatedStep("timber2", AssemblyMotion.slide_along(Z, 0.1), to="apart", leaves=True)],
    })
    return members, [AssemblyJoint("scarf", {"timber1": 1, "timber2": 2, "key": 9}, assembly)]


# 🐪
def test_a_joint_that_takes_several_moves_is_taken_apart_in_order():
    members, joints = kanawa()
    solution = solve_assembly(members, joints, [AssemblyStage("upper", members=pick(members, "timber2"), min_travel=0.5)])
    assert not solution.problems
    assert moves(solution) == [
        ("upper", {9: ((0, 1, 0), 0.3)}),
        ("upper", {2: ((-1, 0, 0), 0.02)}),
        ("upper", {2: ((0, 0, 1), 0.5)}),
    ]
    # The move that does not leave is exact; the last one may be stretched.
    assert [m.exact for step in solution.steps for m in step.movements] == [False, True, False]


def test_one_pull_unlocks_a_different_move_than_another():
    members = [member(1, "box", size=9), member(2, "lid")]
    assembly = StatedAssembly(reference="box", states={
        "closed": [StatedStep("lid", AssemblyMotion.slide_along(X, 0.02), to="shifted x"),
                   StatedStep("lid", AssemblyMotion.slide_along(Y, 0.02), to="shifted y")],
        "shifted x": [StatedStep("lid", AssemblyMotion.slide_along(Z, 0.1), to="open", leaves=True)],
        "shifted y": [],
    }, start_state="closed")
    joints = [AssemblyJoint("lid", {"box": 1, "lid": 2}, assembly)]
    solution = solve_assembly(members, joints, [AssemblyStage("lid", members=pick(members, "lid"))])
    assert [by[2][0] for _, by in moves(solution)] == [(1, 0, 0), (0, 0, 1)]


def two_step(reference, mover, first):
    """A joint whose mover slides `first` along X, which lets it lift out."""
    return StatedAssembly(reference=reference, states={
        "assembled": [StatedStep(mover, AssemblyMotion.slide_along(X, first), to="loose")],
        "loose": [StatedStep(mover, AssemblyMotion.slide_along(Z, 0.1), to="apart", leaves=True)]})


def test_a_slide_stopped_short_by_one_joint_is_finished_by_moving_the_other_timber():
    members = [member(1, "a", size=9), member(2, "b"), member(3, "c", size=9)]
    joints = [AssemblyJoint("left", {"a": 1, "b": 2}, two_step("a", "b", 0.02)),
              AssemblyJoint("right", {"c": 3, "b": 2}, two_step("c", "b", 0.03))]
    solution = solve_assembly(members, joints, [AssemblyStage("b", members=pick(members, "b"))])
    assert not solution.problems
    # 'b' stops where the left joint ends its slide, 'c' goes the rest of the right joint's, then 'b' lifts.
    assert [[(move.member_key, direction(move), pytest.approx(float(move.distance))) for move in step.movements]
            for step in solution.steps] == [[(2, (1, 0, 0), 0.02)], [(3, (-1, 0, 0), 0.01)], [(2, (0, 0, 1), 0.1)]]
    joints[1] = AssemblyJoint("right", {"c": 3, "b": 2}, two_step("c", "b", 0.02))
    assert not solve_assembly(members, joints, [AssemblyStage("b", members=pick(members, "b"))]).problems


def by_hand(*moves, **more):
    return AssemblyStage("beam", members=[2], moves=moves, **more)


# 🐪
def test_moves_written_by_hand_guide_the_solver_and_are_checked():
    members, joints = post_and_beam()
    good = solve_assembly(members, joints, [by_hand(AssemblyMotion.slide_along(Z, 0.4))])
    assert not good.problems and moves(good) == [("beam", {2: ((0, 0, 1), 0.4)})]
    # A slide of no distance goes as far as the joint asks.
    solved = solve_assembly(members, joints, [by_hand(AssemblyMotion.slide_along(Z, 0))])
    assert not solved.problems and moves(solved) == [("beam", {2: ((0, 0, 1), 0.1)})]
    # A slide short of what the joint asks is made, and the rest of the way out is solved.
    short = solve_assembly(members, joints, [by_hand(AssemblyMotion.slide_along(Z, 0.05))])
    assert not short.problems
    assert moves(short) == [("beam", {2: ((0, 0, 1), pytest.approx(0.05))}), ("beam", {2: ((0, 0, 1), pytest.approx(0.05))})]
    wrong = solve_assembly(members, joints, [by_hand(AssemblyMotion.slide_along(X, 0.3))])
    assert "not allowed by joint 'tenon'" in wrong.problems[0].message


def test_moves_written_by_hand_choose_between_a_joints_ways():
    """The lid can lift or slide; the search would lift it, and the moves say slide."""
    members = [member(1, "box", size=9), member(2, "beam")]
    joints = [AssemblyJoint("lid", {"box": 1, "beam": 2}, pull("box", beam=[(Z, 0.1), (X, 0.5)]))]
    assert moves(solve_assembly(members, joints, [AssemblyStage("beam", members=pick(members, "beam"))])) == [("beam", {2: ((0, 0, 1), 0.1)})]
    assert moves(solve_assembly(members, joints, [by_hand(AssemblyMotion.slide_along(X, 0))])) == [("beam", {2: ((1, 0, 0), 0.5)})]


def test_several_moves_by_hand_are_taken_in_order():
    members = [member(1, "post", size=9), member(2, "beam")]
    joints = [AssemblyJoint("scarf", {"post": 1, "beam": 2}, two_step("post", "beam", 0.02))]
    stage = by_hand(AssemblyMotion.slide_along(X, 0), AssemblyMotion.slide_along(Z, 0.3))
    solution = solve_assembly(members, joints, [stage])
    assert not solution.problems
    assert moves(solution) == [("beam", {2: ((1, 0, 0), 0.02)}), ("beam", {2: ((0, 0, 1), 0.3)})]
    # A step that does not leave stops the timber where it ends.
    off = solve_assembly(members, joints, [by_hand(AssemblyMotion.slide_along(X, 0.05), AssemblyMotion.slide_along(Z, 0.3))])
    assert "must go no further than 0.02" in off.problems[0].message


def plate_on_two_posts():
    """A beam (2) tenoned down onto a post (1) and pegged sideways into a wall (3): held both ways."""
    members = [member(1, "post", size=9), member(2, "beam"), member(3, "wall", size=8)]
    joints = [AssemblyJoint("tenon", {"post": 1, "beam": 2}, pull("post", beam=(Z, 0.1)), key=10),
              AssemblyJoint("housing", {"wall": 3, "beam": 2}, pull("wall", beam=(X, 0.2)), key=11),
              AssemblyJoint("foot", {"wall": 3, "post": 1}, pull("wall", post=(Y, 0.2)), key=12)]
    return members, joints


# 🐪
def test_replacing_joints_stops_asking_them_and_still_asks_the_others():
    members, joints = plate_on_two_posts()
    lift = AssemblyMotion.slide_along(Z, 0.4)
    assert "not allowed by joint 'housing'" in solve_assembly(members, joints, [by_hand(lift)]).problems[0].message
    replaced = solve_assembly(members, joints, [
        by_hand(lift, override=AssemblyOverride.PERSUADE, joints=[joints[1]])])
    assert not replaced.problems and moves(replaced) == [("beam", {2: ((0, 0, 1), 0.4)})]
    # The joint that is still asked refuses a move it does not allow.
    refused = solve_assembly(members, joints, [
        by_hand(AssemblyMotion.slide_along(Y, 0.4), override=AssemblyOverride.PERSUADE, joints=[joints[1]])])
    assert "not allowed by joint 'tenon'" in refused.problems[0].message


def test_replacing_a_joint_that_does_not_hold_the_unit_is_a_problem():
    members, joints = plate_on_two_posts()
    solution = solve_assembly(members, joints, [
        by_hand(AssemblyMotion.slide_along(Z, 0.4), override=AssemblyOverride.PERSUADE, joints=joints[2])])
    assert "none of the joints given to replace holds it" in solution.problems[0].message


def test_unchecked_moves_ask_no_joint():
    members, joints = plate_on_two_posts()
    solution = solve_assembly(members, joints, [
        by_hand(AssemblyMotion.slide_along(Y, 0.3), override=AssemblyOverride.UNCHECKED)])
    assert not solution.problems and moves(solution) == [("beam", {2: ((0, 1, 0), 0.3)})]
    # The beam is out of both its joints: only the post and wall are still joined.
    assert solution.warnings == ("in no stage, and still joined to each other: post, wall",)


def test_a_unit_can_have_its_own_moves():
    members, joints = rafters()
    stage = AssemblyStage("rafters", uniform=False, members=[
        AssemblyUnit(members[1], moves=[AssemblyMotion.slide_along(Z, 0.7)]), members[2]])
    solution = solve_assembly(members, joints, [stage])
    assert not solution.problems
    distances = sorted(round(float(m.distance), 6) for step in solution.steps for m in step.movements)
    assert distances[-1] == 0.7 and distances[0] < 0.7


def test_an_override_must_be_written_whole():
    lift = AssemblyMotion.slide_along(Z, 1)
    with pytest.raises(ValueError, match="needs moves"):
        AssemblyStage("beam", members=[2], override=AssemblyOverride.UNCHECKED)
    with pytest.raises(ValueError, match="joints are given with override PERSUADE"):
        AssemblyStage("beam", members=[2], moves=[lift], override=AssemblyOverride.PERSUADE)
    with pytest.raises(ValueError, match="joints are given with override PERSUADE"):
        AssemblyUnit([2], moves=[lift], joints=[10])


def test_a_member_that_cannot_leave_is_taken_out_so_the_rest_is_still_checked():
    members = [member(1, "sill"), member(2, "stud"), member(3, "plate")]
    joints = [AssemblyJoint("foot", {"sill": 1, "stud": 2}, pull("sill", stud=(Z, 0.1))),
              AssemblyJoint("head", {"plate": 3, "stud": 2}, pull("plate", stud=(-Z, 0.1)))]
    solution = solve_assembly(members, joints, [AssemblyStage("studs", members=pick(members, "stud")),
                                                AssemblyStage("again", members=pick(members, "stud"))])
    assert [problem.stage for problem in solution.problems] == ["studs", "again"]
    assert "none of the stage's timbers is still joined" in solution.problems[1].message
    assert solution.failure is solution.problems[0]


def test_motions_are_in_the_reference_members_frame():
    """The reference is turned a quarter turn about Z: its local +X is the world's +Y."""
    turned = Matrix([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    members = [member(1, "post", size=2, orientation=turned), member(2, "beam")]
    joints = [AssemblyJoint("tenon", {"post": 1, "beam": 2}, pull("post", beam=(X, 0.1)))]
    solution = solve_assembly(members, joints, [AssemblyStage("beam", members=pick(members, "beam"))])
    assert moves(solution) == [("beam", {2: ((0, 1, 0), 0.1)})]


class _Ticketed:
    """Stands in for a timber or a joint: something with a ticket."""

    def __init__(self, key):
        self.ticket = type("Ticket", (), {"kumiki_id": key})()


# 🐪
def test_a_stage_names_timbers_and_joints_by_reference():
    members, joints = plate_on_two_posts()
    cut_timber = type("CutTimber", (), {"timber": _Ticketed(3)})()
    # A key, a member, anything with a ticket, a cut timber, nested to any depth, each once.
    assert reference_keys([1, members[1], [_Ticketed(3), (cut_timber, 1)]]) == (1, 2, 3)
    assert reference_keys(joints[1]) == (11,)
    stage = AssemblyStage("s", members=[members[0], AssemblyUnit([members[1], members[2]])])
    assert stage.unit_keys() == [(2, 3)] and stage.single_keys() == (1,) and stage.member_keys() == (2, 3, 1)
    with pytest.raises(TypeError, match="is a name, not a reference"):
        AssemblyStage("s", members="beam")
    with pytest.raises(ValueError, match="no timber is given"):
        AssemblyStage("s", members=[])


def test_a_stage_naming_what_is_not_in_the_frame_is_a_problem():
    members, joints = plate_on_two_posts()
    solution = solve_assembly(members, joints, [
        AssemblyStage("beam", members=[2, 77], moves=[AssemblyMotion.slide_along(Z, 1)],
                      override=AssemblyOverride.PERSUADE, joints=[11, 78])])
    assert [problem.message for problem in solution.problems] == [
        "1 of the stage's timbers are not timbers of this frame", "1 of the stage's joints are not joints of this frame"]


def test_members_left_joined_and_joints_that_say_nothing_are_warned_of():
    members, joints = wall()
    members.append(member(5, "brace"))
    joints.append(AssemblyJoint("brace foot", {"sill": 4, "brace": 5}))
    solution = solve_assembly(members, joints, [AssemblyStage("brace", members=pick(members, "brace"))])
    # Held by nothing, the brace is not something a stage can take.
    assert [problem.message for problem in solution.problems] == ["none of the stage's timbers is still joined to anything"]
    assert not solution.steps
    assert any("joint 'brace foot' says nothing" in warning for warning in solution.warnings)
    assert any(warning.startswith("in no stage, and still joined") and "girt" in warning for warning in solution.warnings)


def turns(solution):
    """Return every turn as (member key, axis, point on the axis, radians)."""
    return [(m.member_key, tuple(round(float(x), 6) for x in m.rotation.axis_direction),
             tuple(round(float(x), 6) for x in m.rotation.axis_position), round(float(m.rotation.angle), 6))
            for step in solution.steps for m in step.movements if m.rotation is not None]


# 🐪
def test_a_member_turns_out_of_its_joint():
    members = [member(1, "box", size=9), member(2, "lid")]
    assembly = FreedomAssembly(reference="box", freedoms={"lid": (AssemblyMotion.turn_about(create_v3(0, 2, 0), Z, 1.0),)})
    solution = solve_assembly(members, [AssemblyJoint("lid", {"box": 1, "lid": 2}, assembly)],
                              [AssemblyStage("lid", members=pick(members, "lid"), min_travel=5)])
    assert not solution.problems and not solution.warnings
    # A turn is never stretched, and has no distance.
    assert turns(solution) == [(2, (0, 0, 1), (0, 2, 0), 1.0)]
    assert moves(solution) == [("lid", {2: ((0, 0, 1), 0)})]


def test_a_turn_follows_its_reference_member():
    """The axis is in the reference member's frame: turned a quarter about Z, and sat at (10, 0, 0)."""
    quarter = Matrix([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
    members = [member(1, "box", size=9, orientation=quarter, origin=create_v3(10, 0, 0)), member(2, "lid")]
    assembly = FreedomAssembly(reference="box", freedoms={"lid": (AssemblyMotion.turn_about(create_v3(1, 0, 0), X, -0.5),)})
    solution = solve_assembly(members, [AssemblyJoint("lid", {"box": 1, "lid": 2}, assembly)])
    # A turn the other way is a turn about the opposite axis.
    assert turns(solution) == [(2, (0, -1, 0), (10, 1, 0), 0.5)]


def test_a_turn_and_a_slide_must_agree_like_two_slides():
    """One joint lets the lid turn out and another only lets it slide: neither frees it."""
    members = [member(1, "box", size=9), member(2, "lid"), member(3, "catch")]
    hinge = FreedomAssembly(reference="box", freedoms={"lid": (AssemblyMotion.turn_about(create_v3(0, 0, 0), Z, 1.0),)})
    joints = [AssemblyJoint("hinge", {"box": 1, "lid": 2}, hinge),
              AssemblyJoint("catch", {"catch": 3, "lid": 2}, pull("catch", lid=(X, 1)))]
    solution = solve_assembly(members, joints, [AssemblyStage("lid", members=pick(members, "lid"))])
    assert "lid cannot leave" in solution.problems[0].message
    assert any("a turn about (0, 0, 1)" in line for line in solution.problems[0].diagnostics)


def test_a_screw_is_skipped_with_a_warning():
    members = [member(1, "box", size=9), member(2, "lid")]
    assembly = FreedomAssembly(reference="box", freedoms={"lid": (AssemblyMotion.screw(create_v3(0, 0, 0), Z, 1, 1.0),)})
    solution = solve_assembly(members, [AssemblyJoint("lid", {"box": 1, "lid": 2}, assembly)],
                              [AssemblyStage("lid", members=pick(members, "lid"))])
    assert "lid cannot leave" in solution.problems[0].message
    assert any("turns and slides at once" in warning for warning in solution.warnings)


def key_lock():
    """A bolt (2) that slides out of a case (1) only once a key (3) has turned a quarter in the case.

    The key's turn does not part it from the bolt; the case lets the key turn freely and never go.
    """
    axis = create_v3(0, 0, 0)
    members = [member(1, "case", size=9), member(2, "bolt", size=2), member(3, "key", size=1)]
    joints = [
        AssemblyJoint("bolt in case", {"case": 1, "bolt": 2}, pull("case", bolt=(X, 1))),
        AssemblyJoint("key on bolt", {"key": 3, "bolt": 2}, StatedAssembly(reference="bolt", states={
            "assembled": [StatedStep("key", AssemblyMotion.turn_about(axis, Z, 1.5), to="turned")],
            "turned": [StatedStep("bolt", AssemblyMotion.slide_along(X, 0.5), to="apart", leaves=True)],
        })),
        AssemblyJoint("key in case", {"case": 1, "key": 3}, FreedomAssembly(
            reference="case", freedoms={}, permitted={"key": (AssemblyMotion.turn_about(axis, Z, 1),)})),
    ]
    return members, joints


# 🐪
def test_a_timber_that_stays_moves_to_let_another_leave():
    members, joints = key_lock()
    solution = solve_assembly(members, joints, [AssemblyStage("bolt", members=pick(members, "bolt"))])
    assert not solution.problems
    # The key turns by exactly what its joint with the bolt asks, then the bolt slides out.
    assert turns(solution) == [(3, (0, 0, 1), (0, 0, 0), 1.5)]
    assert [sorted(m.member_key for m in step.movements) for step in solution.steps] == [[3], [2]]
    assert moves(solution)[1] == ("bolt", {2: ((1, 0, 0), 1)})


def test_a_proposed_plan_uses_an_unlocking_move():
    members, joints = key_lock()
    solution = solve_assembly(members, joints)
    assert solution.proposed and taken(solution.stages[0], members) == ["bolt"]
    assert turns(solution) == [(3, (0, 0, 1), (0, 0, 0), 1.5)]
    # The case never lets the key go, and says so.
    assert [problem.message for problem in solution.problems] == ["no plan could be proposed for: case, key"]


def test_a_move_no_other_joint_allows_unlocks_nothing():
    """Without the case letting the key turn, the key is stuck and so is the bolt."""
    members, joints = key_lock()
    solution = solve_assembly(members, joints[:2] + [AssemblyJoint("key in case", {"case": 1, "key": 3}, pull("case", key=(Z, 1)))],
                              [AssemblyStage("bolt", members=pick(members, "bolt"))])
    assert "bolt cannot leave" in solution.problems[0].message
    assert not turns(solution)


def test_a_frame_no_plan_can_be_proposed_for_says_what_holds_each_timber():
    members = [member(1, "a"), member(2, "b")]
    joints = [AssemblyJoint("up", {"a": 1, "b": 2}, pull("a", b=(Z, 1))),
              AssemblyJoint("across", {"a": 1, "b": 2}, pull("a", b=(X, 1)))]
    solution = solve_assembly(members, joints)
    assert solution.problems[0].message == "no plan could be proposed for: a, b"
    assert any(line.startswith("b: joint 'up' with a") for line in solution.problems[0].diagnostics)


def test_a_move_with_several_axes_is_refused():
    with pytest.raises(NotImplementedError, match="several axes"):
        AssemblyMove("lid", (AssemblyMotion.slide_along(X, 1), AssemblyMotion.slide_along(Y, 1)))


# 🐪
def test_a_frame_with_no_plan_gets_a_proposed_one():
    members, joints = rafters()
    solution = solve_assembly(members, joints)
    assert solution.proposed and not solution.problems
    # Everything that can leave the largest member does, in one stage.
    members[0] = member(1, "plate", size=9)
    solution = solve_assembly(members, joints)
    assert [stage.name for stage in solution.stages] == ["step 1"]
    assert moves(solution) == [("step 1", {2: ((0, 0, 1), 0.08), 3: ((0, 0, 1), 0.08), 4: ((0, 0, 1), 0.08)})]


def test_a_proposed_plan_peels_round_after_round_and_stops_where_nothing_can_leave():
    members = [member(1, "sill", size=9), member(2, "stud"), member(3, "plate")]
    joints = [AssemblyJoint("foot", {"sill": 1, "stud": 2}, pull("sill", stud=(Z, 0.1))),
              AssemblyJoint("head", {"plate": 3, "stud": 2}, pull("plate", stud=(-Z, 0.1)))]
    stages = propose_stages(members, joints)
    # The last two part from each other, so both are taken: they spread evenly.
    assert [taken(stage, members) for stage in stages] == [["plate"], ["sill", "stud"]]
    # Two timbers held to each other in opposite ways: nothing can leave.
    stuck = [member(1, "a", size=2), member(2, "b")]
    held = [AssemblyJoint("one", {"a": 1, "b": 2}, pull("a", b=(X, 0.1))),
            AssemblyJoint("two", {"a": 1, "b": 2}, pull("a", b=(-X, 0.1)))]
    solution = solve_assembly(stuck, held)
    assert solution.proposed and "no plan could be proposed for: a, b" in solution.problems[0].message
    # The rest of a plan can be proposed after stages written by hand.
    wall_members, wall_joints = wall()
    rest = propose_stages(wall_members, wall_joints, earlier=[AssemblyStage("wall", members=AssemblyUnit(pick(wall_members, "* post", "girt")))])
    assert [taken(stage, wall_members) for stage in rest] == [["left post", "right post"]]
    assert [stage.name for stage in rest] == ["step 2"]


def test_try_stage_reports_each_unit_without_adding_the_stage():
    members, joints = wall()
    results = try_stage(members, joints, [], AssemblyStage("girt", members=pick(members, "girt")))
    assert [result.members for result in results] == [("girt",)]
    assert results[0].problem is not None and not results[0].slides
    results = try_stage(members, joints, [AssemblyStage("wall", members=AssemblyUnit(pick(members, "* post", "girt")))],
                        AssemblyStage("posts", members=pick(members, "* post")))
    assert [(result.members, [tuple(float(x) for x in direction) for direction, _ in result.slides])
            for result in results] == [(("left post",), [(-1.0, 0.0, 0.0)]), (("right post",), [(1.0, 0.0, 0.0)])]


def test_freedoms_can_still_be_combined():
    freedom = AssemblyFreedom.combine(AssemblyFreedom.translation(X, 1), AssemblyFreedom.bidirectional_translation(Z, 2))
    assert len(freedom.translations) == 3


def ring():
    """Four timbers around a middle, each held to the next: none can leave while the others stay."""
    spots = [(1, 0), (0, 1), (-1, 0), (0, -1)]
    members = [AssemblyMember(key=i + 1, name=f"arm {i + 1}", position=create_v3(x, y, 0)) for i, (x, y) in enumerate(spots)]
    joints = []
    for i in range(4):
        (ax, ay), (bx, by) = spots[i], spots[(i + 1) % 4]
        # The next arm leaves this one by going outward as this one does: their difference.
        joints.append(AssemblyJoint(f"lap {i + 1}", {"this": i + 1, "next": (i + 1) % 4 + 1},
                                    pull("this", next=(create_v3(bx - ax, by - ay, 0), 0.1))))
    return members, joints


# 🐪
def test_timbers_that_can_only_leave_together_move_at_once_and_evenly():
    members, joints = ring()
    alone = solve_assembly(members, joints, [AssemblyStage("one", members=pick(members, "arm 1"))])
    assert "arm 1 cannot leave" in alone.problems[0].message
    solution = solve_assembly(members, joints, [AssemblyStage("all", members=pick(members, "arm *"))])
    assert not solution.problems and len(solution.steps) == 1
    (_, moved), = moves(solution)
    # Each goes straight out, and all go as far: the laps part 0.1 along their own ways.
    far = round(0.1 / 2 ** 0.5, 6)
    assert moved == {1: ((1, 0, 0), far), 2: ((0, 1, 0), far), 3: ((-1, 0, 0), far), 4: ((0, -1, 0), far)}
    # A plan is proposed for them too.
    proposed = solve_assembly(members, joints)
    assert proposed.proposed and not proposed.problems and moves(proposed)[0][1] == moved
    # Room asked for stretches them all by one factor.
    spaced = solve_assembly(members, joints, [AssemblyStage("all", members=pick(members, "arm *"), min_travel=1.0)])
    assert {distance for _, by in moves(spaced) for _, distance in by.values()} == {1.0}


def test_timbers_moved_at_once_may_go_at_different_speeds():
    """A triangle whose joints close only if the third parts faster than the other two."""
    members = [AssemblyMember(key=key, name=name, position=create_v3(0, 0, 0)) for key, name in ((1, "a"), (2, "b"), (3, "c"))]
    slant = create_v3(-1, -1, 0)
    joints = [AssemblyJoint("ab", {"a": 1, "b": 2}, pull("a", b=(X, 0.1))),
              AssemblyJoint("bc", {"b": 2, "c": 3}, pull("b", c=(Y, 0.1))),
              AssemblyJoint("ca", {"c": 3, "a": 1}, pull("c", a=(slant, 0.1)))]
    solution = solve_assembly(members, joints, [AssemblyStage("all", members=pick(members, "a", "b", "c"))])
    assert not solution.problems and len(solution.steps) == 1
    at = {m.member_key: [float(x) * float(m.distance) for x in m.direction] for m in solution.steps[0].movements}
    at = {key: at.get(key, [0.0, 0.0, 0.0]) for key in (1, 2, 3)}

    def apart(first, second):
        return [round(at[second][axis] - at[first][axis], 6) for axis in range(3)]
    # b leaves a along +X and c leaves b along +Y, each by at least its 0.1; a leaves c along the slant.
    ab, bc, ca = apart(1, 2), apart(2, 3), apart(3, 1)
    assert ab[1] == 0 and ab[0] >= 0.1 and bc[0] == 0 and bc[1] >= 0.1
    assert ca[0] == ca[1] <= -0.1 / 2 ** 0.5 + 1e-6 and ca[2] == 0
    # Nothing stays to push against: the three move about their common middle.
    assert [round(sum(at[key][axis] for key in at), 6) for axis in range(3)] == [0, 0, 0]


def test_a_motion_at_once_may_leave_some_joined_for_a_later_one():
    """b and c lift off the base only together, as one; then b slides off c."""
    members = [member(1, "base", size=9), member(2, "b"), member(3, "c")]
    joints = [AssemblyJoint("b on base", {"base": 1, "b": 2}, pull("base", b=(Y, 0.1))),
              AssemblyJoint("c on base", {"base": 1, "c": 3}, pull("base", c=(Y, 0.1))),
              AssemblyJoint("b to c", {"c": 3, "b": 2}, pull("c", b=(X, 0.2)))]
    solution = solve_assembly(members, joints, [AssemblyStage("both", members=pick(members, "b", "c"), uniform=False)])
    assert not solution.problems
    assert moves(solution) == [
        ("both", {2: ((0, 1, 0), 0.1), 3: ((0, 1, 0), 0.1)}),
        ("both", {2: ((1, 0, 0), 0.2)}),
    ]


def test_timbers_that_no_motion_parts_are_still_a_problem():
    members = [member(1, "a", size=2), member(2, "b")]
    joints = [AssemblyJoint("one", {"a": 1, "b": 2}, pull("a", b=(X, 0.1))),
              AssemblyJoint("two", {"a": 1, "b": 2}, pull("a", b=(-X, 0.1)))]
    solution = solve_assembly(members, joints, [AssemblyStage("both", members=pick(members, "a", "b"))])
    assert [problem.message.split(":")[0] for problem in solution.problems] == [
        "a cannot leave"]
    assert not solution.steps


def one_slide(reference, mover, along, length):
    """A joint whose mover slides `length` along `along` and is then out."""
    return StatedAssembly(reference=reference, states={
        "assembled": [StatedStep(mover, AssemblyMotion.slide_along(along, length), to="apart", leaves=True)]})


def board_on_a_rafter_and_a_long_dovetail():
    """A board held two ways: it slides 0.02 to free a rafter under it, and 0.3 to leave a dovetail."""
    members = [member(1, "board"), member(2, "rafter"), member(3, "middle", size=9)]
    joints = [AssemblyJoint("yose ari", {"rafter": 2, "board": 1}, two_step("rafter", "board", 0.02)),
              AssemblyJoint("dovetail", {"middle": 3, "board": 1}, one_slide("middle", "board", X, 0.3))]
    return members, joints


def moves_of(solution):
    return [[(move.member_key, direction(move), pytest.approx(float(move.distance))) for move in step.movements]
            for step in solution.steps]


def test_a_timber_free_to_slide_itself_does_so():
    members, joints = board_on_a_rafter_and_a_long_dovetail()
    solution = solve_assembly(members, joints, [AssemblyStage("top", members=pick(members, "board", "rafter"))])
    assert not solution.problems
    # Only the board holds the rafter, so the rafter makes the yose ari's slide and drops; then the board goes.
    assert moves_of(solution) == [[(2, (-1, 0, 0), 0.02)], [(2, (0, 0, -1), 0.3)], [(1, (1, 0, 0), 0.3)]]


def test_a_joint_part_way_along_a_slide_allows_only_that_slide():
    members, joints = board_on_a_rafter_and_a_long_dovetail()
    # The rafter stays, so the board would have to lift off it while still on the dovetail.
    solution = solve_assembly(members, joints, [AssemblyStage("board", members=pick(members, "board"))])
    assert "board cannot leave" in solution.problems[0].message
    # A unit that cannot get out is not moved at all.
    assert moves_of(solution) == []


def test_written_moves_that_do_not_free_a_unit_are_made_and_the_rest_is_solved():
    members, joints = board_on_a_rafter_and_a_long_dovetail()
    board, rafter = pick(members, "board", "rafter")
    written = AssemblyUnit([board], moves=[AssemblyMotion.slide_along(X, 0.02)])
    solution = solve_assembly(members, joints, [AssemblyStage("top", members=[written, rafter])])
    assert not solution.problems
    # The rafter leaves first. The board's written 0.02 is a stop part way along the dovetail; the rest is solved.
    assert moves_of(solution) == [[(2, (-1, 0, 0), 0.02)], [(2, (0, 0, -1), 0.28)],
                                  [(1, (1, 0, 0), 0.02)], [(1, (1, 0, 0), 0.28)]]
    # With the rafter staying, the board makes its written move and is then reported as held.
    solution = solve_assembly(members, joints, [AssemblyStage("top", members=[written])])
    assert "board cannot leave" in solution.problems[0].message
    assert moves_of(solution) == [[(1, (1, 0, 0), 0.02)]]


def test_timbers_take_turns_when_none_can_leave_outright():
    # Two boards over one rafter. Each slides its own way, still on the middle dovetail, before the
    # rafter can drop; then each slides the rest of the way off.
    members = [member(1, "front"), member(2, "back"), member(3, "rafter"), member(4, "middle", size=9)]
    joints = [AssemblyJoint("front yose ari", {"rafter": 3, "front": 1}, two_step("rafter", "front", 0.02)),
              AssemblyJoint("back yose ari", {"rafter": 3, "back": 2}, StatedAssembly(reference="rafter", states={
                  "assembled": [StatedStep("back", AssemblyMotion.slide_along(-X, 0.02), to="loose")],
                  "loose": [StatedStep("back", AssemblyMotion.slide_along(Z, 0.1), to="apart", leaves=True)]})),
              AssemblyJoint("front dovetail", {"middle": 4, "front": 1}, one_slide("middle", "front", X, 0.3)),
              AssemblyJoint("back dovetail", {"middle": 4, "back": 2}, one_slide("middle", "back", -X, 0.3))]
    solution = solve_assembly(members, joints, [AssemblyStage("top", members=pick(members, "front", "back", "rafter"))])
    assert not solution.problems
    assert moves_of(solution) == [[(1, (1, 0, 0), 0.02), (2, (-1, 0, 0), 0.02)], [(3, (0, 0, -1), 0.28)],
                                  [(1, (1, 0, 0), 0.28), (2, (-1, 0, 0), 0.28)]]
