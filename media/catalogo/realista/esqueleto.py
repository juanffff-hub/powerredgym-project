"""Solver de poses del atleta: cinemática analítica sobre el rig default de MakeHuman.

Cada pose describe pelvis, columna, cabeza, clavículas, manos (posición del agarre
y orientación) y pies (apoyo y orientación). El solver calcula transformaciones
rígidas por segmento y las convierte en rotaciones locales de los huesos.

Convenciones del mundo: Z arriba. En reposo el atleta mira hacia -Y y su lado
izquierdo está en +X. Unidades en metros.
"""

from dataclasses import dataclass, field
import math

from mathutils import Matrix, Quaternion, Vector

V = Vector
SIDES = (("L", 1), ("R", -1))
SPINE = ("spine05", "spine04", "spine03", "spine02", "spine01")
SPINE_SHARE = (.16, .2, .2, .24, .2)
NECK = ("neck01", "neck02", "neck03", "head")
NECK_SHARE = (.3, .3, .2, .2)
FINGERS = (2, 3, 4, 5)


def rot(axis, degrees):
    return Quaternion(V(axis).normalized(), math.radians(degrees)).to_matrix()


def euler(pitch=0., yaw=0., roll=0.):
    """Rotación en el marco del cuerpo en reposo.

    pitch: flexión hacia delante (+) sobre el eje X.
    yaw: giro hacia la izquierda del atleta (+) sobre Z.
    roll: inclinación lateral hacia la derecha del atleta (+) sobre -Y.
    """
    return rot((0, 0, 1), yaw) @ rot((0, -1, 0), roll) @ rot((1, 0, 0), pitch)


def frame(a, b):
    """Base ortonormal [a, b', a×b'] con a principal."""
    a = a.normalized()
    b = (b - a * b.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed()


def align(a_rest, b_rest, a_new, b_new):
    return frame(a_new, b_new) @ frame(a_rest, b_rest).transposed()


def rigid(rotation, pivot_rest, pivot_new):
    return Matrix.Translation(pivot_new) @ rotation.to_4x4() @ Matrix.Translation(-pivot_rest)


def twist_angle(rotation, axis):
    """Ángulo de torsión de una rotación alrededor de un eje (descomposición swing-twist)."""
    q = rotation.to_quaternion()
    axis = axis.normalized()
    proj = V((q.x, q.y, q.z)).dot(axis)
    angle = 2 * math.atan2(proj, q.w)
    if angle > math.pi:
        angle -= math.tau
    if angle < -math.pi:
        angle += math.tau
    return math.degrees(angle)


def partial(rotation, share):
    q = rotation.to_quaternion()
    return Quaternion().slerp(q, share).to_matrix()


def hinge_point(origin, end, first, second, bend):
    """Codo o rodilla: intersección de esferas con el punto desplazado hacia bend."""
    direction = end - origin
    distance = direction.length
    reach = first + second
    if distance > reach * .9995:
        distance = reach * .9995
    axis = direction.normalized()
    perp = bend - axis * bend.dot(axis)
    perp.normalize()
    along = (first * first - second * second + distance * distance) / (2 * distance)
    height = math.sqrt(max(0., first * first - along * along))
    return origin + axis * along + perp * height, origin + axis * distance


@dataclass
class Hand:
    grip: Vector                # punto del objeto agarrado (centro del mango)
    fingers: Vector             # dirección muñeca → nudillos
    palm: Vector                # normal de la palma (hacia el objeto)
    elbow: Vector               # hacia dónde apunta el codo
    curl: float = 1.0           # 0 mano abierta · 1 agarre cerrado sobre barra
    radius: float = .014        # radio del mango
    thumb: float = 1.0          # 1 pulgar envolviendo
    flat: bool = False          # palma apoyada (plancha, suelo)
    offset: float = None        # distancia del eje del mango al plano de la palma
    upper_twist_limit: float | None = None  # limita la torsión de la piel alrededor del hombro


@dataclass
class Foot:
    sole: Vector                # punto de la suela bajo el tobillo
    forward: Vector = field(default_factory=lambda: V((0, -1, 0)))
    up: Vector = field(default_factory=lambda: V((0, 0, 1)))
    knee: Vector = field(default_factory=lambda: V((0, -1, 0)))
    toes: float = 0.            # flexión de los dedos (grados, + hacia arriba)


@dataclass
class Pose:
    hips: Vector                         # centro entre las articulaciones de la cadera
    pelvis: Matrix = field(default_factory=lambda: Matrix.Identity(3))
    chest: Matrix = field(default_factory=lambda: Matrix.Identity(3))   # relativo a la pelvis
    head: Matrix = field(default_factory=lambda: Matrix.Identity(3))    # relativo al pecho
    clavicles: tuple = ((0., 0.), (0., 0.))   # (elevación, protracción) grados, L y R
    hands: tuple = (None, None)
    feet: tuple = (None, None)
    blink: float = 0.
    jaw: float = 0.


class Skeleton:
    def __init__(self, rig):
        self.rig = rig
        bones = rig.data.bones
        self.rest = {b.name: b.matrix_local.copy() for b in bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in bones}
        self.head = {b.name: b.head_local.copy() for b in bones}
        self.tail = {b.name: b.tail_local.copy() for b in bones}
        self.children = {}
        for name, parent in self.parent.items():
            self.children.setdefault(parent, []).append(name)
        h = self.head
        self.hip_center = (h["upperleg01.L"] + h["upperleg01.R"]) / 2
        self.arm = {}
        self.leg = {}
        for s, sign in SIDES:
            shoulder, elbow, wrist = h[f"upperarm01.{s}"], h[f"lowerarm01.{s}"], h[f"wrist.{s}"]
            knuckle = h[f"finger3-1.{s}"]
            d_rest = (knuckle - wrist).normalized()
            across = h[f"finger2-1.{s}"] - h[f"finger5-1.{s}"]
            n_rest = d_rest.cross(across).normalized()
            tip = self.tail[f"finger3-3.{s}"] - knuckle
            if n_rest.dot(tip) < 0:
                n_rest = -n_rest
            mid = shoulder + (wrist - shoulder).normalized() * (elbow - shoulder).dot((wrist - shoulder).normalized())
            self.arm[s] = dict(
                shoulder=shoulder, elbow=elbow, wrist=wrist,
                upper=(elbow - shoulder).length, fore=(wrist - elbow).length,
                bend=(elbow - mid).normalized(), d=d_rest, n=n_rest,
                palm=(knuckle - wrist).length,
            )
            hip, knee, ankle = h[f"upperleg01.{s}"], h[f"lowerleg01.{s}"], h[f"foot.{s}"]
            toes = [h[n] for n in h if n.startswith("toe") and n.endswith("-1." + s)]
            toe_mid = sum(toes, V()) / len(toes)
            fwd = toe_mid - ankle
            fwd.z = 0
            self.leg[s] = dict(hip=hip, knee=knee, ankle=ankle, thigh=(knee - hip).length,
                               shin=(ankle - knee).length, forward=fwd.normalized(),
                               ball=toe_mid)
        self.segments = {}

    # ------------------------------------------------------------ resolución
    def solve(self, pose):
        W = {}
        I3 = Matrix.Identity(3)
        hips_rest = self.hip_center
        W["root"] = rigid(pose.pelvis, hips_rest, pose.hips)
        # Columna: la flexión del pecho se reparte entre las vértebras.
        current = W["root"]
        for name, share in zip(SPINE, SPINE_SHARE):
            pivot = self.head[name]
            local = partial(pose.chest, share)
            current = current @ rigid(local, pivot, pivot)
            W[name] = current
        chest_w = current
        for name, share in zip(NECK, NECK_SHARE):
            pivot = self.head[name]
            current = current @ rigid(partial(pose.head, share), pivot, pivot)
            W[name] = current
        head_w = current
        chest_rot = chest_w.to_3x3()
        # Brazos
        for (s, sign), clav, hand in zip(SIDES, pose.clavicles, pose.hands):
            pivot = self.head[f"clavicle.{s}"]
            elev, prot = clav
            local = rot((0, -1, 0), -sign * elev) @ rot((0, 0, 1), -sign * prot)
            W[f"clavicle.{s}"] = chest_w @ rigid(local, pivot, pivot)
            if hand is None:
                continue
            self._arm(W, s, sign, hand)
        # Piernas
        for (s, sign), foot in zip(SIDES, pose.feet):
            if foot is None:
                continue
            self._leg(W, s, sign, foot)
        # Párpados (parpadeo) y mandíbula.
        if pose.blink:
            for s, sign in SIDES:
                for name, angle in ((f"orbicularis03.{s}", 38), (f"orbicularis04.{s}", -10)):
                    if name in self.head:
                        pivot = self.head[name]
                        W[name] = head_w @ rigid(rot((1, 0, 0), angle * pose.blink), pivot, pivot)
        return W

    def _arm(self, W, s, sign, hand):
        a = self.arm[s]
        clav = W[f"clavicle.{s}"]
        shoulder = clav @ a["shoulder"]
        # Mano: orientación a partir de dedos y palma.
        d = hand.fingers.normalized()
        n = (hand.palm - d * hand.palm.dot(d)).normalized()
        R_hand = align(a["d"], a["n"], d, n)
        offset = hand.offset if hand.offset is not None else (hand.radius + .020)
        palm_point = d * (a["palm"] * .70) + n * offset
        wrist = hand.grip - palm_point
        elbow, wrist_reach = hinge_point(shoulder, wrist, a["upper"], a["fore"], hand.elbow)
        if (wrist_reach - wrist).length > .002:
            wrist = wrist_reach  # fuera de alcance: se extiende al máximo
        axis = (wrist - shoulder).normalized()
        bend = elbow - shoulder - axis * (elbow - shoulder).dot(axis)
        bend = bend.normalized() if bend.length > 1e-6 else (hand.elbow - axis * hand.elbow.dot(axis)).normalized()
        u = (elbow - shoulder).normalized()
        f = (wrist - elbow).normalized()
        u_r = (a["elbow"] - a["shoulder"]).normalized()
        f_r = (a["wrist"] - a["elbow"]).normalized()
        h_r = a["bend"].cross((a["wrist"] - a["shoulder"]).normalized()).normalized()
        h = bend.cross(axis).normalized()
        # Rotaciones en el espacio del reposo, compuestas con la clavícula.
        clav_rot = clav.to_3x3()
        R_upper = align(u_r, h_r, u, h)
        R_fore = align(f_r, h_r, f, h)
        rel = clav_rot.transposed() @ R_upper
        tw = twist_angle(rel, u_r)
        upper01 = R_upper @ rot(u_r, -tw * .5)
        upper02 = R_upper
        if hand.upper_twist_limit is not None:
            limit = hand.upper_twist_limit
            upper01 = R_upper @ rot(u_r, max(-limit, min(limit, tw * .5)) - tw)
            upper02 = R_upper @ rot(u_r, max(-limit * 1.4, min(limit * 1.4, tw)) - tw)
        pron = twist_angle(R_hand @ R_fore.transposed(), f)
        W[f"upperarm01.{s}"] = rigid(upper01, a["shoulder"], shoulder)
        W[f"upperarm02.{s}"] = rigid(upper02, a["shoulder"], shoulder)
        mid_el = self.head[f"lowerarm02.{s}"]
        W[f"lowerarm01.{s}"] = rigid(rot(f, pron * .35) @ R_fore, a["elbow"], elbow)
        mid = W[f"lowerarm01.{s}"] @ mid_el
        W[f"lowerarm02.{s}"] = rigid(rot(f, pron * .8) @ R_fore, mid_el, mid)
        W[f"wrist.{s}"] = rigid(R_hand, a["wrist"], wrist)
        self._fingers(W, s, sign, hand, R_hand)

    def _fingers(self, W, s, sign, hand, R_hand):
        a = self.arm[s]
        wrist_w = W[f"wrist.{s}"]
        n_r = a["n"]
        d = hand.fingers.normalized()
        n = (hand.palm - d * hand.palm.dot(d)).normalized()
        bar_axis = d.cross(n).normalized()
        wrap = not hand.flat and hand.curl >= .99
        thick = (.0088, .0078, .0068)
        for i, f in enumerate(FINGERS):
            current = wrist_w
            fixed = (tuple(angle * hand.curl for angle in (8, 6, 4)) if hand.flat else
                     (40 * hand.curl + 4 * i, 55 * hand.curl, 30 * hand.curl))
            for k in range(1, 4):
                name = f"finger{f}-{k}.{s}"
                head, tail = self.head[name], self.tail[name]
                d_k = (tail - head).normalized()
                axis = d_k.cross(n_r).normalized()
                pivot_new = current @ head
                R_prev = current.to_3x3()
                if wrap:
                    angle = self._wrap_angle(pivot_new, R_prev @ d_k, (tail - head).length, R_prev @ axis,
                                             hand.grip, bar_axis, hand.radius + thick[k - 1], 105)
                else:
                    angle = fixed[k - 1]
                R_k = R_prev @ rot(axis, angle)
                current = rigid(R_k, head, pivot_new)
                W[name] = current
        # Pulgar: oposición en la base y cierre alrededor del mango por el lado contrario.
        current = wrist_w
        for k in range(1, 4):
            name = f"finger1-{k}.{s}"
            head, tail = self.head[name], self.tail[name]
            d_k = (tail - head).normalized()
            R_prev = current.to_3x3()
            pivot_new = current @ head
            if hand.flat:
                R_k = R_prev @ rot(a["d"], -sign * 8)
            elif k == 1:
                R_k = R_prev @ rot(a["d"], -sign * (40 * hand.thumb)) @ rot(d_k.cross(n_r), 12 * hand.thumb)
            elif wrap:
                u = R_prev @ d_k
                C = self._closest_on_axis(pivot_new, hand.grip, bar_axis)
                to_bar = C - pivot_new
                ax = u.cross(to_bar)
                if ax.length < 1e-6:
                    R_k = R_prev
                else:
                    ax.normalize()
                    angle = self._wrap_angle(pivot_new, u, (tail - head).length, ax, hand.grip, bar_axis,
                                             hand.radius + .0095, 80)
                    R_k = rot(ax, angle) @ R_prev
            else:
                R_k = R_prev @ rot(d_k.cross(n_r), 30 * hand.thumb)
            current = rigid(R_k, head, pivot_new)
            W[name] = current

    @staticmethod
    def _closest_on_axis(p, origin, axis):
        return origin + axis * (p - origin).dot(axis)

    def _wrap_angle(self, joint, u, length, axis, origin, bar_axis, radius, limit):
        """Ángulo de flexión (grados, sobre axis) para que el extremo toque el cilindro de radio dado."""
        axis = axis.normalized()
        C = self._closest_on_axis(joint, origin, bar_axis)
        p = joint - C
        p -= axis * p.dot(axis)
        u_p = u - axis * u.dot(axis)
        if u_p.length < 1e-6:
            return 0.
        u_p.normalize()
        v = axis.cross(u_p)
        k = (radius * radius - p.length_squared - length * length) / (2 * length)
        pu, pv = p.dot(u_p), p.dot(v)
        rho = math.hypot(pu, pv)
        alpha = math.atan2(pv, pu)
        if rho < 1e-6:
            return 0.
        c = k / rho
        if c < -1:      # no alcanza el mango: apuntar hacia él
            phi = alpha + math.pi
        elif c > 1:     # ya envuelto
            phi = 0.
        else:
            options = [alpha + math.acos(c), alpha - math.acos(c)]
            options = [((o + math.pi) % math.tau) - math.pi for o in options]
            positive = [o for o in options if o > -math.radians(10)]
            phi = min(positive) if positive else max(options)
        phi = ((phi + math.pi) % math.tau) - math.pi
        return max(-10., min(limit, math.degrees(phi)))

    def _leg(self, W, s, sign, foot):
        g = self.leg[s]
        hip = W["root"] @ g["hip"]
        R_foot = align(g["forward"], V((0, 0, 1)), foot.forward, foot.up)
        sole_rest = V((g["ankle"].x, g["ankle"].y, 0))
        ankle = foot.sole + R_foot @ (g["ankle"] - sole_rest)
        knee, reach = hinge_point(hip, ankle, g["thigh"], g["shin"], foot.knee)
        if (reach - ankle).length > .002:
            raise ValueError(f"Pierna {s} fuera de alcance por {(reach - ankle).length:.3f} m")
        axis = (ankle - hip).normalized()
        bend = knee - hip - axis * (knee - hip).dot(axis)
        bend = bend.normalized() if bend.length > 1e-6 else (foot.knee - axis * foot.knee.dot(axis)).normalized()
        h = bend.cross(axis).normalized()
        t_r = (g["knee"] - g["hip"]).normalized()
        s_r = (g["ankle"] - g["knee"]).normalized()
        axis_r = (g["ankle"] - g["hip"]).normalized()
        bend_r = V((0, -1, 0))
        bend_r = (bend_r - axis_r * bend_r.dot(axis_r)).normalized()
        h_r = bend_r.cross(axis_r).normalized()
        R_thigh = align(t_r, h_r, (knee - hip).normalized(), h)
        R_shin = align(s_r, h_r, (ankle - knee).normalized(), h)
        pelvis_rot = W["root"].to_3x3()
        tw = twist_angle(pelvis_rot.transposed() @ R_thigh, t_r)
        W[f"upperleg01.{s}"] = rigid(R_thigh @ rot(t_r, -tw * .5), g["hip"], hip)
        W[f"upperleg02.{s}"] = rigid(R_thigh, g["hip"], hip)
        shin_tw = twist_angle(R_foot @ R_shin.transposed(), (ankle - knee).normalized())
        W[f"lowerleg01.{s}"] = rigid(R_shin, g["knee"], knee)
        mid = self.head[f"lowerleg02.{s}"]
        W[f"lowerleg02.{s}"] = rigid(rot((ankle - knee), shin_tw * .5) @ R_shin, mid, W[f"lowerleg01.{s}"] @ mid)
        W[f"foot.{s}"] = rigid(R_foot, g["ankle"], ankle)
        if foot.toes:
            lateral = g["forward"].cross(V((0, 0, 1))).normalized()
            for name in self.head:
                if name.startswith("toe") and name.endswith("-1." + s):
                    pivot = self.head[name]
                    W[name] = W[f"foot.{s}"] @ rigid(rot(lateral, foot.toes), pivot, pivot)

    # ------------------------------------------------------------ conversión
    def world(self, W, name):
        """Transformación rígida efectiva de un hueso (hereda del ancestro con segmento)."""
        while name is not None:
            if name in W:
                return W[name]
            name = self.parent[name]
        return Matrix.Identity(4)

    def basis(self, W):
        """Matrices locales (pose basis) para todos los huesos con movimiento propio."""
        out = {}
        for name in self.rest:
            if name not in W and name != "root":
                continue
            W_b = self.world(W, name)
            W_p = self.world(W, self.parent[name])
            R_b = self.rest[name]
            out[name] = R_b.inverted() @ W_p.inverted() @ W_b @ R_b
        return out

    def joints(self, W):
        """Posiciones de articulaciones clave para verificar contactos."""
        pts = {}
        for name in ("upperarm01.L", "upperarm01.R", "lowerarm01.L", "lowerarm01.R", "wrist.L", "wrist.R",
                     "upperleg01.L", "upperleg01.R", "lowerleg01.L", "lowerleg01.R", "foot.L", "foot.R",
                     "head", "neck01", "spine01", "spine05", "finger3-1.L", "finger3-1.R"):
            pts[name] = self.world(W, name) @ self.head[name]
        return pts


def key_pose(rig, skeleton, poses, start=1):
    """Escribe todas las poses como curvas de animación (un fotograma por pose)."""
    action = bpy_action(rig)
    rig.animation_data_create()
    rig.animation_data.action = action
    ACTIVE_RIG[0] = rig
    channels = {}
    names = set()
    frames = []
    for pose in poses:
        frames.append(skeleton.basis(skeleton.solve(pose)))
        names.update(frames[-1])
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    for name in sorted(names):
        locs, quats = [], []
        prev = None
        for basis in frames:
            m = basis.get(name, Matrix.Identity(4))
            loc, q, _ = m.decompose()
            if prev is not None and prev.dot(q) < 0:
                q = -q
            prev = q
            locs.append(loc)
            quats.append(q)
        path_loc = f'pose.bones["{name}"].location'
        path_rot = f'pose.bones["{name}"].rotation_quaternion'
        for path, values, size in ((path_loc, locs, 3), (path_rot, quats, 4)):
            for i in range(size):
                curve = fcurve(action, path, i, name)
                curve.keyframe_points.add(len(values))
                co = []
                for k, v in enumerate(values):
                    co.extend((start + k, v[i]))
                curve.keyframe_points.foreach_set("co", co)
                curve.keyframe_points.foreach_set("interpolation", [1] * len(values))  # LINEAR
                curve.update()
    return action


def bpy_action(rig):
    import bpy
    return bpy.data.actions.new(rig.name + " · movimiento")


def fcurve(action, path, index, group):
    """Crea una F-Curve compatible con acciones por capas (Blender 4.4+) o clásicas."""
    if hasattr(action, "fcurve_ensure_for_datablock"):
        return action.fcurve_ensure_for_datablock(ACTIVE_RIG[0], path, index=index, group_name=group)
    return action.fcurves.new(path, index=index, action_group=group)


ACTIVE_RIG = [None]
