"""User-facing parameters for one vessel."""
from dataclasses import dataclass

from .kinds import FORMS, KINDS, MATERIALS


@dataclass(frozen=True)
class VesselSpec:
    """Everything needed to build one vessel. Frozen; invalid values raise ValueError.

    `seed` picks the form (unless `form` names one), its structure (wall, foot, rim,
    handle, saucer) and its dimensions; `color_seed` picks the colours only (None = same
    as `seed`). `material`, `handle` and `saucer` override the seed's choice, within
    what the form comes in."""

    kind: str = "cup"
    seed: int = 0
    color_seed: int | None = None
    form: str | None = None
    material: str | None = None
    handle: str | None = None
    saucer: bool | None = None

    def __post_init__(self) -> None:
        if self.kind not in KINDS:
            raise ValueError(f"Unknown kind {self.kind!r}; choose from {sorted(KINDS)}")
        if self.seed < 0:
            raise ValueError("seed must be non-negative")
        if self.color_seed is not None and self.color_seed < 0:
            raise ValueError("color_seed must be non-negative")
        forms = sorted(set(KINDS[self.kind].forms))
        if self.form is not None and self.form not in forms:
            raise ValueError(f"form {self.form!r} is not a {self.kind}; choose from {forms}")
        if self.material is not None and self.material not in MATERIALS:
            raise ValueError(f"material must be one of {sorted(MATERIALS)}, not {self.material!r}")
        if self.form is not None:
            problem = self.misfit(self.form)
            if problem:
                raise ValueError(problem)
        elif not self.forms():
            raise ValueError(f"no {self.kind} form takes material={self.material}, "
                             f"handle={self.handle}, saucer={self.saucer}")

    def misfit(self, form_name: str) -> str | None:
        """Why the overrides do not fit form `form_name`, or None when they do."""
        form = FORMS[form_name]
        if self.material is not None and self.material not in form.materials:
            return (f"a {form_name} is not made of {self.material}; choose from "
                    f"{sorted(form.materials)}")
        if self.handle is not None and self.handle not in form.handles:
            return (f"a {form_name} takes no {self.handle!r} handle; choose from "
                    f"{sorted(set(form.handles))}")
        if self.saucer and form.saucer == 0:
            return f"a {form_name} has no saucer"
        return None

    def forms(self) -> tuple[str, ...]:
        """The kind's forms the seed picks among (repeated for odds): the one named, or
        every form the overrides fit."""
        if self.form is not None:
            return (self.form,)
        return tuple(f for f in KINDS[self.kind].forms if self.misfit(f) is None)
