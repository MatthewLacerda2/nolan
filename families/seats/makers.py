"""Every kind of the family, and what makes it: a spec of its own, whose fields are the options it takes, and what plans it,
describes it and holds it to its rules. A new kind that is put together differently is a row here. Pure Python."""
from collections.abc import Callable
from dataclasses import dataclass, fields
from typing import Any

from core.rules import Problem, Range

from . import kinds, plan, rules, spec
from .office import kinds as desk
from .office import plan as office
from .office import rules as office_rules
from .office.spec import OfficeSpec
from .piece import Piece
from .upholstered import kinds as soft
from .upholstered import pillow
from .upholstered import plan as sofa
from .upholstered import rules as sofa_rules
from .upholstered.spec import SofaSpec


@dataclass(frozen=True)
class Maker:
    spec: type                                  # (kind, seed, color_seed, style, place, and its options)
    plan: Callable[[Any], Piece]
    sidecar: Callable[[Any], dict]
    problem: Callable[[Any], Problem | None]
    size_ranges: Callable[[Any], tuple[Range, Range, Range]]
    triangles: tuple[int, int]                  # suggestion and ceiling
    coarser: tuple[int, ...]                    # and the suggestions at levels 1 and 2

    @property
    def options(self) -> set[str]:
        return {f.name for f in fields(self.spec)}


MAKERS: dict[str, Maker] = {
    **{name: Maker(spec.SeatSpec, plan.plan_seat, plan.plan_to_dict, rules.seat_problem, rules.size_ranges, (k.triangle_suggestion, k.triangle_ceiling), k.coarser_suggestions)
       for name, k in kinds.KINDS.items()},
    **{name: Maker(SofaSpec, sofa.plan_sofa, sofa.plan_to_dict, sofa_rules.sofa_problem, sofa_rules.size_ranges, (k.triangle_suggestion, k.triangle_ceiling), k.coarser_suggestions)
       for name, k in soft.SOFT_KINDS.items()},
    "pillow": Maker(pillow.PillowSpec, pillow.plan_pillow, pillow.plan_to_dict, pillow.pillow_problem, pillow.size_ranges,
                    (pillow.TRIANGLE_SUGGESTION, pillow.TRIANGLE_CEILING), pillow.COARSER_SUGGESTIONS),
    "office": Maker(OfficeSpec, office.plan_office, office.plan_to_dict, office_rules.office_problem, office_rules.size_ranges,
                    (desk.TRIANGLE_SUGGESTION, desk.TRIANGLE_CEILING), desk.COARSER_SUGGESTIONS),
}


def spec_of(kind: str, **options):
    """A kind's spec; an option that it does not take is refused unless it is None."""
    maker = MAKERS[kind]
    given = {name: value for name, value in options.items() if value is not None}
    strange = sorted(set(given) - maker.options)
    if strange:
        raise ValueError(f"a {kind} takes no {', '.join(strange)}")
    return maker.spec(kind=kind, **given)


def plan_of(spec) -> Piece:
    return MAKERS[spec.kind].plan(spec)
