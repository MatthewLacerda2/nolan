"""Headless generator for any family. The family is the first argument after `--`.

    blender -b --factory-startup -P tools/generate.py -- buildings \
        --archetype brownstone --floors 4 --width 6.5 --depth 14 --seed 3 \
        --out out/buildings/brownstone.glb --preview out/buildings/brownstone.png

    blender -b --factory-startup -P tools/generate.py -- cars --kind sedan \
        --count 12 --seed 1 --out-dir out/cars/sedan_batch

    blender -b --factory-startup -P tools/generate.py -- --help            # families
    blender -b --factory-startup -P tools/generate.py -- buildings --help  # its options

Common options (every family; tools/contract.py, `add_common_arguments`):
    --seed            the asset's seed (default 0); with --count, the first of the batch
    --out             GLB output path (optional); a sidecar <out>.json is written next to it
    --preview         PNG preview path (optional)
    --view V ...      what --preview, or a batch's sheet, shows: front (the default, a
                      three-quarter), side, rear, above, below, eye-level or close-up (core/views.py).
                      Several give a picture each from one build, named <name>_<view>.png
    --plain           --preview in one grey, glass darker, so only shape speaks; a batch
                      writes sheet_plain.png beside sheet.png. The GLB keeps its colours
    --engine          eevee (the default) or cycles, slower and right where eevee is not
                      (core/preview.py)
    --preview-device  where Cycles runs: auto (whichever is less busy), CPU or GPU. eevee runs
                      on the GPU only, so CPU draws with Cycles
    --blend           .blend output path (optional), saved uncompressed
    --count N         a batch: N assets from consecutive seeds, into --out-dir
    --out-dir         the batch folder: <kind>_<seed>.glb and .json, manifest.json and
                      sheet.png, its assets in rows of 8 with their seeds (sheet_01.png,
                      ... past SHEET_CELLS assets)
    --no-sheet        a batch without the contact sheet
    --sheet-only      a batch's sheets and nothing else: no GLB, sidecar or manifest
    --jobs N          Blender processes that share out a batch's builds (default: JOBS, fewer
                      for a small batch); the files are the same whatever it is

An asset that breaks a rule or fails to build is refused: nothing of it is written, what an
earlier run left under its names is removed, a batch goes on without it, and the exit code is 1.

A family is a subpackage of families/ with the names in tools/contract.py, REQUIRED,
and optionally PREVIEW_SEE_THROUGH and PREVIEW_CYCLES; its sidecar carries top-level `family`, `kind` and
`variants`, which name a batch's files and fill its manifest.
"""
import argparse
import concurrent.futures
import functools
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from collections.abc import Mapping, Sequence

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.export import export_glb, triangle_counts, write_sidecar  # noqa: E402
from core.built import built_problem  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.rules import Problem, Side  # noqa: E402
from core.sheet import COLUMNS, ROWS, load_asset, render_sheet, save_asset  # noqa: E402
from core.views import DEFAULT_VIEW  # noqa: E402
from tools.contract import add_common_arguments, check_sidecar, families  # noqa: E402

SHEET_CELLS = COLUMNS * ROWS     # assets per sheet
SINGLE_ONLY = ("out", "preview", "blend")    # options a batch refuses
JOBS = 3                         # processes that build a batch, unless --jobs says otherwise
SEEDS_PER_JOB = 4                # by default, fewer than this do not repay starting a process
NOT_IN_MANIFEST = ("--out-dir", "--jobs")    # how a run was made, not what it made
SHARE = "--share"                # how a process is told to build a share of a batch
ASSET_END = "[nolan] ----"       # the line after all that a share printed about one asset


class Refused(Exception):
    """An asset that breaks a rule or could not be made. Its text names the family, the kind and
    the seed, then the `Problem`."""

    def __init__(self, args, problem: Problem) -> None:
        super().__init__(f"{args.family} {args.kind} seed {args.seed} is refused: {problem}")
        self.problem = problem


def _triangle_line(total: int, family, args) -> str:
    """The count beside the kind's suggestion (a signal) and ceiling."""
    suggestion, ceiling = family.triangle_targets(args)
    return f"{total} triangles (suggestion {suggestion}, ceiling {ceiling})"


@functools.cache
def _factory_settings() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def empty_scene() -> None:
    """A new, empty file. Blender's own settings are read once a process: with them it starts all
    its add-ons again, which takes longer than building a cup."""
    _factory_settings()
    bpy.ops.wm.read_homefile(use_factory_startup=True, use_empty=True, load_ui=False)


def build_asset(family, args) -> tuple[list, dict, Side]:
    """One asset, its sidecar and what it is placed against, in a fresh, empty scene, as a single run builds it: nothing left from
    an earlier asset can rename this one's objects (`Body.001`) in the GLB. Raises `Refused` for
    one that breaks a rule of its family's plan or of core/built.py, or that fails to build."""
    try:
        told = family.validate(args)
        problem = told.problem
        if not problem:
            empty_scene()
            objs, doc = family.generate(args)
            problem = built_problem(objs, told, family.triangle_targets(args)[1])
    except Exception as err:
        traceback.print_exc()
        problem = Problem("asset", "its generator raised", repr(err))
    if problem:
        raise Refused(args, problem)
    if breaches := check_sidecar(args.family, doc):
        raise SystemExit("[nolan] " + "; ".join(breaches))
    return objs, doc, told.side


def _parser(found: dict) -> argparse.ArgumentParser:
    # no abbreviations: `--out-d` would slip past _manifest_argv into the manifest
    p = argparse.ArgumentParser(prog="tools/generate.py", allow_abbrev=False,
                                description="Nolan headless generator")
    sub = p.add_subparsers(dest="family", required=True, metavar="family")
    for name, family in sorted(found.items()):
        fp = sub.add_parser(name, help=family.DESCRIPTION, description=family.DESCRIPTION,
                            allow_abbrev=False)
        family.add_arguments(fp)
        add_common_arguments(fp)
    return p


def _manifest_argv(argv: list[str]) -> list[str]:
    """The arguments as given, less NOT_IN_MANIFEST: a manifest holds no machine path and is
    the same however many processes built the batch."""
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a in NOT_IN_MANIFEST:
            skip = True
        elif a.partition("=")[0] not in NOT_IN_MANIFEST:
            out.append(a)
    return out


def _remove(*paths: str) -> None:
    """Remove what an earlier run left where this one would have written a refused asset."""
    for path in paths:
        if os.path.isfile(path):
            os.remove(path)


def _sidecar_path(glb: str) -> str:
    return os.path.splitext(glb)[0] + ".json"


def _views(args) -> list[str]:
    return list(dict.fromkeys(args.view or [DEFAULT_VIEW]))


def picture_paths(args, path: str) -> dict[str, str]:
    """The picture of each view asked for: `path` itself, or with several `<path>_<view>.png`."""
    views = _views(args)
    stem, end = os.path.splitext(path)
    return {v: path if len(views) == 1 else f"{stem}_{v}{end}" for v in views}


def drawing(family, args, view: str) -> dict:
    """What a preview and a sheet are both told: the view, the engine, the device and
    see_through."""
    needs_cycles = view in getattr(family, "PREVIEW_CYCLES", ())
    return {"view": view, "engine": args.engine or ("cycles" if needs_cycles else None),
            "device": None if args.preview_device == "auto" else args.preview_device,
            "see_through": getattr(family, "PREVIEW_SEE_THROUGH", ())}


def single(family, args) -> None:
    pictures = picture_paths(args, args.preview) if args.preview else {}
    try:
        objs, sidecar_doc, side = build_asset(family, args)
    except Refused as err:
        _remove(*filter(None, (args.out, args.out and _sidecar_path(args.out), args.blend)),
                *pictures.values())
        raise SystemExit(f"[nolan] {err}; nothing is written")
    tris = triangle_counts(objs)
    print(f"[nolan] {args.family}: built {_triangle_line(sum(tris.values()), family, args)}: "
          f"{tris}")
    if args.out:
        export_glb(args.out, objs)
        sidecar = _sidecar_path(args.out)
        write_sidecar(sidecar, sidecar_doc)
        print(f"[nolan] wrote {args.out} and {sidecar}")
    for view, path in pictures.items():
        used = render_preview(path, objs, plain=args.plain, side=side, **drawing(family, args, view))
        print(f"[nolan] wrote {path} (drawn with {used})")
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend), compress=False)
        print(f"[nolan] wrote {args.blend}")


def _batch_asset(family, args, seed: int, tmp: str) -> dict:
    """Build one asset of a batch and write what the run asks for: its GLB and sidecar, and
    its objects into `tmp` for the sheet. The files are written in `tmp` and moved to their
    names once whole, so a build cut off leaves none there. Returns its manifest entry, and its
    `side` for the sheet, which `batch` takes out; a refused
    asset has no files, an earlier run's removed, and its entry has a `rule`."""
    one = argparse.Namespace(**{**vars(args), "seed": seed})
    start = time.perf_counter()
    try:
        objs, doc, side = build_asset(family, one)
        total = sum(triangle_counts(objs).values())
        stem = f"{doc['kind']}_{seed}"
        if not args.no_sheet:
            save_asset(_kept(tmp, seed), objs)
        if not args.sheet_only:
            export_glb(os.path.join(tmp, stem + ".glb"), objs)
            write_sidecar(os.path.join(tmp, stem + ".json"), doc)
            for name in (stem + ".glb", stem + ".json"):
                os.replace(os.path.join(tmp, name), os.path.join(args.out_dir, name))
    except Refused as err:
        print(f"[nolan] {err}", flush=True)
        if not args.sheet_only:
            _remove(*(os.path.join(args.out_dir, f"{args.kind}_{seed}{end}") for end in (".glb", ".json")))
        return {"seed": seed, **err.problem._asdict()}
    except (Exception, SystemExit) as err:
        traceback.print_exc()
        raise SystemExit(f"[nolan] {args.family}: seed {seed} failed: {err}")
    print(f"[nolan] {args.family} {stem}: {_triangle_line(total, family, one)}, "
          f"{time.perf_counter() - start:.1f} s", flush=True)
    return {"seed": seed, "glb": stem + ".glb", "sidecar": stem + ".json",
            "triangles": total, "variants": doc["variants"], "side": side}


def _kept(tmp: str, seed: int) -> str:
    return os.path.join(tmp, f"{seed}.blend")


def _entry(tmp: str, seed: int) -> str:
    return os.path.join(tmp, f"{seed}.json")


def build_share(argv: list[str]) -> None:
    """What a process started by `_build_in_processes` does: `<tmp> <start:stop:step>` and
    the batch's own arguments. An asset's entry, written last, says that it is finished."""
    tmp, share, *rest = argv
    found = families()
    args = _parser(found).parse_args(rest)
    for seed in range(*map(int, share.split(":"))):
        entry = _batch_asset(found[args.family], args, seed, tmp)
        with open(_entry(tmp, seed), "w") as f:
            json.dump(entry, f)
        print(ASSET_END, flush=True)


def _forward(process: subprocess.Popen, lock: threading.Lock) -> int:
    """Print what `process` prints, all the lines about one asset together; its exit status."""
    lines = []

    def show() -> None:
        with lock:
            print("".join(lines), end="", flush=True)
        lines.clear()
    with process:
        for line in process.stdout:
            if line.startswith(ASSET_END):
                show()
            else:
                lines.append(line)
        show()
    return process.returncode


def _build_in_processes(args, argv: list[str], seeds: range, tmp: str, jobs: int) -> list[dict]:
    """The manifest entries of `seeds`, built by `jobs` headless Blenders. The first process
    that fails or is killed ends the others and the run, naming the seed it was at."""
    lock = threading.Lock()
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        started, running = [], {}
        try:
            for share in (seeds[i::jobs] for i in range(jobs)):
                started.append(subprocess.Popen(
                    [bpy.app.binary_path, "-b", "--factory-startup", "--python-exit-code", "1",
                     "-P", os.path.abspath(__file__), "--", SHARE, tmp,
                     f"{share.start}:{share.stop}:{share.step}", *argv],
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    errors="replace"))
                running[pool.submit(_forward, started[-1], lock)] = share
            for done in concurrent.futures.as_completed(running):
                share = running[done]
                missing = [s for s in share if not os.path.exists(_entry(tmp, s))]
                if done.result() != 0 or missing:
                    at = f"seed {missing[0]}" if missing else f"after seed {share[-1]}"
                    raise SystemExit(f"[nolan] {args.family}: {at} failed: its process ended "
                                     f"with status {done.result()} (what it printed is above)")
        finally:        # before the pool waits for its threads, which wait for these
            for process in started:
                process.kill()
    entries = []
    for seed in seeds:
        with open(_entry(tmp, seed)) as f:
            entries.append(json.load(f))
    return entries


def batch(family, args, argv: list[str]) -> None:
    """`args.count` assets from consecutive seeds, each written as a single run would
    write it, the contact sheet(s) of those same builds, then manifest.json. A refused one leaves
    its seed out of all three and under the manifest's `rejected`, no other seed takes its place,
    and the run ends with exit code 1. It goes a sheet
    at a time, so what waits in the temporary folder is never more than one sheet's assets.
    That folder is inside `out_dir`: moving a file out of it is a rename, and the system's
    own temporary folder is often memory."""
    seeds = range(args.seed, args.seed + args.count)
    os.makedirs(args.out_dir, exist_ok=True)
    manifest_path = os.path.join(args.out_dir, "manifest.json")
    if not args.sheet_only and os.path.exists(manifest_path):
        os.remove(manifest_path)        # it would describe files this run is about to replace
    entries = []
    for name, chunk in [("", seeds)] if args.no_sheet else sheet_chunks(seeds):
        jobs = min(args.jobs or min(JOBS, len(chunk) // SEEDS_PER_JOB), len(chunk))
        with tempfile.TemporaryDirectory(prefix=".nolan_batch_", dir=args.out_dir) as tmp:
            if jobs > 1:
                made = _build_in_processes(args, argv, chunk, tmp, jobs)
            else:
                made = [_batch_asset(family, args, seed, tmp) for seed in chunk]
            entries += made
            good = {e["seed"]: Side(*e.pop("side")) for e in made if "rule" not in e}
            if name and good:
                sheets(family, args, name, good, tmp)
            elif name:
                _remove(*(path for path, _view, _plain in sheet_pictures(args, name)))
    rejected = [e for e in entries if "rule" in e]
    if not args.sheet_only:
        assets = [e for e in entries if "rule" not in e]
        manifest = {"family": args.family, "argv": _manifest_argv(argv), "assets": assets, "rejected": rejected}
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=1)
        print(f"[nolan] wrote {len(assets)} assets and manifest.json to {args.out_dir}", flush=True)
    if rejected:
        raise SystemExit(f"[nolan] {len(rejected)} of {len(entries)} {args.family} refused, seeds "
                         f"{', '.join(str(e['seed']) for e in rejected)}")


def sheet_chunks(seeds: Sequence[int]) -> list[tuple[str, Sequence[int]]]:
    """(file name, seeds) per contact sheet: `sheet.png` for up to SHEET_CELLS assets,
    else `sheet_01.png`, `sheet_02.png`, ... of SHEET_CELLS each."""
    chunks = [seeds[i:i + SHEET_CELLS] for i in range(0, len(seeds), SHEET_CELLS)]
    if len(chunks) == 1:
        return [("sheet.png", chunks[0])]
    return [(f"sheet_{n:02d}.png", c) for n, c in enumerate(chunks, 1)]


def sheet_pictures(args, name: str) -> list[tuple[str, str, bool]]:
    """(path, view, plain) of the contact sheet `name` from every view, and with --plain of
    the grey one beside each."""
    paths = picture_paths(args, os.path.join(args.out_dir, name))
    return [("_plain".join(os.path.splitext(path)) if plain else path, view, plain)
            for view, path in paths.items() for plain in ((False, True) if args.plain else (False,))]


def sheets(family, args, name: str, good: Mapping[int, Side], tmp: str) -> None:
    """The contact sheet `name` of the assets kept in `tmp`, `good` by their seeds with what each is placed against, in all its `sheet_pictures`."""
    empty_scene()
    seeds = list(good)
    assets = [load_asset(_kept(tmp, seed)) for seed in seeds]
    for path, view, plain in sheet_pictures(args, name):
        start = time.perf_counter()
        used = render_sheet(path, assets, [str(s) for s in seeds], plain=plain, sides=list(good.values()),
                            **drawing(family, args, view))
        print(f"[nolan] wrote {path} (seeds {seeds[0]}-{seeds[-1]}, drawn with {used} "
              f"in {time.perf_counter() - start:.0f} s)")


def main(argv: list[str]) -> None:
    found = families()
    p = _parser(found)
    args = p.parse_args(argv)
    family = found[args.family]
    if args.engine == "eevee" and args.preview_device == "CPU":
        p.error("--engine eevee runs on the GPU only: drop --preview-device CPU")
    if args.count is None:
        if args.out_dir or args.no_sheet or args.sheet_only or args.jobs is not None:
            p.error("--out-dir, --no-sheet, --sheet-only and --jobs are for a batch: "
                    "add --count N")
        if (args.view or args.plain or args.engine) and not args.preview:
            p.error("--view, --plain and --engine are for the preview: add --preview <png>")
        single(family, args)
        return
    refused = [f"--{o}" for o in SINGLE_ONLY if getattr(args, o)]
    if refused:
        p.error(f"{', '.join(refused)} build one asset; a batch writes into --out-dir")
    if args.count < 1 or not args.out_dir:
        p.error("--count needs a positive N and --out-dir, the batch folder")
    if args.jobs is not None and args.jobs < 1:
        p.error("--jobs needs a positive number of processes")
    if args.no_sheet and args.sheet_only:
        p.error("--no-sheet and --sheet-only together leave nothing to make")
    if args.no_sheet and (args.view or args.plain or args.engine):
        p.error("--view, --plain and --engine are for a batch's sheet: drop --no-sheet")
    batch(family, args, argv)


def _on_terminate(*_) -> None:
    """Leave as an error does, so that a batch ends its processes and removes its temporary
    folder. `timeout` may send the signal twice: the second must not cut that short."""
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    raise SystemExit("[nolan] terminated")


if __name__ == "__main__":
    given = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    try:
        if given[:1] == [SHARE]:
            build_share(given[1:])
        else:
            signal.signal(signal.SIGTERM, _on_terminate)
            main(given)
    except Exception:       # Blender would print it and exit 0
        traceback.print_exc()
        sys.exit(1)
