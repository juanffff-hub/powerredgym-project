"""Equipamiento de gimnasio realista: geometría procedural y materiales."""

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

V = Vector


# ---------------------------------------------------------------- materiales

def _mat(name):
    mat = bpy.data.materials.get(name)
    if mat:
        return mat, None
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    return mat, mat.node_tree


def _noise_bump(tree, bsdf, scale, strength, distance=.0004, coord="Object"):
    n = tree.nodes
    c = n.new("ShaderNodeTexCoord")
    tex = n.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    tree.links.new(c.outputs[coord], tex.inputs["Vector"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = distance
    tree.links.new(tex.outputs["Fac"], bump.inputs["Height"])
    tree.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return tex


class Materials:
    def __init__(self):
        self.paint = self.powder("Pintura electrostática negra", (.016, .017, .02), .42)
        self.red = self.powder("Pintura roja Power Red", (.42, .008, .016), .3, coat=.5)
        self.chrome = self.metal("Cromo", (.86, .86, .88), .12)
        self.steel = self.metal("Acero cepillado", (.62, .63, .65), .3)
        self.knurl = self.knurled()
        self.iron = self.powder("Hierro fundido", (.02, .021, .024), .55, bump=1.2)
        self.rubber = self.plain("Caucho negro", (.014, .014, .016), .82)
        self.vinyl = self.upholstery()
        self.cable = self.metal("Cable de acero", (.45, .46, .48), .35)
        self.nylon = self.plain("Polímero gris", (.06, .062, .068), .55)
        self.label = self.plain("Rotulado blanco", (.75, .75, .75), .5)

    def powder(self, name, color, rough, coat=0., bump=.25):
        mat, t = _mat(name)
        if t:
            b = t.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (*color, 1)
            b.inputs["Roughness"].default_value = rough
            b.inputs["Coat Weight"].default_value = coat
            _noise_bump(t, b, 1800, bump * .3, .0002)
        return mat

    def metal(self, name, color, rough):
        mat, t = _mat(name)
        if t:
            b = t.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (*color, 1)
            b.inputs["Metallic"].default_value = 1
            b.inputs["Roughness"].default_value = rough
            b.inputs["Anisotropic"].default_value = .3
        return mat

    def plain(self, name, color, rough):
        mat, t = _mat(name)
        if t:
            b = t.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (*color, 1)
            b.inputs["Roughness"].default_value = rough
        return mat

    def knurled(self):
        mat, t = _mat("Acero moleteado")
        if t:
            b = t.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (.58, .59, .61, 1)
            b.inputs["Metallic"].default_value = 1
            b.inputs["Roughness"].default_value = .38
            n = t.nodes
            c = n.new("ShaderNodeTexCoord")
            m = n.new("ShaderNodeMapping")
            m.inputs["Scale"].default_value = (1, 1, 1)
            t.links.new(c.outputs["Object"], m.inputs["Vector"])
            w1 = n.new("ShaderNodeTexWave")
            w1.wave_type, w1.bands_direction = "BANDS", "DIAGONAL"
            w1.inputs["Scale"].default_value = 260
            w1.wave_profile = "TRI"
            t.links.new(m.outputs[0], w1.inputs["Vector"])
            w2 = n.new("ShaderNodeTexWave")
            w2.wave_type, w2.bands_direction = "BANDS", "X"
            w2.inputs["Scale"].default_value = 260
            w2.wave_profile = "TRI"
            t.links.new(m.outputs[0], w2.inputs["Vector"])
            mul = n.new("ShaderNodeMath")
            mul.operation = "MULTIPLY"
            t.links.new(w1.outputs["Fac"], mul.inputs[0])
            t.links.new(w2.outputs["Fac"], mul.inputs[1])
            bump = n.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = .6
            bump.inputs["Distance"].default_value = .0004
            t.links.new(mul.outputs[0], bump.inputs["Height"])
            t.links.new(bump.outputs[0], b.inputs["Normal"])
        return mat

    def upholstery(self):
        mat, t = _mat("Tapizado de vinilo negro")
        if t:
            b = t.nodes["Principled BSDF"]
            b.inputs["Base Color"].default_value = (.012, .012, .014, 1)
            b.inputs["Roughness"].default_value = .48
            b.inputs["Specular IOR Level"].default_value = .55
            n = t.nodes
            c = n.new("ShaderNodeTexCoord")
            vor = n.new("ShaderNodeTexVoronoi")
            vor.inputs["Scale"].default_value = 520
            t.links.new(c.outputs["Object"], vor.inputs["Vector"])
            noise = n.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 14
            t.links.new(c.outputs["Object"], noise.inputs["Vector"])
            add = n.new("ShaderNodeMath")
            add.operation = "MULTIPLY_ADD"
            add.inputs[1].default_value = .5
            t.links.new(noise.outputs["Fac"], add.inputs[0])
            t.links.new(vor.outputs["Distance"], add.inputs[2])
            bump = n.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = .22
            bump.inputs["Distance"].default_value = .0006
            t.links.new(add.outputs[0], bump.inputs["Height"])
            t.links.new(bump.outputs[0], b.inputs["Normal"])
        return mat


# ---------------------------------------------------------------- geometría base

class Kit:
    def __init__(self, collection, mats):
        self.col = collection
        self.m = mats

    def obj(self, name, mesh, mat=None, smooth=True):
        o = bpy.data.objects.new(name, mesh)
        self.col.objects.link(o)
        if mat:
            mesh.materials.append(mat)
        if smooth:
            for p in mesh.polygons:
                p.use_smooth = True
        return o

    def empty(self, name, loc=(0, 0, 0)):
        e = bpy.data.objects.new(name, None)
        e.empty_display_size = .1
        e.location = loc
        self.col.objects.link(e)
        return e

    def revolve(self, name, profile, mat, segments=48, axis="X", cap=True, smooth=True):
        """Sólido de revolución. profile: lista (radio, posición) a lo largo del eje."""
        bm = bmesh.new()
        rings = []
        for r, z in profile:
            ring = []
            for i in range(segments):
                a = math.tau * i / segments
                p = V((r * math.cos(a), r * math.sin(a), z))
                ring.append(bm.verts.new(p))
            rings.append(ring)
        for r0, r1 in zip(rings, rings[1:]):
            for i in range(segments):
                j = (i + 1) % segments
                try:
                    bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
                except ValueError:
                    pass
        if cap:
            for ring, rev in ((rings[0], True), (rings[-1], False)):
                if profile[0 if rev else -1][0] > 1e-5:
                    try:
                        bm.faces.new(list(reversed(ring)) if rev else ring)
                    except ValueError:
                        pass
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
        bm.normal_update()
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        if axis == "X":
            mesh.transform(Matrix.Rotation(math.pi / 2, 4, "Y"))
        elif axis == "Y":
            mesh.transform(Matrix.Rotation(-math.pi / 2, 4, "X"))
        o = self.obj(name, mesh, mat, smooth)
        if smooth:
            o.data.set_sharp_from_angle(angle=math.radians(40))
        return o

    def box(self, name, size, mat, bevel=.004, segments=3, loc=(0, 0, 0)):
        mesh = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        for v in bm.verts:
            v.co = V((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
        bm.to_mesh(mesh)
        bm.free()
        o = self.obj(name, mesh, mat, smooth=False)
        if bevel:
            b = o.modifiers.new("Bisel", "BEVEL")
            b.width, b.segments = bevel, segments
            b.limit_method = "NONE"
            b.harden_normals = False
            for p in mesh.polygons:
                p.use_smooth = True
            o.data.set_sharp_from_angle(angle=math.radians(50))
        o.location = loc
        return o

    def beam(self, name, a, b, w, h=None, mat=None, up=V((0, 0, 1)), bevel=.004):
        """Tubo rectangular entre a y b."""
        a, b = V(a), V(b)
        h = h or w
        d = b - a
        o = self.box(name, (w, h, d.length), mat or self.m.paint, bevel)
        z = d.normalized()
        x = up.cross(z)
        if x.length < 1e-4:
            x = V((1, 0, 0)).cross(z)
        x.normalize()
        y = z.cross(x)
        o.matrix_world = Matrix.Translation((a + b) / 2) @ Matrix((x, y, z)).transposed().to_4x4()
        return o

    def rod(self, name, a, b, r, mat=None, segments=24):
        a, b = V(a), V(b)
        d = b - a
        o = self.revolve(name, [(0, 0), (r, 0), (r, d.length), (0, d.length)], mat or self.m.chrome,
                         segments, axis="Z")
        q = d.to_track_quat("Z", "Y")
        o.matrix_world = Matrix.Translation(a) @ q.to_matrix().to_4x4()
        return o

    def place_rod(self, o, a, b):
        d = b - a
        o.matrix_world = Matrix.Translation(a) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4()
        o.scale.z = d.length / max(1e-6, o["length"]) if "length" in o else 1

    def pad(self, name, length, width, thick, loc, pitch=0., yaw=0.):
        """Tapizado: espuma redondeada sobre tablero."""
        root = self.empty(name, loc)
        cushion = self.box(name + " · espuma", (width, length, thick), self.m.vinyl, bevel=min(.03, thick * .45), segments=6)
        cushion.parent = root
        cushion.location = (0, 0, thick / 2 + .012)
        board = self.box(name + " · tablero", (width - .02, length - .02, .018), self.m.nylon, bevel=.003)
        board.parent = root
        board.location = (0, 0, .006)
        root.rotation_euler = (math.radians(pitch), 0, math.radians(yaw))
        return root


# ---------------------------------------------------------------- piezas

def plate(kit, name, radius, width, mat=None, rim_mat=None, hub=.0255):
    """Disco olímpico de hierro con aro elevado y buje cromado."""
    w = width / 2
    prof = [(hub, -w * .9), (hub + .02, -w * .9), (hub + .022, -w), (radius * .38, -w), (radius * .42, -w * .55),
            (radius * .86, -w * .55), (radius * .9, -w), (radius - .006, -w), (radius, -w + .006),
            (radius, w - .006), (radius - .006, w), (radius * .9, w), (radius * .86, w * .55),
            (radius * .42, w * .55), (radius * .38, w), (hub + .022, w), (hub + .02, w * .9), (hub, w * .9),
            (hub, -w * .9)]
    o = kit.revolve(name, prof, mat or kit.m.iron, 64, axis="X", cap=False)
    ring = kit.revolve(name + " · franja", [(radius * .865, -w * .56), (radius * .895, -w * .56),
                                           (radius * .895, w * .56), (radius * .865, w * .56)],
                       rim_mat or kit.m.red, 64, axis="X", cap=False)
    ring.parent = o
    return o


def grip_plate(kit, name, radius, width):
    """Disco negro con tres ventanas de agarre y buje de acero."""
    half = width / 2
    hub = .0255
    outline = [(hub, -half), (radius - .009, -half), (radius, -half + .008),
               (radius, half - .008), (radius - .009, half), (hub, half), (hub, -half)]
    disk = kit.revolve(name, outline, kit.m.iron, 24, axis="X", cap=False)
    for degree in (0, 120, 240):
        angle = math.radians(degree)
        opening = kit.box("Molde de agarre", (width + .06, radius * .59, radius * .21),
                          kit.m.iron, bevel=.018,
                          loc=(0, -math.sin(angle) * radius * .72, math.cos(angle) * radius * .72))
        opening.rotation_euler.x = angle
        cut = disk.modifiers.new("Ventana de agarre", "BOOLEAN")
        cut.operation, cut.object = "DIFFERENCE", opening
        with bpy.context.temp_override(object=disk, active_object=disk):
            bpy.ops.object.modifier_apply(modifier=cut.name)
        bpy.data.objects.remove(opening, do_unlink=True)
    sleeve = kit.revolve(name + " · buje", [(hub, -half - .001), (.041, -half - .001),
                                            (.041, half + .001), (hub, half + .001)],
                          kit.m.steel, 32, axis="X", cap=False)
    sleeve.parent = disk
    return disk


def barbell(kit, plates=((.225, .045), (.225, .045)), length=2.2, grip_plates=False):
    """Barra olímpica de 20 kg centrada en su origen, eje X."""
    root = kit.empty("Barra olímpica")
    shaft = kit.revolve("Barra · eje moleteado", [(0, -.655), (.0142, -.655), (.0142, .655), (0, .655)],
                        kit.m.knurl, 32, "X")
    shaft.parent = root
    smooth = kit.revolve("Barra · centro liso", [(.01425, -.21), (.01425, .21)], kit.m.steel, 32, "X", cap=False)
    smooth.parent = root
    for s in (-1, 1):
        for x0 in (.42, .61):
            ring = kit.revolve("Barra · marca", [(.01428, s * x0), (.01428, s * (x0 + .004))], kit.m.steel, 32, "X", cap=False)
            ring.parent = root
        sleeve = kit.revolve("Barra · manga", [(0, 0), (.026, 0), (.031, .005), (.031, .035), (.026, .04),
                                               (.025, .04), (.025, .44), (.023, .445), (0, .445)],
                             kit.m.chrome, 40, "X")
        sleeve.parent = root
        sleeve.location.x = s * .655
        if s < 0:
            sleeve.rotation_euler.z = math.pi
        x = .655 + .045
        for r, wdt in plates:
            p = (grip_plate if grip_plates else plate)(kit, "Disco", r, wdt)
            p.parent = root
            p.location.x = s * (x + wdt / 2)
            x += wdt + .002
        clip = kit.revolve("Barra · seguro", [(.0255, -.012), (.04, -.012), (.04, .012), (.0255, .012)],
                           kit.m.red, 32, "X", cap=False)
        clip.parent = root
        clip.location.x = s * (x + .014)
    root["eje"] = .0142
    return root


def dumbbell(kit, name="Mancuerna", head=.062, handle=.135):
    """Mancuerna hexagonal de caucho con mango cromado moleteado. Eje X."""
    root = kit.empty(name)
    grip = kit.revolve(name + " · mango", [(0, -handle / 2 - .03), (.0165, -handle / 2 - .03),
                                          (.0165, handle / 2 + .03), (0, handle / 2 + .03)], kit.m.knurl, 32, "X")
    grip.parent = root
    for s in (-1, 1):
        hexa = kit.revolve(name + " · cabeza", [(0, -.05), (head, -.05), (head, .05), (0, .05)], kit.m.rubber, 6, "X",
                           smooth=False)
        b = hexa.modifiers.new("Bisel", "BEVEL")
        b.width, b.segments, b.limit_method = .006, 3, "ANGLE"
        hexa.parent = root
        hexa.location.x = s * (handle / 2 + .05)
        hexa.rotation_euler.x = math.radians(30)
        cap = kit.revolve(name + " · tapa", [(0, .0505), (head * .45, .0505), (head * .45, .053), (0, .053)],
                          kit.m.red, 32, "X")
        cap.parent = hexa
        if s < 0:
            cap.rotation_euler.z = math.pi
            cap.location.x = 0
    root["eje"] = .0165
    return root


def attach(child, parent):
    """Emparenta conservando la posición en el mundo."""
    bpy.context.view_layer.update()
    world = child.matrix_world.copy()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    child.matrix_world = world
    return child


def weight_stack(kit, name, x, y, height=2.0, plates=14, moving_from=10, yaw=0.):
    """Torre con columna de placas y guías. Devuelve (raíz, grupo móvil)."""
    root = kit.empty(name, (0, 0, 0))
    moving = kit.empty(name + " · placas móviles", (0, 0, 0))
    attach(moving, root)
    pw, pd, ph = .30, .14, .027
    parts = []
    for dx in (-.24, .24):
        parts.append(kit.beam("Torre · poste", (dx, 0, 0), (dx, 0, height), .07, .09))
    parts.append(kit.beam("Torre · base", (-.32, 0, .03), (.32, 0, .03), .09, .6))
    parts.append(kit.beam("Torre · travesaño", (-.28, 0, height - .045), (.28, 0, height - .045), .09, .12))
    for dx in (-.07, .07):
        parts.append(kit.rod("Torre · guía", (dx, 0, .06), (dx, 0, height - .1), .0105))
    for dx in (-.24, .24):
        parts.append(kit.beam("Torre · filete rojo", (dx, -.046, .25), (dx, -.046, height - .15), .012, .006, kit.m.red, bevel=.001))
    movers = []
    for i in range(plates):
        z = .09 + i * (ph + .002)
        p = kit.box("Placa de la torre", (pw, pd, ph), kit.m.paint, bevel=.003, loc=(0, 0, z + ph / 2))
        lab = kit.box("Número de placa", (.045, .002, .010), kit.m.label, bevel=0, loc=(.1, -pd / 2 - .001, z + ph / 2))
        (movers if i >= moving_from else parts).extend((p, lab))
    top = .09 + plates * (ph + .002)
    movers.append(kit.rod("Torre · selector", (0, 0, .09 + moving_from * (ph + .002)), (0, 0, top + .5), .009))
    movers.append(kit.box("Torre · cabezal", (.33, .15, .045), kit.m.red, bevel=.006, loc=(0, 0, top + .025)))
    zp = .09 + (moving_from + .5) * (ph + .002)
    movers.append(kit.rod("Pasador", (0, -.03, zp), (0, -.16, zp), .006, kit.m.red))
    for o in parts:
        attach(o, root)
    for o in movers:
        attach(o, moving)
    root.location = (x, y, 0)
    root.rotation_euler.z = yaw
    moving["tope"] = top + .05
    return root, moving


def pulley(kit, name, loc, axis="X", r=.045):
    o = kit.revolve(name, [(0, -.012), (r, -.012), (r, -.009), (r - .012, -.003), (r - .012, .003), (r, .009),
                           (r, .012), (0, .012)], kit.m.nylon, 40, axis)
    o.location = loc
    return o


def cable(kit, name, points, r=.0035):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = r
    curve.bevel_resolution = 3
    sp = curve.splines.new("POLY")
    sp.points.add(len(points) - 1)
    for p, co in zip(sp.points, points):
        p.co = (*co, 1)
    o = bpy.data.objects.new(name, curve)
    kit.col.objects.link(o)
    curve.materials.append(kit.m.cable)
    return o


def set_cable(obj, points, frame):
    sp = obj.data.splines[0]
    for p, co in zip(sp.points, points):
        p.co = (*co, 1)
        p.keyframe_insert("co", frame=frame)


def floor_mat(kit, loc, size=(.62, 1.85, .008), yaw=0.):
    m = kit.box("Colchoneta", size, kit.m.rubber, bevel=.003)
    m.location = loc
    m.location.z = size[2] / 2
    m.rotation_euler.z = yaw
    return m
