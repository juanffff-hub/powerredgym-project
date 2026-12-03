"""Crea un piloto editable en Blender 5.0. Su salida web está en public/videos."""

import argparse
import math
from pathlib import Path
import sys
from tempfile import gettempdir

import bpy
from mathutils import Vector


PILOT = Path(__file__).resolve().parent
PUBLIC = PILOT.parents[1] / "public" / "videos"
SCENE_FILE = PILOT / "press-banca.blend"
WIDTH, HEIGHT, FPS = 720, 1280, 24
BENCH_TOP = .50
BAR_RADIUS = .014
GRIP_X = .365
WRIST_DROP = .050
UPPER_LENGTH, FOREARM_LENGTH = .285, .263
SHOULDER_Y, SHOULDER_Z = .420, .638
BAR_TOP = Vector((0, .423, 1.216))
BAR_LOW = Vector((0, .239, .816))
GUIDED_END = 10 * FPS
NORMAL_REPS = 2
NORMAL_DOWN, NORMAL_PAUSE, NORMAL_UP, NORMAL_RESET = 32, 4, 20, 10
NORMAL_PERIOD = NORMAL_DOWN + NORMAL_PAUSE + NORMAL_UP + NORMAL_RESET
NORMAL_STARTS = tuple(GUIDED_END + i * NORMAL_PERIOD for i in range(NORMAL_REPS))
END_FRAME = GUIDED_END + NORMAL_REPS * NORMAL_PERIOD + FPS // 2


def repetition_poses(start):
    """Poses del ritmo normal, con descenso más largo que el empuje."""
    bottom = start + NORMAL_DOWN
    push = bottom + NORMAL_PAUSE
    top = push + NORMAL_UP
    return ((bottom, 1), (push, 1), (top, 0), (top + NORMAL_RESET, 0))


POSES = (
    (1, 0), (40, 0), (112, 1), (126, 1), (193, 0), (GUIDED_END, 0),
    *(pose for start in NORMAL_STARTS for pose in repetition_poses(start)),
    (END_FRAME, 0),
)


def material(name, color, roughness=.44, metallic=0, emission=0):
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color, 1)
    result.use_nodes = True
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = emission
    return result


def finish(obj, name, mat, group, smooth=True):
    obj.name = name
    obj.data.materials.append(mat)
    for collection in tuple(obj.users_collection):
        collection.objects.unlink(obj)
    group.objects.link(obj)
    if smooth:
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    return obj


def collection(name):
    result = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(result)
    return result


def ball(name, location, scale, mat, group):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, location=location)
    obj = finish(bpy.context.object, name, mat, group)
    obj.scale = scale
    return obj


def box(name, location, dimensions, mat, group, bevel=.012):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = finish(bpy.context.object, name, mat, group, smooth=False)
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        edge = obj.modifiers.new("Cantos redondeados", "BEVEL")
        edge.width = bevel
        edge.segments = 3
        obj.modifiers.new("Normales ponderadas", "WEIGHTED_NORMAL")
    return obj


def cylinder(name, location, radius, length, mat, group, axis="X"):
    rotation = (0, math.pi / 2, 0) if axis == "X" else (0, 0, 0)
    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=radius, depth=length,
                                       location=location, rotation=rotation)
    obj = finish(bpy.context.object, name, mat, group)
    bevel = obj.modifiers.new("Cantos", "BEVEL")
    bevel.width = .003
    bevel.segments = 2
    obj.modifiers.new("Normales", "WEIGHTED_NORMAL")
    return obj


def loft(name, rings, mat, group, along_y=False, sculpt=None, sides=24):
    """Secciones elípticas editables; cada una da eje, centro y sus dos radios."""
    count = sides
    vertices = []
    for axis, center, a, b in rings:
        for i in range(count):
            angle = math.tau * i / count
            x, across = a * math.cos(angle), center + b * math.sin(angle)
            if sculpt:
                across = sculpt(x, axis, across, math.sin(angle))
            vertices.append((x, axis, across) if along_y else (x, across, axis))
    faces = []
    for row in range(len(rings) - 1):
        for i in range(count):
            j = (i + 1) % count
            offset = row * count
            faces.append((offset + i, offset + j, offset + count + j, offset + count + i))
    faces.append(tuple(reversed(range(count))))
    faces.append(tuple(range(len(vertices) - count, len(vertices))))
    if along_y:
        faces = [tuple(reversed(face)) for face in faces]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    finish(obj, name, mat, group)
    smoothing = obj.modifiers.new("Superficie", "SUBSURF")
    smoothing.levels = 2
    smoothing.render_levels = 2
    return obj


def limb(name, start, end, profile, mat, group):
    length = (Vector(end) - Vector(start)).length
    obj = loft(name, [(t * length, center, width, depth)
                      for t, center, width, depth in profile], mat, group)
    orient_limb(obj, Vector(start), Vector(end))
    return obj


def orient_limb(obj, start, end):
    obj.location = start
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = (end - start).to_track_quat("Z", "Y")


def tube(name, points, thickness, mat, group, radii=None):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = thickness
    curve.bevel_resolution = 3
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for i, (point, position) in enumerate(zip(spline.points, points)):
        point.co = (*position, 1)
        if radii:
            point.radius = radii[i]
    obj = bpy.data.objects.new(name, curve)
    group.objects.link(obj)
    curve.materials.append(mat)
    return obj


def mound(x, y, x0, y0, width, height):
    return math.exp(-((x - x0) / width) ** 2 - ((y - y0) / height) ** 2)


def torso_relief(x, y, z, facing):
    if facing <= 0:
        return max(z, BENCH_TOP - .001)
    x = abs(x)
    sternum = -.006 * mound(x, y, 0, .29, .031, .120)
    ribs = .007 * mound(x, y, .124, .098, .046, .070)
    abdomen = sum(.009 * mound(x, y, .055, level, .048, .036)
                  for level in (-.143, -.070, .005, .080))
    collar = .009 * mound(x, y, .119, .400, .093, .024)
    return z + (sternum + ribs + abdomen + collar) * facing


def head_mesh(skin, detail, group):
    def face_relief(x, y, z, facing):
        if facing <= 0:
            return z
        x = abs(x)
        brow = .013 * mound(x, y, .044, .721, .036, .017)
        socket = -.013 * mound(x, y, .044, .705, .021, .009)
        cheek = .011 * mound(x, y, .060, .681, .026, .022)
        nose = .036 * mound(x, y, 0, .694, .022, .027)
        lips = .009 * mound(x, y, 0, .652, .032, .012)
        chin = .009 * mound(x, y, 0, .628, .035, .018)
        return z + (brow + socket + cheek + nose + lips + chin) * facing**2

    # De la mandíbula a la coronilla. El relieve facial forma parte de la misma malla.
    profiles = [
        (.560, .597, .030, .044), (.589, .602, .052, .062),
        (.615, .603, .067, .078), (.639, .604, .076, .085),
        (.662, .607, .081, .093), (.683, .610, .085, .099),
        (.704, .610, .086, .110), (.724, .616, .086, .111),
        (.744, .618, .085, .108), (.767, .620, .076, .098),
        (.788, .617, .059, .079), (.806, .612, .030, .046),
        (.813, .611, .012, .018),
    ]
    head = loft("Cabeza · cráneo, mandíbula y rostro", profiles, skin, group,
                along_y=True, sculpt=face_relief, sides=64)
    surface = head.evaluated_get(bpy.context.evaluated_depsgraph_get())
    head.location.z = BENCH_TOP - min(vertex.co.z for vertex in surface.data.vertices)

    def surface_point(x, y):
        hit, point, _, _ = surface.ray_cast((x, y, 2), (0, 0, -1))
        assert hit, (x, y)
        return (x, y, point.z + .0018)

    for side, label in ((-1, "L"), (1, "R")):
        lid = [surface_point(side * (.026 + .038 * t / 8),
                             .704 + .003 * math.sin(math.pi * t / 8)) for t in range(9)]
        tube(f"Párpado {label}", lid, .0019, detail, group).parent = head
        ear = ball(f"Oreja {label}", (side * .081, .679, .611),
                   (.016, .027, .019), skin, group)
        ear.parent = head
        inner = ball(f"Concha de la oreja {label}", (side * .093, .677, .614),
                     (.004, .013, .010), detail, group)
        inner.parent = head
    lips = [surface_point((t - 4) * .006, .649 + .002 * abs(t - 4) / 4)
            for t in range(9)]
    tube("Línea de labios", lips, .0016, detail, group).parent = head
    return head


def arm_mesh(label, shoulder, mat, group):
    """Una malla continua con dos huesos y una transición de pesos en el codo."""
    skeleton = bpy.data.armatures.new(f"Esqueleto brazo {label}")
    rig = bpy.data.objects.new(f"CTRL · Brazo {label}", skeleton)
    group.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    upper = skeleton.edit_bones.new("Brazo")
    upper.head, upper.tail = (0, 0, 0), (0, UPPER_LENGTH, 0)
    lower = skeleton.edit_bones.new("Antebrazo")
    lower.head, lower.tail = upper.tail, (0, UPPER_LENGTH + FOREARM_LENGTH, 0)
    lower.parent = upper
    lower.use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.select_set(False)
    rig.location = shoulder
    rig.show_in_front = True
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"

    end = UPPER_LENGTH + FOREARM_LENGTH
    sections = [
        (-.077, -.009, .021, .024), (-.056, -.003, .055, .052),
        (-.018, .003, .070, .072), (.042, .006, .073, .075),
        (.094, .006, .065, .066), (.144, .009, .060, .065),
        (.194, .011, .053, .059), (.235, .005, .047, .049),
        (.265, -.002, .041, .043), (.285, -.003, .040, .042),
        (.310, .000, .042, .043), (.350, .007, .045, .048),
        (.394, .008, .041, .043), (.449, .004, .033, .032),
        (.508, .002, .025, .025), (end, .000, .025, .023),
        (end + .010, .000, .018, .017),
    ]
    skin = loft(f"Brazo continuo {label}", sections, mat, group, along_y=True, sides=32)
    skin.parent = rig
    upper_group = skin.vertex_groups.new(name="Brazo")
    lower_group = skin.vertex_groups.new(name="Antebrazo")
    for v in skin.data.vertices:
        fraction = min(1., max(0., (v.co.y - (UPPER_LENGTH - .035)) / .070))
        weight = fraction * fraction * (3 - 2 * fraction)
        upper_group.add([v.index], 1 - weight, "REPLACE")
        lower_group.add([v.index], weight, "REPLACE")
    modifier = skin.modifiers.new("Flexión con volumen conservado", "ARMATURE")
    modifier.object = rig
    modifier.use_deform_preserve_volume = True
    skin.modifiers.move(len(skin.modifiers) - 1, 0)
    return rig


def key_arm(rig, shoulder, elbow, wrist, frame):
    upper = rig.pose.bones["Brazo"]
    lower = rig.pose.bones["Antebrazo"]
    upper_rotation = (elbow - shoulder).to_track_quat("Y", "X")
    lower_rotation = upper_rotation.inverted() @ (wrist - elbow).to_track_quat("Y", "X")
    for bone, rotation in ((upper, upper_rotation), (lower, lower_rotation)):
        rotation.make_compatible(bone.rotation_quaternion)
        bone.rotation_quaternion = rotation
        bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=bone.name)


def closed_grip(side, label, bar, skin, group):
    hand = rig_empty(f"Agarre {label}", group, parent=bar)
    hand.location.x = side * GRIP_X
    palm = ball(f"Palma {label}", (0, .010, -.028), (.037, .027, .033), skin, group)
    palm.parent = hand
    for digit, scale in enumerate((1.06, 1.1, 1.0, .84)):
        points = []
        radii = []
        for i in range(27):
            t = i / 26
            angle = math.radians(-67 + t * (249 + 13 * scale))
            radius = .0217 + .006 * (1 - t)**4
            x = side * ((digit - 1.5) * .016 + .003 * t)
            points.append((x, radius * math.cos(angle), radius * math.sin(angle)))
            radii.append(scale * (1.0 - .34 * t**5))
        tube(f"Dedo flexionado {label}.{digit + 1}", points, .008, skin, group, radii).parent = hand
    thumb = tube(f"Pulgar opuesto {label}", [
        (-side * .031, .000, -.039), (-side * .040, -.010, -.026),
        (-side * .041, -.022, -.014), (-side * .032, -.025, -.006),
        (-side * .021, -.023, -.002),
    ], .0105, skin, group, (1.15, 1.05, .93, .83, .58))
    thumb.parent = hand
    return hand


def trainer(side, label, fabric, trim, rubber, group):
    x = side * .291
    root = rig_empty(f"Zapatilla {label}", group)
    root.location.x = x
    root.rotation_euler.z = side * -.08
    sole = box(f"Suela {label} · apoyo", (0, -.710, .015), (.114, .233, .030),
               rubber, group, .014)
    sole.parent = root
    midsole = box(f"Entresuela {label}", (0, -.708, .027), (.112, .230, .020), trim, group, .009)
    midsole.parent = root
    vamp = loft(f"Zapatilla {label} · tejido", [
        (-.828, .048, .026, .018), (-.814, .050, .045, .022),
        (-.784, .050, .052, .026), (-.737, .055, .049, .030),
        (-.696, .064, .044, .041), (-.660, .070, .042, .049),
        (-.625, .063, .046, .034), (-.605, .057, .036, .027),
        (-.596, .056, .018, .017),
    ], fabric, group, along_y=True)
    vamp.parent = root
    for y, z in ((-.747, .087), (-.731, .093), (-.715, .101), (-.699, .108)):
        lace = tube(f"Cordón {label}", ((-.020, y, z - .005), (-.007, y + .002, z),
                                        (.008, y + .005, z + .001), (.020, y + .007, z - .005)),
                    .0025, trim, group)
        lace.parent = root
    return sole


def pectoral_patch(name, side, torso, mat, group):
    """Proyecta la silueta pectoral sobre el torso y la levanta unos milímetros."""
    outline = ((.017, .211), (.025, .192), (.058, .181), (.108, .188),
               (.156, .211), (.184, .244), (.200, .294), (.204, .359),
               (.184, .383), (.143, .383), (.093, .366), (.045, .346),
               (.023, .326), (.014, .271))
    center = Vector((.104, .278))
    surface = torso.evaluated_get(bpy.context.evaluated_depsgraph_get())

    def lift(point, relief):
        x, y = point
        hit, location, _, _ = surface.ray_cast((side * x, y, 2), (0, 0, -1))
        assert hit, (name, x, y)
        return (side * x, y, location.z + relief)

    vertices = [lift(center, .006)]
    count = len(outline)
    for size, relief in ((.30, .006), (.61, .005), (.84, .004), (1., .0018)):
        vertices.extend(lift(center.lerp(Vector(point), size), relief) for point in outline)
    faces = [(0, i + 1, (i + 1) % count + 1) for i in range(count)]
    for row in range(3):
        for i in range(count):
            j = (i + 1) % count
            offset = 1 + row * count
            faces.append((offset + i, offset + count + i, offset + count + j, offset + j))
    if side < 0:
        faces = [tuple(reversed(face)) for face in faces]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    group.objects.link(obj)
    finish(obj, name, mat, group)
    smooth = obj.modifiers.new("Contorno pectoral", "SUBSURF")
    smooth.levels = 2
    smooth.render_levels = 2
    return obj


def torus(name, location, major, minor, mat, group, rotation=(0, math.pi / 2, 0)):
    bpy.ops.mesh.primitive_torus_add(major_segments=40, minor_segments=10,
                                    major_radius=major, minor_radius=minor,
                                    location=location, rotation=rotation)
    return finish(bpy.context.object, name, mat, group)


def rig_empty(name, group, parent=None):
    obj = bpy.data.objects.new(name, None)
    group.objects.link(obj)
    obj.parent = parent
    obj.empty_display_size = .08
    return obj


def camera(name, position, target, scale, group):
    data = bpy.data.cameras.new(name)
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    data.type = "ORTHO"
    data.ortho_scale = scale
    return obj


def light(name, position, target, energy, color, size, group):
    data = bpy.data.lights.new(name, "AREA")
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    obj.location = position
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    data.energy = energy
    data.color = color
    data.shape = "DISK"
    data.size = size


def elbow_position(side, shoulder, wrist):
    """Triangula el codo manteniendo la longitud de ambos segmentos."""
    axis = wrist - shoulder
    distance = axis.length
    assert abs(UPPER_LENGTH - FOREARM_LENGTH) < distance < UPPER_LENGTH + FOREARM_LENGTH
    axis.normalize()
    along = (UPPER_LENGTH**2 - FOREARM_LENGTH**2 + distance**2) / (2 * distance)
    pole = Vector((side * .46, .155, .29)) - shoulder
    bend = (pole - axis * pole.dot(axis)).normalized()
    return shoulder + along * axis + math.sqrt(UPPER_LENGTH**2 - along**2) * bend


def pose_depth(frame):
    for (first, start), (last, end) in zip(POSES, POSES[1:]):
        if frame <= last:
            t = (frame - first) / (last - first)
            return start + (end - start) * (t * t * (3 - 2 * t))
    return 0


def configure_video(scene, output):
    scene.render.image_settings.media_type = "VIDEO"
    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "MEDIUM"
    scene.render.ffmpeg.audio_codec = "NONE"
    scene.render.filepath = str(output)


def render_still(scene, path, frame):
    scene.frame_set(frame)
    scene.render.image_settings.media_type = "IMAGE"
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def build_scene(engine):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Power Red Gym · Press banca"
    scene.render.engine = engine
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps = FPS
    scene.frame_end = END_FRAME
    scene.view_settings.view_transform = "AgX"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 8
    if engine == "CYCLES":
        scene.cycles.samples = 12
        scene.cycles.use_denoising = True
    if engine == "BLENDER_EEVEE":
        scene.eevee.taa_render_samples = 16
    scene.world = bpy.data.worlds.new("Magnesio · ambiente")
    scene.world.use_nodes = True
    ambient = scene.world.node_tree.nodes.get("Background")
    ambient.inputs[0].default_value = (.11, .12, .15, 1)
    ambient.inputs[1].default_value = .34

    body = collection("01 · Maniquí editable")
    gym = collection("02 · Banco y barra")
    studio = collection("03 · Estudio y cámaras")
    overlay = collection("04 · Rótulos")
    graphite = material("Maniquí · titanio satinado", (.19, .215, .25), .43, .23)
    features = material("Maniquí · rasgos en sombra", (.065, .077, .097), .55)
    shorts = material("Ropa · licra de grafito", (.023, .029, .041), .70)
    textile_trim = material("Ropa · hilo y ribetes", (.13, .15, .185), .77)
    shoe_fabric = material("Calzado · malla oscura", (.046, .057, .077), .67)
    sole_trim = material("Calzado · entresuela", (.27, .29, .32), .56)
    red = material("Pectoral mayor · rojo", (.45, .006, .016), .37, .13, .045)
    rubber = material("Goma", (.035, .038, .047), .63)
    frame_mat = material("Acero pintado", (.077, .091, .105), .36, .60)
    steel = material("Acero pulido", (.54, .58, .63), .27, .73)
    dark_floor = material("Piso · carbón", (.007, .008, .012), .92)
    line_mat = material("Juntas del piso", (.019, .022, .030), .90)

    pad = box("Banco plano · tapizado", (0, .205, BENCH_TOP - .052),
              (.355, 1.48, .104), rubber, gym, .025)
    box("Banco · costura roja", (0, .205, .409), (.350, 1.466, .018), red, gym, .007)
    box("Banco · viga inferior", (0, .205, .33), (.10, 1.23, .09), frame_mat, gym)
    for y in (-.39, .77):
        box("Banco · poste", (0, y, .19), (.10, .09, .34), frame_mat, gym)
        box("Banco · base", (0, y, .027), (.53, .10, .054), frame_mat, gym)
        for side in (-1, 1):
            box("Banco · goma", (side * .242, y, .025), (.066, .110, .050), rubber, gym)

    bar = rig_empty("CTRL · Barra / manos", gym)
    shaft = cylinder("Barra olímpica · eje", (0, 0, 0), BAR_RADIUS, 1.9, steel, gym)
    shaft.parent = bar
    for side in (-1, 1):
        end = cylinder("Manguito", (side * .794, 0, 0), .027, .31, steel, gym)
        end.parent = bar
        plate = cylinder("Disco · cuerpo", (side * .740, 0, 0), .143, .054, frame_mat, gym)
        plate.parent = bar
        rim = torus("Disco · aro rojo", (side * .769, 0, 0), .128, .004, red, gym)
        rim.parent = bar
        hub = cylinder("Disco · buje", (side * .776, 0, 0), .039, .011, steel, gym)
        hub.parent = bar

    chest = loft("Torso · espalda apoyada", [
        (-.345, .586, .107, .077), (-.265, .597, .175, .104),
        (-.186, .602, .172, .108), (-.125, .609, .165, .112),
        (-.058, .614, .157, .113), (.013, .620, .163, .117),
        (.082, .632, .184, .132), (.142, .641, .207, .143),
        (.220, .646, .217, .151), (.275, .646, .219, .151),
        (.326, .640, .221, .145), (.372, .632, .225, .137),
        (.418, .622, .222, .124), (.458, .610, .198, .113),
        (.515, .579, .084, .070),
    ], graphite, body, along_y=True, sculpt=torso_relief, sides=48)
    pelvis = ball("Short · pelvis apoyada", (0, -.251, .615), (.175, .144, .115), shorts, body)
    loft("Short · cinturilla", [
        (-.219, .611, .171, .116), (-.209, .611, .180, .118),
        (-.185, .610, .179, .122), (-.166, .610, .171, .118),
        (-.162, .610, .165, .111),
    ], shorts, body, along_y=True)
    tube("Cinturilla · pespunte", [
        (.169 * math.cos(math.pi * i / 32), -.181, .610 + .121 * math.sin(math.pi * i / 32))
        for i in range(33)
    ], .0017, textile_trim, body)
    neck = loft("Cuello · trapecio y mandíbula", [
        (.433, .601, .112, .084), (.473, .602, .082, .075),
        (.514, .600, .060, .065), (.552, .596, .061, .061),
        (.583, .595, .063, .058), (.623, .594, .051, .049),
    ], graphite, body, along_y=True)
    head = head_mesh(graphite, features, body)

    pectorals, shoes, arms = [], [], []
    for side, label in ((-1, "L"), (1, "R")):
        pec = pectoral_patch(f"Pectoral mayor {label}", side, chest, red, body)
        pectorals.append(pec)
        shoulder = Vector((side * .226, SHOULDER_Y, SHOULDER_Z))
        deltoid = ball(f"Deltoide {label}", (side * .210, .413, .638),
                       (.079, .073, .080), graphite, body)
        deltoid.rotation_euler.z = side * -.20

        hip = (side * .108, -.258, .616)
        knee = (side * .270, -.687, .471)
        ankle = (side * .283, -.640, .092)
        limb(f"Muslo · cuádriceps {label}", hip, knee, [
            (-.040, .001, .063, .064), (.03, .006, .090, .089),
            (.19, .007, .092, .095), (.38, .011, .089, .089),
            (.56, .012, .078, .077), (.72, .009, .069, .066),
            (.86, .006, .055, .051), (.99, .004, .052, .048),
            (1.085, .002, .040, .035),
        ], graphite, body)
        limb(f"Short · pernera {label}", hip, knee, [
            (-.062, .001, .056, .056), (.015, .006, .092, .091),
            (.135, .007, .098, .100), (.28, .010, .098, .101),
            (.425, .011, .092, .093), (.510, .012, .086, .086),
            (.539, .012, .084, .083), (.559, .012, .082, .081),
        ], shorts, body)
        limb(f"Short · costura de bajo {label}", hip, knee, [
            (.529, .012, .083, .082), (.536, .012, .086, .086),
            (.543, .012, .085, .085), (.550, .012, .081, .081),
        ], textile_trim, body)
        knee_cap = ball(f"Rodilla {label}", (knee[0], knee[1] - .024, knee[2] + .006),
                        (.047, .044, .052), graphite, body)
        knee_cap.rotation_euler.z = side * .13
        limb(f"Pierna · gemelos y tendón {label}", knee, ankle, [
            (-.085, .000, .036, .034), (-.018, .002, .044, .046),
            (.12, .006, .049, .053), (.28, .013, .060, .060),
            (.44, .019, .059, .057), (.64, .014, .047, .043),
            (.82, .006, .032, .030), (.99, .002, .033, .029),
            (1.05, .000, .027, .023),
        ], graphite, body)
        shoe = trainer(side, label, shoe_fabric, sole_trim, rubber, body)
        shoes.append(shoe)
        rig = arm_mesh(label, shoulder, graphite, body)
        hand = closed_grip(side, label, bar, graphite, body)
        arms.append((side, shoulder, rig, hand))

    box("Piso", (0, 0, -.041), (200, 200, .082), dark_floor, studio, 0)
    for i in range(-5, 6):
        box("Piso · junta X", (i * .46, 0, .001), (.003, 12, .002), line_mat, studio, 0)
        box("Piso · junta Y", (0, i * .46, .001), (12, .003, .002), line_mat, studio, 0)
    main = camera("Vertical · tres cuartos", (3.65, -2.80, 2.55), (0, .025, .740), 3.36, studio)
    side_cam = camera("Control · perfil", (3.65, -.40, 1.22), (0, .015, .69), 3.40, studio)
    scene.camera = main
    light("Principal · suave", (1.0, -.9, 3.0), (0, 0, .55), 430, (.88, .92, 1), 3.0, studio)
    light("Relleno · neutro", (-1.7, -1.0, 1.6), (0, .10, .55), 160, (.8, .89, 1), 2.6, studio)
    light("Contra · rojo", (-1.0, 1.6, 2.2), (0, .14, .62), 140, (1, .036, .052), 2.0, studio)
    light("Rim · plata", (1.1, 1.4, 2.1), (0, .34, .64), 115, (1, .94, .91), 1.7, studio)

    create_overlays(main, overlay)
    for frame in range(1, scene.frame_end + 1):
        depth = pose_depth(frame)
        bar.location = BAR_TOP.lerp(BAR_LOW, depth)
        bar.keyframe_insert(data_path="location", frame=frame, group="Trayectoria")
        for side, shoulder, rig, _ in arms:
            wrist = bar.location + Vector((side * GRIP_X, 0, -WRIST_DROP))
            elbow = elbow_position(side, shoulder, wrist)
            key_arm(rig, shoulder, elbow, wrist, frame)

    for frame, name in ((1, "INICIO"), (41, "BAJADA"), (112, "PARTE BAJA"),
                        (127, "SUBIDA"), (193, "REGRESO")):
        scene.timeline_markers.new(name, frame=frame)
    for number, start in enumerate(NORMAL_STARTS, 1):
        scene.timeline_markers.new(f"RITMO NORMAL · REPETICIÓN {number}", frame=start + 1)
    audit(scene, pad, pelvis, head, neck, chest, pectorals, shoes, bar, arms)
    scene.frame_set(1)
    bpy.context.preferences.filepaths.save_version = 0
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                area.spaces.active.region_3d.view_perspective = "CAMERA"
    return scene, main, side_cam, overlay


def create_overlays(cam, group):
    ivory = material("Rótulo · blanco", (.78, .81, .86), emission=1.8)
    dim = material("Rótulo · gris", (.24, .27, .33), emission=1.65)
    accent = material("Rótulo · rojo", (.85, .013, .028), emission=1.7)
    rule = material("Rótulo · línea", (.115, .13, .17), emission=1.1)
    card = material("Rótulo · fondo", (.008, .010, .015), emission=1.0)

    def label(name, value, x, y, size, mat, spacing=1.0, shear=0):
        curve = bpy.data.curves.new(name, "FONT")
        curve.body, curve.size, curve.space_character = value, size, spacing
        curve.shear = shear
        obj = bpy.data.objects.new(name, curve)
        group.objects.link(obj)
        obj.data.materials.append(mat)
        obj.parent = cam
        obj.location = (x, y, -.88)
        return obj

    def rectangle(name, x, y, width, height, mat, z=-.90):
        obj = box(name, (x, y, z), (width, height, .001), mat, group, 0)
        obj.parent = cam
        return obj

    rectangle("Acento", -.714, 1.291, .080, .010, accent)
    label("Marca", "POWER RED GYM", -.646, 1.270, .065, accent, 1.18)
    label("Título", "PRESS BANCA", -.758, 1.035, .208, ivory, .94, .16)
    label("Variante", "Banco plano con barra", -.750, .907, .077, dim)
    rectangle("Línea de cabecera", 0, .828, 1.50, .004, rule)
    rectangle("Tarjeta de instrucción", 0, -1.095, 1.50, .399, card)
    rectangle("Acento de instrucción", -.748, -1.095, .012, .399, accent, -.895)
    label("Zona", "PECTORAL MAYOR", -.704, -.982, .052, accent, 1.13)

    phases = (
        (1, 40, "POSICIÓN INICIAL", "Mantén los pies firmes."),
        (41, 126, "DESCENSO CONTROLADO", "Acerca la barra al pecho."),
        (127, 192, "EMPUJE", "Sube hacia los hombros."),
        (193, GUIDED_END, "POSICIÓN FINAL", "Estabiliza la barra."),
    )
    phases += tuple(
        (start + 1, start + NORMAL_PERIOD if number < NORMAL_REPS else END_FRAME,
         "RITMO NORMAL", f"Repetición {number} de {NORMAL_REPS}")
        for number, start in enumerate(NORMAL_STARTS, 1)
    )
    for first, last, title, cue in phases:
        title_obj = label(title, title, -.704, -1.097, .080, ivory)
        cue_obj = label(cue, cue, -.704, -1.222, .063, dim)
        for obj in (title_obj, cue_obj):
            for frame, hidden in ((1, first != 1), (max(1, first - 1), first != 1),
                                  (first, False), (last, False), (last + 1, True)):
                obj.hide_render = hidden
                obj.keyframe_insert(data_path="hide_render", frame=frame)
    for obj in group.objects:
        obj.location.x *= cam.data.ortho_scale / 3.02
        obj.location.y *= cam.data.ortho_scale / 3.02
        obj.scale *= cam.data.ortho_scale / 3.02


def audit(scene, pad, pelvis, head, neck, chest, pectorals, shoes, bar, arms):
    """Comprueba los apoyos, las repeticiones y la geometría evaluada."""
    scene.frame_set(1)
    depsgraph = bpy.context.evaluated_depsgraph_get()

    def lowest_z(obj):
        evaluated = obj.evaluated_get(depsgraph)
        return min((evaluated.matrix_world @ v.co).z for v in evaluated.data.vertices)

    assert abs(pad.location.z + pad.dimensions.z / 2 - BENCH_TOP) < .0001
    for support, base in ((pelvis, BENCH_TOP), (head, BENCH_TOP),
                          *((shoe, 0) for shoe in shoes)):
        assert abs(lowest_z(support) - base) < .002, support.name
    assert abs(lowest_z(chest) - BENCH_TOP) < .004, chest.name

    # Las mallas estáticas permiten medir el recorrido de la cara inferior de la barra.
    surfaces = (chest, neck, head, *pectorals)
    probes = [(obj.evaluated_get(depsgraph), obj.matrix_world.inverted(), obj.matrix_world.copy())
              for obj in surfaces]
    tightest = 1.0
    grip_error = 0.0
    depth_at_frame = []
    for frame in range(1, scene.frame_end + 1):
        scene.frame_set(frame)
        depth_at_frame.append(bar.location.z)
        for side, _, rig, hand in arms:
            grip = hand.matrix_world.translation
            expected = bar.location + Vector((side * GRIP_X, 0, 0))
            wrist = rig.matrix_world @ rig.pose.bones["Antebrazo"].tail
            grip_error = max(grip_error, (grip - expected).length,
                             (wrist - grip + Vector((0, 0, WRIST_DROP))).length)
        for evaluated, inverse, matrix in probes:
            direction = inverse.to_3x3() @ Vector((0, 0, -1))
            for i in range(-26, 27):
                start = inverse @ Vector((i * .01, bar.location.y, 2))
                hit, location, _, _ = evaluated.ray_cast(start, direction)
                if hit:
                    gap = bar.location.z - BAR_RADIUS - (matrix @ location).z
                    tightest = min(tightest, gap)
    assert grip_error < .0001, grip_error
    assert -.001 <= tightest < .015, tightest
    for start in NORMAL_STARTS:
        (bottom, _), (_, _), (top, _), (_, _) = repetition_poses(start)
        assert abs(depth_at_frame[start - 1] - BAR_TOP.z) < .0001
        assert abs(depth_at_frame[bottom - 1] - BAR_LOW.z) < .0001
        assert abs(depth_at_frame[top - 1] - BAR_TOP.z) < .0001
    print(f"QA: {scene.frame_end} fotogramas y {NORMAL_REPS} repeticiones a ritmo normal; "
          f"holgura mínima barra/torso {tightest * 1000:.2f} mm; "
          f"error máximo de muñeca/agarre {grip_error * 1000:.4f} mm", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("preview", "save", "stills"))
    parser.add_argument("--engine", default="BLENDER_EEVEE")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    PUBLIC.mkdir(parents=True, exist_ok=True)
    evidence = PILOT / "capturas"
    evidence.mkdir(exist_ok=True)

    if args.action == "stills":
        bpy.ops.wm.open_mainfile(filepath=str(SCENE_FILE))
        scene = bpy.context.scene
        render_still(scene, PUBLIC / "press-banca-portada.jpg", 20)
        render_still(scene, evidence / "inicio.jpg", 20)
        render_still(scene, evidence / "parte-baja.jpg", 115)
        render_still(scene, evidence / "regreso.jpg", 202)
        for number, start in enumerate(NORMAL_STARTS, 1):
            render_still(scene, evidence / f"ritmo-normal-{number}.jpg", start + NORMAL_DOWN)
        return

    scene, _, side_cam, overlay = build_scene(args.engine)
    if args.action == "preview":
        draft = Path(gettempdir()) / "powerred-blender-preview"
        draft.mkdir(exist_ok=True)
        scene.render.resolution_percentage = 60
        render_still(scene, draft / "inicio.jpg", 20)
        render_still(scene, draft / "parte-baja.jpg", 115)
        scene.camera = side_cam
        overlay.hide_render = True
        render_still(scene, draft / "perfil.jpg", 115)
    else:
        configure_video(scene, "//../../public/videos/press-banca-")
        bpy.ops.wm.save_as_mainfile(filepath=str(SCENE_FILE), compress=True)


if __name__ == "__main__":
    main()
