"""pruebas de gancho, sin ventana: PYTHONPATH=. python -m games.gancho.test_gancho"""
import math
import random

from games.gancho import bot
from games.gancho.game import (ALCANCE, Ancla, BORDE, CUERDA, FRAGIL, H, MULT_MAX, ORO, PISO,
                               QUIEBRE, R, TIME, Trepada, VIVA, VMAX, W)

FALLAS = []


def chk(cond, msg):
    if not cond:
        FALLAS.append(msg)
        print("   !! FALLA:", msg)


def nueva(seed=3):
    return Trepada(rng=random.Random(seed))


def test_inicio():
    t = nueva()
    chk(not t.over and t.time == TIME and t.score == 0, "arranca entero")
    chk(t.objetivo() is t.anclas[0], "y con un ancla a mano desde el primer frame")


def test_mantener_engancha_y_soltar_lanza():
    t = nueva()
    ev = t.step(True)
    chk(any(e[0] == "gancho" for e in ev) and t.ancla is t.anclas[0], "apretar engancha")
    for _ in range(60):
        t.step(True)
    chk(abs(math.hypot(t.x - t.ancla.x, t.y - t.ancla.y) - CUERDA) < 1.5,
        "la cuerda se recoge a su largo")
    va = t.salida()
    t.step(False)
    chk(t.ancla is None, "soltar te suelta")
    chk(abs(t.vx - va[0]) < 0.6 and abs(t.vy - va[1]) < 0.6,
        "y sales por donde decían los puntos")


def test_sin_apretar_se_acaba():
    t = nueva()
    n = 0
    while not t.over:
        t.step(False)
        n += 1
    chk(t.causa == "marea" and n < 14 * 60, "sin tocar nada te lleva la marea (%d)" % n)


def test_el_piso_aguanta_hasta_que_lo_tapa_la_marea():
    t = nueva()
    while not t.over:
        t.step(False)
        if t.marea > PISO + R + VMAX:
            chk(t.y <= PISO + 0.01, "atravesó el piso con la marea en %.0f" % t.marea)
            if FALLAS:
                return


def test_quedarse_colgado_no_salva():
    t = nueva()
    n = 0
    while not t.over:
        t.step(True)
        n += 1
    chk(t.causa == "marea" and n < 25 * 60, "colgarse para siempre tampoco (%d)" % n)


def test_no_se_sale_de_las_paredes():
    r = random.Random(1)
    t = nueva()
    a = True
    for i in range(3000):
        if i % 17 == 0:
            a = r.random() < 0.6
        t.step(a)
        t.marea = t.y + 200
        chk(BORDE + R - 0.01 <= t.x <= W - BORDE - R + 0.01, "x fuera: %.1f" % t.x)
        if FALLAS:
            return


def test_el_fragil_se_quiebra():
    t = nueva()
    t.anclas[0].tipo = FRAGIL
    roto = 0
    for i in range(QUIEBRE + 5):
        if any(e[0] == "quiebra" for e in t.step(True)):
            roto = i
            break
    chk(roto >= QUIEBRE - 2, "aguanta lo prometido (%d)" % roto)
    chk(t.ancla is None and t.objetivo() is not t.anclas[0], "y ya no sirve")


def test_el_dorado_lanza_mas():
    v = []
    for tipo in (0, ORO):
        t = nueva()
        t.anclas[0].tipo = tipo
        for _ in range(40):
            t.step(True)
        v.append(math.hypot(*t.salida()))
    chk(v[1] > v[0] * 1.25, "el dorado lanza más lejos (%.1f vs %.1f)" % (v[1], v[0]))


def test_la_cadena_multiplica_con_techo():
    t = nueva()
    for i in range(40):
        a = Ancla(t.x, t.y - 40)
        t.ancla = None
        t._enganchar(a, [])
    chk(t.mult() == MULT_MAX, "el multiplicador tiene techo (%d)" % t.mult())
    p = t.puntos
    t.ancla = None
    t._enganchar(a, [])
    chk(t.puntos == p, "volver a la misma ancla no paga")


def test_siempre_hay_un_ancla_al_alcance():
    for s in range(30):
        t = nueva(s)
        t.y = -9000
        t._poblar()
        for a, b in zip(t.anclas, t.anclas[1:]):
            d = math.hypot(a.x0 - b.x0, a.y - b.y)
            chk(d < ALCANCE + 2 * CUERDA, "salto imposible: %.0f" % d)
            chk(b.y < a.y - 50, "cada ancla sube")


def test_jugadores():
    for habil, minimo in ((1.0, 5000), (0.5, 1500)):
        altos, n_max, pts = [], 0, []
        for s in range(8):
            t, n = bot.jugar(random.Random(s), habil)
            altos.append(t.alto)
            pts.append(t.score)
            n_max = max(n_max, n)
        altos.sort()
        pts.sort()
        print("  habil %.1f: alto mediano %d m, puntos %s" % (habil, altos[4] / 10, pts))
        chk(altos[4] > minimo, "habil %.1f sube poco: %d" % (habil, altos[4]))
        chk(n_max <= TIME, "la partida nunca pasa de 90 s (%d)" % n_max)


def test_marea_viva():
    t = nueva()
    t.time = VIVA + 1
    chk(any(e[0] == "viva" for e in t.step(True)), "avisa la marea viva")
    chk(t.mult() == 2, "y todo vale doble")


def test_no_se_acumula_nada():
    t = nueva()
    b = bot.Bot(random.Random(2))
    for _ in range(TIME - 5):
        t.step(b(t))
        if t.over:
            break
    chk(len(t.anclas) < 40 and len(t.luces) < 120, "lo que queda abajo se borra")


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            print(k)
            fn()
    print("=== TODO OK ===" if not FALLAS else "=== %d FALLAS ===" % len(FALLAS))
