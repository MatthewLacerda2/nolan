"""Low-cost preview renders: low resolution, few samples.

EEVEE draws them, on the graphics card, unless Cycles is asked for. A machine where EEVEE has
no graphics card to run on gets Cycles instead, with a printed line. Cycles runs on whichever
of CPU or GPU is less busy right now, judged by a short /proc/stat sample and nvidia-smi;
what fails there falls back to the CPU, so a missing driver never blocks a headless run.
"""
import functools
import math
import os
import shutil
import subprocess
import tempfile
import time

from collections.abc import Callable, Sequence
from typing import NamedTuple

import bpy
from mathutils import Matrix, Vector

from .materials import GLASS_ROLES
from .rules import FLOOR, Side
from .views import CLOSE_UP, DEFAULT_VIEW, DIRECTIONS, ENGINES, EYE_LEVEL, VIEWS

GROUND_MIN = 2000.0         # metres, the ground plane's side: its edge is the horizon
GROUND_SHARE = 200.0        # of the asset's largest dimension, for one that needs more
GROUND_ORTHO = 30.0         # the same without a horizon: what the lowest of DIRECTIONS shows. No
                            # wider, as EEVEE spreads its shadow pixels over all the depth in view
SKY_FILL = 0.45             # the sky's strength for all but reflections
GROUND_LIGHT = (0.11, 0.115, 0.13, 1)   # linear: what the sunlit ground plane sends back
PLAIN_GREY, PLAIN_GLASS = 0.35, 0.04     # linear: a plain render's one grey, and its glass
PLAIN_ROUGHNESS = 0.6
COAT_ROUGHNESS = 0.3        # a material this smooth is drawn under a clear coat
HUNG_OVER = 1.9             # what hangs or is on a wall is drawn over a floor this far under its lowest point, m
EYE_HEIGHT = 1.7            # metres, a standing person's eyes
EYE_STAND = (1.2, 20.0)     # nearest and farthest a person stands from the asset, metres
EYE_LENS_MIN = 24.0         # mm: the widest lens before the picture looks stretched
CLOSE_UP_SHARE = 0.35       # of the asset's largest dimension, what a close-up shows
CLOSE_UP_FOOT = 0.5         # of the height: above any saucer, below a car's bonnet
CLOSE_UP_MAX = 6.0          # metres: a building's entrance, however tall it is


EEVEE, CYCLES = ENGINES
GPU_FREE_MIN = 1500.0       # MiB of the card's memory a preview scene wants
SHADERS = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"),
                       "nolan", "gl-shaders")
# how thick EEVEE takes what it sees: a share of the asset, and the most, in metres. Thicker,
# and a car's roof rail shades and mirrors the roof under it as a wall would
THICKNESS = (0.1, 0.03)
# EEVEE's shadow pixel, the same two. Finer than this, a cup's rim shadows itself in specks
SHADOW_GRAIN = (0.004, 0.001)
PROBE = """import gpu
gpu.init()
print("graphics:", gpu.platform.device_type_get(), gpu.platform.renderer_get(), flush=True)"""


# ---------- load sampling -------------------------------------------------

def _cpu_busy_fraction(interval: float = 0.3) -> float:
    def snapshot() -> tuple[int, int]:
        with open("/proc/stat") as f:
            fields = [int(x) for x in f.readline().split()[1:]]
        idle = fields[3] + fields[4]  # idle + iowait
        return sum(fields), idle

    try:
        total0, idle0 = snapshot()
        time.sleep(interval)
        total1, idle1 = snapshot()
        dt = total1 - total0
        return 1.0 - (idle1 - idle0) / dt if dt > 0 else 1.0
    except OSError:
        return 1.0


def _gpu_load() -> tuple[float, float] | None:
    """Return (utilisation 0..1, free memory in MiB) or None if unknown."""
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5, check=True,
        ).stdout.strip().splitlines()[0]
        util, used, total = (float(x) for x in out.split(","))
        return util / 100.0, total - used
    except (subprocess.SubprocessError, ValueError, IndexError):
        return None


def choose_render_device() -> str:
    """Return 'GPU' or 'CPU', whichever is less busy right now."""
    cpu_busy = _cpu_busy_fraction()
    gpu = _gpu_load()
    if gpu is None:
        return "CPU"
    gpu_busy, free_mib = gpu
    if free_mib < GPU_FREE_MIN:
        return "CPU"
    return "GPU" if gpu_busy < cpu_busy else "CPU"


def _enable_gpu() -> bool:
    """Point Cycles at CUDA/OptiX devices. Returns True if a GPU is usable."""
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except KeyError:
        return False
    for device_type in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = device_type
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type != "CPU"]
        if gpus:
            for d in prefs.devices:
                d.use = d.type != "CPU"
            return True
    return False


# ---------- engine --------------------------------------------------------

class Renderer(NamedTuple):
    """What draws a preview: one of ENGINES, and "GPU" or "CPU"."""
    engine: str
    device: str

    def __str__(self) -> str:
        return "EEVEE" if self.engine == EEVEE else f"Cycles on the {self.device}"


@functools.cache
def eevee_problem() -> str | None:
    """Why EEVEE cannot draw on this machine, or None. A Blender of its own asks: one that
    finds no OpenGL dies on the spot, with no error to catch. OpenGL done by the processor
    (a machine without a graphics card, CI's) counts as none: EEVEE's shaders alone take it
    longer than the whole picture takes Cycles."""
    with tempfile.TemporaryDirectory(prefix="nolan_probe_") as tmp:    # its crash report
        try:
            said = subprocess.run(
                [bpy.app.binary_path, "-b", "--factory-startup", "--python-expr", PROBE],
                capture_output=True, text=True, errors="replace", timeout=60,
                env={**os.environ, "TMPDIR": tmp}).stdout
        except (OSError, subprocess.SubprocessError) as err:
            return f"the check for a graphics card failed ({err})"
    found = [line.split(maxsplit=2)[1:] for line in said.splitlines()
             if line.startswith("graphics: ")]
    if not found:
        return "Blender finds no OpenGL"
    kind, name = found[0]
    return f"there is no graphics card, only {name}" if kind == "SOFTWARE" else None


def _keep_shaders() -> None:
    """Have NVIDIA's driver keep EEVEE's compiled shaders in a folder of our own. The one it
    shares among all programs takes no more once it is full (1 GB), and then every Blender
    compiles them again, 20 s against 2. The driver reads this at the first render. The folder
    only saves time: where it cannot be made, the driver goes on with its own."""
    if "__GL_SHADER_DISK_CACHE_PATH" in os.environ:
        return
    try:
        os.makedirs(SHADERS, exist_ok=True)
    except OSError as err:
        print(f"[nolan] EEVEE's shaders are not kept, each run may compile them again: {err}", flush=True)
        return
    os.environ["__GL_SHADER_DISK_CACHE_PATH"] = SHADERS


def choose_renderer(engine: str | None = None, device: str | None = None) -> Renderer:
    """What to draw with. EEVEE needs the graphics card, so asking for the CPU asks for Cycles;
    where the card is missing or full, Cycles stands in and a line says why."""
    if engine not in (None, *ENGINES):
        raise ValueError(f"no engine named {engine!r}; the engines are {', '.join(ENGINES)}")
    if engine == EEVEE and device == "CPU":
        raise ValueError("EEVEE runs on the graphics card only; drop the CPU or use cycles")
    if engine != CYCLES and device != "CPU":
        problem = eevee_problem()
        if not problem and device is None:
            load = _gpu_load()
            if load and load[1] < GPU_FREE_MIN:
                problem = f"the graphics card has {load[1]:.0f} MiB free"
        if not problem:
            _keep_shaders()
            return Renderer(EEVEE, "GPU")
        print(f"[nolan] no EEVEE here, drawing with Cycles: {problem}", flush=True)
    return Renderer(CYCLES, device or choose_render_device())


def _scaled(share: tuple[float, float], size: float) -> float:
    return min(share[0] * size, share[1])


def _set_up(scene: bpy.types.Scene, renderer: Renderer, samples: int, size: float) -> None:
    """Point `scene` at `renderer`, at preview settings for an asset `size` metres large."""
    if renderer.engine == EEVEE:
        scene.render.engine = "BLENDER_EEVEE"
        eevee = scene.eevee
        eevee.taa_render_samples = samples
        # without these what lies in shade (under a car, behind a grille) is lit as if in the
        # open. At full resolution, as thin parts smear at half; its denoiser blurs them too
        eevee.use_raytracing = True
        eevee.fast_gi_resolution = "1"
        tracing = eevee.ray_tracing_options
        tracing.resolution_scale, tracing.use_denoise = "1", False
        eevee.fast_gi_thickness_near = tracing.screen_trace_thickness = _scaled(THICKNESS, size)
        return
    scene.render.engine = "CYCLES"
    use_gpu = renderer.device == "GPU" and _enable_gpu()
    scene.cycles.device = "GPU" if use_gpu else "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass


# ---------- preview -------------------------------------------------------

def ground_level(side: Side, lowest: float) -> float:
    """The height of the ground under an asset placed against `side`: z = 0 for what stands, whatever of it goes lower, as a clamp's jaw
    does; a room's floor for what hangs or is on a wall, whose lowest point is at `lowest`."""
    return 0.0 if (side.axis, side.way) == (2, 1) else lowest - HUNG_OVER


def _clip_range(eye: Vector, lo: Vector, hi: Vector, half_ground: float, level: float) -> tuple[float, float]:
    """(clip_start, clip_end) that cut neither the box `lo`..`hi` nor the ground.

    Blender's default near plane (0.1 m) slices through a subject a few centimetres
    across, fitted that close. The near plane goes in front of the nearest point of
    the box and of the ground square (at the height `level`, side 2 * `half_ground`), the far plane
    behind the farthest corner of a box holding both. Straight-line distances are
    never less than the depth along the view axis, so neither plane cuts either."""
    def gap(a: Vector, b: Vector) -> float:   # from the eye to the box a..b
        return (Vector([min(max(eye[i], a[i]), b[i]) for i in range(3)]) - eye).length

    g_lo, g_hi = Vector((-half_ground, -half_ground, level)), Vector((half_ground, half_ground, level))
    near = min(gap(lo, hi), gap(g_lo, g_hi))
    span_lo = Vector([min(lo[i], g_lo[i]) for i in range(3)])
    span_hi = Vector([max(hi[i], g_hi[i]) for i in range(3)])
    far = max((Vector((x, y, z)) - eye).length for x in (span_lo.x, span_hi.x)
              for y in (span_lo.y, span_hi.y) for z in (span_lo.z, span_hi.z))
    return max(near * 0.5, 1e-4), far * 1.1 + 1.0


def _box(points: Sequence[Vector]) -> tuple[Vector, Vector]:
    return (Vector([min(p[i] for p in points) for i in range(3)]),
            Vector([max(p[i] for p in points) for i in range(3)]))


def _box_corners(lo: Vector, hi: Vector) -> list[Vector]:
    return [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]


def _look(direction: Vector) -> Matrix:
    """The rotation of a camera looking along `direction`, its up axis upright."""
    return direction.to_track_quat("-Z", "Y").to_matrix()


def _place_fitted(cam: bpy.types.Object, corners: Sequence[Vector],
                  view: tuple[float, float, float], eye_z: float | None, aspect: float) -> None:
    """Fit the box around `corners` in the picture, seen from direction `view`."""
    lo, hi = _box(corners)
    center = (lo + hi) / 2
    direction = Vector(view).normalized()
    # fit the asset's bounding box in frame, with a small margin
    coords = [x for corner in _box_corners(lo, hi) for x in corner]
    for _ in range(4 if eye_z is not None else 1):
        cam.rotation_euler = _look(-direction).to_euler()
        fitted, _scale = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), coords)
        dist = (Vector(fitted) - center).length * 1.08
        if cam.data.type == "ORTHO":    # frame the projection on the camera's own axes
            rot = cam.rotation_euler.to_matrix()
            right, up = rot.col[0], rot.col[1]
            # `corners` are every object's own box: a rotated grid stays tight
            ext_r = max(p.dot(right) for p in corners) - min(p.dot(right) for p in corners)
            ext_u = max(p.dot(up) for p in corners) - min(p.dot(up) for p in corners)
            cam.data.ortho_scale = 1.04 * (max(ext_r, ext_u * aspect) if aspect >= 1
                                           else max(ext_u, ext_r / aspect))
            dist = (hi - lo).length * 2 + 10
        if eye_z is not None:   # aim at the asset from the wanted height
            flat = Vector((view[0], view[1], 0.0)).normalized()
            sin_e = max(-0.95, min(0.95, (eye_z - center.z) / dist))
            direction = flat * (1 - sin_e * sin_e) ** 0.5 + Vector((0, 0, sin_e))
    if eye_z is None and cam.data.type != "ORTHO":
        cam.location = Vector(fitted) + direction * 0.08 * (Vector(fitted) - center).length
    else:
        cam.location = center + direction * dist


def _place_eye_level(cam: bpy.types.Object, lo: Vector, hi: Vector, aspect: float, level: float) -> None:
    """Stand the camera EYE_HEIGHT over the ground, at `level`, in front of the front face, about the asset's own size
    away within EYE_STAND, with the lens that frames the box. What does not fit the widest
    lens (a building seen from across its street) runs out of the top, its foot in the
    picture."""
    face = Vector(((lo.x + hi.x) / 2, lo.y, 0.0))
    stand = min(max(0.9 * max(hi - lo), EYE_STAND[0]), EYE_STAND[1])
    # measured from the front face, never the centre: a deep lot must not put the camera
    # beside it. This near to straight on, the face outweighs the side of an 80 m deep lot
    eye = face + Vector((0.4, -1.0, 0.0)).normalized() * stand
    eye.z = level + EYE_HEIGHT

    rays = [c - eye for c in _box_corners(lo, hi)]
    turns = [math.atan2(v.x, v.y) for v in rays]                # sideways, from +Y
    turn = (min(turns) + max(turns)) / 2
    ahead = Vector((math.sin(turn), math.cos(turn), 0.0))
    lifts = [math.atan2(v.z, v.dot(ahead)) for v in rays]
    wide_up = 18.0 / EYE_LENS_MIN / max(aspect, 1.0)            # tangent of half the height
    pitch = min((min(lifts) + max(lifts)) / 2, min(lifts) + 0.8 * math.atan(wide_up))
    rot = _look(ahead * math.cos(pitch) + Vector((0, 0, math.sin(pitch))))
    local = [rot.transposed() @ v for v in rays]
    reach_x = max(abs(p.x / p.z) for p in local)
    reach_y = max(abs(p.y / p.z) for p in local)
    longer = max(reach_x, reach_y * aspect) if aspect >= 1 else max(reach_y, reach_x / aspect)
    cam.data.lens = max(EYE_LENS_MIN, 18.0 / (longer * 1.08))
    cam.rotation_euler = rot.to_euler()
    cam.location = eye


def close_up_aim(objects: Sequence[bpy.types.Object], lo: Vector,
                 hi: Vector) -> tuple[Vector, float]:
    """(point, metres across) a close-up shows: the surface nearest to a point of the
    asset's front, high enough to show a rim or a bonnet and no higher than an entrance.
    The front is that of what rises above CLOSE_UP_FOOT: a cup's, not its saucer's."""
    height = hi.z - lo.z
    foot = lo.z + min(CLOSE_UP_FOOT * height, CLOSE_UP_MAX / 4)
    raised = [p for o in objects for p in (o.matrix_world @ v.co for v in o.data.vertices)
              if p.z >= foot]
    lo_main, hi_main = _box(raised)
    size = hi_main - lo_main
    span = min(CLOSE_UP_SHARE * max(size.x, size.y, height), CLOSE_UP_MAX)
    want = Vector(((lo_main.x + hi_main.x) / 2 + min(size.x / 4, 0.5), lo_main.y,
                   lo.z + min(0.9 * height, CLOSE_UP_MAX / 2)))
    hits = []
    for o in objects:
        found, point, _normal, _face = o.closest_point_on_mesh(o.matrix_world.inverted() @ want)
        if found:
            hits.append(o.matrix_world @ point)
    return min(hits, key=lambda p: (p - want).length), span


class Frame(NamedTuple):
    """What the camera is placed for when several assets are rendered one by one from the
    same angle at the same scale (a sheet's cells): all of them, not the one it renders."""
    corners: list[Vector]       # of the objects' own boxes, the outermost ones
    close_up: float             # metres across a close-up, enough for the largest


def world_corners(objects: Sequence[bpy.types.Object]) -> list[Vector]:
    return [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]


def shared_frame(assets: Sequence[Sequence[bpy.types.Object]], view: str) -> Frame:
    """The Frame that holds each of `assets`, all standing at the origin."""
    bpy.context.view_layer.update()
    boxes = [world_corners(objs) for objs in assets]
    span = max((close_up_aim(objs, *_box(box))[1] for objs, box in zip(assets, boxes)),
               default=0.0) if view == CLOSE_UP else 0.0
    # only the outermost corner each way the camera and the box around them ask about: there are
    # thousands in a sheet, and every cell of it goes through them
    ways = [Vector(axis) for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    if view in DIRECTIONS:
        rot = _look(-Vector(DIRECTIONS[view]).normalized())
        ways += [rot.col[0], rot.col[1]]
    corners = [c for box in boxes for c in box]
    return Frame([pick(corners, key=way.dot) for way in ways for pick in (min, max)], span)


def _place_close_up(cam: bpy.types.Object, objects: Sequence[bpy.types.Object],
                    lo: Vector, hi: Vector, aspect: float, span: float | None) -> None:
    """Fill the picture with the part of the asset `close_up_aim` picks, `span` metres
    across when given."""
    aim, own_span = close_up_aim(objects, lo, hi)
    span = span or own_span
    direction = Vector((0.7, -1.0, 0.3)).normalized()
    cam.rotation_euler = _look(-direction).to_euler()
    # `span` metres across the picture's shorter side
    cam.location = aim + direction * (span * max(aspect, 1 / aspect) * cam.data.lens / 36.0)


def _sky(world: bpy.types.World) -> None:
    """A gradient made of nodes for paint and glass to reflect: the ground below the
    horizon, a bright band on it, blue overhead. The hard step at the horizon is what draws a line
    over a car's body. Reflections see it at full strength and everything else at SKY_FILL,
    or its light on a pale body would drown that line. Below the horizon it is as bright as
    the lit ground, whatever looks at it: EEVEE reflects the ground plane only where the
    picture shows it, and this everywhere else."""
    # EEVEE makes a second sun of a sky's brightest part; of this band it makes one that comes out
    # differently in one picture of five, with tints and stray patches of shadow
    world.sun_threshold = 0.0
    world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()
    coord = tree.nodes.new("ShaderNodeTexCoord")
    axes = tree.nodes.new("ShaderNodeSeparateXYZ")
    height = tree.nodes.new("ShaderNodeMapRange")       # the ray's z, -1..1, to 0..1
    height.inputs["From Min"].default_value = -1.0
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    background = tree.nodes.new("ShaderNodeBackground")
    output = tree.nodes.new("ShaderNodeOutputWorld")
    path = tree.nodes.new("ShaderNodeLightPath")
    strength = tree.nodes.new("ShaderNodeMapRange")     # glossy ray 0 or 1, to the strength
    below = tree.nodes.new("ShaderNodeMath")            # 1 below the horizon, else 0
    below.operation = "LESS_THAN"
    below.inputs[1].default_value = 0.0
    fill = tree.nodes.new("ShaderNodeMapRange")
    fill.inputs["To Min"].default_value = SKY_FILL
    tree.links.new(axes.outputs["Z"], below.inputs[0])
    tree.links.new(below.outputs["Value"], fill.inputs["Value"])
    tree.links.new(fill.outputs["Result"], strength.inputs["To Min"])
    tree.links.new(path.outputs["Is Glossy Ray"], strength.inputs["Value"])
    tree.links.new(strength.outputs["Result"], background.inputs["Strength"])
    tree.links.new(coord.outputs["Generated"], axes.inputs["Vector"])
    tree.links.new(axes.outputs["Z"], height.inputs["Value"])
    tree.links.new(height.outputs["Result"], ramp.inputs["Fac"])
    tree.links.new(ramp.outputs["Color"], background.inputs["Color"])
    tree.links.new(background.outputs["Background"], output.inputs["Surface"])
    stops = ramp.color_ramp.elements
    stops[0].position, stops[0].color = 0.499, GROUND_LIGHT
    stops[1].position, stops[1].color = 1.0, (0.07, 0.15, 0.4, 1)
    for position, color in ((0.501, (3.5, 3.3, 3.0, 1)), (0.56, (2.2, 2.4, 2.7, 1)),
                            (0.66, (0.35, 0.55, 0.95, 1))):
        stops.new(position).color = color


def _is_glass(material_name: str) -> bool:
    return material_name.rpartition("_")[2] in GLASS_ROLES


def _preview_materials(objects: Sequence[bpy.types.Object], see_through: Sequence[str],
                       plain: bool) -> Callable[[], None]:
    """Change the asset's materials for one render; returns what puts them back.

    `see_through` ones are drawn partly transparent. Smooth non-metals get a mirror-like
    clear coat, stronger than a real one: the horizon it reflects bends over a crease or a
    dent, which light paint would otherwise hide. `plain` draws all of it in one matt grey
    instead, its glass darker; an asset of nothing but glass (a tumbler) is grey."""
    wanted, unlinked = [], []
    names = sorted({m.name for o in objects for m in o.data.materials if m})
    all_glass = all(_is_glass(n) for n in names)
    for mat in (bpy.data.materials[n] for n in names):
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat.node_tree else None
        if bsdf is None:
            continue
        sockets = bsdf.inputs
        if mat.name in see_through:
            wanted.append((sockets["Alpha"], 0.45))
        if plain:
            tone = PLAIN_GLASS if _is_glass(mat.name) and not all_glass else PLAIN_GREY
            wanted += [(sockets["Base Color"], (tone, tone, tone, 1.0)),
                       (sockets["Roughness"], PLAIN_ROUGHNESS), (sockets["Metallic"], 0.0)]
            for link in list(sockets["Base Color"].links):
                unlinked.append((mat.node_tree, link.from_socket, sockets["Base Color"]))
                mat.node_tree.links.remove(link)
        elif (sockets["Roughness"].default_value <= COAT_ROUGHNESS + 1e-6
                and sockets["Metallic"].default_value < 0.5):
            wanted += [(sockets["Coat Weight"], 1.0), (sockets["Coat Roughness"], 0.03),
                       (sockets["Coat IOR"], 2.0)]
    # a colour's value is a live view of the socket: copy it
    before = [(s, tuple(s.default_value) if s.type == "RGBA" else s.default_value)
              for s, _ in wanted]
    for socket, value in wanted:
        socket.default_value = value

    def put_back() -> None:
        for socket, value in before:
            socket.default_value = value
        for tree, source, socket in unlinked:
            tree.links.new(source, socket)
    return put_back


def _render(scene: bpy.types.Scene, renderer: Renderer, samples: int, size: float) -> Renderer:
    """Render to the scene's path; what fails on the GPU (its memory is shared with other
    programs) is rendered again by Cycles on the CPU. Returns what drew it."""
    _set_up(scene, renderer, samples, size)
    if renderer.engine == CYCLES:
        renderer = Renderer(CYCLES, scene.cycles.device)    # a GPU that Cycles cannot use is none
    try:
        bpy.ops.render.render(write_still=True)
        return renderer
    except RuntimeError as err:
        if renderer.device == "CPU":
            raise
        print(f"[nolan] {renderer} failed, trying Cycles on the CPU: {err}")
    renderer = Renderer(CYCLES, "CPU")
    _set_up(scene, renderer, samples, size)
    bpy.ops.render.render(write_still=True)
    return renderer


def render_preview(path: str, objects: Sequence[bpy.types.Object], width: int = 640,
                   height: int = 480, samples: int = 24, engine: str | None = None,
                   device: str | None = None,
                   view: str | tuple[float, float, float] = DEFAULT_VIEW,
                   eye_z: float | None = None, see_through: Sequence[str] = (),
                   lens: float = 70.0, ground_size: float | None = None, ortho: bool = False,
                   plain: bool = False, frame: Frame | None = None, side: Side = FLOOR) -> Renderer:
    """Render `objects` quickly to a PNG. Returns what drew it: `engine` and `device` ask for
    one (`choose_renderer`).

    `view` is a name from core/views.py, or a vector from the asset to the camera. With
    `eye_z` the camera is kept at that height (street level, rooftop) and only the
    sideways direction of `view` is used; neither it nor `ortho` goes with a view that
    places its own camera (eye-level, close-up). Materials named in `see_through` are
    drawn at alpha 0.45 for this render only (thin parts such as railings then read as a
    frame).
    `lens` is the focal length in mm, `ground_size` the side of the square ground plane in
    metres (by default wide enough that its edge is the horizon, or out of an `ortho` picture); `ortho` uses an
    orthographic camera (contact sheets). `plain` draws the asset in one grey, its glass
    darker, for this render only. `frame` (`shared_frame`) places the camera for several
    assets, of which `objects` is one. `side` is what the asset is placed against, which says where the ground is."""
    if isinstance(view, str) and view not in VIEWS:
        raise ValueError(f"no view named {view!r}; the views are {', '.join(VIEWS)}")
    placed = view if view in (EYE_LEVEL, CLOSE_UP) else None
    if placed and (ortho or eye_z is not None):
        raise ValueError(f"the {view} view places its own camera; drop ortho and eye_z")
    if isinstance(view, str) and not placed:
        view = DIRECTIONS[view]

    scene = bpy.context.scene
    renderer = choose_renderer(engine, device)
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    scene.render.filepath = path

    # bounding box of the asset in world space
    own = world_corners(objects)
    corners = frame.corners if frame else own
    lo, hi = _box(corners)

    # ground plane for context
    size = max(hi - lo)
    g = (ground_size or (GROUND_ORTHO * size if ortho
                         else max(GROUND_MIN, GROUND_SHARE * size))) / 2
    ground_mesh = bpy.data.meshes.new("PreviewGround")
    ground_mesh.from_pydata(
        [(-g, -g, 0), (g, -g, 0), (g, g, 0), (-g, g, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("PreviewGround", ground_mesh)
    level = ground.location.z = ground_level(side, lo.z)
    ground.hide_render = not placed and eye_z is None and view[2] < 0       # it would hide the asset from who looks up at it
    scene.collection.objects.link(ground)
    ground_mat = bpy.data.materials.new("PreviewGroundMat")
    ground_mat.use_nodes = True
    ground_bsdf = ground_mat.node_tree.nodes["Principled BSDF"]
    ground_bsdf.inputs["Base Color"].default_value = (0.12, 0.12, 0.125, 1)
    ground_bsdf.inputs["Specular IOR Level"].default_value = 0.0
    ground_mesh.materials.append(ground_mat)

    # camera
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = lens
    if ortho:
        cam_data.type = "ORTHO"
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    if placed == EYE_LEVEL:
        _place_eye_level(cam, lo, hi, width / height, level)
    elif placed == CLOSE_UP:
        _place_close_up(cam, objects, *_box(own), width / height,
                        frame.close_up if frame else None)
    else:
        _place_fitted(cam, corners, view, eye_z, width / height)
    bpy.context.view_layer.update()
    cam_data.clip_start, cam_data.clip_end = _clip_range(cam.location, lo, hi, g, level)

    # light and world
    sun_data = bpy.data.lights.new("PreviewSun", "SUN")
    sun_data.energy = 3.0
    sun_data.shadow_maximum_resolution = _scaled(SHADOW_GRAIN, size)
    sun = bpy.data.objects.new("PreviewSun", sun_data)
    sun.rotation_euler = (0.9, 0.2, 0.6)
    scene.collection.objects.link(sun)
    own_world = scene.world
    scene.world = bpy.data.worlds.new("PreviewSky")
    _sky(scene.world)

    put_back = _preview_materials(objects, see_through, plain)
    try:
        used = _render(scene, renderer, samples, size)
    finally:
        put_back()

    # tidy up the helper objects
    sky, scene.world = scene.world, own_world
    bpy.data.worlds.remove(sky)
    for obj in (ground, cam, sun):
        data = obj.data
        bpy.data.objects.remove(obj, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Camera):
                bpy.data.cameras.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)
    bpy.data.materials.remove(ground_mat)
    return used
