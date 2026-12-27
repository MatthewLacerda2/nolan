"""The sample pictures the operator judges the families by: PICTURES of a family at most, of
PER_PICTURE assets at most, in colour, each asset named by its kind and seed.

    make samples                              # every family, into out/samples
    make samples FAMILY=cars TO=/some/folder

A plain Python run that starts a headless Blender per family, JOBS at once; that Blender builds the
family's assets, and draws them once their sizes are known. The kinds come from the family's own
options (`kinds`, tools/contract.py) and share its places evenly; their seeds go up from 0, a refused one
passed over for the next. The assets are ordered by size and cut into pictures, so close sizes share
one and its scale suits them all. The same generators give the same assets in the same places; EEVEE rounds about
one pixel in a hundred otherwise from run to run, by one or two levels in 255, so a picture's bytes differ.

A family's old pictures in the folder go once its new ones are drawn; nothing else there is touched.
"""
import argparse
import concurrent.futures
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from typing import NamedTuple

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tools.contract import families, family_parser, kinds  # noqa: E402

PICTURES, PER_PICTURE = 4, 6    # the operator's limits, for a family and for a picture; no option changes them
COLUMNS = 3
CELL = (640, 540)               # pixels, one asset's: a full picture is 1920 by 1080
SAMPLES = 32
JOBS = 3                        # Blenders at once
REFUSED_MAX = 20                # seeds of one kind refused before the run gives the kind up


class Asset(NamedTuple):
    """One asset on its way into a picture."""
    size: float         # the diagonal of its box, m
    kind: str
    seed: int


def share_out(names: Sequence[str]) -> dict[str, int]:
    """How many assets of each kind a family's pictures hold: its places shared evenly, the first
    kinds taking what is left over. No kind has more than fills one picture, so a family of
    fewer than PICTURES kinds has a picture for each."""
    places = PICTURES * PER_PICTURE
    if len(names) > places:
        raise ValueError(f"{len(names)} kinds and room for {places} ({PICTURES} pictures of {PER_PICTURE}): "
                         f"split the family, or ask the operator for more pictures")
    each, over = divmod(places, len(names))
    return {name: min(PER_PICTURE, each + (i < over)) for i, name in enumerate(names)}


def pictures(assets: Sequence[Asset]) -> list[list[Asset]]:
    """The assets of each picture, the smallest first."""
    ordered = sorted(assets)
    return [ordered[i:i + PER_PICTURE] for i in range(0, len(ordered), PER_PICTURE)]


def old_pictures(folder: str, family: str) -> list[str]:
    """The names in `folder` that an earlier run gave this family's pictures."""
    return sorted(name for name in os.listdir(folder) if re.fullmatch(rf"{re.escape(family)}_\d+\.png", name))


def heaviest_first(found: dict) -> list[str]:
    """The families, the one of the most triangles first: it takes longest, and started last it
    would be waited for alone."""
    def suggestion(name: str) -> int:
        args = family_parser(found[name]).parse_args([])
        return max(found[name].triangle_targets(argparse.Namespace(**{**vars(args), "kind": kind}))[0]
                   for kind in kinds(found[name]))
    return sorted(found, key=lambda name: (-suggestion(name), name))


# ---------- inside Blender ----------------------------------------------------

def draw_family(name: str, folder: str) -> None:
    """Build and draw the pictures of one family into `folder`, in this Blender."""
    import bpy

    from core.preview import world_corners
    from core.rules import FLOOR, box_of
    from core.sheet import load_asset, render_sheet, save_asset
    from core.views import DEFAULT_VIEW
    from tools.generate import Refused, build_asset, drawing, empty_scene

    start = time.perf_counter()
    family = families()[name]
    args = family_parser(family).parse_args([])
    args.family = name
    sides = {}
    with tempfile.TemporaryDirectory(prefix=".nolan_samples_", dir=folder) as tmp:
        def kept(asset: Asset) -> str:
            return os.path.join(tmp, f"{asset.kind}_{asset.seed}.blend")

        for kind, wanted in share_out(kinds(family)).items():
            args.kind, args.seed, made = kind, 0, 0
            while made < wanted:
                try:
                    objs, _doc, side = build_asset(family, args)
                    bpy.context.view_layer.update()     # where the objects are is read from their matrices
                    low, high = box_of(world_corners(objs))
                    asset = Asset(math.dist(low, high), kind, args.seed)
                    if (side.axis, side.way) != (FLOOR.axis, FLOOR.way):
                        # what hangs shares its picture with what stands: foot by foot, at the scale of the tallest
                        for obj in objs:
                            obj.location.z -= low[2]
                    save_asset(kept(asset), objs)
                    sides[asset] = side
                    made += 1
                except Refused as err:
                    print(f"[nolan] {err}; the next seed takes its place", flush=True)
                    if args.seed - made + 1 >= REFUSED_MAX:
                        raise SystemExit(f"[nolan] {name} {kind}: {REFUSED_MAX} seeds refused; no samples")
                args.seed += 1
        drawn = [f"{name}_{i}.png" for i, _ in enumerate(pictures(list(sides)), 1)]
        for picture, assets in zip(drawn, pictures(list(sides))):
            empty_scene()
            used = render_sheet(os.path.join(tmp, picture), [load_asset(kept(a)) for a in assets],
                                [f"{a.kind} {a.seed}" for a in assets], samples=SAMPLES,
                                sides=[sides[a] for a in assets], columns=COLUMNS, cell_size=CELL,
                                **drawing(family, args, DEFAULT_VIEW))
        for picture in old_pictures(folder, name):
            os.remove(os.path.join(folder, picture))
        for picture in drawn:
            os.replace(os.path.join(tmp, picture), os.path.join(folder, picture))
    print(f"[nolan] {name}: {len(drawn)} pictures of {len(sides)} assets, drawn with {used}, "
          f"{time.perf_counter() - start:.0f} s", flush=True)


# ---------- the command -------------------------------------------------------

def draw(names: Sequence[str], folder: str) -> list[str]:
    """Draw the families `names`, each in a Blender of its own, JOBS at once. Returns those that failed,
    whose old pictures are left as they were."""
    failed, running = [], set()

    def one(name: str) -> int:
        with subprocess.Popen(
                [os.environ.get("BLENDER") or "blender", "-b", "--factory-startup", "--python-exit-code", "1",
                 "-P", os.path.abspath(__file__), "--", name, folder],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace") as process:
            running.add(process)
            told = process.communicate()[0]
            running.discard(process)
        lines = told.splitlines(keepends=True)
        print("".join(lines if process.returncode else [li for li in lines if li.startswith("[nolan]")]),
              end="", flush=True)
        return process.returncode

    pool = concurrent.futures.ThreadPoolExecutor(JOBS)
    try:
        jobs = {pool.submit(one, name): name for name in names}
        for job in concurrent.futures.as_completed(jobs):
            if job.result():
                failed.append(jobs[job])
    finally:        # reached early when the run is stopped: what waits never starts, what runs ends
        pool.shutdown(wait=False, cancel_futures=True)
        for process in list(running):
            process.terminate()
    return sorted(failed)


def main(argv: list[str]) -> None:
    found = families()
    p = argparse.ArgumentParser(prog="tools/samples.py", description=f"At most {PICTURES} pictures of "
                                f"{PER_PICTURE} assets of every family, for the operator")
    p.add_argument("--family", choices=sorted(found), help="this one alone")
    p.add_argument("--to", default=os.path.join(ROOT, "out", "samples"), help="the folder (default: out/samples)")
    args = p.parse_args(argv)
    wanted = {args.family: found[args.family]} if args.family else found
    for name, family in wanted.items():
        try:
            share_out(kinds(family))
        except ValueError as err:
            p.error(f"{name}: {err}")
    folder = os.path.abspath(args.to)
    os.makedirs(folder, exist_ok=True)
    start = time.perf_counter()
    failed = draw(heaviest_first(wanted), folder)
    print(f"[nolan] {len(wanted) - len(failed)} of {len(wanted)} families drawn into {folder} in "
          f"{time.perf_counter() - start:.0f} s")
    if failed:
        raise SystemExit(f"[nolan] failed, their old pictures left there: {', '.join(failed)} (what they printed is above)")


def _on_terminate(*_) -> None:
    raise SystemExit("[nolan] terminated")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _on_terminate)        # so that the temporary folder goes
    if "--" in sys.argv:
        draw_family(*sys.argv[sys.argv.index("--") + 1:])
    else:
        main(sys.argv[1:])
