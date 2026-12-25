"""rebote — una sola bala, y vale por sus rebotes.

tiras hacia atrás y sueltas. la bala sale derecha y se carga en cada pared: el
número de una diana dice cuántos rebotes tiene que traer para romperla. si
llega con menos, la diana la devuelve (y eso también cuenta como rebote).

- **cada rebote dobla** lo que paga la próxima diana, hasta x32.
- **la guía** dibuja el tiro completo hasta el segundo rebote: el resto lo
  pone tu ojo. en las salas de más adelante es más corta.
- **paredes**: la de goma carga doble, el vidrio se rompe al primer toque.
- **de una**: vaciar la sala con una sola bala paga extra y regala segundos.
- parte con 60 segundos y cada sala suma, pero nunca pasa de 105 en total.

si una sala se atraganta, las dianas bajan su número y después las paredes se
vuelven vidrio: nunca te quedas pegado. la lógica vive en Mesa, sin pyxel. `python -m games.rebote.test_rebote`.
"""
import math
import random

import pyxel

from pixelkit import fx, mando, sonido, web
from pixelkit.arcade import Cabinet, UIColors
from pixelkit.pxtext import big_ctext, big_text, big_width, ctext, text

W, H = 240, 360
HUD = 28
X0, Y0, X1, Y1 = 8, HUD + 6, W - 8, H - 10       # la mesa
CX, CY = W / 2, Y1 - 22.0                        # desde dónde se tira
CEL = 28                                         # la grilla de la sala
COLS, FILAS = 8, 8

BR = 4                           # radio de la bala
DR = 10                          # radio de una diana
VEL = 6.4
REBOTES = 9                      # la bala muere al pasar este número
MULT_TOPE = 5                    # 2**5 = x32
DIANA_VALE = 10
SALA_VALE = 50                   # por número de sala
DE_UNA_VALE = 250

TIEMPO = 60 * 60
SALA_T = 5 * 60                  # lo que regala cada sala
DE_UNA_T = 3 * 60
TOPE_T = 105 * 60                # la partida entera, pase lo que pase
ANG_MIN = 0.14                   # no se tira para abajo ni de canto
RESPIRO = 34                     # entre una sala y la siguiente
ABLANDA = 3                      # tiros sin romper nada: el número baja

PARED, GOMA, VIDRIO = range(3)
NOMBRES = {1: "la diana 1 pide un rebote", 3: "la goma carga doble",
           5: "el vidrio se rompe", 7: "dianas que se mueven"}


class Diana:
    __slots__ = ("x0", "x", "y", "pide", "fase", "movil")

    def __init__(self, x, y, pide=0, movil=False, fase=0.0):
        self.x0 = self.x = float(x)
        self.y, self.pide, self.movil, self.fase = float(y), pide, movil, fase


def rayo(x, y, dx, dy, bloques, dianas, ignora=None):
    """lo primero que toca una bala que va derecho desde (x, y): devuelve
    (distancia, nx, ny, qué) con qué = None para el borde de la mesa."""
    t, nx, ny, que = 1e9, 0.0, 0.0, None
    if dx > 1e-9:
        t, nx = (X1 - BR - x) / dx, -1.0
    elif dx < -1e-9:
        t, nx = (X0 + BR - x) / dx, 1.0
    if dy > 1e-9:
        k = (Y1 - BR - y) / dy
        if k < t:
            t, nx, ny = k, 0.0, -1.0
    elif dy < -1e-9:
        k = (Y0 + BR - y) / dy
        if k < t:
            t, nx, ny = k, 0.0, 1.0
    for b in bloques:                      # rectángulos engordados por la bala
        ax, ay, bx, by = b[0] - BR, b[1] - BR, b[0] + b[2] + BR, b[1] + b[3] + BR
        if abs(dx) > 1e-9:
            ta, tb = (ax - x) / dx, (bx - x) / dx
            if ta > tb:
                ta, tb = tb, ta
        elif ax < x < bx:
            ta, tb = -1e9, 1e9
        else:
            continue
        if abs(dy) > 1e-9:
            tc, td = (ay - y) / dy, (by - y) / dy
            if tc > td:
                tc, td = td, tc
        elif ay < y < by:
            tc, td = -1e9, 1e9
        else:
            continue
        en = max(ta, tc)
        if en < min(tb, td) and -1e-6 <= en < t:
            t, que = en, b
            nx, ny = ((-1.0 if dx > 0 else 1.0), 0.0) if ta > tc else \
                (0.0, (-1.0 if dy > 0 else 1.0))
    for d in dianas:
        if d is ignora:
            continue
        fx_, fy = x - d.x, y - d.y
        b = fx_ * dx + fy * dy
        c = fx_ * fx_ + fy * fy - (DR + BR) ** 2
        disc = b * b - c
        if b < 0 and disc > 0:
            en = -b - math.sqrt(disc)
            if -1.0 <= en < t:
                t, que = max(0.0, en), d
                hx, hy = x + dx * t - d.x, y + dy * t - d.y
                m = math.hypot(hx, hy) or 1.0
                nx, ny = hx / m, hy / m
    return max(0.0, t), nx, ny, que


def espejo(dx, dy, nx, ny):
    k = 2 * (dx * nx + dy * ny)
    dx, dy = dx - k * nx, dy - k * ny
    m = math.hypot(dx, dy) or 1.0
    return dx / m, dy / m


def simular(ang, bloques, dianas):
    """qué dianas rompería un tiro en ese ángulo. no toca nada de la mesa."""
    x, y, dx, dy = CX, CY, math.cos(ang), -math.sin(ang)
    bl, di = list(bloques), list(dianas)
    n, rotas, ig = 0, [], None
    while n <= REBOTES:
        t, nx, ny, que = rayo(x, y, dx, dy, bl, di, ig)
        x, y = x + dx * t, y + dy * t
        ig = None
        if isinstance(que, Diana) and n >= que.pide:
            di.remove(que)
            rotas.append(que)
            if not di:
                break
            continue
        if que is not None and not isinstance(que, Diana):
            if que[4] == VIDRIO:
                bl.remove(que)
            elif que[4] == GOMA:
                n += 1
        elif que is not None:
            ig = que
        n += 1
        dx, dy = espejo(dx, dy, nx, ny)
    return rotas


ANGULOS = [ANG_MIN + (math.pi - 2 * ANG_MIN) * i / 71 for i in range(72)]


def armar_sala(n, rng):
    """un intento de sala número `n`: (bloques, dianas). puede salir mala."""
    celdas = [(c, f) for c in range(COLS) for f in range(FILAS)]
    rng.shuffle(celdas)
    usadas = set()

    def libre(c, f, w=1):
        return all((c + i, f) not in usadas and c + i < COLS for i in range(w))
    bloques = []
    espejado = rng.random() < 0.6                # la simetría se lee mejor
    for _ in range(min(5, 1 + n // 2)):
        c, f = celdas.pop()
        w = rng.choice((1, 2, 2))
        if f < 1 or not libre(c, f, w):
            continue
        p = rng.random()
        tipo = GOMA if n >= 3 and p < 0.3 else VIDRIO if n >= 5 and p < 0.5 else PARED
        pares = [(c, w)] + ([(COLS - c - w, w)] if espejado else [])
        for cc, ww in pares:
            if libre(cc, f, ww):
                usadas.update((cc + i, f) for i in range(ww))
                bloques.append((X0 + cc * CEL, Y0 + f * CEL + 7, ww * CEL, 14, tipo))
    dianas = []
    tope = min(4, (n + 1) // 2)                  # el número más alto posible
    for i in range(min(6, 2 + n // 2)):
        for _ in range(12):
            c, f = rng.choice(celdas)
            if libre(c, f):
                break
        else:
            continue
        usadas.add((c, f))
        pide = 0 if i == 0 else rng.randint(0, tope)
        if n == 1 and i == 1:
            pide = 1
        movil = n >= 7 and i == 1 and libre(c - 1, f) and libre(c + 1, f) and 0 < c < COLS - 1
        if movil:
            usadas.update(((c - 1, f), (c + 1, f)))
        dianas.append(Diana(X0 + (c + 0.5) * CEL, Y0 + (f + 0.5) * CEL, pide, movil,
                            rng.uniform(0, math.tau)))
    return bloques, dianas


class Mesa:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.sala = 0
        self.score = 0
        self.time = TIEMPO
        self.t = 0
        self.over = False
        self.bala = None                 # [x, y, dx, dy, rebotes, ignora]
        self.bloques, self.dianas = [], []
        self.prox = None
        self.cand = None                 # la sala que se está revisando
        self.respiro = 0
        self.tiros = 0                   # en esta sala
        self.secos = 0                   # tiros seguidos sin romper nada
        self.rotas = 0                   # con esta bala
        self.rotas_total = 0
        self.de_una = 0
        self.mejor = 0                   # el mejor rebote que rompió algo
        while self.prox is None:
            self._preparar(1)
        self._entrar([])

    # --- las salas -----------------------------------------------------------
    def _preparar(self, n, angulos=len(ANGULOS)):
        """busca la sala siguiente de a poco, unos pocos ángulos por frame: así
        nunca hay un tirón. sólo sirve si cada diana se rompe con algún tiro."""
        if self.prox is not None:
            return
        if self.cand is None:
            b, d = armar_sala(n, self.rng)
            if len(d) < 2:
                return
            self.cand = [b, d, set(), 0]
        b, d, vistas, i = self.cand
        for a in ANGULOS[i:i + angulos]:
            vistas.update(map(id, simular(a, b, d)))
        self.cand[3] = i + angulos
        if len(vistas) == len(d):
            self.prox, self.cand = (b, d), None
        elif self.cand[3] >= len(ANGULOS):
            self.cand = None

    def _entrar(self, ev):
        self.sala += 1
        self.bloques, self.dianas = list(self.prox[0]), list(self.prox[1])
        self.prox = None
        self.tiros = self.secos = 0
        self.bala = None
        ev.append(("sala", self.sala))

    def guia(self):
        """cuántos tramos del tiro se dibujan."""
        return 3 if self.sala <= 4 else 2

    def mult(self, n=None):
        n = self.bala[4] if n is None else n
        return 2 ** min(MULT_TOPE, n)

    # --- jugar -----------------------------------------------------------------
    def tirar(self, ang, ev):
        """lanza (o corta la bala que iba en el aire y lanza otra)."""
        if self.over or self.respiro:
            return False
        if self.bala is not None:
            self._muere(ev, cortada=True)
        ang = max(ANG_MIN, min(math.pi - ANG_MIN, ang))
        self.bala = [CX, CY, math.cos(ang), -math.sin(ang), 0, None]
        self.tiros += 1
        self.rotas = 0
        ev.append(("tiro", ang))
        return True

    def _muere(self, ev, cortada=False):
        b, self.bala = self.bala, None
        self.secos = 0 if self.rotas else self.secos + 1
        ev.append(("muere", b[0], b[1], cortada))
        if self.secos >= ABLANDA:
            self.secos = 0
            if any(d.pide for d in self.dianas):
                for d in self.dianas:
                    d.pide = max(0, d.pide - 1)
                ev.append(("ablanda", "las dianas ceden: -1"))
            else:                        # ya no piden nada: estorban las paredes
                self.bloques = [q[:4] + (VIDRIO,) for q in self.bloques]
                ev.append(("ablanda", "las paredes ceden: vidrio"))

    def step(self):
        ev = []
        if self.over:
            return ev
        self.t += 1
        self.time = min(self.time - 1, TOPE_T - self.t)
        for d in self.dianas:
            if d.movil:
                d.x = d.x0 + math.sin(d.fase + self.t * 0.03) * 24
        self._preparar(self.sala + 1, 6)
        if self.respiro:
            if self.respiro > 1 or self.prox is not None:
                self.respiro -= 1
            if not self.respiro:
                self._entrar(ev)
        elif self.bala is not None:
            self._avanzar(ev)
        if self.time <= 0:
            self.time = 0
            self.over = True
            ev.append(("fin",))
        return ev

    def _avanzar(self, ev):
        falta = VEL
        b = self.bala
        for _ in range(12):
            t, nx, ny, que = rayo(b[0], b[1], b[2], b[3], self.bloques, self.dianas, b[5])
            if t >= falta:
                b[0] += b[2] * falta
                b[1] += b[3] * falta
                return
            b[0] += b[2] * t
            b[1] += b[3] * t
            falta -= t
            b[5] = None
            if isinstance(que, Diana) and b[4] >= que.pide:
                self._romper(que, ev)
                if self.bala is None:
                    return
                continue                          # la atraviesa y sigue
            carga = 1
            if isinstance(que, Diana):
                b[5] = que
                ev.append(("aguanta", que.x, que.y, que.pide - b[4]))
            elif que is not None and que[4] == GOMA:
                carga = 2
            elif que is not None and que[4] == VIDRIO:
                self.bloques.remove(que)
                ev.append(("vidrio", que[0] + que[2] / 2, que[1] + 7, que[2]))
            b[4] += carga
            b[2], b[3] = espejo(b[2], b[3], nx, ny)
            ev.append(("rebote", b[0], b[1], b[4], nx, ny, carga))
            if b[4] > REBOTES:
                self._muere(ev)
                return

    def _romper(self, d, ev):
        self.dianas.remove(d)
        n = self.bala[4]
        self.rotas += 1
        self.rotas_total += 1
        self.mejor = max(self.mejor, n)
        gan = DIANA_VALE * self.mult()
        self.score += gan
        ev.append(("diana", d.x, d.y, gan, n, len(self.dianas)))
        if self.dianas:
            return
        una = self.tiros == 1
        gan = SALA_VALE * self.sala + (DE_UNA_VALE if una else 0)
        self.score += gan
        self.de_una += una
        self.time = min(TOPE_T - self.t, self.time + SALA_T + (DE_UNA_T if una else 0))
        self.bala = None
        self.respiro = RESPIRO
        ev.append(("limpia", self.sala, gan, una))


# --- la piel -----------------------------------------------------------------
(NEGRO, BLANCO, TXT, DIM, FONDO, FONDO2, LINEA, MARCO, MARCO2, LIMA, LIMA2, ROSA,
 ROSA2, CELE, CELE2, ORO, ORO2, ROJO, ROJO2, LILA, LILA2) = range(21)
PAL = [0x05060C, 0xFFFFFF, 0xEAF0F2, 0x6F8A92, 0x08191D, 0x0B2228, 0x12343B, 0x2A6A70,
       0x4FB0AE, 0xC8F24A, 0x5E8A1E, 0xFF5FA8, 0x8A2458, 0x7ADCFF, 0x2A6C9A, 0xFFC93C,
       0xA8641A, 0xFF5A3C, 0x7E1E1A, 0xB48CFF, 0x553A9A]
# la bala y las dianas comparten color: "traigo 2" y "pide 2" se ven iguales
CARGA = ((TXT, DIM), (CELE, CELE2), (LIMA, LIMA2), (ORO, ORO2), (ROSA, ROSA2), (ROJO, ROJO2))
SON = {"tiro": "laser", "muere": "cae", "aguanta": "toc", "vidrio": "rompe",
       "ablanda": "poder", "fin": "fin", "sala": "fase"}


def color(n):
    return CARGA[max(0, min(len(CARGA) - 1, n))]


class World:
    def __init__(self):
        self.m = Mesa()
        self.fx = fx.Fx(gravity=0.03, max_parts=280)
        self.f = 0
        self.ang = math.pi / 2 + 0.35
        self.mano = None                 # [x0, y0] donde apoyaste el dedo
        self.tenso = 0.0                 # cuánto está tirado, de 0 a 1
        self.cola = []
        self.brillos = []                # [x, y, nx, ny, vida, color]
        self.cartel = None
        self.entra = 0
        self.ultimo_tick = 0
        self._cartel("SALA 1", NOMBRES[1], LIMA)

    @property
    def over(self):
        return self.m.over

    @property
    def score(self):
        return self.m.score

    @property
    def intensidad(self):
        m = self.m
        return 3 if m.time < 12 * 60 else 2 if m.bala and m.bala[4] >= 4 else min(1, m.sala // 4)

    # --- input -----------------------------------------------------------------
    def _apuntar(self, ev):
        m = self.m
        mx, my = web.puntero()
        if pyxel.btnp(pyxel.MOUSE_BUTTON_LEFT):
            self.mano = [mx, my]
        if self.mano is not None:
            dx, dy = self.mano[0] - mx, self.mano[1] - my    # al revés: honda
            d = math.hypot(dx, dy)
            self.tenso = min(1.0, d / 60)
            if d > 8 and dy < 0.35 * d:           # tiras para abajo: sale arriba
                self.ang = max(ANG_MIN, min(math.pi - ANG_MIN, math.atan2(-dy, dx)))
            if not pyxel.btn(pyxel.MOUSE_BUTTON_LEFT):
                self.mano = None
                if self.tenso > 0.2:
                    m.tirar(self.ang, ev)
                self.tenso = 0.0
        p = mando.palanca()
        if p and self.mano is None:
            x, y = p[0], p[1]
            if math.hypot(x, y) > 0.55 and not 0.0 < y < 0.35:
                # hacia arriba apunta derecho; hacia abajo es una honda
                meta = math.atan2(abs(y), x if y <= 0 else -x)
                meta = max(ANG_MIN, min(math.pi - ANG_MIN, meta))
                self.ang += (meta - self.ang) * 0.22
            self.tenso = p[2]
        giro = (1 if pyxel.btn(pyxel.KEY_LEFT) or pyxel.btn(pyxel.KEY_A) else 0) \
            - (1 if pyxel.btn(pyxel.KEY_RIGHT) or pyxel.btn(pyxel.KEY_D) else 0)
        if giro:                                  # parte fino y después acelera
            self.gira = min(24, getattr(self, "gira", 0) + 1)
            self.ang += giro * (0.004 + 0.0015 * self.gira)
            self.ang = max(ANG_MIN, min(math.pi - ANG_MIN, self.ang))
        else:
            self.gira = 0
        tick = int(self.ang * 14)
        if tick != self.ultimo_tick:              # la honda cruje al apuntar
            self.ultimo_tick = tick
            sonido.son("grano", 0.8)
        if pyxel.btnp(pyxel.KEY_SPACE) or pyxel.btnp(pyxel.KEY_UP) \
                or pyxel.btnp(pyxel.KEY_RETURN):
            m.tirar(self.ang, ev)

    def update(self):
        self.f += 1
        self.entra += 1
        ev = []
        self._apuntar(ev)
        ev += self.m.step()
        for e in ev:
            self._efecto(e)
        b = self.m.bala
        if b:
            self.cola.append((b[0], b[1], b[4]))
        if self.cola and (not b or len(self.cola) > 18):
            self.cola.pop(0)
        self.brillos = [[*q[:4], q[4] - 1, q[5]] for q in self.brillos if q[4] > 1]
        if self.cartel:
            self.cartel[3] -= 1
            if self.cartel[3] <= 0:
                self.cartel = None
        s = self.m.time // 60
        if self.m.time % 60 == 0 and 0 < s <= 5:
            sonido.son("cuenta", 0.8)
        self.fx.update()

    def _cartel(self, s, sub, col, vida=70):
        self.cartel = [s, sub, col, vida]

    def _efecto(self, ev):
        k, f = ev[0], self.fx
        sonido.eventos(SON, ev)
        if k == "tiro":
            f.burst(CX, CY, (BLANCO, CELE, CELE2), n=10, speed=2.0, life=14,
                    angle=-ev[1], spread=0.9)
            self.cola = []
        elif k == "rebote":
            n, col = ev[3], color(ev[3])
            sonido.son("nota", sonido.escala(n))        # cada rebote, una nota más
            f.burst(ev[1], ev[2], (BLANCO,) + col, n=6 + n, speed=1.4 + n * 0.15, life=14,
                    angle=math.atan2(ev[5], ev[4]), spread=2.4)
            self.brillos.append([ev[1], ev[2], ev[4], ev[5], 12, col[0]])
            if ev[6] > 1:
                f.popup(ev[1], ev[2] - 6, "¡GOMA! +2", ROSA, life=26)
            f.shake(1 + n // 4)
        elif k == "aguanta":
            f.popup(ev[1], ev[2] - 16, "le falta %d" % ev[3], TXT, life=30)
        elif k == "vidrio":
            f.burst(ev[1], ev[2], (BLANCO, CELE, CELE2), n=24, speed=2.0, life=24)
        elif k == "diana":
            _, x, y, gan, n, quedan = ev
            col = color(n)
            sonido.son("smash" if n >= 3 else "rompe", 0.9 + 0.08 * n)
            sonido.son("moneda", sonido.escala(self.m.rotas - 1))
            f.burst(x, y, (BLANCO,) + col, n=16 + n * 4, speed=2.0 + n * 0.25, life=26)
            f.popup(x, y - 16, "+%d" % gan + (" x%d" % (gan // DIANA_VALE) if n else ""),
                    ORO if n >= 3 else TXT, life=44)
            f.shake(2 + min(5, n))
            f.parar(3 + min(5, n) + (4 if not quedan else 0))
            if n >= 4:
                f.destello(col[0], 5)
        elif k == "limpia":
            una = ev[3]
            sonido.son("record" if una else "vida")
            self._cartel("¡DE UNA!" if una else "¡LIMPIA!", "+%d · más tiempo" % ev[2],
                         ORO if una else LIMA, 40)
            f.destello(ORO if una else LIMA, 7)
        elif k == "sala":
            self.entra = 0
            self._cartel("SALA %d" % ev[1], NOMBRES.get(ev[1], ""), LIMA, 55)
        elif k == "ablanda":
            f.popup(W / 2, CY - 40, ev[1], ORO, life=60)
        elif k == "muere":
            f.burst(ev[1], ev[2], (TXT, DIM), n=8, speed=1.0, life=16)

    # --- dibujo --------------------------------------------------------------
    def draw(self):
        m, f = self.m, self.f
        sx, sy = self.fx.offset()
        pyxel.cls(FONDO)
        pyxel.camera(-sx, -sy)
        for i in range(COLS):                          # el paño, a cuadros
            for j in range(FILAS + 4):
                if (i + j) % 2:
                    pyxel.rect(X0 + i * CEL, Y0 + j * CEL, CEL, min(CEL, Y1 - Y0 - j * CEL),
                               FONDO2)
        b = m.bala
        col = color(b[4])[0] if b else MARCO2
        pyxel.rectb(X0 - 1, Y0 - 1, X1 - X0 + 2, Y1 - Y0 + 2, col)
        pyxel.rectb(X0 - 2, Y0 - 2, X1 - X0 + 4, Y1 - Y0 + 4, MARCO)
        pyxel.rectb(X0 - 4, Y0 - 4, X1 - X0 + 8, Y1 - Y0 + 8, LINEA)
        cae = max(0, 14 - self.entra)                  # la sala nueva cae en su lugar
        for q in m.bloques:
            self._bloque(q, -cae * cae // 2)
        if not m.respiro:
            self._guia()
        for d in m.dianas:
            self._diana(d, -cae * cae // 2)
        for x, y, nx, ny, v, c in self.brillos:        # la pared se enciende
            L = v * 2
            pyxel.line(x - ny * L, y - nx * L, x + ny * L, y + nx * L, c if v > 5 else MARCO)
        for i, (x, y, n) in enumerate(self.cola):
            c = color(n)
            r = (i * (2 + n // 3)) // max(1, len(self.cola))
            pyxel.circ(int(x), int(y), r, c[1] if i < len(self.cola) // 2 else c[0])
        if b:
            c = color(b[4])
            r = BR + min(3, b[4] // 2)
            pyxel.circ(int(b[0]), int(b[1]), r + 1, c[1])
            pyxel.circ(int(b[0]), int(b[1]), r, c[0])
            pyxel.circ(int(b[0]), int(b[1]), 2, BLANCO)
            if b[4]:
                text(int(b[0]) + r + 4, int(b[1]) - 8, "x%d" % m.mult(), c[0])
        self._honda()
        self.fx.draw()
        pyxel.camera()
        self.fx.draw_flash(0, HUD, W, H - HUD)
        self._hud()
        if self.cartel:
            s, sub, col, v = self.cartel
            if v > 10 or v % 4 < 2:
                y = Y0 + FILAS * CEL + 8           # bajo la grilla: no tapa dianas
                pyxel.dither(0.7)
                pyxel.rect(X0, y - 8, X1 - X0, 44, NEGRO)
                pyxel.dither(1.0)
                big_ctext(W / 2, y, s, col, 3, NEGRO)
                ctext(W / 2, y + 24, sub, BLANCO)

    def _bloque(self, q, dy):
        x, y, w, h, tipo = int(q[0]), int(q[1]) + dy, int(q[2]), int(q[3]), q[4]
        luz, som = ((MARCO2, MARCO), (ROSA, ROSA2), (CELE, CELE2))[tipo]
        pyxel.rect(x + 2, y + 3, w, h, NEGRO)
        if tipo == VIDRIO:
            pyxel.dither(0.5)
            pyxel.rect(x, y, w, h, som)
            pyxel.dither(1.0)
            pyxel.rectb(x, y, w, h, luz)
            pyxel.line(x + 4, y + h - 3, x + 12, y + 2, BLANCO)
        else:
            pyxel.rect(x, y, w, h, som)
            pyxel.rect(x, y, w, 2, luz)
            pyxel.rectb(x, y, w, h, luz)
            if tipo == GOMA:
                for i in range(x + 5, x + w - 5, 7):
                    pyxel.line(i, y + h - 4, i + 3, y + 4, luz)

    def _diana(self, d, dy):
        x, y = int(d.x), int(d.y) + dy
        luz, som = color(d.pide)
        b = self.m.bala
        lista = (b[4] if b else 0) >= d.pide           # ¿la romperías ahora?
        pyxel.circ(x + 1, y + 3, DR, NEGRO)
        pyxel.circ(x, y, DR, luz)
        pyxel.circ(x, y, DR - 2, som if d.pide else FONDO)
        pyxel.circb(x, y, DR - 4, luz)
        if d.pide:
            pyxel.circ(x, y, DR - 4, NEGRO)
            big_text(x - 3, y - 5, "%d" % d.pide, luz, 2)
        else:
            pyxel.circ(x, y, 3, luz)
        if lista and b and (self.f // 3) % 2:
            pyxel.circb(x, y, DR + 2, BLANCO)
        elif lista and (self.f // 8) % 4 == 0:
            pyxel.circb(x, y, DR + 1, luz)

    def _guia(self):
        """el tiro, dibujado antes de que pase: puntos que corren."""
        m = self.m
        if m.bala is not None and self.mano is None:
            return
        x, y, dx, dy = CX, CY, math.cos(self.ang), -math.sin(self.ang)
        n, ig, corre = 0, None, (self.f // 2) % 8
        for _ in range(m.guia() + 3):
            t, nx, ny, que = rayo(x, y, dx, dy, m.bloques, m.dianas, ig)
            c = color(n)
            s = 8 - corre
            while s < t:
                pyxel.rect(int(x + dx * s), int(y + dy * s), 2, 2, c[0])
                s += 8
            corre = int(corre + t) % 8
            x, y = x + dx * t, y + dy * t
            ig = None
            if isinstance(que, Diana):
                pyxel.circb(int(que.x), int(que.y), DR + 3, BLANCO if n >= que.pide else ROJO)
                if n >= que.pide:
                    ig = que
                    continue
                ig = que
            n += 2 if que is not None and not isinstance(que, Diana) and que[4] == GOMA else 1
            if n >= m.guia():
                pyxel.circb(int(x), int(y), 3, color(n)[0])
                return
            dx, dy = espejo(dx, dy, nx, ny)

    def _honda(self):
        x, y = int(CX), int(CY)
        dx, dy = math.cos(self.ang), -math.sin(self.ang)
        k = 6 + self.tenso * 14
        px, py = x - dx * k, y - dy * k
        ox, oy = -dy * 11, dx * 11
        pyxel.circ(x, y + 1, 13, NEGRO)
        pyxel.circb(x, y, 13, MARCO2)
        for s in (-1, 1):                              # los dos elásticos
            pyxel.line(x + ox * s, y + oy * s, px, py, ROSA)
            pyxel.circ(x + ox * s, y + oy * s, 2, BLANCO)
        if self.m.bala is None or self.mano is not None:
            pyxel.circ(px, py, BR, TXT)
            pyxel.pset(px - 1, py - 1, BLANCO)
        if self.m.sala == 1 and self.m.tiros == 0 and self.mano is None \
                and not self.cartel:
            yy = y - 30 + (self.f // 5) % 14           # la mano que enseña
            pyxel.tri(x - 5, yy, x + 5, yy, x, yy + 7, ORO)
            ctext(x, y - 42, "tira hacia atrás y suelta", BLANCO)

    def _hud(self):
        m, f = self.m, self.f
        pyxel.rect(0, 0, W, HUD - 2, NEGRO)
        pyxel.rect(0, HUD - 3, W, 2, LINEA)
        pyxel.rect(0, HUD - 3, int(W * min(1.0, m.time / TIEMPO)), 2,
                   ROJO if m.time < 600 else LIMA)
        big_text(6, 7, "%d" % m.score, TXT, 2)
        ctext(W / 2 + 14, 3, "sala", DIM)
        big_ctext(W / 2 + 14, 11, "%d" % m.sala, LIMA, 2)
        seg = (m.time + 59) // 60
        s = str(seg)
        big_text(W - 6 - big_width(s, 2), 7, s, ROJO if seg <= 10 and (f // 10) % 2 else TXT, 2)
        n = m.bala[4] if m.bala else 0                 # la carga de la bala
        for i in range(MULT_TOPE):
            pyxel.rect(150 + i * 8, 10, 6, 8, color(i + 1)[0] if i < n else LINEA)


class Game:
    def __init__(self):
        Cabinet(
            game_id="rebote", title="REBOTE",
            subtitle="una sola bala, y vale por sus rebotes",
            howto=["tira hacia atrás y suelta",
                   "el número: cuántos rebotes pide la diana",
                   "cada rebote dobla lo que paga (x32)",
                   "vacía la sala de una: más puntos y tiempo",
                   "si vas mal, tira de nuevo sin esperar"],
            width=W, height=H, palette=PAL, scale=2,
            ui=UIColors(bg=FONDO, text=TXT, dim=DIM, accent=LIMA, warn=ROSA,
                        shadow=NEGRO, panel=LINEA),
            make_world=lambda: World(),
        ).run()


if __name__ == "__main__":
    Game()
