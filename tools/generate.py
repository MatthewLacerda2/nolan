"""Headless generator for any family. The family is the first argument after `--`.

    blender -b --factory-startup -P tools/generate.py -- buildings \
        --archetype brownstone --floors 4 --width 6.5 --depth 14 --seed 3 \
        --out out/buildings/brownstone.glb --preview out/buildings/brownstone.png

    blender -b --factory-startup -P tools/generate.py -- --help            # families
    blender -b --factory-startup -P tools/generate.py -- buildings --help  # its options

Common options (every family):
    --out             GLB output path (optional); a sidecar <out>.json is written next to it
    --preview         PNG preview path (optional)
    --preview-device  auto | CPU | GPU   (auto = whichever is less busy)
    --blend           .blend output path (optional), saved uncompressed

A family is a subpackage of families/ with DESCRIPTION, add_arguments(parser),
generate(args) -> (objects, sidecar dict), triangle_targets(args) -> (suggestion,
ceiling) and optionally PREVIEW_SEE_THROUGH.
"""
import argparse
import importlib
import os
import pkgutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import bpy  # noqa: E402

import families  # noqa: E402
from core.export import export_glb, triangle_counts, write_sidecar  # noqa: E402
from core.preview import render_preview  # noqa: E402


def _families() -> dict:
    """Every subpackage of families/, by name."""
    return {m.name: importlib.import_module(f"families.{m.name}")
            for m in pkgutil.iter_modules(families.__path__) if m.ispkg}


def _triangle_line(total: int, family, args) -> str:
    """The count beside the kind's suggestion (a signal) and ceiling (what the tests hold)."""
    suggestion, ceiling = family.triangle_targets(args)
    over = "; OVER THE CEILING, optimise it" if total > ceiling else ""
    return f"{total} triangles (suggestion {suggestion}, ceiling {ceiling}{over})"


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    found = _families()
    p = argparse.ArgumentParser(prog="tools/generate.py",
                                description="Nolan headless generator")
    sub = p.add_subparsers(dest="family", required=True, metavar="family")
    for name, family in sorted(found.items()):
        fp = sub.add_parser(name, help=family.DESCRIPTION, description=family.DESCRIPTION)
        family.add_arguments(fp)
        fp.add_argument("--out", help="GLB path; the sidecar <out>.json goes next to it")
        fp.add_argument("--preview", help="PNG preview path")
        fp.add_argument("--preview-device", default="auto", choices=["auto", "CPU", "GPU"])
        fp.add_argument("--blend", help=".blend path, saved uncompressed")
    args = p.parse_args(argv)
    family = found[args.family]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs, sidecar_doc = family.generate(args)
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
                              see_through=getattr(family, "PREVIEW_SEE_THROUGH", ()))
        print(f"[nolan] wrote {args.preview} (rendered on {used})")
    if args.blend:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.blend), compress=False)
        print(f"[nolan] wrote {args.blend}")


main()
