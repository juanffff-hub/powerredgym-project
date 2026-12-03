"""Biomecánica y equipo de las 15 demostraciones realistas.

Cada ejercicio construye su equipo y devuelve, para una cantidad de movimiento
a ∈ [0, 1], la pose completa del atleta y el estado del equipo. a = 0 es la
posición inicial y a = 1 el otro extremo del recorrido.
"""

import math

from mathutils import Matrix, Quaternion, Vector

import equipo as Q
from esqueleto import Foot, Hand, Pose, SIDES, align, euler, rot

V = Vector
X, Y, Z = V((1, 0, 0)), V((0, 1, 0)), V((0, 0, 1))


def ease(x):
    x = max(0., min(1., x))
    return x * x * (3 - 2 * x)


def ramp(x, a, b):
    return ease((x - a) / (b - a))


def mix(a, b, t):
    return a + (b - a) * t


def place(obj, loc, rotation=None, frame=None):
    obj.location = loc
    if rotation is not None:
        obj.rotation_mode = "QUATERNION"
        q = rotation.to_quaternion() if hasattr(rotation, "to_quaternion") else rotation
        q.make_compatible(obj.rotation_quaternion)
        obj.rotation_quaternion = q
    if frame is not None:
        obj.keyframe_insert("location", frame=frame)
        if rotation is not None:
            obj.keyframe_insert("rotation_quaternion", frame=frame)


class Exercise:
    title = variant = muscle = ""
    cues = ("", "", "")
    masks = ()
    timing = (26, 3, 33, 4)     # salida, pausa, regreso, pausa (fotogramas a ritmo normal)
    mode = "cycle"
    breath_pitch = .9
    camera = (52, 24, 50)       # azimut desde el frente (+ hacia la izquierda del atleta), elevación, lente
    walk = False

    def __init__(self, kit, sk):
        self.kit, self.sk, self.m = kit, sk, kit.m
        self.framing = []
        self.build()

    # --------------------------------------------------------- utilidades
    def stance(self, half=.14, toe_out=10., y=0., x=0., knee_out=.15, z=0.):
        feet = []
        for s, sign in SIDES:
            fwd = rot(Z, sign * toe_out) @ V((0, -1, 0))
            ank = self.sk.leg[s]["ankle"]
            feet.append(Foot(V((x + sign * half, y + ank.y, z)), fwd,
                             knee=(fwd + V((sign * knee_out, 0, 0))).normalized()))
        return tuple(feet)

    def foot_at(self, s, ankle, forward, up, knee, toes=0.):
        g = self.sk.leg[s]
        R = align(g["forward"], Z, forward, up)
        sole_rest = V((g["ankle"].x, g["ankle"].y, 0))
        return Foot(ankle - R @ (g["ankle"] - sole_rest), forward, up, knee, toes)

    def fit_hips(self, p, margin=.996):
        """Baja la cadera lo justo para que ambos pies alcancen su apoyo."""
        for _ in range(4):
            for (s, sign), f in zip(SIDES, p.feet):
                if f is None:
                    continue
                g = self.sk.leg[s]
                R = align(g["forward"], Z, f.forward, f.up)
                ankle = f.sole + R @ (g["ankle"] - V((g["ankle"].x, g["ankle"].y, 0)))
                hip = p.hips + p.pelvis @ V((sign * .11, 0, 0))
                reach = (g["thigh"] + g["shin"]) * margin
                if (ankle - hip).length > reach:
                    off = hip - p.hips
                    horiz = V((ankle.x - hip.x, ankle.y - hip.y, 0)).length
                    p.hips.z = ankle.z + math.sqrt(max(0, reach ** 2 - horiz ** 2)) - off.z - .001
        return p

    def solved(self, pose):
        hands, pose.hands = pose.hands, (None, None)
        W = self.sk.solve(pose)
        pose.hands = hands
        return W

    def shoulders(self, W):
        return [W[f"clavicle.{s}"] @ self.sk.arm[s]["shoulder"] for s, _ in SIDES]

    def chest_point(self, W, rest_point):
        return W["spine01"] @ rest_point

    def hand_offset(self, s, d, n, radius=.014, offset=None):
        a = self.sk.arm[s]
        d = d.normalized()
        n = (n - d * n.dot(d)).normalized()
        return d * (a["palm"] * .70) + n * (offset if offset is not None else radius + .020)

    def arm_reach(self, s, frac=.985):
        a = self.sk.arm[s]
        return (a["upper"] + a["fore"]) * frac

    def bench(self, top=.45, y0=-.42, y1=.78, width=.30):
        k = self.kit
        length = y1 - y0
        k.pad("Banco · tapizado", length, width, .065, (0, (y0 + y1) / 2, top - .077))
        k.beam("Banco · viga", (0, y0 + .05, top - .1), (0, y1 - .05, top - .1), .06, .08)
        for y in (y0 + .08, y1 - .08):
            k.beam("Banco · pata", (0, y, .04), (0, y, top - .1), .06, .06)
            k.beam("Banco · pie", (-.24, y, .03), (.24, y, .03), .06, .05)
            for sx in (-1, 1):
                k.box("Regatón de caucho", (.05, .07, .02), self.m.rubber, loc=(sx * .25, y, .01))
        k.box("Banco · placa roja", (.004, .18, .035), self.m.red, bevel=.001, loc=(.032, y0 + .3, top - .1))

    def uprights(self, y, z_hook, half=.56, face=-1, height=None):
        k = self.kit
        height = height or z_hook + .25
        for sx in (-1, 1):
            x = sx * half
            k.beam("Soporte · poste", (x, y, 0), (x, y, height), .06, .06)
            k.beam("Soporte · base", (x, y - .3, .03), (x, y + .3, .03), .07, .06)
            for z in [.2 + .065 * i for i in range(int((height - .3) / .065))]:
                k.box("Soporte · orificio", (.016, .002, .022), self.m.chrome, bevel=0, loc=(x, y + face * .031, z))
            k.box("Soporte · gancho J", (.065, .09, .02), self.m.red, bevel=.004, loc=(x, y + face * .055, z_hook - .02))
            k.box("Soporte · labio", (.065, .016, .06), self.m.red, bevel=.004, loc=(x, y + face * .095, z_hook + .01))
            k.box("Soporte · protector UHMW", (.06, .07, .006), self.m.rubber, bevel=.001,
                  loc=(x, y + face * .055, z_hook - .007))
        self.framing += [V((sx * half, y, height)) for sx in (-1, 1)]

    def barbell(self, plates=((.225, .045), (.225, .045)), grip_plates=False):
        self.bar = Q.barbell(self.kit, plates, grip_plates=grip_plates)
        return self.bar

    def key_bar(self, frame, center, axis=X):
        rotation = axis.to_track_quat("X", "Z")
        place(self.bar, center, rotation, frame)

    # --------------------------------------------------------- interfaz
    def build(self):
        pass

    def pose(self, a, rep):
        raise NotImplementedError

    def animate(self, frame, pose, a):
        pass

    def contraction(self, a):
        return a


# =================================================================== PECHO

class PressBanca(Exercise):
    title, variant, muscle = "PRESS BANCA", "Banco plano con barra", "PECTORAL MAYOR"
    cues = ("Apoya los pies en el suelo.", "Baja la barra hacia el pecho.", "Empuja hacia los hombros.")
    masks = ("pectoral", "deltoide_anterior", "triceps")
    timing = (32, 4, 20, 10)
    camera = (38, 34, 50)
    top = .45

    def build(self):
        self.bench(self.top, -.42, .80)
        self.uprights(.70, 1.09, .58, face=-1, height=1.25)
        self.barbell()
        self.hips = V((0, 0, self.top + .122))

    def body(self, a):
        p = Pose(hips=self.hips.copy(), pelvis=euler(pitch=-90), chest=euler(pitch=-9 - 2 * a),
                 head=euler(pitch=8), clavicles=((-4, -8), (-4, -8)))
        feet = []
        for s, sign in SIDES:
            fwd = rot(Z, sign * 16) @ V((0, -1, 0))
            feet.append(Foot(V((sign * .31, -.53, 0)), fwd, knee=V((sign * .45, -.2, 1)).normalized()))
        p.feet = tuple(feet)
        return p

    def pose(self, a, rep):
        p = self.body(a)
        W = self.solved(p)
        sh = self.shoulders(W)
        d = V((0, .42, .9)).normalized()
        n = V((0, -.9, .42)).normalized()
        half = .405
        off = self.hand_offset("L", d, n)
        dx = half - abs(sh[0].x) + off.x
        reach = self.arm_reach("L", .975)
        z_lock = sh[0].z + math.sqrt(max(.01, reach ** 2 - dx ** 2)) + off.z
        y_lock = sh[0].y - off.y
        chest = self.chest_point(W, V((0, -.155, 1.295)))
        y_bot, z_bot = chest.y, chest.z + .020
        t = ease(a)
        bar = V((0, mix(y_lock, y_bot, t ** .85), mix(z_lock, z_bot, t)))
        hands = []
        for s, sign in SIDES:
            hands.append(Hand(bar + V((sign * half, 0, 0)), d, n,
                              elbow=V((sign, mix(-.1, -.55, t), mix(-.15, -.5, t))).normalized()))
        p.hands = tuple(hands)
        p.props = {"bar": bar}
        self.framing_points = [bar + V((s * 1.1, 0, 0)) for s in (-1, 1)]
        return p

    def animate(self, frame, pose, a):
        self.key_bar(frame, pose.props["bar"])


class PressInclinado(PressBanca):
    title, variant = "PRESS INCLINADO", "Banco inclinado con barra"
    cues = ("Apoya los pies y la espalda.", "Baja hacia la parte alta del pecho.", "Empuja hacia arriba con control.")
    timing = (32, 3, 21, 10)
    camera = (56, 16, 46)
    incline = 40.

    def build(self):
        k = self.kit
        base = V((0, -.096, .437))
        back_len = .87
        R = rot(X, self.incline)
        axis, normal = R @ Y, R @ Z
        k.pad("Banco inclinado · respaldo largo", back_len, .292, .052,
              base + axis * (back_len / 2) - normal * .064, pitch=self.incline)
        k.pad("Banco inclinado · asiento angosto", .265, .28, .054,
              (0, -.225, .398), pitch=-18)
        # El banco rojo se apoya en una base negra unida a los postes de la barra.
        low, high = base - normal * .102, base + axis * .78 - normal * .092
        k.beam("Banco · larguero rojo inclinado", low, high, .082, .068, self.m.red)
        k.beam("Banco · bastidor rojo inferior", (0, -.22, .09), (0, .65, .09), .086, .069, self.m.red)
        for mount in (low + axis * .11, high - axis * .14):
            k.beam("Banco · montante rojo", (0, mount.y + .035, .095), mount, .071, .060, self.m.red)
        k.beam("Banco · soporte rojo del asiento", (0, -.54, .11), (0, -.215, .39), .065, .06, self.m.red)
        k.beam("Banco · pie delantero rojo", (-.22, -.54, .063), (.22, -.54, .063), .070, .052, self.m.red)
        k.rod("Banco · pasador del asiento", (-.055, -.47, .224), (.056, -.47, .224), .012, self.m.steel)
        self.uprights(.68, 1.49, .611, face=-1, height=1.72)
        k.beam("Bastidor · travesaño negro", (-.61, .67, .34), (.61, .67, .34), .08, .075)
        for sign in (-1, 1):
            k.beam("Bastidor · refuerzo", (sign * .61, .94, .06), (sign * .61, .68, .58), .065, .068)
        self.barbell(((.225, .042),), grip_plates=True)
        self.hips = base + axis * .099 + normal * .103

    def body(self, a):
        pitch = self.incline - 90
        p = Pose(hips=self.hips.copy(), pelvis=euler(pitch=pitch), chest=euler(pitch=-1 - 2 * a), head=euler(pitch=6),
                 clavicles=((-3, -7), (-3, -7)))
        feet = []
        for s, sign in SIDES:
            fwd = rot(Z, sign * 14) @ V((0, -1, 0))
            feet.append(Foot(V((sign * .30, -.62, 0)), fwd, knee=V((sign * .35, -1, .3)).normalized()))
        p.feet = tuple(feet)
        return p

    def pose(self, a, rep):
        p = self.body(a)
        W = self.solved(p)
        sh = self.shoulders(W)
        d = V((0, .40, .92)).normalized()
        n = V((0, -.92, .40)).normalized()
        half = .40
        off = self.hand_offset("L", d, n)
        dx = half - abs(sh[0].x)
        reach = self.arm_reach("L", .975)
        z_lock = sh[0].z + math.sqrt(max(.01, reach ** 2 - dx ** 2)) + off.z
        chest = self.chest_point(W, V((0, -.14, 1.375)))
        normal = W["spine01"].to_3x3() @ V((0, -1, 0))
        bottom = chest + normal * .022
        t = ease(a)
        y_lock = mix(sh[0].y, bottom.y, .55) - off.y
        bar = V((0, mix(y_lock, bottom.y, t), mix(z_lock, bottom.z, t)))
        p.hands = tuple(Hand(bar + V((sign * half, 0, 0)), d, n,
                             elbow=V((sign, mix(-.05, -.45, t), -.4)).normalized()) for s, sign in SIDES)
        p.props = {"bar": bar}
        return p


class Apertura(Exercise):
    title, variant, muscle = "APERTURA CON POLEAS", "De pie · poleas a la altura del pecho", "PECTORAL MAYOR"
    cues = ("Ajusta las poleas y adelanta un pie.", "Junta los agarres en arco al frente.",
            "Abre despacio con los codos flexionados.")
    masks = ("pectoral", "deltoide_anterior")
    camera = (24, 14, 40)

    def build(self):
        k = self.kit
        self.towers = []
        self.cables, self.handles = [], []
        self.outlets = []
        span = 1.32
        for sign in (1, -1):
            x = sign * span
            root, moving = Q.weight_stack(k, "Torre de poleas", x, .30, 2.15, yaw=0)
            self.towers.append((moving, moving.location.copy()))
            k.beam("Columna de ajuste", (x - sign * .30, .30, .1), (x - sign * .30, .30, 2.1), .06, .06, self.m.steel)
            outlet = V((x - sign * .30, .22, 1.38))
            k.box("Carro de polea", (.12, .12, .16), self.m.red, bevel=.008, loc=outlet + V((0, .05, 0)))
            Q.pulley(k, "Polea de salida", outlet, axis="Z")
            self.outlets.append(outlet)
            h = k.empty("Estribo D")
            grip = k.rod("Estribo · empuñadura", (0, 0, -.06), (0, 0, .06), .0165, self.m.rubber)
            Q.attach(grip, h)
            for sz in (-1, 1):
                Q.attach(k.rod("Estribo · marco", (0, 0, sz * .065), (.075, 0, sz * .02), .006, self.m.steel), h)
            Q.attach(k.box("Estribo · anilla", (.02, .012, .03), self.m.steel, loc=(.085, 0, 0)), h)
            self.handles.append(h)
            self.cables.append(Q.cable(k, "Cable", [outlet, outlet + V((0, -.1, 0))]))
        k.beam("Crossover · travesaño", (-span, .30, 2.15), (span, .30, 2.15), .08, .1)
        self.framing += [V((s * span, .3, 2.2)) for s in (-1, 1)]

    def pose(self, a, rep):
        p = Pose(hips=V((0, .02, .955)), pelvis=euler(pitch=10), chest=euler(pitch=6), head=euler(pitch=-8),
                 clavicles=((0, mix(-10, 8, a)), (0, mix(-10, 8, a))))
        feet = []
        for (s, sign), dy in zip(SIDES, (-.30, .26)):
            fwd = rot(Z, sign * 8) @ V((0, -1, 0))
            ank = self.sk.leg[s]["ankle"]
            heel = 18. if dy > 0 else 0.
            if dy > 0:
                f = self.foot_at(s, V((sign * .13, dy + ank.y + .02, .14)), fwd,
                                 rot(V((1, 0, 0)), -heel) @ Z, (fwd + V((sign * .1, 0, 0))).normalized(), toes=heel)
                feet.append(f)
            else:
                feet.append(Foot(V((sign * .13, dy + ank.y, 0)), fwd, knee=(fwd + V((sign * .12, 0, 0))).normalized()))
        p.feet = tuple(feet)
        self.fit_hips(p, .985)
        W = self.solved(p)
        sh = self.shoulders(W)
        t = ease(a)
        hands = []
        grips = []
        for (s, sign), S in zip(SIDES, sh):
            ang = math.radians(mix(-6, 102, t))
            out = rot(Z, -sign * math.degrees(ang)) @ V((sign, 0, 0))
            out = (out + V((0, 0, -.12))).normalized()
            grip = S + out * .575 + V((0, 0, -.06))
            d = (out + V((0, 0, .05))).normalized()
            n = rot(Z, -sign * math.degrees(ang)) @ V((0, -1, 0))
            hands.append(Hand(grip, d, n, elbow=(V((0, .9, -.4)) + out * .0).normalized(), radius=.0165))
            grips.append(grip)
        p.hands = tuple(hands)
        p.props = {"grips": grips, "d": [h.fingers for h in hands], "n": [h.palm for h in hands]}
        return p

    def animate(self, frame, pose, a):
        for i, (h, cab, outlet) in enumerate(zip(self.handles, self.cables, self.outlets)):
            grip = pose.props["grips"][i]
            d, n = pose.props["d"][i], pose.props["n"][i]
            axis = d.cross(n).normalized()
            pull = (outlet - grip).normalized()
            xdir = (pull - axis * pull.dot(axis)).normalized()
            R = Matrix((xdir, axis.cross(xdir), axis)).transposed()
            place(h, grip, R, frame)
            Q.set_cable(cab, [outlet, grip + R @ V((.09, 0, 0))], frame)
            moving, home = self.towers[i]
            moving.location = home + V((0, 0, .06 + .5 * ((outlet - grip).length - .55)))
            moving.keyframe_insert("location", frame=frame)


# =================================================================== PIERNA

class Sentadilla(Exercise):
    title, variant, muscle = "SENTADILLA LIBRE", "Barra sobre la espalda alta", "CUÁDRICEPS Y GLÚTEOS"
    cues = ("Apoya el pie completo.", "Flexiona rodillas y caderas.", "Empuja el suelo para subir.")
    masks = ("cuadriceps", "gluteo")
    timing = (35, 3, 24, 4)
    camera = (49, 12, 45)

    def build(self):
        self.uprights(1.0, 1.36, .62, face=-1, height=1.7)
        self.barbell(((.225, .045), (.225, .045), (.17, .03)))

    def pose(self, a, rep):
        t = ease(a)
        pitch = mix(5, 32, t)
        p = Pose(hips=V((0, 0, mix(.983, .542, t))), pelvis=euler(pitch=pitch),
                 head=euler(pitch=-pitch * .38), clavicles=((-2, -5),) * 2)
        # El eje queda encima del mediopié y descansa sobre el trapecio alto.
        trap = V((0, .084, 1.491))
        mid_foot = self.sk.leg["L"]["ankle"].y - .069
        p.hips.y += mid_foot - self.chest_point(self.solved(p), trap).y
        p.feet = self.stance(.176, 19, knee_out=0., z=.007)
        self.fit_hips(p, .999)
        W = self.solved(p)
        R = W["spine01"].to_3x3()
        bar = self.chest_point(W, trap)
        up, back = R @ Z, R @ Y
        d = (up - back * .19).normalized()
        n = X.cross(d)
        p.hands = tuple(Hand(bar + X * (sign * .327), d, n,
                             elbow=back * .52 - up * .81 + X * (sign * .65),
                             upper_twist_limit=30)
                        for _, sign in SIDES)
        p.props = {"bar": bar}
        return p

    def animate(self, frame, pose, a):
        self.key_bar(frame, pose.props["bar"])


class PesoMuerto(Exercise):
    title, variant, muscle = "PESO MUERTO", "Convencional · agarre supino", "CADENA POSTERIOR"
    cues = ("Palmas al frente y brazos extendidos.", "Extiende caderas y rodillas.", "Lleva la cadera atrás al bajar.")
    masks = ("gluteo", "isquiotibiales", "lumbar", "espalda_alta", "trapecio")
    timing = (24, 4, 34, 4)
    camera = (68, 10, 45)

    def build(self):
        self.barbell(((.225, .045), (.225, .045)))
        Q.floor_mat(self.kit, V((0, -.05, 0)), (2.4, 1.2, .012))

    def contraction(self, a):
        return a

    def pose(self, a, rep):
        t = ease(a)
        pitch = mix(61, 0, t ** 1.67)
        p = Pose(hips=V((0, mix(.36, .059, t ** 2.1), 0)), pelvis=euler(pitch=pitch),
                 head=euler(pitch=-pitch * .24), clavicles=((1, 3),) * 2)
        # Los discos apoyan en la plataforma y la barra se desplaza por delante de las piernas.
        drift = mix(.105, .146, ramp(t, .12, .75))
        bar = V((0, self.sk.leg["L"]["ankle"].y - drift, mix(.237, .849, t)))
        d, n = -Z, -Y
        half = .272
        off = self.hand_offset("L", d, n)
        shoulder = self.shoulders(self.solved(p))[0]
        dx, dy = half - shoulder.x, bar.y - off.y - shoulder.y
        reach = self.arm_reach("L", .999)
        drop = math.sqrt(reach ** 2 - dx ** 2 - dy ** 2)
        p.hips.z = bar.z - off.z + drop - shoulder.z
        p.feet = self.stance(.132, 9, knee_out=.05, z=.012)
        free_height = p.hips.z
        self.fit_hips(p, .999)
        bar.z += p.hips.z - free_height
        p.hands = tuple(Hand(bar + X * (sign * half), d, n,
                             elbow=V((sign * .4, .85, -.08)),
                             upper_twist_limit=35) for _, sign in SIDES)
        p.props = {"bar": bar}
        return p

    def animate(self, frame, pose, a):
        self.key_bar(frame, pose.props["bar"])


class PrensaPierna(Exercise):
    title, variant, muscle = "PRENSA DE PIERNA", "Trineo inclinado · plataforma", "CUÁDRICEPS Y GLÚTEOS"
    cues = ("Apoya espalda, cadera y pies.", "Empuja con toda la planta.", "Flexiona sin despegar la cadera.")
    masks = ("cuadriceps", "gluteo")
    camera = (-83, 35, 43)
    rail = V((0, -math.cos(math.radians(45)), math.sin(math.radians(45))))
    up_plate = V((0, math.cos(math.radians(45)), math.sin(math.radians(45))))
    recline = -58.

    def pad_at(self, name, surface, normal, along, length, width, thick=.075):
        root = self.kit.pad(name, length, width, thick, (0, 0, 0))
        z = normal.normalized()
        y = (along - z * along.dot(z)).normalized()
        R = Matrix((z.cross(y), y, z)).transposed()
        root.matrix_world = Matrix.Translation(surface - z * (thick + .012)) @ R.to_4x4()
        return root

    def build(self):
        k = self.kit
        self.hips = V((0, .30, .60))
        P = euler(pitch=self.recline)
        torso = P @ Z
        back_n = P @ Y
        self.pad_at("Prensa · respaldo", self.hips + torso * .36 + back_n * .108, -back_n, torso, .78, .46)
        seat_n = (P @ Z * .35 + Z).normalized()
        self.pad_at("Prensa · asiento", self.hips + P @ V((0, .02, 0)) - seat_n * .062 + V((0, -.04, 0)), seat_n,
                    V((0, -1, 0)), .40, .46)
        k.beam("Prensa · bastidor del asiento", (0, .05, .06), (0, 1.05, .06), .12, .08)
        k.beam("Prensa · soporte rojo del asiento", (0, .32, .06), self.hips - seat_n * .2, .10, .095, self.m.red)
        k.beam("Prensa · montante rojo ajustable", (0, .93, .07), self.hips + torso * .49 + back_n * .18,
               .087, .093, self.m.red)
        k.beam("Prensa · refuerzo rojo bajo respaldo", self.hips + torso * .11 + back_n * .15,
               self.hips + torso * .61 + back_n * .15, .084, .06, self.m.red)
        k.rod("Prensa · pasador del respaldo", (-.055, .83, .219), (.065, .83, .219), .014, self.m.steel)
        # Trayectoria de la plataforma: centros sobre la recta de 45° que parte de la cadera.
        self.path0 = self.hips + V((0, 0, -.03))
        rail_off = self.rail * .11 - self.up_plate * .165
        for sx in (-1, 1):
            a0 = self.path0 + self.rail * .18 + rail_off + V((sx * .375, 0, 0))
            a1 = self.path0 + self.rail * 1.72 + rail_off + V((sx * .375, 0, 0))
            k.beam("Prensa · larguero diagonal negro", a0, a1, .095, .105)
            k.rod("Prensa · guía cromada del trineo", a0 + self.up_plate * .058,
                  a1 + self.up_plate * .058, .021, self.m.chrome)
            k.beam("Prensa · columna", (a1.x, a1.y, 0), a1, .09, .09)
            k.beam("Prensa · pata baja", (a0.x, a0.y, 0), a0, .09, .09)
            k.beam("Prensa · larguero inferior", (sx * .375, 1.0, .05), (sx * .375, a1.y - .14, .05), .11, .09)
            k.rod("Prensa · asidero", (sx * .31, self.hips.y + .12, self.hips.z - .05),
                  (sx * .31, self.hips.y - .16, self.hips.z - .05), .016, self.m.rubber)
            k.beam("Prensa · brazo del asidero", (sx * .31, self.hips.y + .12, self.hips.z - .05),
                   (sx * .31, self.hips.y + .12, .08), .035, .035)
            latch_grip = V((sx * .35, self.hips.y - .045, self.hips.z - .025))
            elbow = a0 + self.rail * .47 + self.up_plate * .09 + V((sx * .045, 0, 0))
            latch = a0 + self.rail * .76 + self.up_plate * .12 + V((sx * .045, 0, 0))
            k.rod("Prensa · palanca roja del seguro", latch_grip, elbow, .017, self.m.red)
            k.rod("Prensa · gancho rojo del seguro", elbow, latch, .017, self.m.red)
            k.rod("Prensa · empuñadura del seguro", latch_grip + V((0, .13, .018)), latch_grip, .022, self.m.rubber)
            k.rod("Prensa · casquillo del seguro", latch_grip + V((0, .127, .016)),
                  latch_grip + V((0, .146, .020)), .022, self.m.steel)
        self.sled = k.empty("Prensa · trineo")
        parts = [k.box("Prensa · plataforma ancha", (.842, .62, .045), self.m.paint, bevel=.009, loc=(0, 0, -.023))]
        for i in range(6):
            parts.append(k.box("Plataforma · banda estriada", (.808, .055, .007), self.m.iron, bevel=.002,
                               loc=(0, -.255 + i * .102, .003)))
        for sx in (-1, 1):
            parts.append(k.box("Trineo · carro negro", (.106, .40, .096), self.m.paint, loc=(sx * .375, .11, -.117)))
            parts.append(k.beam("Trineo · brazo de carga", (sx * .34, .078, -.11), (sx * .52, .078, -.11), .080, .080))
            horn_z = -.11
            parts.append(k.rod("Trineo · cuerno de carga cromado", (sx * .47, .078, horn_z),
                               (sx * .72, .078, horn_z), .025, self.m.chrome))
            for j in range(2):
                pl = Q.grip_plate(k, "Disco de la prensa", .219, .042)
                pl.location = (sx * (.52 + j * .046), .078, horn_z)
                parts.append(pl)
        for o in parts:
            Q.attach(o, self.sled)
        self.framing += [self.path0 + self.rail * 1.75 + V((sx * .42, -.07, .22))
                         for sx in (-1, 1)]
        self.framing.append(V((0, 1.09, .09)))

    def pose(self, a, rep):
        t = ease(a)
        p = Pose(hips=self.hips.copy(), pelvis=euler(pitch=self.recline), chest=euler(pitch=-3),
                 head=euler(pitch=mix(26, 30, t)), clavicles=((0, 0), (0, 0)))
        up = -self.rail
        target = mix(.84, .575, t)
        lo, hi = .2, 1.6
        for _ in range(40):
            s_mid = (lo + hi) / 2
            center = self.path0 + self.rail * s_mid
            feet, dist = [], 0
            for s, sign in SIDES:
                fwd = (rot(up, -sign * 12) @ self.up_plate).normalized()
                sole = center + V((sign * .15, 0, 0)) - self.up_plate * .02
                gL = self.sk.leg[s]
                R = align(gL["forward"], Z, fwd, up)
                ankle = sole + R @ (gL["ankle"] - V((gL["ankle"].x, gL["ankle"].y, 0)))
                dist = (ankle - (self.hips + euler(pitch=self.recline) @ V((sign * .11, 0, 0)))).length
                feet.append(Foot(sole, fwd, up, knee=(self.up_plate + V((sign * .35, 0, 0))).normalized()))
            if dist > target:
                hi = s_mid
            else:
                lo = s_mid
        p.feet = tuple(feet)
        hands = []
        for s, sign in SIDES:
            grip = V((sign * .31, self.hips.y - .04, self.hips.z - .05))
            hands.append(Hand(grip, V((0, -.25, -1)), V((-sign, 0, .1)), elbow=V((sign * .4, .8, -.3)).normalized(),
                              radius=.016))
        p.hands = tuple(hands)
        p.props = {"sled": center}
        return p

    def animate(self, frame, pose, a):
        R = Matrix.Rotation(math.radians(-135), 3, "X")
        place(self.sled, pose.props["sled"], R, frame)


class ExtensionPierna(Exercise):
    title, variant, muscle = "EXTENSIÓN DE PIERNA", "Máquina · rodillo en las tibias", "CUÁDRICEPS"
    cues = ("Alinea la rodilla con el eje.", "Extiende sin despegar la cadera.", "Baja sin soltar el peso.")
    masks = ("cuadriceps",)
    camera = (72, 12, 45)

    def build(self):
        k = self.kit
        self.seat_top = .50
        self.hips = V((0, .05, self.seat_top + .086))
        k.pad("Extensión · asiento", .46, .42, .075, (0, .00, self.seat_top - .087))
        back = k.pad("Extensión · respaldo", .62, .40, .075, (0, .335, self.seat_top + .28))
        back.rotation_euler.x = math.radians(102)
        k.beam("Extensión · columna", (0, .05, .08), (0, .05, self.seat_top - .1), .09, .09)
        k.beam("Extensión · bastidor", (0, -.3, .06), (0, .75, .06), .1, .08)
        k.beam("Extensión · soporte respaldo", (0, .44, .06), (0, .44, self.seat_top + .3), .07, .07)
        root, self.stack = Q.weight_stack(k, "Torre de placas", -.75, .45, 1.45, plates=12, moving_from=8)
        self.stack_home = self.stack.location.copy()
        for sx in (-1, 1):
            k.rod("Extensión · asidero", (sx * .29, .22, self.seat_top + .04), (sx * .29, -.12, self.seat_top + .04),
                  .016, self.m.rubber)
            k.beam("Extensión · soporte asidero", (sx * .29, .1, self.seat_top + .04), (sx * .29, .1, .1), .03, .03)
        self.lever = k.empty("Extensión · palanca")
        self.knee_pivot = None
        self.framing += [V((-.75, .45, 1.5))]

    def legs(self, a):
        t = ease(a)
        phi = mix(-4., 78., t)
        p = Pose(hips=self.hips.copy(), pelvis=euler(pitch=-6), chest=euler(pitch=-4), head=euler(pitch=-6))
        feet = []
        knees = []
        for s, sign in SIDES:
            g = self.sk.leg[s]
            hip = self.hips + V((sign * .11, 0, 0))
            knee = hip + V((sign * .018, -math.sqrt(g["thigh"] ** 2 - .018 ** 2 - .02 ** 2), .02))
            R = Matrix.Rotation(math.radians(-phi), 3, "X")
            ankle = knee + R @ V((0, 0, -g["shin"]))
            fwd = (Matrix.Rotation(math.radians(-phi - 12), 3, "X") @ V((0, -1, 0))).normalized()
            upv = (Matrix.Rotation(math.radians(-phi - 12), 3, "X") @ Z).normalized()
            feet.append(self.foot_at(s, ankle, fwd, upv, V((0, -1, .2)).normalized()))
            knees.append(knee)
        p.feet = tuple(feet)
        return p, knees, phi

    def pose(self, a, rep):
        p, knees, phi = self.legs(a)
        self.knee_pivot = (knees[0] + knees[1]) / 2
        hands = tuple(Hand(V((sign * .29, .05, self.seat_top + .04)), V((sign * .3, -.2, -1)), V((-sign * .2, 0, -1)),
                           elbow=V((sign * .3, 1, 0)).normalized(), radius=.016) for s, sign in SIDES)
        p.hands = hands
        p.props = {"phi": phi, "knee": self.knee_pivot}
        return p

    def build_lever(self, knee):
        k = self.kit
        piv = V((-.30, knee.y, knee.z))
        self.pivot = piv
        lever = self.lever
        lever.location = piv
        parts = [k.revolve("Palanca · eje", [(0, -.04), (.05, -.04), (.05, .04), (0, .04)], self.m.red, 32, "X")]
        parts[0].location = piv
        arm_len = self.sk.leg["L"]["shin"] * .79
        parts.append(k.beam("Palanca · brazo", piv, piv + V((0, 0, -arm_len)), .05, .04, self.m.red))
        parts.append(k.beam("Palanca · travesaño", piv + V((0, -.09, -arm_len)), piv + V((.36, -.09, -arm_len)), .035, .035))
        roller = k.revolve("Rodillo tibial", [(0, -.24), (.055, -.24), (.058, -.23), (.058, .23), (.055, .24), (0, .24)],
                           self.m.vinyl, 40, "X")
        roller.location = piv + V((.30, -.075, -arm_len))
        parts.append(roller)
        k.revolve("Pivote fijo", [(0, -.05), (.03, -.05), (.03, .05), (0, .05)], self.m.steel, 24, "X").location = piv - V((.05, 0, 0))
        for o in parts:
            Q.attach(o, lever)

    def animate(self, frame, pose, a):
        if not self.lever.children:
            self.build_lever(pose.props["knee"])
        R = Matrix.Rotation(math.radians(-pose.props["phi"]), 3, "X")
        place(self.lever, self.pivot, R, frame)
        self.stack.location = self.stack_home + V((0, 0, .16 * ease(a)))
        self.stack.keyframe_insert("location", frame=frame)


class Zancada(Exercise):
    title, variant, muscle = "ZANCADA CAMINANDO", "Desplazamiento · dos mancuernas", "GLÚTEOS Y CUÁDRICEPS"
    cues = ("Da un paso y planta el pie delantero.", "Baja la rodilla de atrás con control.", "Sube y avanza con el otro pie.")
    masks = ("gluteo", "cuadriceps")
    timing = (66, 0, 0, 0)
    mode = "walk"
    walk = True
    camera = (64, 10, 45)
    stride = .74

    def build(self):
        self.bells = [Q.dumbbell(self.kit, "Mancuerna") for _ in SIDES]

    def pose(self, a, step):
        stride = self.stride
        leader = step % 2
        swing = ramp(a, 0, .26)
        drop = ramp(a, .22, .52)
        rise = ramp(a, .56, .84)
        follow = ramp(a, .72, 1)
        depth = drop * (1 - rise)
        base_y = -stride * step
        feet = []
        ankles = []
        for i, (s, sign) in enumerate(SIDES):
            front = i == leader
            travel = swing if front else follow
            g = self.sk.leg[s]
            y = base_y - stride * travel + g["ankle"].y
            lift = .11 * math.sin(math.pi * travel)
            heel = 0. if front else 52. * (swing * (1 - follow))
            heel = max(heel, 0)
            fwd = rot(Z, sign * 6) @ V((0, -1, 0))
            if heel > .5:
                ball = V((sign * .13, y - .13, lift))
                R = rot(fwd.cross(Z), -heel)
                up = R @ Z
                f = fwd
                fwd2 = R @ fwd
                ankle_rest = g["ankle"] - V((g["ankle"].x, g["ankle"].y, 0))
                sole = ball - fwd2 * .13 + V((0, 0, 0))
                feet.append(Foot(sole + V((0, 0, .0)), fwd2, up, knee=(fwd + V((sign * .1, 0, 0))).normalized(), toes=heel))
            else:
                feet.append(Foot(V((sign * .13, y, lift)), fwd, knee=(fwd + V((sign * .1, 0, 0))).normalized()))
        mid = (feet[0].sole.y + feet[1].sole.y) / 2
        hips = V((0, mid + .03 * depth, .955 - .40 * depth - .03 * swing * (1 - rise)))
        p = Pose(hips=hips, pelvis=euler(pitch=4 + 4 * depth), chest=euler(pitch=2 + 3 * depth), head=euler(pitch=-6),
                 feet=tuple(feet), clavicles=((-5, -4), (-5, -4)))
        # Limitar la altura de la cadera al alcance de ambas piernas.
        for _ in range(3):
            ok = True
            for (s, sign), f in zip(SIDES, p.feet):
                g = self.sk.leg[s]
                R = align(g["forward"], Z, f.forward, f.up)
                ankle = f.sole + R @ (g["ankle"] - V((g["ankle"].x, g["ankle"].y, 0)))
                hip = p.hips + V((sign * .11, 0, 0))
                reach = (g["thigh"] + g["shin"]) * .995
                dist = (ankle - hip).length
                if dist > reach:
                    ok = False
                    horiz = V((ankle.x - hip.x, ankle.y - hip.y, 0)).length
                    p.hips.z = ankle.z + math.sqrt(max(0, reach ** 2 - horiz ** 2)) - .001
            if ok:
                break
        W = self.solved(p)
        sh = self.shoulders(W)
        hands = []
        grips = []
        for (s, sign), S in zip(SIDES, sh):
            swing_arm = .03 * math.sin(math.tau * a + (0 if sign > 0 else math.pi))
            d = V((sign * .06, swing_arm, -1)).normalized()
            n = V((-sign, 0, 0))
            reach = self.arm_reach(s, .975)
            wrist = S + d * reach
            grip = wrist + self.hand_offset(s, d, n, .0165)
            hands.append(Hand(grip, d, n, elbow=V((sign * .2, 1, 0)).normalized(), radius=.0165))
            grips.append(grip)
        p.hands = tuple(hands)
        p.props = {"grips": grips, "axes": [h.fingers.cross(h.palm).normalized() for h in hands]}
        return p

    def animate(self, frame, pose, a):
        for bell, grip, axis in zip(self.bells, pose.props["grips"], pose.props["axes"]):
            place(bell, grip, axis.to_track_quat("X", "Z"), frame)


# =================================================================== HOMBRO Y BRAZO

class _Raise(Exercise):
    timing = (26, 4, 32, 4)
    end_dir = None

    def build(self):
        self.bells = [Q.dumbbell(self.kit, "Mancuerna", head=.055, handle=.13) for _ in SIDES]

    def pose(self, a, rep):
        t = ease(a)
        p = Pose(hips=V((0, .01, .962)), pelvis=euler(pitch=3), chest=euler(pitch=1 - 2 * t), head=euler(pitch=-3),
                 feet=self.stance(.14, 9), clavicles=((mix(-2, 6, t), 0), (mix(-2, 6, t), 0)))
        W = self.solved(p)
        sh = self.shoulders(W)
        hands, grips = [], []
        for (s, sign), S in zip(SIDES, sh):
            arm = self.sk.arm[s]
            down = V((sign * .10, -.05, -1)).normalized()
            end = self.end(sign)
            axis = down.cross(end).normalized()
            R = rot(axis, math.degrees(down.angle(end)) * t)
            bend = math.radians(16)
            back = self.elbow_dir(sign)
            back = (back - down * back.dot(down)).normalized()
            u0 = (down * math.cos(bend * .45) + back * math.sin(bend * .45)).normalized()
            E0 = S + u0 * arm["upper"]
            f0 = (down * math.cos(bend * .55) - back * math.sin(bend * .55)).normalized()
            W0 = E0 + f0 * arm["fore"]
            n0 = self.palm(sign, f0)
            d = R @ f0
            n = R @ n0
            wrist = S + R @ (W0 - S)
            grip = wrist + self.hand_offset(s, d, n, .0165)
            hands.append(Hand(grip, d, n, elbow=R @ back, radius=.0165))
            grips.append(grip)
        p.hands = tuple(hands)
        p.props = {"grips": grips, "axes": [h.fingers.cross((h.palm - h.fingers * h.palm.dot(h.fingers)).normalized())
                                            for h in hands]}
        return p

    def animate(self, frame, pose, a):
        for bell, grip, axis in zip(self.bells, pose.props["grips"], pose.props["axes"]):
            place(bell, grip, axis.normalized().to_track_quat("X", "Z"), frame)


class ElevacionLateral(_Raise):
    title, variant, muscle = "ELEVACIÓN LATERAL", "De pie · dos mancuernas", "DELTOIDES LATERALES"
    cues = ("Codos ligeramente flexionados.", "Abre hasta la altura del hombro.", "Desciende sin balancear el torso.")
    masks = ("deltoide_lateral",)
    camera = (8, 8, 50)

    def end(self, sign):
        return V((sign, -.38, .02)).normalized()

    def elbow_dir(self, sign):
        return V((sign * .4, 1, 0))

    def palm(self, sign, f):
        return V((-sign, -.15, 0))


class ElevacionFrontal(_Raise):
    title, variant, muscle = "ELEVACIÓN FRONTAL", "De pie · dos mancuernas", "DELTOIDES ANTERIORES"
    cues = ("Empieza con las pesas abajo.", "Eleva al frente hasta los hombros.", "Baja con el torso firme.")
    masks = ("deltoide_anterior",)
    camera = (62, 10, 50)

    def end(self, sign):
        return V((sign * .16, -1, .03)).normalized()

    def elbow_dir(self, sign):
        return V((sign, .5, 0))

    def palm(self, sign, f):
        return V((0, 1, 0))


class CopaTriceps(Exercise):
    title, variant, muscle = "COPA DE TRÍCEPS", "Sentado · una mancuerna", "TRÍCEPS"
    cues = ("Sujeta la mancuerna con las dos manos.", "Flexiona sin abrir los codos.", "Extiende los brazos por encima.")
    masks = ("triceps",)
    timing = (31, 3, 25, 7)
    camera = (79, 10, 50)

    def build(self):
        k = self.kit
        self.seat_top = .47
        k.pad("Banco · asiento", .40, .32, .07, (0, .02, self.seat_top - .082))
        back = k.pad("Banco · respaldo", .42, .30, .07, (0, .21, self.seat_top + .22))
        back.rotation_euler.x = math.radians(84)
        k.beam("Banco · viga", (0, -.3, .07), (0, .55, .07), .07, .07)
        k.beam("Banco · columna", (0, .05, .07), (0, .05, self.seat_top - .1), .06, .06)
        k.beam("Banco · soporte del respaldo", (0, .36, .07), (0, .30, self.seat_top + .2), .06, .06)
        for y in (-.26, .5):
            k.beam("Banco · pie", (-.25, y, .03), (.25, y, .03), .07, .05)
        self.bell = Q.dumbbell(k, "Mancuerna", head=.069, handle=.135)
        self.hips = V((0, .03, self.seat_top + .098))

    def contraction(self, a):
        return 1 - a

    def pose(self, a, rep):
        # a = 0 brazos extendidos arriba · a = 1 mancuerna detrás de la cabeza.
        t = ease(a)
        theta = math.radians(mix(1., 109., t))
        p = Pose(hips=self.hips.copy(), pelvis=euler(pitch=-2), chest=euler(pitch=-2),
                 clavicles=((-22, 10),) * 2)
        feet = []
        for s, sign in SIDES:
            fwd = rot(Z, sign * 12) @ V((0, -1, 0))
            feet.append(Foot(V((sign * .24, -.46, 0)), fwd, knee=V((sign * .3, -1, 0)).normalized()))
        p.feet = tuple(feet)
        sh = self.shoulders(self.solved(p))
        axis = V((0, -.29 * t, 1)).normalized()
        hands = []
        for (s, sign), shoulder in zip(SIDES, sh):
            arm = self.sk.arm[s]
            upper = V((-sign * .23, mix(-.21, -.035, t), 1)).normalized()
            elbow = shoulder + upper * arm["upper"]
            fore = V((-sign * .31, math.sin(theta), math.cos(theta))).normalized()
            wrist = elbow + fore * arm["fore"]
            fingers = V((-sign * .76, mix(.62, .76, t), .05)).normalized()
            support = wrist + self.hand_offset(s, fingers, axis, offset=.014)
            hands.append(Hand(support, fingers, axis, elbow=upper, curl=.24, thumb=.48,
                              radius=.022, offset=.014, upper_twist_limit=34))
        p.hands = tuple(hands)
        # Las dos palmas sostienen por debajo el mismo cabezal durante el arco.
        contact = (hands[0].grip + hands[1].grip) / 2
        center = contact - axis * (.135 / 2 + .003)
        p.props = {"center": center, "axis": axis}
        self.framing += [center + axis * .2, center - axis * .2]
        return p

    def animate(self, frame, pose, a):
        axis = pose.props["axis"]
        place(self.bell, pose.props["center"], axis.to_track_quat("X", "Y"), frame)


# =================================================================== ESPALDA

class _CableStation(Exercise):
    def station(self, stack_y, top=2.25):
        k = self.kit
        root, self.stack = Q.weight_stack(k, "Torre de poleas", 0, stack_y, top)
        self.stack_home = self.stack.location.copy()
        self.framing += [V((0, stack_y, top + .1))]

    def key_stack(self, frame, travel):
        self.stack.location = self.stack_home + V((0, 0, travel))
        self.stack.keyframe_insert("location", frame=frame)


class Jalon(_CableStation):
    title, variant, muscle = "JALÓN AL PECHO", "Polea alta · agarre prono", "DORSALES"
    cues = ("Asegura los muslos bajo el rodillo.", "Lleva la barra al pecho alto.", "Deja subir con control.")
    masks = ("dorsal", "espalda_alta", "biceps")
    camera = (72, 10, 43)

    def build(self):
        k = self.kit
        self.seat_top = .48
        k.pad("Jalón · asiento", .40, .40, .075, (0, .02, self.seat_top - .087))
        k.beam("Jalón · columna del asiento", (0, .02, .06), (0, .02, self.seat_top - .1), .08, .08)
        k.beam("Jalón · bastidor", (0, -.85, .06), (0, .4, .06), .1, .09)
        self.station(-.80)
        k.beam("Jalón · brazo superior", (0, -.80, 2.25), (0, -.05, 2.25), .09, .12)
        self.top_pulley = V((0, -.08, 2.18))
        Q.pulley(k, "Polea superior", self.top_pulley, axis="X")
        Q.pulley(k, "Polea de la torre", V((0, -.80, 2.18)), axis="X")
        for sx in (-1, 1):
            k.revolve("Jalón · rodillo de muslos", [(0, -.11), (.05, -.11), (.055, -.1), (.055, .1), (.05, .11), (0, .11)],
                      self.m.vinyl, 32, "X").location = (sx * .14, -.22, .73)
        k.beam("Jalón · soporte rodillos", (0, -.22, .73), (0, -.22, .06), .05, .05)
        k.beam("Jalón · eje rodillos", (-.03, -.22, .73), (.03, -.22, .73), .04, .04)
        self.latbar = k.empty("Barra de jalón")
        parts = [k.rod("Barra jalón · tramo", (-.36, 0, 0), (.36, 0, 0), .0145, self.m.chrome)]
        for sx in (-1, 1):
            parts.append(k.rod("Barra jalón · extremo", (sx * .36, 0, 0), (sx * .60, 0, -.07), .0145, self.m.chrome))
            parts.append(k.rod("Barra jalón · puño", (sx * .40, 0, -.012), (sx * .57, 0, -.06), .0175, self.m.rubber))
        parts.append(k.box("Barra jalón · anilla", (.02, .02, .05), self.m.steel, loc=(0, 0, .03)))
        for o in parts:
            Q.attach(o, self.latbar)
        self.cable = Q.cable(k, "Cable", [V((0, 0, 1)), self.top_pulley, V((0, -.8, 2.18)), V((0, -.8, 1.0))])
        self.hips = V((0, .05, self.seat_top + .090))

    def pose(self, a, rep):
        t = ease(a)
        p = Pose(hips=self.hips.copy(), pelvis=euler(pitch=mix(-3, -8, t)),
                 head=euler(pitch=mix(3, 7, t)), clavicles=((mix(-17, 3, t), mix(5, -8, t)),) * 2)
        feet = []
        for s, sign in SIDES:
            fwd = rot(Z, sign * 10) @ V((0, -1, 0))
            feet.append(Foot(V((sign * .2, -.48, 0)), fwd, knee=V((sign * .2, -1, .2)).normalized()))
        p.feet = tuple(feet)
        W = self.solved(p)
        sh = self.shoulders(W)
        d = V((0, mix(-.07, -.38, t), 1)).normalized()
        n = X.cross(d)
        half = .442
        grip_drop = .07 * (half - .36) / .24
        off = self.hand_offset("L", d, n)
        dx = half - abs(sh[0].x)
        reach = self.arm_reach("L", .996)
        top_y = -.17
        dy = top_y - off.y - sh[0].y
        top = V((0, top_y, sh[0].z + math.sqrt(reach ** 2 - dx ** 2 - dy ** 2) + off.z + grip_drop))
        bottom = self.chest_point(W, V((0, -.150, 1.421)))
        bar = top.lerp(bottom, t)
        bar.y -= .043 * math.sin(math.pi * t)
        p.hands = tuple(Hand(bar + V((sign * half, 0, -grip_drop)), d, n, radius=.0175,
                             elbow=V((sign * .90, mix(.03, .08, t), -.85)),
                             upper_twist_limit=43) for _, sign in SIDES)
        p.props = {"bar": bar}
        return p

    def animate(self, frame, pose, a):
        bar = pose.props["bar"]
        place(self.latbar, bar, Quaternion(), frame)
        stack_z = .015 + .50 * a
        self.key_stack(frame, stack_z)
        Q.set_cable(self.cable, [bar + V((0, 0, .05)), self.top_pulley + V((0, 0, .045)), V((0, -.8, 2.225)),
                                 V((0, -.8, self.stack_home.z + 1.03 + stack_z))], frame)


class Remo(_CableStation):
    title, variant, muscle = "REMO EN POLEA", "Polea baja · agarre en V", "DORSALES Y ESPALDA ALTA"
    cues = ("Apoya los pies y flexiona las rodillas.", "Lleva el agarre hacia el abdomen.", "Vuelve al frente con control.")
    masks = ("dorsal", "espalda_alta", "deltoide_posterior", "biceps")
    camera = (88, 10, 42)

    def build(self):
        k = self.kit
        self.seat_top = .42
        k.pad("Remo · asiento", .46, .38, .075, (0, .18, self.seat_top - .087))
        k.beam("Remo · bastidor", (0, -1.25, .06), (0, .55, .06), .12, .09)
        k.beam("Remo · columna", (0, .18, .06), (0, .18, self.seat_top - .1), .08, .08)
        self.station(-1.35, 1.9)
        self.pulley = V((0, -.95, .78))
        k.beam("Remo · poste de la polea", (0, -1.0, .06), (0, -1.0, .80), .09, .09)
        Q.pulley(k, "Polea de remo", self.pulley, axis="X")
        plate = k.box("Remo · apoyapiés", (.52, .045, .36), self.m.paint, bevel=.006, loc=(0, -.68, .24))
        plate.rotation_euler.x = math.radians(-22)
        k.beam("Remo · soporte apoyapiés", (0, -.70, .06), (0, -.66, .24), .07, .07)
        self.vbar = k.empty("Agarre en V")
        parts = []
        for sx in (-1, 1):
            parts.append(k.rod("V · empuñadura", (sx * .055, 0, -.06), (sx * .055, .0, .06), .0165, self.m.rubber))
            parts.append(k.rod("V · brazo", (sx * .055, 0, .06), (0, -.16, .0), .009, self.m.chrome))
            parts.append(k.rod("V · brazo inferior", (sx * .055, 0, -.06), (0, -.16, .0), .009, self.m.chrome))
        parts.append(k.box("V · anilla", (.02, .04, .02), self.m.steel, loc=(0, -.18, 0)))
        for o in parts:
            Q.attach(o, self.vbar)
        self.cable = Q.cable(k, "Cable", [self.pulley, V((0, -.2, .8))])
        self.hips = V((0, .14, self.seat_top + .098))

    def pose(self, a, rep):
        t = ease(a)
        p = Pose(hips=self.hips.copy(), pelvis=euler(pitch=mix(16, -4, t)), chest=euler(pitch=mix(6, -6, t)),
                 head=euler(pitch=mix(-12, 0, t)), clavicles=((mix(0, -4, t), mix(14, -14, t)),) * 2)
        feet = []
        for s, sign in SIDES:
            g = self.sk.leg[s]
            up = (Matrix.Rotation(math.radians(-68), 3, "X") @ Z).normalized()
            fwd = (Matrix.Rotation(math.radians(-68), 3, "X") @ V((0, -1, 0))).normalized()
            fwd = rot(up, -sign * 6) @ fwd
            feet.append(Foot(V((sign * .14, -.62, .12)), fwd, up, knee=V((sign * .2, -.3, 1)).normalized()))
        p.feet = tuple(feet)
        W = self.solved(p)
        sh = self.shoulders(W)
        belly = self.chest_point(W, V((0, -.165, 1.16)))
        start = V((0, sh[0].y - self.arm_reach("L", .93), belly.z + .06))
        end = V((0, belly.y - .05, belly.z + .01))
        handle = start.lerp(end, t)
        hands = []
        for s, sign in SIDES:
            d = V((0, -1, -.15)).normalized()
            n = V((-sign, 0, 0))
            hands.append(Hand(handle + V((sign * .055, 0, 0)) + d * 0, d, n, radius=.0165,
                              elbow=V((sign * .25, 1, -.6)).normalized()))
        p.hands = tuple(hands)
        p.props = {"handle": handle}
        return p

    def animate(self, frame, pose, a):
        h = pose.props["handle"]
        place(self.vbar, h, Quaternion(), frame)
        Q.set_cable(self.cable, [self.pulley + V((0, 0, .0)), h + V((0, -.19, 0))], frame)
        self.key_stack(frame, .08 + .5 * ((self.pulley - h).length - .5))


# =================================================================== ABDOMEN

class ElevacionPiernas(Exercise):
    title, variant, muscle = "ELEVACIÓN DE PIERNAS", "Boca arriba · en colchoneta", "ABDOMEN"
    cues = ("Coloca las manos debajo de los glúteos.", "Sube las piernas juntas.", "Baja sin arquear la espalda.")
    masks = ("abdomen",)
    camera = (77, 15, 45)
    breath_pitch = .12

    def build(self):
        Q.floor_mat(self.kit, V((0, .05, 0)), (.66, 1.95, .012))

    def pose(self, a, rep):
        t = ease(a)
        mat = .012
        hips = V((0, -.02, mat + .115))
        p = Pose(hips=hips, pelvis=euler(pitch=-90), chest=euler(pitch=-5), head=euler(pitch=-8))
        ang = math.radians(mix(6, 84, t))
        distal = V((0, -math.cos(ang), math.sin(ang)))
        knee_dir = V((0, math.sin(ang), math.cos(ang)))
        # Se conserva la misma ligera flexión plantar al girar la pierna.
        lean = math.radians(20)
        forward = knee_dir * math.cos(lean) + distal * math.sin(lean)
        feet = []
        root = self.solved(p)["root"]
        for s, sign in SIDES:
            g = self.sk.leg[s]
            hip = root @ g["hip"]
            reach = (g["thigh"] + g["shin"]) * .9975
            feet.append(self.foot_at(s, hip + distal * reach, forward, -distal, knee_dir))
        p.feet = tuple(feet)
        p.hands = tuple(Hand(V((sign * .073, hips.y + .014, mat + .033)),
                             V((-sign * .08, -1, .10)), -Z, elbow=V((sign * .92, 0, -.08)),
                             flat=True, curl=0., offset=.019) for _, sign in SIDES)
        return p


class Plancha(Exercise):
    title, variant, muscle = "PLANCHA", "Isométrico · sobre antebrazos", "ABDOMEN"
    cues = ("Apoya antebrazos y puntas de los pies.", "Activa abdomen y glúteos.", "Alinea hombros, cadera y talones.")
    masks = ("abdomen", "gluteo")
    mode = "hold"
    camera = (80, 10, 45)

    def build(self):
        Q.floor_mat(self.kit, V((0, .025, 0)), (.69, 2.23, .012))

    def contraction(self, a):
        return .85

    def pose(self, a, rep):
        mat = .012
        p = Pose(hips=V((0, .155, .29)), pelvis=euler(pitch=81), head=euler(pitch=4),
                 clavicles=((0, 6),) * 2)
        shoulder = self.shoulders(self.solved(p))[0]
        p.hips.z += mat + .036 + self.sk.arm["L"]["upper"] - shoulder.z
        W = self.solved(p)
        feet = []
        foot_pitch = 55
        foot_rotation = rot(X, foot_pitch)
        for s, sign in SIDES:
            g = self.sk.leg[s]
            hip = W["root"] @ g["hip"]
            dz = mat + .185 - hip.z
            reach = (g["thigh"] + g["shin"]) * .9995
            ankle = hip + V((0, math.sqrt(reach ** 2 - dz ** 2), dz))
            feet.append(self.foot_at(s, ankle, foot_rotation @ -Y, foot_rotation @ Z,
                                     V((0, -.075, -1)), toes=foot_pitch))
        p.feet = tuple(feet)
        hands = []
        for (s, sign), shoulder in zip(SIDES, self.shoulders(W)):
            arm = self.sk.arm[s]
            upper = V((0, -.045, -1)).normalized()
            elbow = shoulder + upper * arm["upper"]
            fingers = V((-sign * .12, -1, .16)).normalized()
            fore = V((-sign * .12, -1, .035)).normalized()
            wrist = elbow + fore * arm["fore"]
            grip = wrist + self.hand_offset(s, fingers, -Z, offset=.022)
            hands.append(Hand(grip, fingers, -Z, elbow=upper, flat=True, offset=.022))
        p.hands = tuple(hands)
        return p


EXERCISES = {
    "press-banca": PressBanca,
    "prensa-pierna": PrensaPierna,
    "press-banca-inclinado": PressInclinado,
    "copa-triceps": CopaTriceps,
    "apertura": Apertura,
    "extensiones-de-piernas": ExtensionPierna,
    "sentadilla-libre": Sentadilla,
    "jalon-al-pecho": Jalon,
    "remo-maquina": Remo,
    "peso-muerto": PesoMuerto,
    "elevaciones-laterales": ElevacionLateral,
    "elevaciones-frontales": ElevacionFrontal,
    "elevacion-de-piernas": ElevacionPiernas,
    "plancha": Plancha,
    "desplazamiento-mancuernas": Zancada,
}
