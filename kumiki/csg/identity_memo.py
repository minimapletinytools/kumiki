"""Values derived from an immutable object, worked out once and kept on that object.

The object owns what is derived from it: it goes when the object does, and a copy made with
`dataclasses.replace` starts with none. Nothing is kept in a module-level table.
"""

import functools
from typing import Any, Callable, Dict, Hashable, TypeVar

Result = TypeVar("Result")

_KEPT = "_kept_derived"


def kept_on(owner: Any, key: Hashable, compute: Callable[[], Result]) -> Result:
    """Return `compute()`, worked out once and kept on `owner` under `key`.

    `owner` must not change afterwards in any way `compute` depends on.
    """
    kept: Dict[Hashable, Any] = owner.__dict__.setdefault(_KEPT, {})
    if key not in kept:
        kept[key] = compute()
    return kept[key]


def memo_by_identity(compute: Callable[..., Result]) -> Callable[..., Result]:
    """Memoize `compute(obj, *args)` on `obj` itself, per hashable `args`."""

    @functools.wraps(compute)
    def memoized(obj: Any, *args: Hashable) -> Result:
        return kept_on(obj, (compute, args), lambda: compute(obj, *args))

    return memoized
