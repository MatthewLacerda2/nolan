"""User-facing parameters for one vessel."""
from dataclasses import dataclass

from .kinds import KINDS, SURFACES


@dataclass(frozen=True)
class VesselSpec:
    """Everything needed to build one vessel. Frozen; invalid values raise ValueError.

    `seed` picks the form (unless `form` names one), its structure (wall, feature, foot,
    rim, handle, saucer) and its dimensions; `color_seed` picks the colours only (None = same
    as `seed`). `material`, `handle`, `saucer` and `feature` override the seed's choice, within
    what the form comes in."""

    kind: str = "cup"
    seed: int = 0
    color_seed: int | None = None
    form: str | None = None
    material: str | None = None
    handle: str | None = None
    saucer: bool | None = None
    feature: str | None = None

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
        if self.material is not None and self.material not in SURFACES:
            raise ValueError(f"material must be one of {sorted(SURFACES)}, not {self.material!r}")
        if self.form is not None:
            problem = self.misfit(self.form)
            if problem:
                raise ValueError(problem)
        elif not self.forms():
            raise ValueError(f"no {self.kind} form takes material={self.material}, "
                             f"handle={self.handle}, saucer={self.saucer}, feature={self.feature}")

    def misfit(self, form_name: str) -> str | None:
        """Why the overrides do not fit form `form_name`, or None when they do."""
        form = KINDS[self.kind].rows[form_name]
        if self.material is not None and self.material not in form.materials:
            return (f"a {form_name} is not made of {self.material}; choose from "
                    f"{sorted(form.materials)}")
        if self.handle is not None and self.handle not in form.handles:
            return (f"a {form_name} takes no {self.handle!r} handle; choose from "
                    f"{sorted(set(form.handles))}")
        if self.saucer and form.saucer == 0:
            return f"a {form_name} has no saucer"
        if self.saucer and self.material and not form.saucer_in(self.material):
            return f"a {form_name} of {self.material} has no saucer"
        materials = [self.material] if self.material else form.materials
        if self.feature is not None:
            fits = {f for m in materials for f in form.features_in(m)}
            if self.feature not in fits:
                of = f" of {self.material}" if self.material else ""
                return f"a {form_name}{of} takes no {self.feature!r}; choose from {sorted(fits)}"
            if self.saucer and not any(self.feature in form.features_in(m) and form.saucer_in(m) for m in materials):
                return f"a {form_name} takes no saucer with {self.feature!r}: no material has both"
        return None

    def forms(self) -> tuple[str, ...]:
        """The kind's forms the seed picks among (repeated for odds): the one named, or
        every form the overrides fit."""
        if self.form is not None:
            return (self.form,)
        return tuple(f for f in KINDS[self.kind].forms if self.misfit(f) is None)
