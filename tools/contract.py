"""The family contract that tools/generate.py relies on, and its check. Plain Python.

    python3 tools/contract.py        # `make contract`: checks every family and test file, exit 1 on a breach

A family is a subpackage of families/ whose __init__.py defines REQUIRED. The options
in `add_common_arguments` belong to the tool (it steps `--seed` through a batch), so a
family's `add_arguments` never declares one of them; `generate(args)` still reads them,
`args.seed` above all.

`validate(args)` gives the family's `Validation` (core/rules.py) of the asset that `generate(args)`
makes, from its plan alone: it runs without Blender (`check_validate`). The tool refuses an asset
that breaks one of its rules, or one of core/built.py on the finished meshes.

The option that picks the kind lists every kind in its `choices`, no more than the sample
pictures hold (`check_kinds`): `make samples` draws each as the family's defaults make it.

Every family also has a seed sweep: `tests/pure_<family>.py`, which runs without Blender
(`make test-pure`), defines a test named `test_every_seed_*` that plans thousands of seeds
and holds the family's own rules on each (`check_sweep`).

A family that makes levels of detail says so in `level_triangles(args)`: a triangle suggestion for each
level of the chosen kind, the full one first. The tool then calls `generate(args)` once for each, `args.level`
saying which, and refuses an asset one of whose levels is not the asset (`tools.generate._build_levels`); a
test named `test_every_level_*` sweeps them (`check_levels`). Without it the tool refuses --lod.
`LEVEL_EASES`, falling shares of the slack, has the tool make an object that fails at a coarser level again with less
(`args.eased`, which `generate` then reads), and at last leave it at the level before.

Every random number comes from core/streams.py: no other module of families/ or core/ uses
`random` (`check_random`). A line that must says why, in a comment on it: `# random-ok: <why>`.

Another check is on every test file rather than a family: none makes a temp folder it leaves
behind (`check_temp`).
"""
import argparse
import ast
import glob
import importlib
import os
import pkgutil
import re
import sys

REQUIRED: tuple[str, ...] = ("DESCRIPTION", "add_arguments", "generate", "triangle_targets", "validate")
# top-level sidecar keys the tool reads: a batch names its files `<kind>_<seed>` and copies
# `variants` (what the seed chose) into its manifest
SIDECAR_KEYS: tuple[str, ...] = ("family", "kind", "variants")
SWEEP_PREFIX = "test_every_seed_"
LEVELS_PREFIX = "test_every_level_"
STREAMS = os.path.join("core", "streams.py")       # the one module that may use `random`
RANDOM = {"random", "secrets"}
RANDOM_EXCUSED = re.compile(r"#\s*random-ok:\s*\S")
LEAKS: tuple[str, ...] = ("mkdtemp", "mkstemp")     # tempfile's calls that leave removal to the caller
KEEPERS: tuple[str, ...] = ("NamedTemporaryFile", "TemporaryDirectory")    # these too, with delete=False
LEAK_OK = re.compile(r"#\s*temp-ok:\s*\S")            # an exception, with its reason, on the same line
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core.levels import LEVELS  # noqa: E402
from core.rules import Validation  # noqa: E402
from core.views import DEFAULT_VIEW, ENGINES, VIEWS  # noqa: E402


def add_common_arguments(parser: argparse.ArgumentParser) -> None:
    """The options every family gets from the tool, after its own."""
    parser.add_argument("--seed", type=int, default=0,
                        help="the asset's seed; with --count, the first of consecutive seeds")
    parser.add_argument("--out", help="GLB path; the sidecar <out>.json goes next to it")
    parser.add_argument("--preview", help="PNG preview path")
    parser.add_argument("--view", nargs="+", default=None, choices=VIEWS,
                        help=f"where --preview, or a batch's sheet, looks from (default: "
                             f"{DEFAULT_VIEW}, a three-quarter); several write a picture each, "
                             f"from one build, the view in its name")
    parser.add_argument("--plain", action="store_true",
                        help="--preview in one grey, glass darker, so only shape speaks; a "
                             "batch writes such a sheet beside the coloured one")
    parser.add_argument("--engine", default=None, choices=ENGINES,
                        help="what draws the pictures (default: eevee, in a fraction of the time; "
                             "cycles where it cannot run, or for a picture that must be right)")
    parser.add_argument("--preview-device", default="auto", choices=["auto", "CPU", "GPU"],
                        help="where Cycles runs (auto: whichever is less busy); eevee runs on "
                             "the GPU, so CPU draws with Cycles")
    parser.add_argument("--lod", nargs="+", type=int, default=None, metavar="N",
                        help="the levels of detail that go in the file, 0 the finest (default: that one alone, "
                             "its objects under their own names), for a family that makes them")
    parser.set_defaults(level=0, eased={})      # the one that the tool asks `generate` for, and an object's name -> the share of its slack
    parser.add_argument("--blend", help=".blend path, saved uncompressed")
    parser.add_argument("--count", type=int, default=None,
                        help="build this many assets, from --seed on, into --out-dir")
    parser.add_argument("--out-dir", help="batch folder: <kind>_<seed>.glb and .json per "
                                          "asset, manifest.json, sheet.png")
    parser.add_argument("--no-sheet", action="store_true",
                        help="batch without rendering the contact sheet")
    parser.add_argument("--sheet-only", action="store_true",
                        help="batch's contact sheets only: no GLB, sidecar or manifest")
    parser.add_argument("--jobs", type=int, default=None,
                        help="Blender processes that share out a batch's builds (default: a few, "
                             "one for a small batch); the files are the same whatever it is")


def family_parser(family) -> argparse.ArgumentParser:
    """The options of `family` alone, its own and the tool's: no arguments give its default asset."""
    p = argparse.ArgumentParser(add_help=False)
    family.add_arguments(p)
    add_common_arguments(p)
    return p


def kinds(family) -> list[str]:
    """Every kind of `family`: the choices of the option that stores `args.kind`."""
    return [kind for action in family_parser(family)._actions if action.dest == "kind"
            for kind in action.choices or ()]


def level_suggestions(family, args: argparse.Namespace) -> tuple[int, ...]:
    """The triangle suggestion of each level of detail that `family` makes of the chosen kind, the full one first:
    a family without `level_triangles` makes that one alone."""
    if hasattr(family, "level_triangles"):
        return tuple(family.level_triangles(args))
    return (family.triangle_targets(args)[0],)


def tool_options() -> set[str]:
    """Every option string the tool owns."""
    p = argparse.ArgumentParser(add_help=False)
    add_common_arguments(p)
    return set(p._option_string_actions)


def check_family(name: str, family) -> list[str]:
    """What `family` lacks or declares against the contract, one sentence each."""
    where = f"families/{name}/__init__.py"
    problems = [f"{where} does not define {attr}; add it (README.md, *Adding a family*)"
                for attr in REQUIRED if not hasattr(family, attr)]
    if hasattr(family, "add_arguments"):
        p = argparse.ArgumentParser(add_help=False)
        family.add_arguments(p)
        for opt in sorted(tool_options() & set(p._option_string_actions)):
            problems.append(f"{where}: add_arguments declares {opt}, which tools/generate.py "
                            f"owns; remove it (generate(args) still reads it from args)")
    problems += [f"{where}: PREVIEW_CYCLES names {view!r}; the views are {', '.join(VIEWS)}"
                 for view in getattr(family, "PREVIEW_CYCLES", ()) if view not in VIEWS]
    return problems


def check_kinds(name: str, family) -> list[str]:
    """Whether the family says which kinds it has, and no more than its sample pictures hold. One
    sentence, or none."""
    from tools.samples import share_out     # which imports this module
    found = kinds(family)
    if not found:
        return [f"families/{name}/__init__.py: the option that picks the kind has no choices; list the kinds there "
                f"(choices=sorted(KINDS)), from which `make samples` draws each of them"]
    try:
        share_out(found)
    except ValueError as err:
        return [f"{name}: {err}"]
    return []


def check_validate(name: str, family) -> list[str]:
    """Whether `validate` answers for the asset that the family's defaults give of every kind, one
    sentence each."""
    args = family_parser(family).parse_args([])
    default = getattr(args, "kind", None)
    return [problem for kind in kinds(family) or [default]
            for problem in _check_kind(name, family, argparse.Namespace(**{**vars(args), "kind": kind}))]


def _check_kind(name: str, family, args: argparse.Namespace) -> list[str]:
    where = f"families/{name}/__init__.py"
    asset = f"the default {args.kind}"
    try:
        told = family.validate(args)
    except Exception as err:  # noqa: BLE001 - any raise is a breach to report
        return [f"{where}: validate(args) raises {err!r} on {asset}; it reads the plan alone, without Blender, and "
                f"`make samples` gives a kind no option but its name and a seed: one that needs another gets that "
                f"option's default from its own data (default=None in add_arguments, resolved in spec_from_args)"]
    if not isinstance(told, Validation):
        return [f"{where}: validate(args) returns {type(told).__name__}, not a Validation (core/rules.py)"]
    if args.kind != told.kind:
        return [f"{where}: args.kind is {args.kind!r} where validate(args) says {told.kind!r}; the "
                f"option that picks the kind stores it there (dest=\"kind\"), for the tool to name a refused asset"]
    if told.problem:
        return [f"{where}: {asset} is refused: {told.problem}"]
    return []


def check_sidecar(name: str, doc: dict) -> list[str]:
    """What the sidecar `generate` returned lacks, one sentence each."""
    return [f"the {name} sidecar has no top-level {key!r}; add it to the dict "
            f"families/{name} generate() returns (its plan_to_dict)"
            for key in SIDECAR_KEYS if key not in doc]


def check_sweep(name: str, path: str | None = None) -> list[str]:
    """Whether the family's pure test file defines its seed sweep, read as source, so a
    file that fails to import is reported by its own run. One sentence, or none."""
    path = path or os.path.join(ROOT, "tests", f"pure_{name}.py")
    rel = os.path.relpath(path, ROOT)
    tests = []
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read(), path)
        tests = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    if any(t.startswith(SWEEP_PREFIX) for t in tests):
        return []
    return [f"{rel} has no seed sweep: add a test named {SWEEP_PREFIX}* that plans every "
            f"kind over thousands of seeds (each option forced, a few huge seeds) and holds "
            f"the family's rules on each plan; model it on tests/pure_vessels.py "
            f"test_every_seed_plans_and_no_part_meets_another"]


def check_levels(name: str, family, folder: str | None = None) -> list[str]:
    """Whether a family that makes levels of detail says how many of each kind, each with fewer triangles than
    the last, eases them by falling shares if at all, and has a test that sweeps them. One sentence for each breach."""
    if not hasattr(family, "level_triangles"):
        return []
    where, problems = f"families/{name}/__init__.py", []
    args = family_parser(family).parse_args([])
    for kind in kinds(family) or [getattr(args, "kind", None)]:
        args.kind = kind
        found = level_suggestions(family, args)
        if (not 2 <= len(found) <= len(LEVELS) or list(found) != sorted(set(found), reverse=True) or found[-1] <= 0
                or found[0] != family.triangle_targets(args)[0]):
            problems.append(f"{where}: level_triangles gives {found} for {kind}; give a suggestion for each of 2 to "
                            f"{len(LEVELS)} levels (core/levels.py), falling, the first that of triangle_targets")
    eases = getattr(family, "LEVEL_EASES", ())
    if list(eases) != sorted({e for e in eases if 0 < e < 1}, reverse=True):
        problems.append(f"{where}: LEVEL_EASES is {eases}; give falling shares of a level's slack, each between 0 and 1")
    folder = folder or os.path.join(ROOT, "tests")
    sources = []
    for path in sorted(glob.glob(os.path.join(folder, f"*_{name}*.py"))):
        with open(path, encoding="utf-8") as f:
            sources.append(f.read())
    if not any(f"def {LEVELS_PREFIX}" in source for source in sources):
        problems.append(f"tests/pure_{name}.py has no sweep of its levels: add a test named {LEVELS_PREFIX}* that holds "
                        f"levels_problem (tests/levels.py) on every level of many seeds of every kind; model it on "
                        f"tests/pure_vessels_levels.py")
    return problems


def check_random(source: str, rel: str) -> list[str]:
    """Every line of a module's source that uses `random` (Python's, numpy's, ...) rather than
    core/streams.py, one sentence each."""
    lines, found = source.splitlines(), set()
    for node in ast.walk(ast.parse(source, rel)):
        names = []
        if isinstance(node, ast.Import):
            names = [part for alias in node.names for part in alias.name.split(".")]
        elif isinstance(node, ast.ImportFrom):
            names = [*(node.module or "").split("."), *(alias.name for alias in node.names)]
        elif isinstance(node, ast.Attribute):
            names = [node.attr]
        if RANDOM & set(names) and not RANDOM_EXCUSED.search(lines[node.lineno - 1]):
            found.add(node.lineno)
    return [f"{rel} line {n} uses `random`: draw from a stream of core/streams.py named after the "
            f"part or the choice, or say why not on that line (`# random-ok: <why>`)" for n in sorted(found)]


def check_modules() -> list[str]:
    """`check_random` of every module of core/ and families/ but core/streams.py."""
    problems = []
    for top in ("core", "families"):
        for folder, _, files in sorted(os.walk(os.path.join(ROOT, top))):
            for path in (os.path.join(folder, f) for f in sorted(files) if f.endswith(".py")):
                rel = os.path.relpath(path, ROOT)
                if rel != STREAMS:
                    with open(path, encoding="utf-8") as f:
                        problems += check_random(f.read(), rel)
    return problems


def check_temp(source: str, where: str) -> list[str]:
    """The lines of a test file that name one of LEAKS, or call one of KEEPERS with
    delete=False, one sentence each."""
    lines = source.splitlines()
    problems = []
    for node in ast.walk(ast.parse(source, where)):
        names = [a.name for a in node.names] if isinstance(node, ast.ImportFrom) else []
        if isinstance(node, ast.Attribute):
            names = [node.attr]
        found = [n for n in names if n in LEAKS]
        if isinstance(node, ast.Call):
            called = getattr(node.func, "attr", getattr(node.func, "id", None))
            if called in KEEPERS and any(k.arg == "delete" and getattr(k.value, "value", None) is False
                                         for k in node.keywords):
                found = [f"{called}(delete=False)"]
        for name in found:
            if not LEAK_OK.search(lines[node.lineno - 1]):
                problems.append(f"{where}, line {node.lineno}: {name} leaves its files in the temp "
                                f"directory; use temp_dir(self) of tests/temp.py, removed when the "
                                f"test ends (or end the line with `# temp-ok: <reason>`)")
    return problems


def check_test_files() -> list[str]:
    """`check_temp` over every file in tests/."""
    problems = []
    for path in sorted(glob.glob(os.path.join(ROOT, "tests", "*.py"))):
        with open(path, encoding="utf-8") as f:
            problems += check_temp(f.read(), os.path.relpath(path, ROOT))
    return problems


def families() -> dict:
    """Every subpackage of families/, by name."""
    import families as pkg
    return {m.name: importlib.import_module(f"families.{m.name}")
            for m in pkgutil.iter_modules(pkg.__path__) if m.ispkg}


def main() -> int:
    found = families()
    problems = [msg for name, fam in sorted(found.items())
                for msg in check_family(name, fam) + check_sweep(name)]
    problems += [] if problems else [m for name, fam in sorted(found.items())
                                       for m in check_kinds(name, fam) + check_validate(name, fam) + check_levels(name, fam)]
    problems += check_test_files() + check_modules()
    for msg in problems:
        print(f"contract: {msg}")
    if not problems:
        print(f"contract: ok ({', '.join(sorted(found))})")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
