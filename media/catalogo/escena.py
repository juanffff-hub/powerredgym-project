"""Genera escenas editables, portadas y MP4 de las demostraciones del catálogo."""

import argparse
import math
from pathlib import Path
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

CATALOG = Path(__file__).resolve().parent
PUBLIC = CATALOG.parents[1] / "public" / "videos"
sys.path.insert(0, str(CATALOG.parent / "press-banca"))
sys.path.insert(0, str(CATALOG))
import crear_escena as pilot
from movimientos import (CLIPS, SIDES, THIGH, SHIN, easing, ramp, rotate,
                         torso_matrix)


V = Vector
FPS = 24
GUIDED = 240
WIDTH, HEIGHT = 540, 960
IDENTITY = Quaternion((1, 0, 0, 0))


def animated(obj, frame, rotation=True, stretch=False):
    obj.keyframe_insert(data_path="location", frame=frame)
    if rotation:
        obj.keyframe_insert(data_path="rotation_quaternion", frame=frame)
    if stretch:
        obj.keyframe_insert(data_path="scale", frame=frame)


def orient(obj, location, rotation):
    obj.location = location
    obj.rotation_mode = "QUATERNION"
    rotation.make_compatible(obj.rotation_quaternion)
    obj.rotation_quaternion = rotation


def cycle_amount(frame, times):
    out, pause, back, _ = times
    return ramp(frame, 0, out) * (1 - ramp(frame, out + pause, out + pause + back))


def timing(clip):
    times = clip.timing
    period = sum(times)
    return GUIDED + (6 * FPS if clip.mode == "hold" else 2 * period + FPS // 2)


def sample(clip, frame):
    if clip.mode == "hold":
        return clip.pose((frame - 1) / (3.2 * FPS), 0)
    if frame <= GUIDED:
        amount = (ramp(frame, 35, 204) if clip.mode == "walk" else
                  ramp(frame, 43, 116) * (1 - ramp(frame, 132, 205)))
        return clip.pose(amount, 0)
    elapsed = frame - GUIDED - 1
    period = sum(clip.timing)
    rep = min(1, elapsed // period)
    local = min(period - 1, elapsed - rep * period)
    if clip.mode == "walk":
        return clip.pose(local / (period - 1), rep + 1)
    return clip.pose(cycle_amount(local, clip.timing), rep + 1)


def torso_geometry(slug, group, skin, dark, red, fabric, dress_trim):
    root = pilot.rig_empty("CTRL · Cadera / torso", group)
    prior = set(group.objects)
    chest = pilot.loft("Torso esculpido", [
        (-.345, .586, .107, .077), (-.265, .597, .175, .104),
        (-.186, .602, .172, .108), (-.125, .609, .165, .112),
        (-.058, .614, .157, .113), (.013, .620, .163, .117),
        (.082, .632, .184, .132), (.142, .641, .207, .143),
        (.220, .646, .217, .151), (.275, .646, .219, .151),
        (.326, .640, .221, .145), (.372, .632, .225, .137),
        (.418, .622, .222, .124), (.458, .610, .198, .113),
        (.515, .579, .084, .070),
    ], skin, group, along_y=True, sculpt=pilot.torso_relief, sides=40)
    pilot.ball("Cadera y short", (0, -.251, .615), (.175, .143, .114), fabric, group)
    pilot.loft("Cuello y trapecio", [
        (.429, .604, .115, .084), (.482, .601, .077, .074),
        (.532, .596, .063, .065), (.580, .595, .062, .057),
        (.625, .594, .049, .048),
    ], skin, group, along_y=True)
    pilot.head_mesh(skin, dark, group)
    for side in SIDES:
        shoulder_material = red if slug.startswith("elevaciones-") else skin
        pilot.ball("Deltoide", (side * .216, .414, .638), (.083, .080, .083), shoulder_material, group)
        if slug in ("press-banca", "press-banca-inclinado", "apertura"):
            pilot.pectoral_patch("Pectoral mayor", side, chest, red, group)
    pilot.tube("Costura de cintura", [
        (.171 * math.cos(math.pi * i / 24), -.188, .612 + .116 * math.sin(math.pi * i / 24))
        for i in range(25)
    ], .0025, dress_trim, group)
    if slug in ("elevacion-de-piernas", "plancha", "jalon-al-pecho", "remo-maquina", "peso-muerto"):
        chest.data.materials.append(red)
        for face in chest.data.polygons:
            center = face.center
            if slug in ("elevacion-de-piernas", "plancha"):
                selected = -.15 < center.y < .125 and abs(center.x) < .106 and center.z > .688
            else:
                selected = (.015 < center.y < .37 and .044 < abs(center.x) < .185
                            and center.z < .567)
            if selected:
                face.material_index = 1
    for obj in set(group.objects) - prior:
        if obj.parent is None:
            obj.parent = root
    return root


def leg_geometry(label, group, skin, fabric, seam, red, highlight):
    data = bpy.data.armatures.new(f"Esqueleto pierna {label}")
    rig = bpy.data.objects.new(f"CTRL · Pierna {label}", data)
    group.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    upper = data.edit_bones.new("Muslo")
    upper.head, upper.tail = (0, 0, 0), (0, THIGH, 0)
    lower = data.edit_bones.new("Tibia")
    lower.head, lower.tail = upper.tail, (0, THIGH + SHIN, 0)
    lower.parent = upper
    lower.use_connect = True
    bpy.ops.object.mode_set(mode="OBJECT")
    rig.select_set(False)
    rig.show_in_front = True
    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
    mesh = pilot.loft(f"Pierna continua {label}", [
        (-.087, 0, .054, .061), (-.025, .004, .081, .088),
        (.066, .008, .097, .098), (.14, .011, .091, .094),
        (.216, .012, .085, .086), (.239, .011, .082, .082),
        (.248, .011, .080, .080), (.26, .010, .075, .076),
        (.341, .010, .063, .060), (.402, .007, .051, .053),
        (.442, .003, .048, .053), (.464, .004, .048, .05),
        (.492, .002, .044, .045), (.550, .014, .055, .055),
        (.627, .018, .058, .056), (.701, .012, .047, .046),
        (.780, .007, .034, .034), (.849, .003, .031, .029),
        (.885, .001, .027, .025),
    ], skin, group, along_y=True)
    mesh.parent = rig
    for mat in (fabric, seam, red):
        mesh.data.materials.append(mat)
    for face in mesh.data.polygons:
        x, y, z = face.center
        if highlight and ((highlight in ("quad", "both") and .065 < y < .393 and z > .057)
                          or (highlight in ("glute", "both") and -.06 < y < .115 and z < -.052)):
            face.material_index = 3
        elif .235 < y < .245:
            face.material_index = 2
        elif y <= .245:
            face.material_index = 1
    thigh = mesh.vertex_groups.new(name="Muslo")
    shin = mesh.vertex_groups.new(name="Tibia")
    for vertex in mesh.data.vertices:
        weight = easing((vertex.co.y - THIGH + .044) / .088)
        thigh.add([vertex.index], 1 - weight, "REPLACE")
        shin.add([vertex.index], weight, "REPLACE")
    modifier = mesh.modifiers.new("Flexión de la rodilla", "ARMATURE")
    modifier.object = rig
    modifier.use_deform_preserve_volume = True
    mesh.modifiers.move(len(mesh.modifiers) - 1, 0)
    return rig


def pose_leg(rig, hip, knee, ankle, frame):
    rig.location = hip
    rig.keyframe_insert(data_path="location", frame=frame)
    # La Z local de la malla apunta hacia la cara anterior de la pierna.
    upper_axis = (knee - hip).to_track_quat("Y", "X")
    lower_axis = upper_axis.inverted() @ (ankle - knee).to_track_quat("Y", "X")
    for name, rotation in (("Muslo", upper_axis), ("Tibia", lower_axis)):
        bone = rig.pose.bones[name]
        rotation.make_compatible(bone.rotation_quaternion)
        bone.rotation_quaternion = rotation
        bone.keyframe_insert(data_path="rotation_quaternion", frame=frame, group=name)


def beam(name, group, mat, radius, a, b, box_width=None):
    if box_width:
        obj = pilot.box(name, (0, 0, 0), (box_width, box_width, 1), mat, group, .013)
    else:
        obj = pilot.cylinder(name, (0, 0, 0), radius, 1, mat, group, "Z")
    update_beam(obj, V(a), V(b))
    return obj


def update_beam(obj, a, b, frame=None):
    direction = b - a
    orient(obj, (a + b) / 2, direction.to_track_quat("Z", "Y"))
    obj.scale.z = direction.length
    if frame:
        animated(obj, frame, stretch=True)


def barbell(name, group, steel, iron, red, length=1.76, disk=.152):
    root = pilot.rig_empty(name, group)
    pilot.cylinder("Eje de acero", (0, 0, 0), .014, length, steel, group).parent = root
    for side in SIDES:
        x = side * (length / 2 - .157)
        pilot.cylinder("Disco olímpico", (x, 0, 0), disk, .062, iron, group).parent = root
        pilot.torus("Aro de disco", (x + side * .032, 0, 0), disk - .012, .004, red, group).parent = root
        pilot.cylinder("Manguito", (x + side * .075, 0, 0), .025, .145, steel, group).parent = root
    return root


def dumbbell(group, steel, iron, red, size=.069):
    root = pilot.rig_empty("Mancuerna", group)
    pilot.cylinder("Mango", (0, 0, 0), .013, .228, steel, group).parent = root
    for side in SIDES:
        head = pilot.box("Cabeza de mancuerna", (side * .093, 0, 0),
                         (.062, size * 2, size * 2), iron, group, .022)
        head.rotation_euler.x = math.radians(45)
        head.parent = root
        pilot.cylinder("Tapón rojo", (side * .125, 0, 0), .021, .004, red, group).parent = root
    return root


class Equipment:
    def __init__(self, slug, group, mats):
        self.slug, self.group = slug, group
        self.iron, self.steel, self.pad, self.red = mats
        self.bar = self.pulley = self.cable = self.roller = self.plate = None
        self.handles, self.levers, self.weights = [], [], []
        self.stacks, self.fly_cables = [], []
        self.framing = []
        self.create()

    def box(self, name, xyz, dims, mat=None, bevel=.014):
        return pilot.box(name, xyz, dims, mat or self.iron, self.group, bevel)

    def cushion(self, name, center, width, length, pitch=0):
        pad = self.box(name, center, (width, length, .105), self.pad, .024)
        pad.rotation_euler.x = math.radians(pitch)
        band = self.box("Ribete rojo del tapizado", (0, 0, -.052),
                        (width - .007, length - .013, .015), self.red, .006)
        band.parent = pad
        return pad

    def rail(self, name, a, b, width=.055, mat=None):
        return beam(name, self.group, mat or self.iron, .02, a, b, box_width=width)

    def seat(self, y, z, width=.395, length=.55):
        self.cushion("Asiento", (0, y, z), width, length)
        self.rail("Pata del asiento", (0, y, .045), (0, y, z), .091)
        self.box("Base del asiento", (0, y, .038), (.55, .15, .076))

    def back(self, pose, length, width=.365):
        transform = torso_matrix(pose.hips, pose.tilt)
        middle = transform @ V((0, .118, .437))
        self.cushion("Respaldo tapizado", middle, width, length, pose.tilt + 90)
        self.rail("Soporte del respaldo", (0, middle.y, .07), middle, .060)

    def tower(self, x, y, height=1.83):
        for dx in (-.128, .128):
            self.rail("Guía de la torre", (x + dx, y, .038), (x + dx, y, height), .056)
            self.rail("Filete rojo de la torre", (x + dx, y - .031, .23),
                      (x + dx, y - .031, height - .07), .013, self.red)
        self.box("Pie de la torre", (x, y, .035), (.38, .37, .07))
        self.box("Cabezal rojo", (x, y, height), (.33, .20, .10), self.red)
        for i in range(7):
            self.box("Placa fija", (x, y, .134 + i * .035), (.233, .114, .029), self.pad, .008)
        return self.box("Placas móviles", (x, y, .401), (.233, .114, .073), self.iron, .009)

    def cables(self, y, height, row=False):
        self.pulley = V((0, y, height))
        self.cable = beam("Cable bajo tensión", self.group, self.steel, .0045,
                          self.pulley, self.pulley + V((0, .12, -.20)))
        pilot.cylinder("Polea", self.pulley, .059, .064, self.iron, self.group)
        if row:
            self.box("Pedal de apoyo", (0, -.679, .138), (.56, .21, .064), self.pad).rotation_euler.x = -.31

    def cable_fly_station(self, grips):
        width, depth, height = .97, .355, 2.09
        self.rail("Travesaño superior", (-width, depth, height), (width, depth, height), .068)
        for side, grip in zip(SIDES, grips):
            x = side * width
            stack = self.tower(x, depth, height)
            stack_home = stack.location.copy()
            outlet = V((x, depth - .142, 1.396))
            self.rail("Riel de ajuste", (x, depth - .084, .13), (x, depth - .084, height - .11), .047, self.steel)
            self.box("Carro rojo de polea", (x, depth - .108, outlet.z), (.124, .105, .136), self.red)
            pilot.cylinder("Rueda de salida", outlet, .038, .058, self.pad, self.group)
            self.rail("Estabilizador de la base", (x, depth + .22, .036), (x, depth - .36, .036), .068)

            handle = pilot.rig_empty("CTRL · Estribo", self.group)
            pilot.cylinder("Empuñadura vertical", (0, 0, 0), .015, .121,
                           self.pad, self.group, "Z").parent = handle
            swivel = V((.100, 0, 0))
            for sign in SIDES:
                end = V((0, 0, sign * .069))
                link = beam("Marco del estribo", self.group, self.steel, .007, end, swivel)
                link.parent = handle
            pilot.ball("Unión giratoria", swivel, (.016, .013, .013), self.steel, self.group).parent = handle
            cable = beam("Cable bajo tensión", self.group, self.steel, .006, outlet, grip)
            self.fly_cables.append((outlet, cable, handle, swivel, stack, stack_home, (outlet - grip).length))
            self.framing.append(outlet)

    def create(self):
        slug = self.slug
        pose = CLIPS[slug].pose(0, 0)
        if slug in ("press-banca", "press-banca-inclinado", "sentadilla-libre", "peso-muerto", "jalon-al-pecho"):
            disk = .201 if slug == "peso-muerto" else .139
            self.bar = barbell("CTRL · Barra", self.group, self.steel, self.iron, self.red, disk=disk)
        if slug == "press-banca":
            self.cushion("Banco plano", (0, .126, .467), .339, 1.33)
            self.rail("Viga inferior", (0, -.440, .34), (0, .68, .34), .080)
            for y in (-.384, .621):
                self.rail("Poste del banco", (0, y, .040), (0, y, .462), .080)
                self.box("Apoyo del banco", (0, y, .031), (.48, .112, .062))
        if slug == "press-banca-inclinado":
            self.seat(-.347, .446, length=.43)
            self.back(pose, .83)
        if slug == "prensa-pierna":
            self.seat(.173, .332, length=.43)
            self.back(pose, .81, .433)
            for side in SIDES:
                self.rail("Riel inclinado de 45°", (side * .342, -.005, .40), (side * .342, -.956, 1.351),
                          .068, self.steel)
                self.rail("Pilar del trineo", (side * .342, -.873, .050), (side * .342, -.877, 1.277), .077)
                self.rail("Base lateral", (side * .342, .330, .047), (side * .342, -1.04, .047), .085)
                self.rail("Filete rojo de la base", (side * .382, .29, .067),
                          (side * .382, -1.00, .067), .014, self.red)
            self.plate = self.box("Plataforma móvil", (0, 0, 0), (.631, .386, .064), self.iron, .020)
            for offset in (-.106, -.053, 0, .053, .106):
                self.box("Ranura antideslizante", (0, offset, .033), (.588, .010, .007), self.steel).parent = self.plate
            for side in SIDES:
                pilot.cylinder("Carga del trineo", (side * .331, 0, -.105), .15, .080,
                               self.pad, self.group).parent = self.plate
                pilot.torus("Aro rojo del trineo", (side * .373, 0, -.105), .126,
                            .006, self.red, self.group).parent = self.plate
            self.framing.append(V((0, -.83, 1.24)))
            self.framing.extend(V((side * .34, -1.02, z)) for side in SIDES for z in (.045, 1.31))
        if slug == "extensiones-de-piernas":
            self.seat(-.203, .495, length=.50)
            self.back(pose, .60)
            stack = self.tower(-.544, .11, 1.35)
            self.stacks.append((stack, stack.location.copy()))
            self.roller = pilot.cylinder("Rodillo tibial", (0, 0, 0), .058, .48, self.pad, self.group)
            pivot = (-.252, -.432, .666)
            pilot.cylinder("Pivote a la altura de la rodilla", pivot, .062, .076, self.red, self.group)
            self.levers.append(self.rail("Brazo rojo del rodillo", pivot, (pivot[0], -.58, .29), .034, self.red))
        if slug == "copa-triceps":
            self.seat(.048, .475, length=.45)
            self.weights.append(dumbbell(self.group, self.steel, self.iron, self.red, .078))
        if slug in ("elevaciones-laterales", "elevaciones-frontales", "desplazamiento-mancuernas"):
            self.weights = [dumbbell(self.group, self.steel, self.iron, self.red, .055) for _ in SIDES]
        if slug == "apertura":
            self.cable_fly_station(pose.grips)
        if slug in ("jalon-al-pecho", "remo-maquina"):
            stack = self.tower(-.04, -.950, 1.93)
            self.stacks.append((stack, stack.location.copy()))
            self.rail("Travesaño superior rojo", (0, -.950, 1.94), (0, -.015, 1.94), .078, self.red)
            if slug == "jalon-al-pecho":
                self.seat(.065, .471, length=.47)
                self.cables(-.014, 1.91)
                pilot.cylinder("Apoyo sobre los muslos", (0, -.221, .698), .063, .470,
                               self.pad, self.group)
                self.rail("Montante del rodillo", (.272, -.220, .07), (.272, -.220, .698), .044)
                self.framing.append(V((0, -.014, 1.97)))
            else:
                self.seat(.140, .311, length=.43)
                self.cables(-.765, .557, row=True)
                self.handles = [pilot.cylinder("Agarre neutro", (0, 0, 0), .022, .126, self.pad, self.group, "Z")
                                for _ in SIDES]
                self.levers = [self.rail("Conector del agarre", (.12, -.2, .56), (0, -.3, .56), .029)
                               for _ in SIDES]
        if slug in ("elevacion-de-piernas", "plancha"):
            self.box("Colchoneta", (0, 0, .017), (.75, 2.14, .034), self.pad, .015)

    def update(self, pose, frame, movement):
        grips = pose.grips
        median = (grips[0] + grips[1]) / 2
        if self.bar:
            orient(self.bar, median, IDENTITY.copy())
            animated(self.bar, frame, rotation=False)
        if len(self.weights) == 2:
            for weight, grip in zip(self.weights, grips):
                rotation = Quaternion((0, 0, 1), math.pi / 2) if self.slug == "elevaciones-laterales" or self.slug.startswith("desplazamiento") else IDENTITY.copy()
                orient(weight, grip, rotation)
                animated(weight, frame)
        if self.slug == "copa-triceps":
            elbow_mid = (pose.elbows[0] + pose.elbows[1]) / 2
            axis = (median - elbow_mid).normalized()
            orient(self.weights[0], median - axis * .086, axis.to_track_quat("X", "Y"))
            animated(self.weights[0], frame)
        if self.plate:
            pitch = rotate(-135)
            sole = (pose.ankles[0] + pose.ankles[1]) / 2 + pitch @ V((0, -.050, -.123))
            orient(self.plate, sole, pitch.to_quaternion())
            animated(self.plate, frame)
        if self.roller:
            _, knee, ankle = tuple(pose.legs())[1]
            shin = (ankle - knee).normalized()
            front = V((0, shin.z, -shin.y)).normalized()
            center = knee.lerp(ankle, .82) + front * .094
            self.roller.location = (0, center.y, center.z)
            animated(self.roller, frame, rotation=False)
            update_beam(self.levers[0], V((-.252, -.432, .666)), V((-.245, center.y, center.z)), frame)
        for fly, grip in zip(self.fly_cables, grips):
            outlet, cable, handle, swivel, stack, home, rest = fly
            pull = outlet - grip
            rotation = Quaternion((0, 0, 1), math.atan2(pull.y, pull.x))
            orient(handle, grip, rotation)
            animated(handle, frame)
            update_beam(cable, outlet, grip + rotation @ swivel, frame)
            stack.location = home + V((0, 0, (pull.length - rest) / 2))
            animated(stack, frame, rotation=False)
        if self.slug == "remo-maquina":
            median.y -= .116
            for handle, lever, grip in zip(self.handles, self.levers, grips):
                handle.location = grip
                animated(handle, frame, rotation=False)
                update_beam(lever, grip, median, frame)
        if self.cable:
            update_beam(self.cable, self.pulley, median, frame)
        for stack, home in self.stacks:
            stack.location = home + V((0, 0, .143 * movement))
            animated(stack, frame, rotation=False)


def card_labels(scene, clip, cam, group, accent):
    white = pilot.material("Rótulo blanco", (.78, .81, .86), emission=1.8)
    grey = pilot.material("Rótulo secundario", (.27, .30, .35), emission=1.65)
    dark = pilot.material("Fondo de rótulo", (.008, .010, .015), emission=1)
    unit = cam.data.ortho_scale / 3.02

    def label(message, x, y, size, mat, limit=1.46, shear=0):
        curve = bpy.data.curves.new(message, "FONT")
        curve.body, curve.size, curve.shear = message, size * unit, shear
        obj = bpy.data.objects.new(message, curve)
        group.objects.link(obj)
        obj.data.materials.append(mat)
        obj.parent = cam
        obj.location = (x * unit, y * unit, -.88)
        bpy.context.view_layer.update()
        if obj.dimensions.x > limit * unit:
            obj.scale *= limit * unit / obj.dimensions.x
        return obj

    def plate(name, x, y, w, h, mat):
        obj = pilot.box(name, (x * unit, y * unit, -.906), (w * unit, h * unit, .001), mat, group, 0)
        obj.parent = cam

    plate("Acento superior", -.710, 1.291, .087, .010, accent)
    plate("Fondo de cabecera", 0, 1.195, 1.72, .644, dark)
    # El filete debe quedar delante del fondo, sin tapar el modelo.
    group.objects["Acento superior"].location.z = -.90
    label("POWER RED GYM", -.643, 1.271, .066, accent)
    label(clip.title, -.756, 1.040, .190, white, shear=.14)
    label(clip.variant, -.748, .915, .074, grey)
    plate("Fondo de instrucción", 0, -1.083, 1.50, .398, dark)
    plate("Acento de instrucción", -.747, -1.081, .012, .398, accent)
    label(clip.muscle, -.702, -.959, .057, accent)

    phases = [(1, 43, "PREPARACIÓN", clip.cues[0]), (44, 131, "MOVIMIENTO", clip.cues[1]),
              (132, GUIDED, "CONTROL", clip.cues[2])]
    if clip.mode == "hold":
        phases.append((GUIDED + 1, scene.frame_end, "EJECUCIÓN CONTINUA", "Sostén la postura y respira."))
    else:
        switch = GUIDED + sum(clip.timing)
        phases.extend(((GUIDED + 1, switch, "RITMO NORMAL", "Repetición 1 de 2"),
                       (switch + 1, scene.frame_end, "RITMO NORMAL", "Repetición 2 de 2")))
    for start, end, heading, cue in phases:
        scene.timeline_markers.new(heading, frame=start)
        for obj in (label(heading, -.702, -1.090, .085, white),
                    label(cue, -.702, -1.206, .071, grey)):
            for frame, hide in ((1, start != 1), (max(1, start - 1), start != 1),
                                (start, False), (end, False), (end + 1, True)):
                obj.hide_render = hide
                obj.keyframe_insert(data_path="hide_render", frame=frame)


def camera_for(clip, poses, equipment, studio):
    view = V(clip.camera)
    rotation = (-view).to_track_quat("-Z", "Y")
    inverse = rotation.inverted()
    points = []
    for pose in poses[::6]:
        tracking = V((0, pose.hips.y, 0)) if clip.mode == "walk" else V()
        torso = torso_matrix(pose.hips, pose.tilt)
        bounds = [torso @ V((0, .813, .69)), torso @ V((0, .758, .52)), pose.hips,
                  *pose.grips, *pose.ankles]
        bounds += [knee for _, knee, _ in pose.legs()]
        if equipment.bar:
            median = (pose.grips[0] + pose.grips[1]) / 2
            bounds += [median + V((s * .872, 0, dz)) for s in SIDES for dz in (-.12, .14)]
        points.extend(inverse @ (point - tracking) for point in bounds)
    points.extend(inverse @ point for point in equipment.framing)
    xs, ys, zs = ([p[i] for p in points] for i in range(3))
    target = rotation @ V(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
                          (min(zs) + max(zs)) / 2))
    width = (max(xs) - min(xs) + .245) / (.5625 * .93)
    height = (max(ys) - min(ys) + .290) / .57
    scale = max(2.37, width, height)
    return pilot.camera("Vertical · vista técnica", target + view, target, scale, studio), target + view


def make_scene(slug):
    clip = CLIPS[slug]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Power Red Gym · " + clip.title
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 8
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.fps, scene.frame_end = FPS, timing(clip)
    scene.render.threads_mode, scene.render.threads = "FIXED", 6
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("Ambiente del estudio")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes.get("Background")
    background.inputs[0].default_value = (.11, .12, .15, 1)
    background.inputs[1].default_value = .34

    body = pilot.collection("01 · Maniquí y controles")
    gym = pilot.collection("02 · Equipo")
    studio = pilot.collection("03 · Luces y cámara")
    labels = pilot.collection("04 · Guía")
    skin = pilot.material("Titanio satinado", (.19, .215, .25), .43, .23)
    contrast = pilot.material("Rasgos en sombra", (.065, .077, .097), .55)
    shorts = pilot.material("Short · grafito", (.023, .029, .041), .70)
    thread = pilot.material("Hilo de costura", (.13, .15, .185), .77)
    cloth = pilot.material("Malla del calzado", (.046, .057, .077), .67)
    sole = pilot.material("Entresuela", (.27, .29, .32), .56)
    pad = pilot.material("Tapizado negro", (.017, .019, .024), .64)
    iron = pilot.material("Estructura · pintura negra", (.012, .014, .018), .45, .27)
    steel = pilot.material("Acero cepillado", (.54, .58, .63), .27, .73)
    red = pilot.material("Grupo muscular activo", (.48, .006, .018), .40, .10, .053)
    trim = pilot.material("Equipo · pintura roja", (.36, .005, .014), .37, .22, .036)
    accent = pilot.material("Rojo de interfaz", (.85, .013, .028), emission=1.55)
    floor = pilot.material("Piso de carbón", (.007, .008, .012), .93)
    join = pilot.material("Junta de piso", (.019, .022, .030), .93)

    torso = torso_geometry(slug, body, skin, contrast, red, shorts, thread)
    highlight = {"prensa-pierna": "both", "extensiones-de-piernas": "quad",
                 "sentadilla-libre": "both", "desplazamiento-mancuernas": "both", "peso-muerto": "glute"}.get(slug)
    arms, hands, legs, feet = [], [], [], []
    for side, label in zip(SIDES, ("L", "R")):
        rig = pilot.arm_mesh(label, V(), skin, body)
        if slug == "copa-triceps" or slug.startswith("elevaciones-"):
            mesh = next(obj for obj in rig.children if obj.type == "MESH")
            mesh.data.materials.append(red)
            for face in mesh.data.polygons:
                x, y, z = face.center
                triceps = slug == "copa-triceps" and .052 < y < .238 and z < -.034
                lateral = slug == "elevaciones-laterales" and -.045 < y < .088 and side * x > .036
                front = slug == "elevaciones-frontales" and -.045 < y < .088 and z > .032
                if triceps or lateral or front:
                    face.material_index = 1
        arms.append(rig)
        hand = pilot.rig_empty("CTRL · Mano " + label, body)
        pilot.ball("Palma", (0, 0, -.017), (.034, .021, .032), skin, body).parent = hand
        for i in range(4):
            x = (i - 1.5) * .015
            digit = pilot.tube("Dedo", [(x, .014, -.022), (x, .023, -.002), (x, .012, .014),
                                       (x, -.008, .014), (x, -.016, .004)], .0077, skin,
                               body, (1., .96, .87, .78, .66))
            digit.parent = hand
        pilot.ball("Pulgar opuesto", (side * -.030, -.016, -.006), (.012, .009, .020),
                   skin, body).parent = hand
        hands.append(hand)
        legs.append(leg_geometry(label, body, skin, shorts, thread, red, highlight))
        feet.append(pilot.trainer(side, label, cloth, sole, pad, body).parent)

    equipment = Equipment(slug, gym, (iron, steel, pad, trim))
    pilot.box("Piso", (0, 0, -.041), (100, 100, .082), floor, studio, 0)
    for i in range(-8, 8):
        pilot.box("Junta longitudinal", (i * .46, 0, .001), (.003, 18, .002), join, studio, 0)
        pilot.box("Junta transversal", (0, i * .46, .001), (18, .003, .002), join, studio, 0)
    pilot.light("Principal suave", (1.05, -.93, 3.25), (0, 0, .75), 430, (.88, .92, 1), 3.1, studio)
    pilot.light("Relleno neutro", (-1.8, -1.6, 2.4), (0, 0, .85), 163, (.82, .89, 1), 2.5, studio)
    pilot.light("Luz roja de contorno", (-1.2, 1.75, 2.7), (0, 0, .65), 189, (1, .038, .060), 2.0, studio)
    pilot.light("Rim metálico", (1.6, 1.25, 2.5), (0, 0, .82), 130, (1, .91, .89), 1.9, studio)
    poses = [sample(clip, frame) for frame in range(1, scene.frame_end + 1)]
    cam, camera_origin = camera_for(clip, poses, equipment, studio)
    scene.camera = cam
    card_labels(scene, clip, cam, labels, accent)
    hand_axis = (V((0, 1, 0)) if slug in ("elevaciones-laterales", "desplazamiento-mancuernas") else
                 V((0, 0, 1)) if slug in ("apertura", "remo-maquina") else V((1, 0, 0)))
    for frame, pose in enumerate(poses, 1):
        matrix = torso_matrix(pose.hips, pose.tilt)
        orient(torso, matrix.to_translation(), matrix.to_quaternion())
        torso.scale = matrix.to_scale()
        animated(torso, frame)
        for rig, hand, (shoulder, elbow, wrist, grip) in zip(arms, hands, pose.arms()):
            rig.location = shoulder
            rig.keyframe_insert(data_path="location", frame=frame)
            pilot.key_arm(rig, shoulder, elbow, wrist, frame)
            # La muñeca orienta la palma sobre el eje del agarre.
            direction = (grip - wrist).normalized()
            z = (direction - hand_axis * direction.dot(hand_axis)).normalized()
            y = z.cross(hand_axis).normalized()
            q = Matrix((hand_axis, y, z)).transposed().to_quaternion()
            orient(hand, grip, q)
            animated(hand, frame)
        for side, rig, foot, angle, (hip, knee, ankle) in zip(SIDES, legs, feet, pose.feet, pose.legs()):
            pose_leg(rig, hip, knee, ankle, frame)
            rotation = rotate(angle).to_quaternion() @ Quaternion((0, 0, 1), side * -.08)
            orient(foot, ankle - rotation @ V((0, -.640, .092)), rotation)
            animated(foot, frame)
        movement = (ramp(frame, 43, 116) * (1 - ramp(frame, 132, 205)) if frame <= GUIDED else
                    cycle_amount(min(sum(clip.timing) - 1, (frame - GUIDED - 1) % sum(clip.timing)), clip.timing))
        equipment.update(pose, frame, movement)
        if clip.mode == "walk":
            cam.location = camera_origin + V((0, pose.hips.y, 0))
            animated(cam, frame, rotation=False)

    # Comprueba una selección de fotogramas intermedios, incluidos los extremos de las dos fases.
    for frame in range(1, scene.frame_end + 1, 3):
        scene.frame_set(frame)
        pose = poses[frame - 1]
        for rig, hand, (_, _, wrist, grip) in zip(arms, hands, pose.arms()):
            actual = rig.matrix_world @ rig.pose.bones["Antebrazo"].tail
            assert (actual - wrist).length < .001 and (hand.matrix_world.translation - grip).length < .001
        for rig, (_, _, ankle) in zip(legs, pose.legs()):
            assert (rig.matrix_world @ rig.pose.bones["Tibia"].tail - ankle).length < .001
    scene.frame_set(21)
    print(f"QA {slug}: {scene.frame_end} fotogramas generados, agarres y longitudes verificados", flush=True)
    return scene


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("stills", "render"))
    parser.add_argument("slugs", nargs="*", choices=None)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    slugs = args.slugs or list(CLIPS)
    proof = CATALOG / "capturas"
    proof.mkdir(exist_ok=True)
    scenes = CATALOG / "blender"
    scenes.mkdir(exist_ok=True)
    PUBLIC.mkdir(exist_ok=True)
    for slug in slugs:
        scene = make_scene(slug)
        if args.action == "stills":
            scene.render.resolution_percentage = 62
            pilot.render_still(scene, proof / f"{slug}-inicio.jpg", 21)
            pilot.render_still(scene, proof / f"{slug}-movimiento.jpg", 125)
            continue
        bpy.context.preferences.filepaths.save_version = 0
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    area.spaces.active.region_3d.view_perspective = "CAMERA"
        pilot.configure_video(scene, f"//../../../public/videos/{slug}-")
        bpy.ops.wm.save_as_mainfile(filepath=str(scenes / f"{slug}.blend"), compress=True)
        pilot.render_still(scene, PUBLIC / f"{slug}-portada.jpg", 21)
        proof_frame = 300 if CLIPS[slug].mode == "hold" else GUIDED + CLIPS[slug].timing[0]
        pilot.render_still(scene, proof / f"{slug}-ritmo.jpg", proof_frame)
        pilot.configure_video(scene, PUBLIC / f"{slug}-")
        bpy.ops.render.render(animation=True)
        generated = PUBLIC / f"{slug}-0001-{scene.frame_end:04}.mp4"
        assert generated.stat().st_size > 60_000
        generated.replace(PUBLIC / f"{slug}.mp4")
        print(f"MP4 terminado: {slug}", flush=True)


if __name__ == "__main__":
    main()
