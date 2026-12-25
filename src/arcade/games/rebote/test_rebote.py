"""pruebas de rebote, sin ventana: PYTHONPATH=. python -m games.rebote.test_rebote"""
import math
import random
import time

from games.rebote import bot
from games.rebote.game import (ABLANDA, ANGULOS, BR, CX, CY, DE_UNA_VALE, DIANA_VALE, DR,
                               Diana, GOMA, Mesa, PARED, REBOTES, SALA_VALE, TIEMPO, TOPE_T,
                               VIDRIO, X0, X1, Y0, Y1, armar_sala, simular)

FALLAS = []


def chk(cond, msg):
    if not cond:
        FALLAS.append(msg)
        print("   !! FALLA:", msg)


def mesa(bloques=(), dianas=(), seed=1):
    m = Mesa(rng=random.Random(seed))
    m.bloques, m.dianas = list(bloques), list(dianas)
    return m


def volar(m, tope=900):
    evs = []
    while m.bala is not None and tope:
        evs += m.step()
        tope -= 1
    return evs


LEJOS = Diana(X0 + 14, Y0 + 14, 99)              # nunca se rompe: la sala sigue abierta


def test_inicio():
    m = Mesa(rng=random.Random(5))
    chk(m.sala == 1 and len(m.dianas) >= 2 and not m.over, "arranca en la sala 1")
    chk(any(d.pide == 0 for d in m.dianas), "con una diana que se rompe derecho")


def test_el_tiro_derecho_rompe():
    m = mesa(dianas=[Diana(CX, 120), LEJOS])
    m.tirar(math.pi / 2, [])
    ev = volar(m)
    d = [e for e in ev if e[0] == "diana"]
    chk(len(d) == 1 and d[0][3] == DIANA_VALE, "sin rebotes paga lo mínimo")


def test_cada_rebote_dobla():
    m = mesa(dianas=[Diana(CX, 200, 1), LEJOS])
    m.tirar(math.pi / 2, [])                     # sube, no puede, vuelve...
    ev = volar(m)
    chk(any(e[0] == "aguanta" for e in ev), "con carga de menos, la diana aguanta")
    d = [e for e in ev if e[0] == "diana"]
    chk(d and d[0][3] == DIANA_VALE * 2 ** min(5, d[0][4]), "y paga 2 a la rebotes")


def test_la_goma_carga_doble_y_el_vidrio_se_rompe():
    for tipo, carga in ((PARED, 1), (GOMA, 2), (VIDRIO, 1)):
        m = mesa([(CX - 28, 150, 56, 14, tipo)], [LEJOS])
        m.tirar(math.pi / 2, [])
        r = None
        for _ in range(80):
            r = r or next((e for e in m.step() if e[0] == "rebote"), None)
        chk(r and r[3] == carga, "tipo %d carga %d" % (tipo, carga))
        chk((len(m.bloques) == 0) == (tipo == VIDRIO), "sólo el vidrio se va")


def test_la_bala_no_se_escapa():
    r = random.Random(9)
    for s in range(12):
        b, d = armar_sala(8, r)
        m = mesa(b, d + [LEJOS])
        for _ in range(8):
            m.tirar(r.choice(ANGULOS), [])
            n = 0
            while m.bala is not None:
                m.step()
                n += 1
                if m.bala:
                    x, y = m.bala[:2]
                    chk(X0 + BR - 1 <= x <= X1 - BR + 1 and Y0 + BR - 1 <= y <= Y1 - BR + 1,
                        "afuera: %.1f %.1f" % (x, y))
                    chk(not any(q[0] + 1 < x < q[0] + q[2] - 1 and
                                q[1] + 1 < y < q[1] + q[3] - 1 for q in m.bloques),
                        "adentro de un bloque")
                if n > 900 or FALLAS:
                    chk(n <= 900, "una bala eterna")
                    return


def test_la_guia_dice_la_verdad():
    r = random.Random(4)
    mal = 0
    for s in range(40):
        b, d = armar_sala(5, r)
        d = [q for q in d if not q.movil]
        a = r.choice(ANGULOS)
        dice = {(q.x, q.y) for q in simular(a, b, d)}
        m = mesa(b, d)
        m.tirar(a, [])
        hace = {(e[1], e[2]) for e in volar(m) if e[0] == "diana"}
        mal += dice != hace
    chk(mal == 0, "%d tiros de 40 no hacen lo que dice la simulación" % mal)


def test_toda_sala_se_puede():
    r = random.Random(2)
    m = Mesa(rng=r)
    for n in range(1, 16):
        m.prox = m.cand = None
        k = 0
        while m.prox is None and k < 400:
            m._preparar(n)
            k += 1
        chk(m.prox is not None, "no encontró sala %d" % n)
        b, d = m.prox
        for q in d:
            chk(any(q in simular(a, b, d) for a in ANGULOS), "sala %d: diana imposible" % n)
        chk(len(b) <= 10 and 2 <= len(d) <= 6, "sala %d razonable" % n)


def test_preparar_no_da_tirones():
    m = Mesa(rng=random.Random(3))
    m.sala = 9
    todos = []
    for _ in range(300):
        m.prox = None
        t = time.perf_counter()
        m.step()
        todos.append(time.perf_counter() - t)
    # el tercero peor: un salto suelto es el sistema operativo, no el juego
    peor = sorted(todos)[-3]
    print("  peor frame armando salas: %.2f ms" % (peor * 1000))
    chk(peor < 0.012, "un tirón de %.1f ms" % (peor * 1000))


def test_de_una_paga():
    m = mesa(dianas=[Diana(CX, 100), Diana(CX, 160)])
    m.tirar(math.pi / 2, [])
    p, t0 = m.score, m.time
    ev = volar(m)
    li = [e for e in ev if e[0] == "limpia"]
    chk(li and li[0][3], "de una sola bala")
    chk(m.score - p == 2 * DIANA_VALE + SALA_VALE + DE_UNA_VALE, "y paga el extra")
    chk(m.time > t0, "y regala tiempo")


def test_se_ablanda():
    m = mesa(dianas=[Diana(X0 + 14, Y0 + 14, 9), Diana(X1 - 14, Y0 + 14, 9)])
    for _ in range(ABLANDA):
        m.tirar(math.pi / 2, [])
        volar(m)
    chk(all(d.pide == 8 for d in m.dianas), "a los %d tiros secos, bajan" % ABLANDA)


def test_nadie_queda_pegado():
    # el peor jugador: siempre el mismo tiro, contra una diana tapada
    m = mesa([(X0, 60, 112, 14, PARED), (CX, 60, 112, 14, PARED)], [Diana(CX, 48)])
    n = 0
    while m.sala == 1 and m.dianas and n < 12:
        m.tirar(math.pi / 2, [])
        volar(m)
        n += 1
    chk(n <= 5, "las paredes ceden y la sala sale (%d tiros)" % n)


def test_retirar_no_espera():
    m = mesa(dianas=[LEJOS])
    m.tirar(1.0, [])
    for _ in range(10):
        m.step()
    chk(m.tirar(2.0, []) and m.bala[4] == 0 and m.tiros == 2, "se puede tirar de nuevo al tiro")


def test_jugadores():
    # flojo: mira poco y le tiembla la mano. bueno: compara muchos tiros
    for nombre, kw, salas in (("flojo", dict(mira=3, error=0.05, piensa=110), 2),
                              ("medio", dict(mira=8, error=0.02, piensa=80), 4),
                              ("bueno", dict(mira=40, error=0.004, piensa=50), 7)):
        res, largo = [], 0
        for s in range(6):
            m, n = bot.jugar(random.Random(s), **kw)
            res.append((m.score, m.sala))
            largo = max(largo, n)
        res.sort()
        print("  %s: %s" % (nombre, res))
        chk(res[3][1] >= salas, "%s llega a la sala %d" % (nombre, res[3][1]))
        chk(TIEMPO <= largo <= TOPE_T, "la partida cabe en su tope (%d)" % largo)


if __name__ == "__main__":
    for k, fn in list(globals().items()):
        if k.startswith("test_"):
            print(k)
            fn()
    print("=== TODO OK ===" if not FALLAS else "=== %d FALLAS ===" % len(FALLAS))
