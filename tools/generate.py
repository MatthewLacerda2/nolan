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
    --view            what --preview, or a batch's sheet, shows: front (the default, a
                      three-quarter), side, rear, above, eye-level or close-up (core/views.py)
    --plain           --preview in one grey, glass darker, so only shape speaks; a batch
                      writes sheet_plain.png beside sheet.png. The GLB keeps its colours
    --preview-device  auto | CPU | GPU   (auto = whichever is less busy)
    --blend           .blend output path (optional), saved uncompressed
    --count N         a batch: N assets from consecutive seeds, into --out-dir
    --out-dir         the batch folder: <kind>_<seed>.glb and .json, manifest.json and
                      sheet.png, its assets in rows of 8 with their seeds (sheet_01.png,
                      ... past SHEET_CELLS assets)
    --no-sheet        a batch without the contact sheet

A family is a subpackage of families/ with the names in tools/contract.py, REQUIRED,
and optionally PREVIEW_SEE_THROUGH; its sidecar carries top-level `family`, `kind` and
`variants`, which name a batch's files and fill its manifest.
"""
import argparse
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

from core.export import export_glb, triangle_counts, write_sidecar  # noqa: E402
from core.preview import render_preview  # noqa: E402
from core.sheet import COLUMNS, ROWS, render_sheet  # noqa: E402
from core.views import DEFAULT_VIEW  # noqa: E402
from tools.contract import add_common_arguments, check_sidecar, families  # noqa: E402

SHEET_CELLS = COLUMNS * ROWS     # assets per sheet
SINGLE_ONLY = ("out", "preview", "blend")    # options a batch refuses


def _triangle_line(total: int, family, args) -> str:
    """The count beside the kind's suggestion (a signal) and ceiling (what the tests hold)."""
    suggestion, ceiling = family.triangle_targets(args)
    over = "; OVER THE CEILING, optimise it" if total > ceiling else ""
    return f"{total} triangles (suggestion {suggestion}, ceiling {ceiling}{over})"


def _build(family, args) -> tuple[list, dict]:
    """One asset in a fresh, empty scene, as a single run builds it: nothing left from
    an earlier asset can rename this one's objects (`Body.001`) in the GLB."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs, doc = family.generate(args)
    problems = check_sidecar(args.family, doc)
    if problems:
        raise SystemExit("[nolan] " + "; ".join(problems))
    return objs, doc


def _parser(found: dict) -> argparse.ArgumentParser:
    # no abbreviations: `--out-d` would slip past _without_out_dir into the manifest
    p = argparse.ArgumentParser(prog="tools/generate.py", allow_abbrev=False,
                                description="Nolan headless generator")
    sub = p.add_subparsers(dest="family", required=True, metavar="family")
    for name, family in sorted(found.items()):
        fp = sub.add_parser(name, help=family.DESCRIPTION, description=family.DESCRIPTION,
                            allow_abbrev=False)
        family.add_arguments(fp)
        add_common_arguments(fp)
    return p


def _without_out_dir(argv: list[str]) -> list[str]:
    """The arguments as given, less `--out-dir`: a manifest holds no machine path."""
    out, skip = [], False
    for a in argv:
        if skip:
            skip = False
        elif a == "--out-dir":
            skip = True
        elif not a.startswith("--out-dir="):
            out.append(a)
    return out


def single(family, args) -> None:
    objs, sidecar_doc = _build(family, args)
    tris = triangle_counts(objs)
    print(f"[nolan] {args.family}: built {_triangle_line(sum(tris.values()), family, args)}: "
          f"{tris}")
    if args.out:
        export_glb(args.out, objs)
        sidecar = os.path.splitext(args.out)[0] + ".json"
        write_sidecar(sidecar, sidecar_doc)
        print(f"[nolan] wrote {args.out} and {sidecar}")
    if args.preview:
        device = None if args.preview_device == "auto" else args.preview_device
        used = render_preview(args.preview, objs, device=device,
                              view=args.view or DEFAULT_VIEW, plain=args.plain,
                              see_through=getattr(family, "PREVIEW_SEE_THROUGH", ()))
        print(f"[nolan] wrote {args.preview} (rendered on {used})")
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend), compress=False)
        print(f"[nolan] wrote {args.blend}")


def batch(family, args, argv: list[str]) -> None:
    """`args.count` assets from consecutive seeds, each written as a single run would
    write it, then manifest.json and the contact sheet(s)."""
    seeds = range(args.seed, args.seed + args.count)
    assets = []
    for seed in seeds:
        one = argparse.Namespace(**{**vars(args), "seed": seed})
        start = time.perf_counter()
        objs, doc = _build(family, one)
        total = sum(triangle_counts(objs).values())
        stem = f"{doc['kind']}_{seed}"
        export_glb(os.path.join(args.out_dir, stem + ".glb"), objs)
        write_sidecar(os.path.join(args.out_dir, stem + ".json"), doc)
        assets.append({"seed": seed, "glb": stem + ".glb", "sidecar": stem + ".json",
                       "triangles": total, "variants": doc["variants"]})
        print(f"[nolan] {args.family} {stem}: {_triangle_line(total, family, one)}, "
              f"{time.perf_counter() - start:.1f} s")
    manifest = {"family": args.family, "argv": _without_out_dir(argv), "assets": assets}
    with open(os.path.join(args.out_dir, "manifest.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    print(f"[nolan] wrote {len(assets)} assets and manifest.json to {args.out_dir}")
    if not args.no_sheet:
        sheets(family, args, list(seeds))


def sheet_chunks(seeds: list[int]) -> list[tuple[str, list[int]]]:
    """(file name, seeds) per contact sheet: `sheet.png` for up to SHEET_CELLS assets,
    else `sheet_01.png`, `sheet_02.png`, ... of SHEET_CELLS each."""
    chunks = [seeds[i:i + SHEET_CELLS] for i in range(0, len(seeds), SHEET_CELLS)]
    if len(chunks) == 1:
        return [("sheet.png", chunks[0])]
    return [(f"sheet_{n:02d}.png", c) for n, c in enumerate(chunks, 1)]


def sheets(family, args, seeds: list[int]) -> None:
    """The contact sheets, each one's assets rebuilt together into one scene."""
    device = None if args.preview_device == "auto" else args.preview_device
    for name, chunk in sheet_chunks(seeds):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        assets = [family.generate(argparse.Namespace(**{**vars(args), "seed": s}))[0]
                  for s in chunk]
        for plain in (False, True) if args.plain else (False,):
            path = os.path.join(args.out_dir,
                                name.replace(".png", "_plain.png") if plain else name)
            start = time.perf_counter()
            used = render_sheet(path, assets, [str(s) for s in chunk],
                                view=args.view or DEFAULT_VIEW, device=device, plain=plain,
                                see_through=getattr(family, "PREVIEW_SEE_THROUGH", ()))
            print(f"[nolan] wrote {path} (seeds {chunk[0]}-{chunk[-1]}, rendered on {used} "
                  f"in {time.perf_counter() - start:.0f} s)")


def main(argv: list[str]) -> None:
    found = families()
    p = _parser(found)
    args = p.parse_args(argv)
    family = found[args.family]
    if args.count is None:
        if args.out_dir or args.no_sheet:
            p.error("--out-dir and --no-sheet are for a batch: add --count N")
        if (args.view or args.plain) and not args.preview:
            p.error("--view and --plain are for the preview: add --preview <png>")
        single(family, args)
        return
    refused = [f"--{o}" for o in SINGLE_ONLY if getattr(args, o)]
    if refused:
        p.error(f"{', '.join(refused)} build one asset; a batch writes into --out-dir")
    if args.count < 1 or not args.out_dir:
        p.error("--count needs a positive N and --out-dir, the batch folder")
    if args.no_sheet and (args.view or args.plain):
        p.error("--view and --plain are for a batch's sheet: drop --no-sheet")
    batch(family, args, argv)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
