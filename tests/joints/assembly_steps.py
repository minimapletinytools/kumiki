"""How one timber of a joint moves against another when the joint alone is taken apart."""

import numpy as np

from kumiki import Frame, solve_frame_assembly


def slides_of(joint, path, against):
    """Return the slides timber `path` makes relative to timber `against`, in turn, as
    (unit direction, distance, exact). The last slide is only as long as the joint asks."""
    frame = Frame.from_joints([joint]).with_assembly_beta()
    keys = {cut.timber.ticket.path: cut.timber.ticket.kumiki_id for cut in frame.cut_timbers}
    solution = solve_frame_assembly(frame)
    assert solution is not None and not solution.problems, solution
    found = []
    for step in solution.steps:
        moved = {keys[path]: np.zeros(3), keys[against]: np.zeros(3)}
        exact = False
        for movement in step.movements:
            if movement.member_key in moved:
                moved[movement.member_key] = np.array([float(v) for v in movement.direction]) * float(movement.distance)
                exact = exact or movement.exact
        relative = moved[keys[path]] - moved[keys[against]]
        distance = float(np.linalg.norm(relative))
        if distance > 1e-12:
            found.append((relative / distance, distance, exact))
    return found
