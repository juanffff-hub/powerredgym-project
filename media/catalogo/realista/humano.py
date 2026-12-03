"""Construye el atleta realista de Power Red Gym a partir de datos de MakeHuman.

Lee únicamente archivos de datos (malla base hm08, targets, esqueleto, pesos y
proxies .mhclo). No ejecuta código del complemento MPFB.

Uso, desde la raíz del proyecto:

    blender -b --python media/catalogo/realista/humano.py -- <mpfb/data> <makehuman_system_assets>

Genera media/catalogo/realista/humano/atleta.blend y copia las texturas usadas.
"""

import gzip
import json
import math
from pathlib import Path
import shutil
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
OUT = HERE / "humano"
TEX = OUT / "texturas"
BODY_VERTS = 13380

# Morfología: hombre joven, atlético, poca grasa y proporciones ideales.
MACRO = {
    "gender": 1.0, "age": 0.5, "muscle": 0.96, "weight": 0.36,
    "proportions": 0.95, "height": 0.56, "cupsize": 0.5, "firmness": 0.5,
    "race": {"caucasian": 0.52, "african": 0.16, "asian": 0.32},
}
# Detalles de musculatura (target, peso).
DETAILS = [
    ("torso/torso-vshape-incr", .55),
    ("torso/torso-muscle-pectoral-incr", .45),
    ("torso/torso-muscle-dorsi-incr", .55),
    ("stomach/stomach-pregnant-decr", .35),
    ("neck/neck-scale-horiz-incr", .25),
    *[(f"arms/{s}-upperarm-muscle-incr", .45) for s in "lr"],
    *[(f"arms/{s}-upperarm-shoulder-muscle-incr", .55) for s in "lr"],
    *[(f"arms/{s}-lowerarm-muscle-incr", .35) for s in "lr"],
    *[(f"legs/{s}-upperleg-muscle-incr", .45) for s in "lr"],
    *[(f"legs/{s}-lowerleg-muscle-incr", .35) for s in "lr"],
    *[(f"legs/{s}-upperleg-fat-decr", .30) for s in "lr"],
]


# ---------------------------------------------------------------- lectura

def read_obj(path):
    verts, uvs, faces, fuvs, groups = [], [], [], [], []
    group = None
    with open(path, encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith("v "):
                verts.append([float(x) for x in line.split()[1:4]])
            elif line.startswith("vt "):
                uvs.append([float(x) for x in line.split()[1:3]])
            elif line.startswith("f "):
                ids, tids = [], []
                for token in line.split()[1:]:
                    parts = token.split("/")
                    ids.append(int(parts[0]) - 1)
                    tids.append(int(parts[1]) - 1 if len(parts) > 1 and parts[1] else -1)
                faces.append(ids)
                fuvs.append(tids)
                groups.append(group)
            elif line.startswith("g "):
                group = line.split(None, 1)[1].strip()
    return np.array(verts, dtype=np.float64), uvs, faces, fuvs, groups


def read_target(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    rows = []
    with opener(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line and line[0] not in "#\"":
                parts = line.split()
                rows.append((int(parts[0]), float(parts[1]), float(parts[2]), float(parts[3])))
    if not rows:
        return np.zeros(0, dtype=int), np.zeros((0, 3))
    data = np.array(rows)
    return data[:, 0].astype(int), data[:, 1:]


def expand_ranges(ranges):
    out = []
    for start, end in ranges:
        out.extend(range(start, end + 1))
    return out


def read_mhmat(path):
    info = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        parts = line.strip().split(None, 1)
        if len(parts) == 2 and not parts[0].startswith(("#", "//")):
            info.setdefault(parts[0], parts[1])
    return info


def read_mhclo(path):
    refs, scales, delete, mode = [], {}, [], None
    for line in open(path, encoding="utf-8", errors="replace"):
        tokens = line.split()
        if not tokens or tokens[0].startswith("#"):
            continue
        key = tokens[0]
        if key in ("x_scale", "y_scale", "z_scale"):
            scales[key[0]] = (int(tokens[1]), int(tokens[2]), float(tokens[3]))
        elif key == "verts":
            mode = "verts"
        elif key == "delete_verts":
            mode = "delete"
        elif mode == "verts" and len(tokens) in (1, 9) and all(t.lstrip("-").replace(".", "", 1).isdigit() for t in tokens):
            if len(tokens) == 1:
                refs.append(((int(tokens[0]),) * 3, (1., 0., 0.), (0., 0., 0.)))
            else:
                refs.append((tuple(int(t) for t in tokens[:3]), tuple(float(t) for t in tokens[3:6]),
                             tuple(float(t) for t in tokens[6:9])))
        elif mode == "delete":
            i = 0
            while i < len(tokens):
                if i + 2 < len(tokens) and tokens[i + 1] == "-":
                    delete.extend(range(int(tokens[i]), int(tokens[i + 2]) + 1))
                    i += 3
                else:
                    delete.append(int(tokens[i]))
                    i += 1
    return refs, scales, delete


# ---------------------------------------------------------------- morfología

def interpolate(macro_cfg, name, value):
    out = []
    for part in macro_cfg[name]["parts"]:
        if part["lowest"] < value < part["highest"]:
            pos = (value - part["lowest"]) / (part["highest"] - part["lowest"])
            if part["low"]:
                out.append((part["low"], 1 - pos))
            if part["high"]:
                out.append((part["high"], pos))
    return out


def macro_stack(macro_cfg, info):
    c = {k: interpolate(macro_cfg, k, info[k]) for k in
         ("gender", "age", "muscle", "weight", "proportions", "height")}
    stack = []
    for race, rw in info["race"].items():
        for a, aw in c["age"]:
            for g, gw in c["gender"]:
                stack.append((f"macrodetails/{race}-{g}-{a}", rw * gw * aw))
    for g, gw in c["gender"]:
        for a, aw in c["age"]:
            for m, mw in c["muscle"]:
                for w, ww in c["weight"]:
                    base = gw * aw * mw * ww
                    stack.append((f"macrodetails/universal-{g}-{a}-{m}-{w}", base))
                    for h, hw in c["height"]:
                        stack.append((f"macrodetails/height/{g}-{a}-{m}-{w}-{h}", base * hw))
                    for p, pw in c["proportions"]:
                        stack.append((f"macrodetails/proportions/{g}-{a}-{m}-{w}-{p}", base * pw))
    return [(n, w) for n, w in stack if w > .01]


def to_blender(mh):
    """Coordenadas MakeHuman (decímetros, Y arriba) a Blender (metros, Z arriba)."""
    return np.stack([mh[:, 0], -mh[:, 2], mh[:, 1]], axis=1) * .1


# ---------------------------------------------------------------- materiales

def image(path):
    dest = TEX / Path(path).name
    if not dest.exists():
        shutil.copy2(path, dest)
    img = bpy.data.images.load(str(dest), check_existing=True)
    return img


def principled(name):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    return mat, nodes, mat.node_tree.links, nodes["Principled BSDF"]


def skin_material(texture):
    mat, nodes, links, bsdf = principled("Piel · atleta")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image(texture)
    tex.location = (-900, 300)
    # Ligero bronceado y saturación cálida.
    tint = nodes.new("ShaderNodeMixRGB")
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 1
    tint.inputs[2].default_value = (.90, .70, .56, 1)
    tint.location = (-600, 300)
    links.new(tex.outputs[0], tint.inputs[1])
    hsv = nodes.new("ShaderNodeHueSaturation")
    hsv.inputs["Hue"].default_value = .49
    hsv.inputs["Saturation"].default_value = .92
    hsv.inputs["Value"].default_value = .92
    hsv.location = (-420, 300)
    links.new(tint.outputs[0], hsv.inputs["Color"])
    # Resaltado muscular controlado por atributo y valor animable.
    attr = nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "musculo"
    attr.attribute_type = "GEOMETRY"
    attr.location = (-600, 0)
    amount = nodes.new("ShaderNodeValue")
    amount.name = amount.label = "Intensidad del resaltado"
    amount.outputs[0].default_value = .0
    amount.location = (-600, -150)
    factor = nodes.new("ShaderNodeMath")
    factor.operation = "MULTIPLY"
    factor.use_clamp = True
    factor.location = (-420, -40)
    links.new(attr.outputs["Fac"], factor.inputs[0])
    links.new(amount.outputs[0], factor.inputs[1])
    red = nodes.new("ShaderNodeMixRGB")
    red.blend_type = "MIX"
    red.inputs[2].default_value = (.62, .025, .03, 1)
    red.location = (-220, 200)
    links.new(factor.outputs[0], red.inputs[0])
    links.new(hsv.outputs[0], red.inputs[1])
    links.new(red.outputs[0], bsdf.inputs["Base Color"])
    glow = nodes.new("ShaderNodeMath")
    glow.operation = "MULTIPLY"
    glow.inputs[1].default_value = .55
    glow.location = (-220, -100)
    links.new(factor.outputs[0], glow.inputs[0])
    bsdf.inputs["Emission Color"].default_value = (1, .02, .03, 1)
    links.new(glow.outputs[0], bsdf.inputs["Emission Strength"])
    # Piel: subsuperficie, rugosidad variable y poros.
    bsdf.inputs["Subsurface Weight"].default_value = .16
    bsdf.inputs["Subsurface Radius"].default_value = (.9, .36, .2)
    bsdf.inputs["Subsurface Scale"].default_value = .007
    bsdf.inputs["Specular IOR Level"].default_value = .42
    rough_noise = nodes.new("ShaderNodeTexNoise")
    rough_noise.inputs["Scale"].default_value = 60
    rough_noise.location = (-600, -350)
    rough = nodes.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = .38
    rough.inputs["To Max"].default_value = .56
    rough.location = (-420, -350)
    links.new(rough_noise.outputs["Fac"], rough.inputs["Value"])
    links.new(rough.outputs[0], bsdf.inputs["Roughness"])
    pores = nodes.new("ShaderNodeTexVoronoi")
    pores.inputs["Scale"].default_value = 900
    pores.feature = "DISTANCE_TO_EDGE"
    pores.location = (-600, -600)
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 300
    fine.location = (-600, -800)
    add = nodes.new("ShaderNodeMath")
    add.operation = "ADD"
    add.location = (-420, -650)
    links.new(pores.outputs["Distance"], add.inputs[0])
    links.new(fine.outputs["Fac"], add.inputs[1])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .10
    bump.inputs["Distance"].default_value = .0006
    bump.location = (-220, -650)
    links.new(add.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs[0], bsdf.inputs["Normal"])
    return mat


def textured_material(name, texture, roughness=.5, alpha=False, normal=None, tint=None, specular=.5):
    mat, nodes, links, bsdf = principled(name)
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image(texture)
    tex.location = (-700, 200)
    color = tex.outputs["Color"]
    if tint:
        mix = nodes.new("ShaderNodeMixRGB")
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = 1
        mix.inputs[2].default_value = (*tint, 1)
        links.new(color, mix.inputs[1])
        color = mix.outputs[0]
    links.new(color, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    if alpha:
        links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        mat.blend_method = "HASHED" if hasattr(mat, "blend_method") else None
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "DITHERED"
    if normal:
        nt = nodes.new("ShaderNodeTexImage")
        nt.image = image(normal)
        nt.image.colorspace_settings.name = "Non-Color"
        nt.location = (-700, -200)
        nm = nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = .8
        links.new(nt.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def fabric_material():
    mat, nodes, links, bsdf = principled("Short deportivo")
    coord = nodes.new("ShaderNodeTexCoord")
    weave = nodes.new("ShaderNodeTexWave")
    weave.wave_type = "BANDS"
    weave.inputs["Scale"].default_value = 420
    weave.inputs["Distortion"].default_value = 2
    links.new(coord.outputs["Object"], weave.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .12
    bump.inputs["Distance"].default_value = .0004
    links.new(weave.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs[0], bsdf.inputs["Normal"])
    attr = nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "franja"
    mix = nodes.new("ShaderNodeMixRGB")
    mix.inputs[1].default_value = (.016, .017, .021, 1)
    mix.inputs[2].default_value = (.55, .012, .02, 1)
    links.new(attr.outputs["Fac"], mix.inputs[0])
    band = nodes.new("ShaderNodeAttribute")
    band.attribute_name = "cintura"
    band_mix = nodes.new("ShaderNodeMixRGB")
    band_mix.inputs[2].default_value = (.045, .047, .055, 1)
    links.new(band.outputs["Fac"], band_mix.inputs[0])
    links.new(mix.outputs[0], band_mix.inputs[1])
    links.new(band_mix.outputs[0], bsdf.inputs["Base Color"])
    ribs = nodes.new("ShaderNodeTexWave")
    ribs.wave_type, ribs.bands_direction = "BANDS", "X"
    ribs.inputs["Scale"].default_value = 160
    links.new(coord.outputs["Object"], ribs.inputs["Vector"])
    rib_amt = nodes.new("ShaderNodeMath")
    rib_amt.operation = "MULTIPLY"
    links.new(ribs.outputs["Fac"], rib_amt.inputs[0])
    links.new(band.outputs["Fac"], rib_amt.inputs[1])
    height = nodes.new("ShaderNodeMath")
    links.new(weave.outputs["Fac"], height.inputs[0])
    links.new(rib_amt.outputs[0], height.inputs[1])
    links.new(height.outputs[0], bump.inputs["Height"])
    bsdf.inputs["Roughness"].default_value = .62
    bsdf.inputs["Sheen Weight"].default_value = .35
    bsdf.inputs["Sheen Tint"].default_value = (.6, .6, .65, 1)
    return mat


def shoe_material():
    """Zapatilla genérica sin marcas: capellada tejida, entresuela, acentos y calcetín."""
    mat, nodes, links, bsdf = principled("Zapatillas")
    zone = nodes.new("ShaderNodeAttribute")
    zone.attribute_name = "zona"
    ramp = nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.interpolation = "CONSTANT"
    cr.elements[0].position, cr.elements[0].color = 0., (.028, .03, .036, 1)     # capellada
    cr.elements[1].position, cr.elements[1].color = .2, (.70, .70, .68, 1)       # entresuela
    e = cr.elements.new(.45)
    e.color = (.50, .012, .02, 1)                                                 # acento rojo
    e = cr.elements.new(.7)
    e.color = (.62, .62, .62, 1)                                                  # calcetín
    links.new(zone.outputs["Fac"], ramp.inputs["Fac"])
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 700
    coord = nodes.new("ShaderNodeTexCoord")
    links.new(coord.outputs["Object"], noise.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .25
    bump.inputs["Distance"].default_value = .0005
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs[0], bsdf.inputs["Normal"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    rough = nodes.new("ShaderNodeMapRange")
    links.new(zone.outputs["Fac"], rough.inputs["Value"])
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = .55, .8
    links.new(rough.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["Sheen Weight"].default_value = .25
    return mat


def eye_material(texture):
    mat, nodes, links, bsdf = principled("Ojos")
    tex = nodes.new("ShaderNodeTexImage")
    tex.image = image(texture)
    links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = .05
    bsdf.inputs["Coat Weight"].default_value = 1
    bsdf.inputs["Coat Roughness"].default_value = .02
    bsdf.inputs["Subsurface Weight"].default_value = .1
    return mat


# ---------------------------------------------------------------- construcción

def make_mesh(name, verts_bl, faces, uv_list=None, face_uvs=None, collection=None):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts_bl], [], faces)
    if uv_list is not None:
        layer = mesh.uv_layers.new(name="UVMap")
        flat = []
        for tids in face_uvs:
            for t in tids:
                flat.extend(uv_list[t] if t >= 0 else (0., 0.))
        layer.data.foreach_set("uv", flat)
    mesh.validate()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(name, mesh)
    (collection or bpy.context.scene.collection).objects.link(obj)
    return obj


def fit_proxy(fitted_mh, refs, scales, base_mh):
    out = np.zeros((len(refs), 3))
    factor = []
    for axis, i in (("x", 0), ("y", 1), ("z", 2)):
        a, b, ref = scales[axis]
        factor.append(abs(fitted_mh[a, i] - fitted_mh[b, i]) / ref)
    factor = np.array(factor)
    for k, (ids, ws, offset) in enumerate(refs):
        out[k] = (fitted_mh[ids[0]] * ws[0] + fitted_mh[ids[1]] * ws[1]
                  + fitted_mh[ids[2]] * ws[2] + np.array(offset) * factor)
    return out


def proxy_weights(refs, weights_by_vertex):
    result = []
    for ids, ws, _ in refs:
        acc = {}
        for vid, w in zip(ids, ws):
            for bone, bw in weights_by_vertex.get(vid, {}).items():
                acc[bone] = acc.get(bone, 0) + bw * w
        result.append(acc)
    return result


def assign_weights(obj, per_vertex):
    groups = {}
    for idx, bones in enumerate(per_vertex):
        total = sum(bones.values())
        if total <= 0:
            continue
        for bone, w in bones.items():
            if w / total < .002:
                continue
            group = groups.get(bone) or obj.vertex_groups.new(name=bone)
            groups[bone] = group
            group.add([idx], w / total, "REPLACE")


def add_armature_modifier(obj, rig, preserve=True):
    mod = obj.modifiers.new("Esqueleto", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = preserve
    obj.parent = rig


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    data = Path(argv[0])
    assets = Path(argv[1])
    OUT.mkdir(exist_ok=True)
    TEX.mkdir(exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    col = bpy.data.collections.new("Atleta")
    bpy.context.scene.collection.children.link(col)

    base_mh, uvs, faces, fuvs, groups = read_obj(data / "3dobjs" / "base.obj")
    fitted = base_mh.copy()
    macro_cfg = json.load(open(data / "targets" / "macrodetails" / "macro.json"))["macrotargets"]
    stack = macro_stack(macro_cfg, MACRO) + DETAILS
    for name, weight in stack:
        path = data / "targets" / f"{name}.target.gz"
        idx, delta = read_target(path)
        fitted[idx] += delta * weight
        print(f"target {name} {weight:.3f}")

    vgroups = json.load(open(data / "mesh_metadata" / "basemesh_vertex_groups.json"))
    rig_def = json.load(open(data / "rigs" / "standard" / "rig.default.json"))
    weights_def = json.load(open(data / "rigs" / "standard" / "weights.default.json"))["weights"]
    weights_by_vertex = {}
    for bone, pairs in weights_def.items():
        for vid, w in pairs:
            weights_by_vertex.setdefault(vid, {})[bone] = w

    # Proxies: se ajustan en espacio MakeHuman.
    proxies = {}
    specs = {
        "ojos": (assets / "eyes" / "high-poly" / "high-poly.mhclo", None),
        "cejas": (assets / "eyebrows" / "eyebrow001" / "eyebrow001.mhclo", None),
        "pestanas": (assets / "eyelashes" / "eyelashes01" / "eyelashes01.mhclo", None),
        "pelo": (assets / "hair" / "short02" / "short02.mhclo", None),
        "zapatillas": (assets / "clothes" / "shoes06" / "shoes06.mhclo", None),
    }
    deleted = set()
    for key, (clo, _) in specs.items():
        refs, scales, delete = read_mhclo(clo)
        p_verts, p_uvs, p_faces, p_fuvs, _ = read_obj(clo.parent / clo.name.replace(".mhclo", ".obj"))
        assert len(refs) == len(p_verts), (key, len(refs), len(p_verts))
        proxies[key] = (clo, refs, fit_proxy(fitted, refs, scales, base_mh), p_uvs, p_faces, p_fuvs)
        if key == "zapatillas":
            deleted.update(delete)

    fitted_bl = to_blender(fitted)
    body_min = fitted_bl[:BODY_VERTS, 2].min()
    shoe_min = to_blender(proxies["zapatillas"][2])[:, 2].min()
    lift = -shoe_min
    print(f"Planta descalza {body_min + lift:.4f} m sobre el suelo, suela en 0")
    fitted_bl[:, 2] += lift

    # Articulaciones (centro de cada cubo de articulación).
    def group_center(name):
        ids = expand_ranges(vgroups[name])
        return Vector(fitted_bl[ids].mean(axis=0))

    def locate(spec):
        if spec["strategy"] == "CUBE":
            return group_center(spec["cube_name"])
        if spec["strategy"] == "VERTEX":
            return Vector(fitted_bl[spec["vertex_index"]])
        return Vector(fitted_bl[spec["vertex_indices"]].mean(axis=0))

    # ---------------- esqueleto
    arm_data = bpy.data.armatures.new("Esqueleto atleta")
    rig = bpy.data.objects.new("Atleta · esqueleto", arm_data)
    col.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, spec in rig_def.items():
        bone = arm_data.edit_bones.new(name)
        bone.head = locate(spec["head"])
        bone.tail = locate(spec["tail"])
        if (bone.tail - bone.head).length < 1e-4:
            bone.tail = bone.head + Vector((0, 0, .01))
        bone.roll = spec["roll"]
    for name, spec in rig_def.items():
        if spec["parent"]:
            arm_data.edit_bones[name].parent = arm_data.edit_bones[spec["parent"]]
            arm_data.edit_bones[name].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    arm_data.display_type = "STICK"
    rig.show_in_front = True

    # ---------------- cuerpo
    body_faces, body_fuvs = [], []
    for f, t in zip(faces, fuvs):
        if max(f) < BODY_VERTS:
            body_faces.append(f)
            body_fuvs.append(t)
    body = make_mesh("Atleta · cuerpo", fitted_bl[:BODY_VERTS], body_faces, uvs, body_fuvs, col)
    assign_weights(body, [weights_by_vertex.get(i, {}) for i in range(BODY_VERTS)])
    body.data.materials.append(skin_material(assets / "skins" / "young_caucasian_male2" /
                                             "young_lightskinned_male_diffuse2.png"))
    add_armature_modifier(body, rig)

    # Máscaras musculares en reposo (coordenadas Blender, metros).
    P = fitted_bl[:BODY_VERTS]
    body.data.update()
    normals = np.zeros((BODY_VERTS, 3))
    body.data.vertices.foreach_get("normal", normals.ravel())
    J = {n: (Vector(arm_data.bones[n].head_local), Vector(arm_data.bones[n].tail_local))
         for n in arm_data.bones.keys()}

    def ellip(center, radii, facing=None, min_dot=.0):
        d = np.sqrt((((P - np.array(center)) / np.array(radii)) ** 2).sum(axis=1))
        m = smoothstep(1., .45, d)
        if facing is not None:
            m *= smoothstep(min_dot - .15, min_dot + .25, normals @ np.array(facing))
        return m

    def capsule(a, b, radius, t0, t1, facing, min_dot=0.):
        a, b = np.array(a), np.array(b)
        ab = b - a
        t = ((P - a) @ ab) / (ab @ ab)
        closest = a + np.clip(t, 0, 1)[:, None] * ab
        dist = np.linalg.norm(P - closest, axis=1)
        m = smoothstep(radius, radius * .6, dist) * smoothstep(t0 - .08, t0 + .08, t) * smoothstep(t1 + .08, t1 - .08, t)
        if facing is not None:
            f = np.array(facing)
            # dirección perpendicular al segmento
            m *= smoothstep(min_dot - .2, min_dot + .3, normals @ f)
        return m

    sh_l, sh_r = J["upperarm01.L"][0], J["upperarm01.R"][0]
    el_l, el_r = J["lowerarm01.L"][0], J["lowerarm01.R"][0]
    hip_l, hip_r = J["upperleg01.L"][0], J["upperleg01.R"][0]
    kn_l, kn_r = J["lowerleg01.L"][0], J["lowerleg01.R"][0]
    chest_z = J["spine01"][0].z
    neck_z = J["neck01"][0].z
    pelvis_z = J["spine05"][0].z
    front = -1.0  # el atleta mira hacia -Y
    masks = {}
    for side, sh, el, hip, kn in ((1, sh_l, el_l, hip_l, kn_l), (-1, sh_r, el_r, hip_r, kn_r)):
        sx = sh.x
        add = lambda k, m: masks.__setitem__(k, np.maximum(masks.get(k, 0), m))
        add("pectoral", ellip((sx * .5, sh.y + front * .09, chest_z + .035), (.115, .11, .085), (side * .25, front, .1), .25))
        add("deltoide_anterior", ellip((sx * 1.02, sh.y + front * .045, sh.z - .01), (.06, .06, .085), (side * .3, front, .1), .1))
        add("deltoide_lateral", ellip((sx * 1.13, sh.y, sh.z - .02), (.055, .07, .095), (side, 0, .25), .2))
        add("deltoide_posterior", ellip((sx * 1.02, sh.y + .05, sh.z - .01), (.06, .06, .085), (side * .3, 1, .1), .1))
        add("triceps", capsule(sh, el, .075, .18, .92, (side * .2, 1, .15), .1))
        add("biceps", capsule(sh, el, .075, .2, .9, (0, front, .1), .1))
        add("cuadriceps", capsule(hip, kn, .11, .12, .95, (side * .25, front, 0), .05))
        add("isquiotibiales", capsule(hip, kn, .11, .15, .9, (0, 1, 0), .1))
        add("gluteo", ellip((hip.x * .85, hip.y + .07, hip.z - .03), (.10, .10, .11), (side * .2, 1, -.1), .2))
        add("dorsal", ellip((sx * .62, sh.y + .07, chest_z - .03), (.085, .10, .14), (side * .55, .8, 0), .2))
        add("espalda_alta", ellip((sx * .38, sh.y + .09, sh.z + .0), (.08, .08, .10), (0, 1, .2), .2))
        add("trapecio", ellip((sx * .4, sh.y + .03, neck_z - .02), (.09, .09, .07), (0, .6, .8), .1))
    masks["abdomen"] = ellip((0, sh_l.y + front * .1, (pelvis_z + chest_z) / 2 - .01),
                             (.085, .12, .15), (0, front, 0), .3)
    masks["lumbar"] = ellip((0, sh_l.y + .1, pelvis_z + .1), (.075, .1, .12), (0, 1, 0), .3)
    for key, values in masks.items():
        attr = body.data.attributes.new("m_" + key, "FLOAT", "POINT")
        attr.data.foreach_set("value", values.astype(np.float32))
    attr = body.data.attributes.new("musculo", "FLOAT", "POINT")
    attr.data.foreach_set("value", np.zeros(BODY_VERTS, dtype=np.float32))

    # ---------------- short deportivo (cortes planos sobre una copia del cuerpo)
    import bmesh
    from mathutils.kdtree import KDTree
    hipc = (hip_l + hip_r) / 2
    thigh_len = (hip_l - kn_l).length
    waist_co = Vector((0, hipc.y, hipc.z + .118))
    waist_no = Vector((0, -.16, 1)).normalized()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=waist_co,
                           plane_no=waist_no, clear_outer=True)
    hems = []
    for side, hip, kn in ((1, hip_l, kn_l), (-1, hip_r, kn_r)):
        axis = (kn - hip).normalized()
        co = hip + axis * thigh_len * .50
        hems.append((side, co, axis))
        geom = [f for f in bm.faces if f.calc_center_median().x * side > -.002]
        verts = {v for f in geom for v in f.verts}
        edges = {e for f in geom for e in f.edges}
        bmesh.ops.bisect_plane(bm, geom=list(verts) + list(edges) + geom, plane_co=co, plane_no=axis,
                               clear_outer=True)
    # Conservar solo la pieza conectada a la pelvis (descarta manos y antebrazos).
    bm.verts.ensure_lookup_table()
    seed = min(bm.verts, key=lambda v: (v.co - Vector((0, hipc.y - .1, hipc.z + .05))).length)
    keep, stack = {seed}, [seed]
    while stack:
        v = stack.pop()
        for e in v.link_edges:
            o = e.other_vert(v)
            if o not in keep:
                keep.add(o)
                stack.append(o)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in keep], context="VERTS")
    bm.normal_update()
    boundary = {v for v in bm.verts if v.is_boundary}
    # Holgura: más amplia en los perniles; cintura elástica más ceñida.
    band_attr, stripe_vals, loose = [], [], []
    for v in bm.verts:
        off = .0065
        for side, co, axis in hems:
            if v.co.x * side > 0:
                t = 1 - min(1, max(0, -(v.co - co).dot(axis) / (thigh_len * .38)))
                off = max(off, .0065 + .017 * t * t)
        dist_waist = -(v.co - waist_co).dot(waist_no)
        band = 1.0 if dist_waist < .038 else 0.0
        if band:
            off = .0075
        loose.append(off)
        band_attr.append(band)
        lateral = abs(v.co.x) > .02 and abs(v.normal.x) > .82 and v.normal.y > -.35
        stripe_vals.append(1.0 if lateral and not band else 0.)
    for v, off in zip(bm.verts, loose):
        v.co += v.normal * off
    shorts_mesh = bpy.data.meshes.new("Atleta · short")
    bm.to_mesh(shorts_mesh)
    bm.free()
    shorts = bpy.data.objects.new("Atleta · short", shorts_mesh)
    col.objects.link(shorts)
    for poly in shorts_mesh.polygons:
        poly.use_smooth = True
    n = len(shorts_mesh.vertices)
    # Franja lateral limpia: extremo lateral de cada corte horizontal.
    co = np.array([v.co[:] for v in shorts_mesh.vertices])
    bins = np.round(co[:, 2] / .012).astype(int)
    stripe_vals = np.zeros(len(co))
    for sgn in (1, -1):
        side = co[:, 0] * sgn > .02
        for b in np.unique(bins[side]):
            sel = np.nonzero(side & (bins == b))[0]
            ext = sel[np.argmax(co[sel, 0] * sgn)]
            near = sel[(co[ext, 0] * sgn - co[sel, 0] * sgn < .02) & (np.abs(co[sel, 1] - co[ext, 1]) < .022)]
            stripe_vals[near] = 1.0
    # Ribete rojo fino en el borde superior de la cintura.
    waist_d = -((co - np.array(waist_co)) @ np.array(waist_no))
    stripe_vals = ((waist_d > .004) & (waist_d < .011)).astype(float)
    for name, values in (("franja", stripe_vals), ("cintura", band_attr)):
        a = shorts_mesh.attributes.new(name, "FLOAT", "POINT")
        a.data.foreach_set("value", np.array(values, dtype=np.float32))
    # Pesos: promedio de los vértices corporales más cercanos.
    tree = KDTree(BODY_VERTS)
    for i, co in enumerate(P):
        tree.insert(co, i)
    tree.balance()
    per_vertex = []
    for v in shorts_mesh.vertices:
        acc = {}
        found = tree.find_n(v.co, 4)
        total = sum(1 / max(d, 1e-4) for _, _, d in found)
        for _, idx, d in found:
            for bone, w in weights_by_vertex.get(idx, {}).items():
                acc[bone] = acc.get(bone, 0) + w * (1 / max(d, 1e-4)) / total
        per_vertex.append(acc)
    smooth = shorts.modifiers.new("Tela relajada", "SMOOTH")
    smooth.factor, smooth.iterations = .5, 5
    sol = shorts.modifiers.new("Grosor", "SOLIDIFY")
    sol.thickness, sol.offset, sol.use_rim = .003, 1, True
    shorts.data.materials.append(fabric_material())
    assign_weights(shorts, per_vertex)
    add_armature_modifier(shorts, rig)
    shorts.modifiers.move(len(shorts.modifiers) - 1, 0)

    # Ocultar el cuerpo cubierto (con margen junto a los bordes).
    hidden = np.zeros(BODY_VERTS, bool)
    below_waist = -((P - np.array(waist_co)) @ np.array(waist_no)) > .03
    inside = below_waist.copy()
    for side, co, axis in hems:
        on_side = P[:, 0] * side > 0
        above_hem = ((P - np.array(co)) @ np.array(axis)) < -.035
        inside &= ~on_side | above_hem
    arm_weight = np.zeros(BODY_VERTS)
    for bname in ("wrist.L", "wrist.R", "lowerarm01.L", "lowerarm01.R", "lowerarm02.L", "lowerarm02.R"):
        for vid, w in weights_def.get(bname, []):
            if vid < BODY_VERTS:
                arm_weight[vid] = max(arm_weight[vid], w)
    for f in weights_def:
        if f.startswith(("finger", "metacarpal")):
            for vid, w in weights_def[f]:
                if vid < BODY_VERTS:
                    arm_weight[vid] = max(arm_weight[vid], w)
    hidden |= inside & (arm_weight < .01) & (P[:, 2] > np.array(hems[0][1])[2] - .2)
    for v in deleted:
        if v < BODY_VERTS:
            hidden[v] = True
    g = body.vertex_groups.new(name="oculto")
    g.add([int(i) for i in np.nonzero(hidden)[0]], 1.0, "REPLACE")
    mask = body.modifiers.new("Ocultar bajo la ropa", "MASK")
    mask.vertex_group = "oculto"
    mask.invert_vertex_group = True

    # ---------------- proxies
    def build_proxy(key, label, material, preserve=False):
        clo, refs, mh, p_uvs, p_faces, p_fuvs = proxies[key]
        verts = to_blender(mh)
        verts[:, 2] += lift
        obj = make_mesh(label, verts, p_faces, p_uvs, p_fuvs, col)
        obj.data.materials.append(material)
        assign_weights(obj, proxy_weights(refs, weights_by_vertex))
        add_armature_modifier(obj, rig, preserve)
        return obj

    eye = build_proxy("ojos", "Atleta · ojos", eye_material(assets / "eyes" / "materials" / "brown_eye.png"))
    build_proxy("cejas", "Atleta · cejas", textured_material(
        "Cejas", assets / "eyebrows" / "eyebrow002" / "eyebrow002.png", .7, alpha=True, tint=(.13, .095, .075)))
    build_proxy("pestanas", "Atleta · pestañas", textured_material(
        "Pestañas", assets / "eyelashes" / "eyelashes01" / "eyelashes01.png", .6, alpha=True, tint=(.12, .1, .09)))
    hair = build_proxy("pelo", "Atleta · pelo", textured_material(
        "Pelo corto", assets / "hair" / "short02" / "short02_diffuse.png", .55, alpha=True,
        normal=assets / "hair" / "short02" / "short02_normal.png", tint=(.16, .12, .10), specular=.28))
    shoes = build_proxy("zapatillas", "Atleta · zapatillas", shoe_material())
    # Zonas de la zapatilla según la altura en reposo: suela, capellada, acento del talón y calcetín.
    zone = []
    ankle_z = min(J["foot.L"][0].z, J["foot.R"][0].z)
    heel_y = max(v.co.y for v in shoes.data.vertices)
    for v in shoes.data.vertices:
        z = v.co.z
        if z < .026:
            zone.append(.3)
        elif z > ankle_z + .025:
            zone.append(.8)
        elif v.co.y > heel_y - .045 and z < .07:
            zone.append(.55)
        else:
            zone.append(0.)
    a = shoes.data.attributes.new("zona", "FLOAT", "POINT")
    a.data.foreach_set("value", np.array(zone, dtype=np.float32))
    hair.data.materials[0].node_tree.nodes["Normal Map"].inputs["Strength"].default_value = .35

    for obj in (body,):
        sub = obj.modifiers.new("Subdivisión", "SUBSURF")
        sub.levels, sub.render_levels = 0, 1
    for obj in col.objects:
        obj["atleta"] = True

    # Datos útiles para el animador.
    rig["altura"] = float(fitted_bl[:BODY_VERTS, 2].max())
    rig["planta"] = float(body_min + lift)
    bpy.context.view_layer.update()
    print("Altura", rig["altura"], "huesos", len(arm_data.bones))
    bpy.ops.file.make_paths_relative() if False else None
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "atleta.blend"), compress=True, relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_mainfile(compress=True)
    print("Guardado", OUT / "atleta.blend")


if __name__ == "__main__":
    main()
