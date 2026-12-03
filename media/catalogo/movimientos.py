"""Poses de las variantes del catálogo. Unidades de Blender en metros."""

from dataclasses import dataclass
import math

from mathutils import Matrix, Vector


V = Vector
SIDES = (-1, 1)
THIGH, SHIN = .455, .425
UPPER, FOREARM, PALM = .285, .263, .044
BODY_SCALE = .84


def across(x, y, z):
    return tuple(V((side * x, y, z)) for side in SIDES)


def mix(start, end, amount):
    return start + (end - start) * amount


def easing(value):
    value = max(0., min(1., value))
    return value * value * (3 - 2 * value)


def ramp(value, start, end):
    return easing((value - start) / (end - start))


def rotate(angle):
    return Matrix.Rotation(math.radians(angle), 3, "X")


def torso_matrix(hips, tilt):
    return (Matrix.Translation(hips) @ rotate(tilt + 90).to_4x4()
            @ Matrix.Scale(BODY_SCALE, 4) @ Matrix.Translation((0, .251, -.615)))


def shoulders(hips, tilt):
    transform = torso_matrix(hips, tilt)
    return tuple(transform @ V((s * .226, .420, .638)) for s in SIDES)


def hinge(origin, end, first, second, pole):
    """Codo o rodilla por intersección de dos esferas de longitud constante."""
    direction = end - origin
    distance = direction.length
    assert abs(first - second) + 1e-5 < distance < first + second - 1e-5, (
        tuple(origin), tuple(end), round(distance, 4), first + second)
    axis = direction / distance
    bend = pole - axis * pole.dot(axis)
    bend.normalize()
    midpoint = (first * first - second * second + distance * distance) / (2 * distance)
    return origin + midpoint * axis + math.sqrt(first * first - midpoint * midpoint) * bend


@dataclass
class Pose:
    hips: Vector
    tilt: float
    ankles: tuple
    grips: tuple = ()
    feet: tuple = (0., 0.)
    knee_poles: tuple = ()
    elbow_poles: tuple = ()
    elbows: tuple = ()
    knees: tuple = ()

    def legs(self):
        for i, side in enumerate(SIDES):
            hip = self.hips + V((side * .108, 0, 0))
            ankle = self.ankles[i]
            pole = self.knee_poles[i] if self.knee_poles else V((side * .15, -1., 0))
            knee = self.knees[i] if self.knees else hinge(hip, ankle, THIGH, SHIN, pole)
            assert abs((knee - hip).length - THIGH) < .001
            assert abs((ankle - knee).length - SHIN) < .001
            yield hip, knee, ankle

    def arms(self):
        for i, shoulder in enumerate(shoulders(self.hips, self.tilt)):
            grip = self.grips[i]
            pole = self.elbow_poles[i] if self.elbow_poles else V((SIDES[i] * .6, .55, -.58))
            elbow = (self.elbows[i] if self.elbows else
                     hinge(shoulder, grip, UPPER, FOREARM + PALM, pole))
            wrist = elbow + (grip - elbow).normalized() * FOREARM
            assert abs((elbow - shoulder).length - UPPER) < .001
            assert abs((grip - wrist).length - PALM) < .001
            yield shoulder, elbow, wrist, grip


def quiet_grips(hips, tilt, spread=.31, forward=-.055):
    return tuple(V((s * spread, shoulder.y + forward, shoulder.z - .565))
                 for s, shoulder in zip(SIDES, shoulders(hips, tilt)))


def incline(t, _):
    hips, tilt = V((0, -.330, .586)), -59.
    shoulder = shoulders(hips, tilt)[1]
    chest = torso_matrix(hips, tilt) @ V((0, .340, .777))
    z, y = mix(shoulder.z + .535, chest.z + .048, t), mix(shoulder.y, chest.y, t)
    return Pose(hips, tilt, across(.232, -.748, .092), across(.360, y, z),
                elbow_poles=across(.73, -.36, -.67))


def flat(t, _):
    hips, tilt = V((0, -.255, .615)), -90.
    shoulder = shoulders(hips, tilt)[1]
    chest = torso_matrix(hips, tilt) @ V((0, .242, .797))
    y, z = mix(shoulder.y, chest.y, t), mix(shoulder.z + .548, chest.z + .021, t)
    return Pose(hips, tilt, across(.239, -.711, .092), across(.354, y, z),
                elbow_poles=across(.46, -.26, -.92))


def press_legs(t, _):
    hips, tilt = V((0, .170, .476)), -43.
    # El trineo se aleja en una recta. Los pies conservan su ángulo con la placa.
    ankles = across(.168, mix(-.307, -.574, t), mix(.651, .918, t))
    return Pose(hips, tilt, ankles, across(.228, .103, .521), feet=(-135., -135.),
                knee_poles=across(.20, -.02, 1.))


def leg_extension(t, _):
    hips, tilt = V((0, .020, .639)), -6.
    knees = across(.126, hips.y - math.sqrt(THIGH**2 - .018**2 - .028**2), hips.z + .028)
    angle = math.radians(mix(13., 86., t))
    ankles = tuple(knee + V((0, -SHIN * math.sin(angle), -SHIN * math.cos(angle)))
                   for knee in knees)
    return Pose(hips, tilt, ankles, across(.215, -.070, .638),
                feet=(-mix(4., 34., t),) * 2, knees=knees)


def squat(t, _):
    hips = V((0, mix(.041, .262, t), mix(.948, .554, t)))
    tilt = mix(8., 35., t)
    bar = torso_matrix(hips, tilt) @ V((0, .430, .488))
    return Pose(hips, tilt, across(.179, -.035, .092), across(.435, bar.y, bar.z),
                knee_poles=across(.29, -1, .01), elbow_poles=across(.59, .55, -.95))


def deadlift(t, _):
    # t=0 en el suelo y t=1 erguido. Los brazos actúan como tirantes.
    hips = V((0, mix(.314, .038, t), mix(.637, .949, t)))
    tilt = mix(73., 6., t)
    shoulder = shoulders(hips, tilt)[1]
    y = mix(-.143, -.144, t)
    z = shoulder.z - math.sqrt(.582**2 - (.271 - shoulder.x)**2 - (y - shoulder.y)**2)
    return Pose(hips, tilt, across(.155, -.049, .092), across(.271, y, z),
                elbow_poles=across(.45, 1., .02))


def lateral(t, _):
    hips, tilt = V((0, 0, .950)), 4.
    a = math.radians(mix(14., 83., t))
    grips = tuple(sh + V((s * .559 * math.sin(a), -.083, -.559 * math.cos(a)))
                  for s, sh in zip(SIDES, shoulders(hips, tilt)))
    return Pose(hips, tilt, across(.153, -.012, .092), grips,
                elbow_poles=across(.4, .65, .32))


def frontal(t, _):
    hips, tilt = V((0, 0, .950)), 2.
    a = math.radians(mix(15., 88., t))
    grips = tuple(sh + V((s * .035, -.565 * math.sin(a), -.565 * math.cos(a)))
                  for s, sh in zip(SIDES, shoulders(hips, tilt)))
    return Pose(hips, tilt, across(.153, -.012, .092), grips,
                elbow_poles=across(.91, .22, -.32))


def copa(t, _):
    hips, tilt = V((0, .038, .611)), -2.
    a = math.radians(mix(-6., 128., t))
    elbows, grips = [], []
    for s, shoulder in zip(SIDES, shoulders(hips, tilt)):
        upper_dir = V((-s * .13, -.11, 1)).normalized()
        elbow = shoulder + upper_dir * UPPER
        fore_dir = V((-s * .25, math.sin(a), math.cos(a))).normalized()
        elbows.append(elbow)
        grips.append(elbow + fore_dir * (FOREARM + PALM))
    return Pose(hips, tilt, across(.188, -.475, .092), tuple(grips), elbows=tuple(elbows))


def cable_fly(t, _):
    hips, tilt = V((0, -.075, .885)), 11.
    angle = math.radians(mix(82., -12.2, t))
    grips = tuple(sh + V((s * .574 * math.sin(angle), -.574 * math.cos(angle), -.065))
                  for s, sh in zip(SIDES, shoulders(hips, tilt)))
    ankles = (V((-.153, -.323, .092)), V((.150, .238, .092)))
    return Pose(hips, tilt, ankles, grips, elbow_poles=across(.69, .38, -.59))


def pulldown(t, _):
    hips, tilt = V((0, .104, .597)), mix(-6., -11., t)
    return Pose(hips, tilt, across(.177, -.405, .092),
                across(.354, mix(-.012, -.057, t), mix(1.685, 1.241, t)),
                elbow_poles=across(.67, .50, -.81))


def row(t, _):
    hips, tilt = V((0, .165, .444)), mix(9., -3., t)
    return Pose(hips, tilt, across(.182, -.637, .153),
                across(.100, mix(-.411, .020, t), mix(.829, .768, t)),
                feet=(-18., -18.), elbow_poles=across(.46, .74, -.4))


def leg_raise(t, _):
    hips, tilt = V((0, 0, .144)), -90.
    a = math.radians(mix(5., 82., t))
    ankles = across(.108, -.870 * math.cos(a), hips.z + .870 * math.sin(a))
    return Pose(hips, tilt, ankles, across(.236, .023, .058),
                feet=(-74. + 70. * t,) * 2, knee_poles=across(0, 0, 1))


def plank(t, _):
    # Desde el primer cuadro, soportes fijos. Una pequeña expansión distingue
    # visualmente una postura sostenida de una fotografía.
    hips = V((0, .154, .307 + .003 * math.sin(t * math.tau)))
    tilt = 82.
    resting = shoulders(V((0, .154, .307)), tilt)
    elbows = tuple(sh + V((0, 0, -.285)) for sh in resting)
    grips = tuple(elbow + V((0, -(FOREARM + PALM), 0)) for elbow in elbows)
    adjusted = tuple(sh + (elbow - sh).normalized() * UPPER
                     for sh, elbow in zip(shoulders(hips, tilt), elbows))
    return Pose(hips, tilt, across(.109, 1.027, .234), grips, feet=(55., 55.),
                knee_poles=across(.08, -.12, -1.), elbows=adjusted)


def lunge(t, step):
    stride = .62
    leader = step % 2
    # El pie delantero se planta antes de bajar y el trasero se recoge al subir.
    swing = ramp(t, 0, .24)
    drop = ramp(t, .24, .54)
    rise = ramp(t, .54, .83)
    follow = ramp(t, .71, 1)
    depth = drop * (1 - rise)
    advance = stride * (.258 * swing + .265 * drop + .371 * rise + .106 * follow)
    hips = V((0, -stride * step - advance, .946 - .358 * depth - .074 * swing * (1 - rise)))
    tilt = 8. + 6. * depth
    ankles, feet = [], []
    for i, s in enumerate(SIDES):
        front = i == leader
        travel = swing if front else follow
        lift = .109 * math.sin(math.pi * travel)
        pitch = 0. if front else 48. * swing * (1 - follow)
        heel = .110 * math.sin(math.radians(pitch))
        ankles.append(V((s * .123, -stride * (step + travel), .092 + lift + heel)))
        feet.append(pitch)
    reach = THIGH + SHIN - .004
    for ankle in ankles:
        available = math.sqrt(reach**2 - .015**2 - (hips.y - ankle.y)**2)
        hips.z = min(hips.z, ankle.z + available)
    return Pose(hips, tilt, tuple(ankles), quiet_grips(hips, tilt, .306, -.086),
                feet=tuple(feet), knee_poles=across(.19, -1., 0))


@dataclass(frozen=True)
class Clip:
    title: str
    variant: str
    muscle: str
    pose: object
    cues: tuple
    camera: tuple
    timing: tuple = (26, 3, 33, 4)
    mode: str = "cycle"


CLIPS = {
    "press-banca": Clip("PRESS BANCA", "Banco plano con barra", "PECTORAL MAYOR",
        flat, ("Apoya los pies en el suelo.", "Baja la barra hacia el pecho.",
              "Empuja hacia los hombros."), (3.65, -2.8, 2.55), (32, 4, 20, 10)),
    "press-banca-inclinado": Clip("PRESS INCLINADO", "Banco inclinado con barra", "PECTORAL MAYOR",
        incline, ("Apoya los pies y la espalda.", "Baja hacia la parte alta del pecho.",
                  "Empuja hacia arriba con control."), (3.55, -2.53, 2.45), (32, 3, 21, 10)),
    "prensa-pierna": Clip("PRENSA DE PIERNA", "Trineo inclinado · plataforma", "CUÁDRICEPS Y GLÚTEOS",
        press_legs, ("Apoya espalda, cadera y pies.", "Empuja con toda la planta.",
                     "Flexiona sin despegar la cadera."), (4.3, .66, 2.85)),
    "extensiones-de-piernas": Clip("EXTENSIÓN DE PIERNA", "Máquina · rodillo en las tibias", "CUÁDRICEPS",
        leg_extension, ("Alinea la rodilla con el eje.", "Extiende sin despegar la cadera.",
                        "Baja sin soltar el peso."), (3.68, -2.6, 2.30)),
    "sentadilla-libre": Clip("SENTADILLA LIBRE", "Barra sobre la espalda alta", "CUÁDRICEPS Y GLÚTEOS",
        squat, ("Apoya el pie completo.", "Flexiona rodillas y caderas.",
                "Empuja el suelo para subir."), (3.62, -2.29, 1.92), (35, 3, 24, 4)),
    "peso-muerto": Clip("PESO MUERTO", "Barra libre · convencional", "CADENA POSTERIOR",
        deadlift, ("Coloca la barra cerca de las tibias.", "Extiende caderas y rodillas.",
                   "Lleva la cadera atrás al bajar."), (3.64, -2.77, 1.74), (24, 4, 34, 4)),
    "elevaciones-laterales": Clip("ELEVACIÓN LATERAL", "De pie · dos mancuernas", "DELTOIDES LATERALES",
        lateral, ("Codos ligeramente flexionados.", "Abre hasta la altura del hombro.",
                  "Desciende sin balancear el torso."), (2.65, -4.4, 1.93)),
    "elevaciones-frontales": Clip("ELEVACIÓN FRONTAL", "De pie · dos mancuernas", "DELTOIDES ANTERIORES",
        frontal, ("Empieza con las pesas abajo.", "Eleva al frente hasta los hombros.",
                  "Baja con el torso firme."), (3.10, -3.60, 1.94)),
    "copa-triceps": Clip("COPA DE TRÍCEPS", "Sentado · una mancuerna", "TRÍCEPS",
        copa, ("Sujeta la mancuerna con las dos manos.", "Flexiona sin abrir los codos.",
               "Extiende los brazos por encima."), (3.66, -1.49, 2.39), (31, 3, 25, 7)),
    "apertura": Clip("APERTURA CON POLEAS", "De pie · poleas a la altura del pecho", "PECTORAL MAYOR",
        cable_fly, ("Ajusta las poleas y adelanta un pie.", "Junta los agarres en arco al frente.",
                    "Abre despacio con los codos flexionados."), (3.20, -4.15, 1.12)),
    "jalon-al-pecho": Clip("JALÓN AL PECHO", "Polea alta · agarre prono", "DORSALES",
        pulldown, ("Asegura los muslos bajo el rodillo.", "Lleva la barra al pecho alto.",
                   "Deja subir con control."), (3.5, -2.18, 2.12)),
    "remo-maquina": Clip("REMO EN POLEA", "Polea baja · agarre en V", "DORSALES Y ESPALDA ALTA",
        row, ("Apoya los pies y flexiona las rodillas.", "Lleva el agarre hacia el abdomen.",
              "Vuelve al frente con control."), (3.70, -2.7, 1.92)),
    "elevacion-de-piernas": Clip("ELEVACIÓN DE PIERNAS", "Boca arriba · en colchoneta", "ABDOMEN",
        leg_raise, ("Apoya espalda y brazos.", "Sube las piernas juntas.",
                    "Baja sin arquear la espalda."), (3.60, -2.4, 2.16)),
    "plancha": Clip("PLANCHA", "Isométrico · sobre antebrazos", "ABDOMEN",
        plank, ("Apoya antebrazos y puntas de los pies.", "Activa abdomen y glúteos.",
                "Alinea hombros, cadera y talones."), (4.30, -2.22, 1.77), mode="hold"),
    "desplazamiento-mancuernas": Clip("ZANCADA CAMINANDO", "Desplazamiento · dos mancuernas", "GLÚTEOS Y CUÁDRICEPS",
        lunge, ("Da un paso y planta el pie delantero.", "Baja la rodilla de atrás con control.",
                "Sube y avanza con el otro pie."), (3.75, -3.08, 1.98), mode="walk"),
}
