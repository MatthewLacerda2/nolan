"""Low-cost preview renders (Cycles, low res, few samples, denoised).

Preview device is chosen per call: whichever of CPU or GPU is less busy right
now, judged by a short /proc/stat sample and nvidia-smi. Anything that fails
falls back to CPU, so a missing driver never blocks a headless run.
"""
import os
import shutil
import subprocess
import time

from collections.abc import Sequence

import bpy
from mathutils import Vector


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
    if free_mib < 1500:  # not enough room for a preview scene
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


# ---------- preview -------------------------------------------------------

def _clip_range(eye: Vector, lo: Vector, hi: Vector, half_ground: float) -> tuple[float, float]:
    """(clip_start, clip_end) that cut neither the box `lo`..`hi` nor the ground.

    Blender's default near plane (0.1 m) slices through a subject a few centimetres
    across, fitted that close. The near plane goes in front of the nearest point of
    the box and of the ground square (z = 0, side 2 * `half_ground`), the far plane
    behind the farthest corner of a box holding both. Straight-line distances are
    never less than the depth along the view axis, so neither plane cuts either."""
    def gap(a: Vector, b: Vector) -> float:   # from the eye to the box a..b
        return (Vector([min(max(eye[i], a[i]), b[i]) for i in range(3)]) - eye).length

    g = Vector((half_ground, half_ground, 0.0))
    near = min(gap(lo, hi), gap(-g, g))
    span_lo = Vector([min(lo[i], -g[i]) for i in range(3)])
    span_hi = Vector([max(hi[i], g[i]) for i in range(3)])
    far = max((Vector((x, y, z)) - eye).length for x in (span_lo.x, span_hi.x)
              for y in (span_lo.y, span_hi.y) for z in (span_lo.z, span_hi.z))
    return max(near * 0.5, 1e-4), far * 1.1 + 1.0


def render_preview(path: str, objects: Sequence[bpy.types.Object], width: int = 640,
                   height: int = 480, samples: int = 24, device: str | None = None,
                   view: tuple[float, float, float] = (0.7, -1.0, 0.4),
                   eye_z: float | None = None, see_through: Sequence[str] = (),
                   lens: float = 70.0, ground_size: float = 120.0, ortho: bool = False) -> str:
    """Render a quick 3/4 view of `objects` to a PNG. Returns the device used.

    `view` points from the asset to the camera. With `eye_z` the camera is
    kept at that height (street level, rooftop) and only the sideways direction
    of `view` is used. Materials named in `see_through` are drawn at alpha 0.45
    for this render only (thin parts such as railings then read as a frame).
    `lens` is the focal length in mm, `ground_size` the side of the square ground
    plane in metres; `ortho` uses an orthographic camera (contact sheets)."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"

    device = device or choose_render_device()
    use_gpu = device == "GPU" and _enable_gpu()
    scene.cycles.device = "GPU" if use_gpu else "CPU"

    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except TypeError:
        pass
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    scene.render.filepath = path

    # bounding box of the asset in world space
    corners = [o.matrix_world @ Vector(c) for o in objects for c in o.bound_box]
    lo = Vector((min(c.x for c in corners), min(c.y for c in corners), min(c.z for c in corners)))
    hi = Vector((max(c.x for c in corners), max(c.y for c in corners), max(c.z for c in corners)))
    center = (lo + hi) / 2

    # ground plane for context
    g = ground_size / 2
    ground_mesh = bpy.data.meshes.new("PreviewGround")
    ground_mesh.from_pydata(
        [(-g, -g, 0), (g, -g, 0), (g, g, 0), (-g, g, 0)], [], [(0, 1, 2, 3)])
    ground = bpy.data.objects.new("PreviewGround", ground_mesh)
    scene.collection.objects.link(ground)
    ground_mat = bpy.data.materials.new("PreviewGroundMat")
    ground_mat.use_nodes = True
    ground_mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.35, 0.35, 0.37, 1)
    ground_mesh.materials.append(ground_mat)

    # camera
    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = lens
    if ortho:
        cam_data.type = "ORTHO"
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    direction = Vector(view).normalized()
    scene.camera = cam
    # fit the asset's bounding box in frame, with a small margin
    coords = [c for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)
              for c in (x, y, z)]
    for _ in range(4 if eye_z is not None else 1):
        cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        fitted, _scale = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), coords)
        dist = (Vector(fitted) - center).length * 1.08
        if ortho:   # frame the box's projection on the camera's right and up axes
            rot = cam.rotation_euler.to_matrix()
            right, up = rot.col[0], rot.col[1]
            pts = corners    # every object's own box: a rotated grid stays tight
            ext_r = max(p.dot(right) for p in pts) - min(p.dot(right) for p in pts)
            ext_u = max(p.dot(up) for p in pts) - min(p.dot(up) for p in pts)
            aspect = width / height
            cam_data.ortho_scale = 1.04 * (max(ext_r, ext_u * aspect) if aspect >= 1
                                           else max(ext_u, ext_r / aspect))
            dist = (hi - lo).length * 2 + 10
        if eye_z is not None:   # aim at the asset from the wanted height
            flat = Vector((view[0], view[1], 0.0)).normalized()
            sin_e = max(-0.95, min(0.95, (eye_z - center.z) / dist))
            direction = flat * (1 - sin_e * sin_e) ** 0.5 + Vector((0, 0, sin_e))
    cam.location = center + direction * dist
    cam_data.clip_start, cam_data.clip_end = _clip_range(cam.location, lo, hi, g)

    # light and world
    sun_data = bpy.data.lights.new("PreviewSun", "SUN")
    sun_data.energy = 3.0
    sun = bpy.data.objects.new("PreviewSun", sun_data)
    sun.rotation_euler = (0.9, 0.2, 0.6)
    scene.collection.objects.link(sun)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("PreviewWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg is not None:
        bg.inputs["Color"].default_value = (0.6, 0.7, 0.85, 1)
        bg.inputs["Strength"].default_value = 0.8

    # previews only: draw the see-through materials partly transparent
    faded = []
    for name in see_through:
        mat = bpy.data.materials.get(name)
        bsdf = mat.node_tree.nodes.get("Principled BSDF") if mat and mat.node_tree else None
        if bsdf is not None:
            faded.append((bsdf, bsdf.inputs["Alpha"].default_value))
            bsdf.inputs["Alpha"].default_value = 0.45

    bpy.ops.render.render(write_still=True)

    for bsdf, alpha in faded:
        bsdf.inputs["Alpha"].default_value = alpha

    # tidy up the helper objects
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
    return scene.cycles.device
