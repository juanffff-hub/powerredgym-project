"""Escenas realistas de Power Red Gym: atleta, equipo, estudio, cámara, rótulos y render.

Uso desde la raíz del proyecto (Blender 5.0):

    blender -b --python media/catalogo/realista/escena.py -- stills press-banca
    blender -b --python media/catalogo/realista/escena.py -- render press-banca
    blender -b --python media/catalogo/realista/escena.py -- encode press-banca

stills  guarda capturas de revisión en capturas/.
render  guarda la escena .blend y los fotogramas PNG (reanudable) en la carpeta temporal powerredgym-fotogramas/<slug>/.
encode  monta los PNG en public/videos/<slug>.mp4 y genera la portada.
"""

import argparse
import math
import os
from pathlib import Path
import sys
import tempfile
import time

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import equipo as Q  # noqa: E402
import esqueleto as E  # noqa: E402
from ejercicios import EXERCISES, ease, ramp  # noqa: E402

V = Vector
PROJECT = HERE.parents[2]
PUBLIC = PROJECT / "public" / "videos"
FPS = 24
GUIDED = 240
WIDTH, HEIGHT = 720, 1280
CONTENT = (-.545, .555)   # entre el borde inferior de la cabecera y el superior de la instrucción
# Los PNG intermedios van fuera de OneDrive (≈ 6 GB para el catálogo completo).
FRAMES = Path(os.environ.get("PRG_FOTOGRAMAS", Path(tempfile.gettempdir()) / "powerredgym-fotogramas"))


# ------------------------------------------------------------------ tiempo

def timeline(ex):
    period = sum(ex.timing)
    if ex.mode == "hold":
        return GUIDED + 6 * FPS
    return GUIDED + 2 * period + FPS // 2


def amount(ex, frame):
    """(cantidad de movimiento, repetición)."""
    if ex.mode == "hold":
        return (frame - 1) / (3.2 * FPS), 0
    if frame <= GUIDED:
        if ex.mode == "walk":
            return ramp(frame, 35, 204), 0
        return ramp(frame, 43, 116) * (1 - ramp(frame, 132, 205)), 0
    period = sum(ex.timing)
    elapsed = frame - GUIDED - 1
    rep = min(1, elapsed // period)
    local = min(period - 1, elapsed - rep * period)
    if ex.mode == "walk":
        return local / (period - 1), rep + 1
    out, pause, back, _ = ex.timing
    a = ramp(local, 0, out) * (1 - ramp(local, out + pause, out + pause + back))
    return a, rep + 1


def blink(frame):
    for start in (30, 118, 199, 262, 340):
        if start <= frame < start + 6:
            return math.sin(math.pi * (frame - start) / 6)
    return 0.


# ------------------------------------------------------------------ estudio

def studio(col, mats):
    floor_mat = bpy.data.materials.new("Piso de caucho")
    floor_mat.use_nodes = True
    t = floor_mat.node_tree
    n, L = t.nodes, t.links
    b = n["Principled BSDF"]
    coord = n.new("ShaderNodeTexCoord")
    flecks = n.new("ShaderNodeTexVoronoi")
    flecks.inputs["Scale"].default_value = 420
    flecks.feature = "F1"
    L.new(coord.outputs["Object"], flecks.inputs["Vector"])
    fleck_ramp = n.new("ShaderNodeValToRGB")
    fleck_ramp.color_ramp.elements[0].color = (.032, .032, .036, 1)
    fleck_ramp.color_ramp.elements[1].position = .08
    fleck_ramp.color_ramp.elements[1].color = (.017, .017, .019, 1)
    L.new(flecks.outputs["Color"], fleck_ramp.inputs["Fac"]) if False else L.new(flecks.outputs["Distance"], fleck_ramp.inputs["Fac"])
    brick = n.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 1
    brick.inputs["Mortar Size"].default_value = .003
    brick.inputs["Brick Width"].default_value = 1.0
    brick.inputs["Row Height"].default_value = 1.0
    brick.offset = 0
    brick.inputs["Color1"].default_value = (1, 1, 1, 1)
    brick.inputs["Color2"].default_value = (1, 1, 1, 1)
    brick.inputs["Mortar"].default_value = (0, 0, 0, 1)
    L.new(coord.outputs["Object"], brick.inputs["Vector"])
    mul = n.new("ShaderNodeMixRGB")
    mul.blend_type = "MULTIPLY"
    mul.inputs[0].default_value = .7
    L.new(fleck_ramp.outputs["Color"], mul.inputs[1])
    L.new(brick.outputs["Color"], mul.inputs[2])
    L.new(mul.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .78
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .25
    bump.inputs["Distance"].default_value = .0008
    noise = n.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 260
    L.new(coord.outputs["Object"], noise.inputs["Vector"])
    add = n.new("ShaderNodeMath")
    L.new(noise.outputs["Fac"], add.inputs[0])
    L.new(brick.outputs["Fac"], add.inputs[1])
    L.new(add.outputs[0], bump.inputs["Height"])
    L.new(bump.outputs[0], b.inputs["Normal"])
    mesh = bpy.data.meshes.new("Piso")
    mesh.from_pydata([(-14, -14, 0), (14, -14, 0), (14, 14, 0), (-14, 14, 0)], [], [(0, 1, 2, 3)])
    floor = bpy.data.objects.new("Piso de caucho", mesh)
    col.objects.link(floor)
    mesh.materials.append(floor_mat)

    # Ciclorama oscuro con franja LED roja.
    wall_mat = bpy.data.materials.new("Muro de estudio")
    wall_mat.use_nodes = True
    wb = wall_mat.node_tree.nodes["Principled BSDF"]
    wb.inputs["Base Color"].default_value = (.035, .036, .042, 1)
    wb.inputs["Roughness"].default_value = .9
    bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=6.5, depth=7, location=(0, 0, 3.5), end_fill_type="NOTHING")
    wall = bpy.context.object
    wall.name = "Ciclorama"
    wall.data.materials.append(wall_mat)
    for c in wall.users_collection:
        c.objects.unlink(wall)
    col.objects.link(wall)
    led = bpy.data.materials.new("LED rojo")
    led.use_nodes = True
    lb = led.node_tree.nodes["Principled BSDF"]
    lb.inputs["Base Color"].default_value = (0, 0, 0, 1)
    lb.inputs["Emission Color"].default_value = (1, .02, .035, 1)
    lb.inputs["Emission Strength"].default_value = 14
    for z, h in ((2.45, .035), (.22, .02)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=6.45, depth=h, location=(0, 0, z), end_fill_type="NOTHING")
        strip = bpy.context.object
        strip.name = "Franja LED"
        strip.data.materials.append(led)
        for c in strip.users_collection:
            c.objects.unlink(strip)
        col.objects.link(strip)


def lights(col, target, azimuth):
    def area(name, az, el, dist, energy, size, color, size_y=None):
        a = math.radians(azimuth + az)
        e = math.radians(el)
        loc = target + V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * dist
        data = bpy.data.lights.new(name, "AREA")
        data.energy, data.color = energy, color
        data.shape = "RECTANGLE"
        data.size, data.size_y = size, size_y or size
        obj = bpy.data.objects.new(name, data)
        obj.location = loc
        obj.rotation_euler = (target - loc).to_track_quat("-Z", "Y").to_euler()
        col.objects.link(obj)
    area("Softbox principal", -38, 38, 4.2, 950, 1.8, (1, .97, .93), 1.2)
    area("Relleno frío", 62, 14, 4.6, 210, 2.4, (.86, .91, 1))
    area("Contraluz blanco", 150, 34, 4.0, 520, .9, (1, .98, .96), 2.2)
    area("Contraluz rojo", -145, 26, 4.0, 360, .8, (1, .10, .12), 2.2)
    area("Cenital", 0, 82, 3.6, 260, 2.6, (1, .98, .95))


# ------------------------------------------------------------------ cámara y rótulos

def fit_camera(scene, points, azimuth, elevation, lens):
    a, e = math.radians(azimuth), math.radians(elevation)
    back = V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))   # de la escena a la cámara
    fwd = -back
    right = fwd.cross(V((0, 0, 1))).normalized()
    up = right.cross(fwd).normalized()
    sensor = 36.0
    tan_w = sensor / 2 / lens * (WIDTH / HEIGHT) if False else None
    # Encaje vertical: el sensor se ajusta a la altura (sensor_fit VERTICAL).
    tan_h = (sensor / 2) / lens
    tan_w = tan_h * WIDTH / HEIGHT
    lo, hi = CONTENT
    center = sum(points, V()) / len(points)
    target = center.copy()
    best = None
    for _ in range(4):
        def fits(dist):
            cam = target - fwd * dist
            for p in points:
                r = p - cam
                z = r.dot(fwd)
                if z <= .2:
                    return False
                x, y = r.dot(right) / z / tan_w, r.dot(up) / z / tan_h
                if abs(x) > .90 or y > hi or y < lo:
                    return False
            return True
        d0, d1 = .5, 40.
        for _ in range(50):
            dm = (d0 + d1) / 2
            if fits(dm):
                d1 = dm
            else:
                d0 = dm
        dist = d1 * 1.02
        cam = target - fwd * dist
        ys = [((p - cam).dot(up) / (p - cam).dot(fwd)) / tan_h for p in points]
        xs = [((p - cam).dot(right) / (p - cam).dot(fwd)) / tan_w for p in points]
        shift_y = ((max(ys) + min(ys)) / 2 - (hi + lo) / 2) * tan_h * dist
        shift_x = ((max(xs) + min(xs)) / 2) * tan_w * dist
        target = target + up * shift_y + right * shift_x
        best = (target, dist)
    target, dist = best
    data = bpy.data.cameras.new("Cámara vertical")
    data.lens = lens
    data.sensor_fit = "VERTICAL"
    data.sensor_height = sensor
    data.clip_start, data.clip_end = .05, 60
    cam = bpy.data.objects.new("Cámara vertical", data)
    scene.collection.objects.link(cam)
    cam.location = target - fwd * dist
    cam.rotation_euler = fwd.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    return cam, target


def emission(name, color, strength=1.):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    n = mat.node_tree.nodes
    for node in list(n):
        if node.type != "OUTPUT_MATERIAL":
            n.remove(node)
    em = n.new("ShaderNodeEmission")
    em.inputs[0].default_value = (*color, 1)
    em.inputs[1].default_value = strength
    mat.node_tree.links.new(em.outputs[0], n["Material Output"].inputs[0])
    return mat


def overlay(scene, ex, cam, col):
    depth = 1.0
    half_h = depth * (cam.data.sensor_height / 2) / cam.data.lens
    unit = half_h / 1.51
    white = emission("Rótulo blanco", (.85, .87, .9), 1.0)
    grey = emission("Rótulo secundario", (.52, .55, .6), 1.0)
    dark = emission("Fondo de rótulo", (.006, .007, .01), 1.0)
    accent = emission("Rojo de interfaz", (.95, .02, .04), 1.2)

    def hide_from_light(obj):
        for attr in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
            setattr(obj, attr, False)

    def label(text, x, y, size, mat, limit=1.46, shear=0., z=0.):
        curve = bpy.data.curves.new(text, "FONT")
        curve.body, curve.size, curve.shear = text, size * unit, shear
        obj = bpy.data.objects.new(text, curve)
        col.objects.link(obj)
        curve.materials.append(mat)
        obj.parent = cam
        obj.location = (x * unit, y * unit, -depth + .002 + z)
        hide_from_light(obj)
        bpy.context.view_layer.update()
        if obj.dimensions.x > limit * unit:
            obj.scale *= limit * unit / obj.dimensions.x
        return obj

    def plate(name, x, y, w, h, mat, z=0.):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([(-w / 2, -h / 2, 0), (w / 2, -h / 2, 0), (w / 2, h / 2, 0), (-w / 2, h / 2, 0)], [], [(0, 1, 2, 3)])
        obj = bpy.data.objects.new(name, mesh)
        col.objects.link(obj)
        mesh.materials.append(mat)
        for v in mesh.vertices:
            v.co *= unit
        obj.parent = cam
        obj.location = (x * unit, y * unit, -depth - .001 + z)
        hide_from_light(obj)
        return obj

    plate("Fondo de cabecera", 0, 1.205, 1.80, .62, dark)
    plate("Acento superior", -.710, 1.291, .087, .010, accent, z=.0005)
    label("POWER RED GYM", -.643, 1.271, .066, accent)
    label(ex.title, -.756, 1.040, .190, white, shear=.14)
    label(ex.variant, -.748, .915, .074, grey)
    plate("Fondo de instrucción", 0, -1.083, 1.50, .398, dark)
    plate("Acento de instrucción", -.747, -1.083, .012, .398, accent, z=.0005)
    label(ex.muscle, -.702, -.959, .057, accent)
    phases = [(1, 43, "PREPARACIÓN", ex.cues[0]), (44, 131, "MOVIMIENTO", ex.cues[1]),
              (132, GUIDED, "CONTROL", ex.cues[2])]
    if ex.mode == "hold":
        phases.append((GUIDED + 1, scene.frame_end, "EJECUCIÓN CONTINUA", "Sostén la postura y respira."))
    else:
        switch = GUIDED + sum(ex.timing)
        phases += [(GUIDED + 1, switch, "RITMO NORMAL", "Repetición 1 de 2"),
                   (switch + 1, scene.frame_end, "RITMO NORMAL", "Repetición 2 de 2")]
    for start, end, heading, cue in phases:
        scene.timeline_markers.new(heading, frame=start)
        for obj in (label(heading, -.702, -1.090, .085, white), label(cue, -.702, -1.206, .071, grey)):
            for frame, hidden in ((1, start != 1), (max(1, start - 1), start != 1), (start, False),
                                  (end, False), (end + 1, True)):
                obj.hide_render = hidden
                obj.keyframe_insert("hide_render", frame=frame)


# ------------------------------------------------------------------ escena

def load_athlete():
    path = HERE / "humano" / "atleta.blend"
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.collections = ["Atleta"]
    col = dst.collections[0]
    bpy.context.scene.collection.children.link(col)
    rig = next(o for o in col.objects if o.type == "ARMATURE")
    body = next(o for o in col.objects if o.name.startswith("Atleta · cuerpo"))
    return col, rig, body


def configure(scene, frames):
    if os.environ.get("PRG_MOTOR", "EEVEE").upper() == "EEVEE":
        # Motor rápido (el mismo de la versión 1): el foco está en el movimiento y el modelo.
        scene.render.engine = "BLENDER_EEVEE"
        scene.eevee.taa_render_samples = 16
        scene.eevee.use_shadows = True
        scene.eevee.use_raytracing = False
    else:
        configure_cycles(scene)
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, frames
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -.15
    world = bpy.data.worlds.new("Ambiente")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (.010, .011, .014, 1)
    bg.inputs[1].default_value = 1


def configure_cycles(scene):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    c = scene.cycles
    c.device = "GPU"
    c.samples = int(os.environ.get("PRG_MUESTRAS", 24))
    c.adaptive_threshold = .04
    c.use_denoising = True
    c.denoiser = "OPTIX"
    c.max_bounces = 4
    c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.transparent_max_bounces = 2, 2, 2, 8
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 6
    scene.render.use_persistent_data = True


def make_scene(slug, verbose=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    athlete, rig, body = load_athlete()
    sk = E.Skeleton(rig)
    gym = bpy.data.collections.new("Equipo")
    scene.collection.children.link(gym)
    env = bpy.data.collections.new("Estudio")
    scene.collection.children.link(env)
    guide = bpy.data.collections.new("Guía")
    scene.collection.children.link(guide)
    mats = Q.Materials()
    kit = Q.Kit(gym, mats)
    ex = EXERCISES[slug](kit, sk)
    frames = timeline(ex)
    scene.name = "Power Red Gym · " + ex.title
    configure(scene, frames)

    poses, amounts = [], []
    for frame in range(1, frames + 1):
        a, rep = amount(ex, frame)
        pose = ex.pose(a, rep)
        breath = math.sin(math.tau * frame / (FPS * 3.6))
        pose.chest = pose.chest @ E.euler(pitch=-ex.breath_pitch * breath)
        pose.blink = blink(frame)
        poses.append(pose)
        amounts.append(a)
    E.key_pose(rig, sk, poses)
    for frame, (pose, a) in enumerate(zip(poses, amounts), 1):
        ex.animate(frame, pose, a)

    # Resaltado muscular sincronizado con la contracción.
    masks = np.zeros(len(body.data.vertices), dtype=np.float32)
    for key in ex.masks:
        values = np.zeros(len(masks), dtype=np.float32)
        body.data.attributes["m_" + key].data.foreach_get("value", values)
        masks = np.maximum(masks, values)
    body.data.attributes["musculo"].data.foreach_set("value", masks)
    node = body.data.materials[0].node_tree.nodes["Intensidad del resaltado"]
    for frame, a in enumerate(amounts, 1):
        node.outputs[0].default_value = .30 + .42 * ex.contraction(a)
        node.outputs[0].keyframe_insert("default_value", frame=frame)

    # Encuadre: articulaciones de todas las poses y puntos del equipo.
    pts = []
    for pose in poses[::4]:
        W = sk.solve(pose)
        j = sk.joints(W)
        head = W["head"] @ (sk.head["head"] + V((0, 0, .16)))
        shift = V((0, pose.hips.y, 0)) if ex.walk else V()
        pts += [p - shift for p in j.values()] + [head - shift]
        for f in pose.feet:
            if f:
                pts.append(f.sole - shift)
        if hasattr(pose, "props"):
            for key in ("bar",):
                if key in pose.props:
                    pts += [pose.props[key] + V((s * .95, 0, dz)) for s in (-1, 1) for dz in (-.2, .2)]
    pts += ex.framing
    cam, target = fit_camera(scene, pts, *ex.camera)
    if ex.walk:
        origin = cam.location.copy()
        for frame, pose in enumerate(poses, 1):
            cam.location = origin + V((0, pose.hips.y, 0))
            cam.keyframe_insert("location", frame=frame)
    env_target = target.copy()
    studio(env, mats)
    lights(env, env_target, ex.camera[0])
    if ex.walk:
        for lamp in [o for o in env.objects if o.type == "LIGHT"]:
            home = lamp.location.copy()
            for frame, pose in enumerate(poses, 1):
                lamp.location = home + V((0, pose.hips.y, 0))
                lamp.keyframe_insert("location", frame=frame)
    overlay(scene, ex, cam, guide)

    # Verificación: contacto de manos con el agarre y de pies con el suelo.
    worst_hand, worst_foot = 0., 0.
    for frame in range(1, frames + 1, 5):
        scene.frame_set(frame)
        pose = poses[frame - 1]
        W = sk.solve(pose)
        for (s, _), hand in zip(E.SIDES, pose.hands):
            if hand is None:
                continue
            wrist = rig.matrix_world @ rig.pose.bones[f"wrist.{s}"].head
            expected = W[f"wrist.{s}"] @ sk.arm[s]["wrist"]
            worst_hand = max(worst_hand, (wrist - expected).length)
    report = penetration(scene, body, [21, 116, GUIDED + ex.timing[0]])
    scene.frame_set(1)
    if verbose and report:
        print(f"QA {slug}: separación cuerpo-tapizado (− = hundido) " + ", ".join(f"{k} {v * 1000:.0f} mm" for k, v in report.items()), flush=True)
    if verbose:
        print(f"QA {slug}: {frames} fotogramas · desvío máx. de muñecas {worst_hand * 1000:.2f} mm", flush=True)
    return scene, ex


def penetration(scene, body, frames):
    """Profundidad (percentil 98) con que el cuerpo entra en cada tapizado."""
    pads = [o for o in bpy.data.objects if o.name.endswith("espuma")]
    out = {}
    for frame in frames:
        if frame > scene.frame_end:
            continue
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        chunks = []
        for obj in (body, bpy.data.objects.get("Atleta · short")):
            if obj is None:
                continue
            ev = obj.evaluated_get(dg)
            mesh = ev.to_mesh()
            c = np.empty(len(mesh.vertices) * 3)
            mesh.vertices.foreach_get("co", c)
            c = c.reshape(-1, 3)
            chunks.append(c @ np.array(ev.matrix_world.to_3x3()).T + np.array(ev.matrix_world.translation))
            ev.to_mesh_clear()
        co = np.concatenate(chunks)
        for pad in pads:
            inv = np.array(pad.matrix_world.inverted())
            local = co @ inv[:3, :3].T + inv[:3, 3]
            vs = np.array([v.co[:] for v in pad.data.vertices])
            hx, hy, hz = (vs.max(axis=0) - vs.min(axis=0)) / 2
            foot = (np.abs(local[:, 0]) < hx * .9) & (np.abs(local[:, 1]) < hy * .9) & (local[:, 2] > -hz - .2) & (local[:, 2] < hz + .15)
            if foot.sum() > 3:
                gap = float(np.percentile(local[foot, 2] - hz, 1))
                key = pad.name.replace(" · espuma", "") + f"@{frame}"
                out[key] = gap
    return out


def save_still(scene, path, frame, percent=100):
    scene.frame_set(frame)
    scene.render.resolution_percentage = percent
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    scene.render.resolution_percentage = 100


def render_frames(scene, slug):
    out = FRAMES / slug
    out.mkdir(parents=True, exist_ok=True)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.compression = 30
    for frame in range(scene.frame_start, scene.frame_end + 1):
        path = out / f"{frame:04}.png"
        if path.exists() and path.stat().st_size > 10_000:
            continue
        scene.frame_set(frame)
        scene.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        print(f"{slug}: fotograma {frame}/{scene.frame_end} {time.strftime('%H:%M:%S')}", flush=True)


def render_video(scene, slug):
    """Renderiza la animación directamente a MP4 (H.264) en public/videos."""
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    scene.render.ffmpeg.gopsize = 24
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = str(PUBLIC / f"{slug}-tmp-")
    bpy.ops.render.render(animation=True)
    generated = PUBLIC / f"{slug}-tmp-0001-{scene.frame_end:04}.mp4"
    assert generated.stat().st_size > 100_000, generated
    generated.replace(PUBLIC / f"{slug}.mp4")
    print(f"MP4 terminado: {slug} {time.strftime('%H:%M:%S')}", flush=True)


def encode(slug, frames):
    src = FRAMES / slug
    files = sorted(src.glob("*.png"))
    assert len(files) == frames, (slug, len(files), frames)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_start, scene.frame_end = 1, frames
    scene.sequence_editor_create()
    strip = scene.sequence_editor.strips.new_image("Fotogramas", str(files[0]), 1, 1)
    for f in files[1:]:
        strip.elements.append(f.name)
    strip.frame_final_duration = frames
    scene.view_settings.view_transform = "Standard"
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "BEST"
    scene.render.ffmpeg.gopsize = 24
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = str(PUBLIC / f"{slug}-")
    bpy.ops.render.render(animation=True)
    generated = PUBLIC / f"{slug}-0001-{frames:04}.mp4"
    assert generated.stat().st_size > 100_000, generated
    generated.replace(PUBLIC / f"{slug}.mp4")
    print(f"MP4 terminado: {slug}", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("stills", "render", "encode", "blend", "video"))
    parser.add_argument("slugs", nargs="*")
    parser.add_argument("--frames", default="")
    parser.add_argument("--camera", default="", help="azimut,elevación,lente")
    parser.add_argument("--zoom", default="", help="cx,cy,cz,tx,ty,tz,lente para un primer plano")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    slugs = args.slugs or list(EXERCISES)
    proof = HERE / "capturas"
    proof.mkdir(exist_ok=True)
    (HERE / "blender").mkdir(exist_ok=True)
    for slug in slugs:
        if args.action == "encode":
            encode(slug, timeline(EXERCISES[slug]))
            continue
        if args.camera:
            EXERCISES[slug].camera = tuple(float(v) for v in args.camera.split(","))
        scene, ex = make_scene(slug)
        if args.action == "stills":
            picks = [int(f) for f in args.frames.split(",")] if args.frames else [21, 116, GUIDED + ex.timing[0]]
            tag = ""
            if args.zoom:
                z = [float(v) for v in args.zoom.split(",")]
                cam = scene.camera
                for child in cam.children:
                    child.hide_render = True
                    child.animation_data_clear()
                cam.location = z[:3]
                cam.rotation_euler = (V(z[3:6]) - V(z[:3])).to_track_quat("-Z", "Y").to_euler()
                cam.data.lens = z[6]
                cam.animation_data_clear()
                tag = "-zoom"
            if args.camera:
                tag += "-cam"
            for f in picks:
                save_still(scene, proof / f"{slug}-{f:03}{tag}.jpg", f, 50)
            continue
        bpy.ops.wm.save_as_mainfile(filepath=str(HERE / "blender" / f"{slug}.blend"), compress=True)
        if args.action == "blend":
            continue
        save_still(scene, PUBLIC / f"{slug}-portada.jpg", 21)
        if args.action == "video":
            render_video(scene, slug)
        else:
            render_frames(scene, slug)


if __name__ == "__main__":
    main()
