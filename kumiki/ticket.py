"""Ticket system for hierarchical naming and metadata.

Tickets are immutable labels that can be attached to timbers, joints, accessories,
and feature concepts. The path field encodes hierarchy using '/' as a separator,
e.g. "posts/frontleft" or "door/boards/1". Folders are implicit in the path and
will be rendered as actual folders in the layer view.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from enum import Enum
from itertools import count
from typing import Dict, Iterable, NewType, Optional, Union

from typing_extensions import Self, deprecated

# The one kumiki import here, and the reason timber_features is its own module:
# reference_features names timber features, and timber.py imports this file.
from .timber_features import (LONG_TIMBER_FEATURES, LongEdgeOrCenterline,
                              SomeTimberFeature, TimberFeature, TimberLongEdge,
                              TimberLongFaceCenterline)
from kumiki.materials import MaterialName, as_material_name
from kumiki.user_warnings import warn_user

# The path a Ticket has when nobody gave it one. Code that displays a name
# needs to recognise it, since it is a placeholder rather than a name; it was
# a bare literal in eight places before this.
UNNAMED_TICKET_PATH = "[no-name]"

KumikiId = NewType("KumikiId", int)
"""Runtime-only identifier type for the Kumiki viewer. See Ticket.kumiki_id."""

_kumiki_id_COUNTER = count(1)


def _next_kumiki_id() -> KumikiId:
    return KumikiId(next(_kumiki_id_COUNTER))


class Member(str, Enum):
    """The structural role a timber plays in a frame.

    Roles form a tree (see _MEMBER_PARENT): a summer beam is a beam, and a beam
    is horizontal. A timber wears at most one of these; ask about the broader
    roles with is_a rather than tagging them as well.

    Closed on purpose: the drawing system will key default marking instructions
    off these names, and a role with no instructions of its own can fall back to
    its parent's. Adding a role is a line here and a line in _MEMBER_PARENT; a
    label that is not a structural role belongs in a GenericTag.
    """

    VERTICAL = "vertical"
    POST = "post"
    CORNER_POST = "corner_post"
    QUEEN_POST = "queen_post"
    KING_POST = "king_post"
    STUD = "stud"

    HORIZONTAL = "horizontal"
    SILL = "sill"
    MUDSILL = "mudsill"
    JOIST = "joist"
    RIM_JOIST = "rim_joist"
    FLOOR_JOIST = "floor_joist"
    GIRDER = "girder"
    BEAM = "beam"
    SUMMER_BEAM = "summer_beam"
    TIE_BEAM = "tie_beam"
    RIDGE_BEAM = "ridge_beam"
    PLATE = "plate"
    TOP_PLATE = "top_plate"
    COLLAR_TIE = "collar_tie"
    GIRT = "girt"
    PURLIN = "purlin"

    RAFTER = "rafter"
    PRINCIPAL_RAFTER = "principal_rafter"
    COMMON_RAFTER = "common_rafter"

    BRACE = "brace"
    KNEE_BRACE = "knee_brace"

    def is_a(self, other: Union["Member", str]) -> bool:
        """True if this role is *other* or a kind of it. POST.is_a(POST) is True."""
        target = Member(other)
        current: Optional["Member"] = self
        while current is not None:
            if current is target:
                return True
            current = _MEMBER_PARENT[current]
        return False


# The member tree: each role maps to the role it is a kind of, roots to None.
# The indentation is the hierarchy.
_MEMBER_PARENT: Dict[Member, Optional[Member]] = {
    Member.VERTICAL: None,
        Member.POST: Member.VERTICAL,
            Member.CORNER_POST: Member.POST,
            Member.QUEEN_POST: Member.POST,
            Member.KING_POST: Member.POST,
        Member.STUD: Member.VERTICAL,
    Member.HORIZONTAL: None,
        Member.SILL: Member.HORIZONTAL,
            Member.MUDSILL: Member.SILL,
        Member.JOIST: Member.HORIZONTAL,
            Member.RIM_JOIST: Member.JOIST,
            Member.FLOOR_JOIST: Member.JOIST,
        Member.GIRDER: Member.HORIZONTAL,
        Member.BEAM: Member.HORIZONTAL,
            Member.SUMMER_BEAM: Member.BEAM,
            Member.TIE_BEAM: Member.BEAM,
            Member.RIDGE_BEAM: Member.BEAM,
        Member.PLATE: Member.HORIZONTAL,
            Member.TOP_PLATE: Member.PLATE,
        Member.COLLAR_TIE: Member.HORIZONTAL,
        Member.GIRT: Member.HORIZONTAL,
        Member.PURLIN: Member.HORIZONTAL,
    Member.RAFTER: None,
        Member.PRINCIPAL_RAFTER: Member.RAFTER,
        Member.COMMON_RAFTER: Member.RAFTER,
    Member.BRACE: None,
        Member.KNEE_BRACE: Member.BRACE,
}


def _validate_member_tree() -> None:
    """A role missing from the tree would silently read as a root."""
    missing = sorted(member.value for member in Member if member not in _MEMBER_PARENT)
    assert not missing, f"Member roles missing from _MEMBER_PARENT: {missing}"
    for member in Member:
        seen = set()
        current: Optional[Member] = member
        while current is not None:
            assert current not in seen, f"Cycle in the member tree at '{current.value}'"
            seen.add(current)
            current = _MEMBER_PARENT[current]


_validate_member_tree()


@dataclass(frozen=True)
class TimberTag(ABC):
    """A label on a timber ticket.

    The kind is the concrete subclass. A tag carries nothing but its name;
    anything shared between timbers wearing the same tag is looked up by that
    name elsewhere.
    """

    name: str


@dataclass(frozen=True)
class GenericTag(TimberTag):
    """User-space label. Bare strings become these."""


@dataclass(frozen=True)
class SliceTag(TimberTag):
    """Names a slice section this timber belongs to."""


@dataclass(frozen=True)
class MemberTag(TimberTag):
    """Names this timber's structural role. The name must be a Member value."""

    def __post_init__(self) -> None:
        try:
            member = Member(self.name)
        except ValueError:
            allowed = ", ".join(m.value for m in Member)
            raise ValueError(
                f"MemberTag name must be one of the Member values, got {self.name!r}. "
                f"Allowed: {allowed}"
            ) from None
        # Member is a str enum, so store the plain value and keep MemberTag
        # equality the same whether it was built from Member.POST or "post".
        object.__setattr__(self, "name", member.value)

    @property
    def member(self) -> Member:
        return Member(self.name)

    def is_a(self, other: Union[Member, str]) -> bool:
        """True if this tag's role is *other* or a kind of it."""
        return self.member.is_a(other)


def as_timber_tag(value: Union[TimberTag, str]) -> TimberTag:
    """Convert a tag parameter to a TimberTag, a bare string becoming a GenericTag."""
    if isinstance(value, TimberTag):
        return value
    if isinstance(value, str):
        return GenericTag(value)
    raise TypeError(f"Expected a TimberTag or a str, got {type(value).__name__}")


def normalize_timber_tags(tags: Iterable[Union[TimberTag, str]]) -> tuple[TimberTag, ...]:
    """Coerce, strip, drop empty names, dedupe on (kind, name), and sort for a stable order."""
    normalized: list[TimberTag] = []
    seen: set[tuple[type, str]] = set()
    for tag in tags:
        coerced = as_timber_tag(tag)
        stripped = coerced.name.strip()
        if not stripped:
            continue
        if stripped != coerced.name:
            coerced = replace(coerced, name=stripped)
        key = (type(coerced), coerced.name)
        if key in seen:
            continue
        seen.add(key)
        normalized.append(coerced)
    normalized.sort(key=lambda tag: (type(tag).__name__, tag.name))

    # A timber is one member. Two roles at once would leave the drawing system
    # with two sets of default marking instructions and no way to choose; a
    # broader role is a question for Member.is_a, not a second tag.
    members = [tag.name for tag in normalized if isinstance(tag, MemberTag)]
    if len(members) > 1:
        raise ValueError(f"A timber has one member role, got {members}")

    return tuple(normalized)


#: The TimberFeature members primary_reference_edge answers with, by kind.
_LONG_EDGE_FEATURES = frozenset(edge.to for edge in TimberLongEdge)
_LONG_FACE_CENTERLINE_FEATURES = frozenset(
    centerline.to for centerline in TimberLongFaceCenterline)


def normalize_reference_features(
    features: Iterable[SomeTimberFeature],
) -> tuple[TimberFeature, ...]:
    """Widen each to a TimberFeature, reject the short ones, dedupe, keep order.

    Order is the whole of the priority, so it is preserved exactly and a repeat
    is dropped at its later position rather than its earlier one.

    A reference has to be something the timber will still have after it is cut
    to length, which is what rules out the ends, the eight short edges and the
    corners: each of those moves with an end cut, so measuring from one means
    measuring from something that shifts when the length changes. What is left
    is LONG_TIMBER_FEATURES -- the long faces, the arrises, the two center
    planes and the five centerlines.
    """
    normalized: list[TimberFeature] = []
    for feature in features:
        # TimberLongFace, TimberCenterplane and the rest are subsets of
        # TimberFeature sharing its values; `.to` is how each widens.
        widened = feature.to
        assert widened in LONG_TIMBER_FEATURES, (
            f"reference feature {widened.name} is not a long feature. A reference "
            f"must survive an end cut, so it has to be a long face, an arris, a "
            f"center plane or a centerline -- not an end, a short edge or a corner."
        )
        if widened in normalized:
            continue
        normalized.append(widened)
    return tuple(normalized)


@dataclass(frozen=True)
class Ticket(ABC):
    """Base ticket shared by all ticket categories.

    The category is represented by the concrete subclass rather than an enum field.

    path: hierarchical identifier using '/' as separator.
          e.g. "posts/frontleft", "door/boards/1"
          The last segment is the display name; preceding segments are folder names.
    """

    path: str = UNNAMED_TICKET_PATH
    # Runtime-only identifier for the Kumiki viewer. It has no meaning outside
    # the viewer runtime and should not be used as persistent data.
    kumiki_id: KumikiId = field(
        default_factory=_next_kumiki_id, init=False, compare=False, repr=False
    )

    def get_name(self) -> str:
        """Return the display name: the last segment of the path."""
        return self.path.rsplit("/", 1)[-1]

@dataclass(frozen=True)
class TimberTicket(Ticket):
    """Ticket metadata for physical timber members."""

    #: What it is made of: a name in the frame's MaterialDatabase. Text is made a MaterialName.
    material: Union[MaterialName, str, None] = None

    #: Where this timber is measured from, most important first. The first is
    #: the primary reference -- the one a drawing marks in red -- and the rest
    #: are fallbacks for when it cannot answer.
    #:
    #: Every entry must be a LONG feature: a long face, an arris, a center
    #: plane, or a centerline. See normalize_reference_features.
    #:
    #: Write these as TimberFeature members. That is the one enum with a name
    #: for all of them, so a mixed list reads as one vocabulary rather than
    #: four. A narrow member is widened if one arrives -- code holding a
    #: TimberLongFace should not have to say `.to` -- but the field always
    #: holds TimberFeature, which is why it says so.
    reference_features: tuple[TimberFeature, ...] = ()

    # Strings are coerced to GenericTag, the same way Timber's factories take
    # either a TimberTicket or a bare name.
    tags: tuple[TimberTag, ...] = ()

    def __post_init__(self) -> None:
        if self.material is not None:
            object.__setattr__(self, "material", as_material_name(self.material))
        object.__setattr__(self, "tags", normalize_timber_tags(self.tags))
        object.__setattr__(
            self, "reference_features",
            normalize_reference_features(self.reference_features))

    def primary_reference_edge(self) -> Optional[LongEdgeOrCenterline]:
        """The highest-priority reference feature that is a line, or None.

        An arris, the timber's axis, or a long face's centerline -- whichever
        of those comes first in reference_features. Faces and center planes are
        skipped rather than turned into one: a drawing's reference edge is a
        line, and this reports the line the author asked for rather than
        inventing one from two faces they might not have meant as a pair.

        Returned as the narrow type, so it goes straight into measuring's
        locate_edge or locate_long_face_centerline.
        """
        for feature in self.reference_features:
            if feature in _LONG_EDGE_FEATURES:
                return feature.long_edge()
            if feature is TimberFeature.CENTERLINE:
                return feature.centerline()
            if feature in _LONG_FACE_CENTERLINE_FEATURES:
                return feature.long_face_centerline()
        return None

    def with_tags(self, *tags: Union[TimberTag, str]) -> Self:
        """Return a copy of this ticket carrying these tags as well as its own."""
        return self._replace_tags((*self.tags, *tags))

    def with_member(self, member: Union[Member, str]) -> Self:
        """Return a copy in this member role, replacing whatever role it had.

        with_tags cannot do this: a second role is an error, not an addition.
        """
        kept = tuple(tag for tag in self.tags if not isinstance(tag, MemberTag))
        return self._replace_tags((*kept, MemberTag(member)))

    def _replace_tags(self, tags: Iterable[Union[TimberTag, str]]) -> Self:
        updated = replace(self, tags=tuple(tags))
        # replace() re-runs __init__, which mints a fresh kumiki_id. The viewer
        # identifies a member by that id, so the original has to come across.
        object.__setattr__(updated, "kumiki_id", self.kumiki_id)
        return updated


@dataclass(frozen=True)
class AccessoryTicket(Ticket):
    """Ticket metadata for accessories (pegs, wedges, hardware, etc.)."""

    #: What it is made of: a name in the frame's MaterialDatabase. Text is made a MaterialName.
    material: Union[MaterialName, str, None] = None

    def __post_init__(self) -> None:
        if self.material is not None:
            object.__setattr__(self, "material", as_material_name(self.material))


@dataclass(frozen=True)
class BoardTicket(TimberTicket):
    """Ticket metadata for board-like members."""

@dataclass(frozen=True)
class JointTicket(Ticket):
    """Concept ticket metadata for joints."""
    joint_type: Optional[str] = None

    # Accepted and discarded, for patterns written when tags lived on every
    # ticket. Joints will get their own tagging system; until then a tag here
    # would land somewhere nothing reads, so it is dropped rather than kept --
    # ticket.tags stays empty, and the warning says so. This used to be a
    # TypeError, which was louder but stopped old patterns opening at all.
    tags: tuple = ()

    def __post_init__(self) -> None:
        if self.tags:
            warn_user(
                f"JointTicket({self.path!r}) was given tags {tuple(self.tags)!r}. Joints do "
                "not carry tags yet, so these are discarded. Move them to the timbers the "
                "joint is cut on, or drop them."
            )
            object.__setattr__(self, "tags", ())
