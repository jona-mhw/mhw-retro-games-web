"""gancho — mantén para colgarte, suelta para volar. la marea sube.

un solo botón. mientras lo aprietas, la cuerda te engancha al ancla marcada y
giras alrededor; al soltar sales disparado en la dirección que llevabas. todo
el juego es elegir ese instante. una línea de puntos muestra para dónde
saldrías, así se entiende sin leer nada.

- **la marea** sube cada vez más rápido y nunca se queda muy atrás: siempre
  está por alcanzarte.
- **la cadena**: anclas nuevas una tras otra multiplican, hasta x5. volver a la
  misma, demorarse o chocar con una púa la corta.
- **anclas**: las que se mueven, las que se quiebran si te quedas y las doradas,
  que te lanzan mucho más lejos.
- la partida dura 90 segundos: los últimos 15 son marea viva y todo vale doble.

la lógica vive en Trepada, sin pyxel. `python -m games.gancho.test_gancho`.
"""
import math
import random

import pyxel

from pixelkit import fx, mando, sonido
from pixelkit.arcade import Cabinet, UIColors
from pixelkit.pxtext import big_ctext, big_text, big_width, ctext, text

W, H = 240, 360
HUD = 28
TIME = 90 * 60
VIVA = 15 * 60                   # la marea viva: los últimos 15 s
R = 6                            # el radio de tu bicho
BORDE = 7                        # las paredes de los lados

G = 0.115                        # la gravedad en vuelo
VMAX = 8.0
GIRO_V = 4.7                     # la velocidad a la que te lleva la cuerda
GIRO_MIN = 3.5
CUERDA = 42                      # el largo al que se recoge
RECOGE = 1.7
ALCANCE = 124                    # hasta dónde llega el gancho
SALIDA = 1.12                    # el empujón al soltar
SALIDA_ORO = 1.5
QUIEBRE = 75                     # lo que aguanta un ancla frágil

NORMAL, MOVIL, FRAGIL, ORO = range(4)

PISO = 60.0                      # el techo del que partes
MAREA_ESPERA = 5 * 60            # el que recién aprende tiene un respiro
MAREA_V0, MAREA_V1 = 0.32, 1.35  # px por frame, al empezar y al final
MAREA_LEJOS, MAREA_CERCA = 340, 165   # lo más atrás que queda, al empezar y al final
LUZ_VALE = 5
PASO_VALE = 10                   # cada ancla nueva
CADENA_TTL = 150
MULT_MAX = 5


class Ancla:
    __slots__ = ("x0", "x", "y", "tipo", "fase", "vida", "usada", "i")

    def __init__(self, x, y, tipo=NORMAL, fase=0.0, i=0):
        self.x0 = self.x = x
        self.y, self.tipo, self.fase, self.i = y, tipo, fase, i
        self.vida = QUIEBRE
        self.usada = False


class Trepada:
    """la subida entera. y crece hacia abajo; el piso está en 0 y se sube a
    los negativos. `step(aprieta)` avanza un frame y devuelve los eventos."""

    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.time = TIME
        self.over = False
        self.anclas = [Ancla(W / 2, -90.0)]
        self.luces = []                  # [x, y]
        self.puas = []                   # [x, y]
        self.n = 1
        self.x, self.y = W / 2, -30.0
        self.vx, self.vy = 1.2, -3.2     # arrancas saltando hacia el primer ancla
        self.ancla = None
        self.largo = self.ang = self.giro = 0.0
        self.lado = 1
        self.t_col = 0                   # frames colgado
        self.ultima = None               # la que acabas de soltar
        self.ultima_t = 0
        self.aturdido = 0
        self.alto = 0.0
        self.puntos = 0
        self.cadena = 0
        self.cadena_t = 0
        self.mejor = 0
        self.marea = 120.0
        self.viva = False
        self.luces_n = 0
        self.causa = None
        self._poblar()

    # --- consultas ---------------------------------------------------------
    @property
    def score(self):
        return self.puntos + int(self.alto / 10)

    def mult(self):
        return min(MULT_MAX, 1 + self.cadena // 3) * (2 if self.viva else 1)

    def objetivo(self):
        """el ancla a la que te colgarías ahora: la más cercana que tire hacia
        arriba. es la que la piel marca, así que nunca hay sorpresas."""
        mejor, val = None, 1e9
        for a in self.anclas:
            if a.vida <= 0 or (a is self.ultima and self.ultima_t > 0):
                continue
            dy = self.y - a.y                  # positivo: está más arriba
            if dy < -30:
                continue
            d = math.hypot(a.x - self.x, dy)
            if d > ALCANCE:
                continue
            v = d - 0.75 * dy + (30 if a.usada else 0)
            if v < val:
                mejor, val = a, v
        return mejor

    def salida(self):
        """la velocidad con la que saldrías si soltaras ahora."""
        k = SALIDA_ORO if self.ancla.tipo == ORO else SALIDA
        v = self.giro * k
        return (-math.sin(self.ang) * self.lado * v, math.cos(self.ang) * self.lado * v)

    # --- el camino ---------------------------------------------------------
    def _poblar(self):
        """siempre hay anclas para dos pantallas más arriba."""
        while self.anclas[-1].y > self.y - 2 * H:
            u, i, r = self.anclas[-1], self.n, self.rng
            y = u.y - r.uniform(58, 80 + min(22, i * 0.5))
            lado = -1 if u.x0 > W / 2 else 1
            if r.random() < 0.25:
                lado = -lado
            x = max(44, min(W - 44, u.x0 + lado * r.uniform(28, 92)))
            p, tipo = r.random(), NORMAL
            if i > 5 and p < 0.24:
                tipo = MOVIL
            elif i > 10 and p < 0.44:
                tipo = FRAGIL
            elif i > 3 and p > 0.9:
                tipo = ORO
            a = Ancla(x, y, tipo, r.uniform(0, math.tau), i)
            for k in range(1, 4):               # luces que dibujan el camino
                t = k / 4
                comba = math.sin(t * math.pi) * 16 * lado
                self.luces.append([u.x0 + (x - u.x0) * t + comba, u.y + (y - u.y) * t])
            if i > 8 and i % 4 == 0:            # la púa, del lado que no toca
                self.puas.append([24.0 if x > W / 2 else W - 24.0, y + r.uniform(-14, 14)])
            self.anclas.append(a)
            self.n += 1
        fondo = self.marea + 60
        if self.anclas[0].y > fondo and len(self.anclas) > 3:
            self.anclas = [a for a in self.anclas if a.y <= fondo or a is self.ancla]
            self.luces = [q for q in self.luces if q[1] <= fondo]
            self.puas = [q for q in self.puas if q[1] <= fondo]

    # --- un frame ------------------------------------------------------------
    def step(self, aprieta):
        ev = []
        if self.over:
            return ev
        self.time -= 1
        jug = TIME - self.time
        if not self.viva and self.time <= VIVA:
            self.viva = True
            ev.append(("viva",))
        if self.ultima_t:
            self.ultima_t -= 1
        if self.aturdido:
            self.aturdido -= 1
        if self.cadena_t:
            self.cadena_t -= 1
            if not self.cadena_t and self.cadena:
                if self.cadena >= 3:
                    ev.append(("cadena_rota", self.x, self.y))
                self.cadena = 0
        for a in self.anclas:
            if a.tipo == MOVIL:
                a.x = a.x0 + math.sin(a.fase + jug * 0.028) * 30

        if self.ancla is None:
            if aprieta and not self.aturdido:
                a = self.objetivo()
                if a is not None:
                    self._enganchar(a, ev)
        elif not aprieta:
            self._soltar(ev)
        if self.ancla is not None:
            self._girar(ev)
        else:
            self._volar(ev)

        self._tomar(ev)
        if -self.y > self.alto:
            self.alto = -self.y
        # la marea: acelera con el reloj y no se deja sacar mucha ventaja
        k = jug / TIME
        if jug > MAREA_ESPERA:
            self.marea -= MAREA_V0 + (MAREA_V1 - MAREA_V0) * k + (0.35 if self.viva else 0)
        self.marea = min(self.marea, self.y + MAREA_LEJOS + (MAREA_CERCA - MAREA_LEJOS) * k)
        self._poblar()
        if self.y + R > self.marea:
            self.over, self.causa = True, "marea"
            ev.append(("ahogado", self.x, self.marea))
        elif self.time <= 0:
            self.time = 0
            self.over, self.causa = True, "tiempo"
            ev.append(("aguantaste",))
        return ev

    def _enganchar(self, a, ev):
        dx, dy = self.x - a.x, self.y - a.y
        self.ancla = a
        self.largo = max(20.0, math.hypot(dx, dy))
        self.ang = math.atan2(dy, dx)
        # sigues girando para el lado al que ya ibas
        vt = -math.sin(self.ang) * self.vx + math.cos(self.ang) * self.vy
        self.lado = 1 if vt >= 0 else -1
        self.giro = max(GIRO_MIN, min(VMAX, abs(vt)))
        self.t_col = 0
        nueva = not a.usada
        if nueva:
            a.usada = True
            self.cadena += 1
            self.cadena_t = CADENA_TTL
            self.mejor = max(self.mejor, self.cadena)
            gan = PASO_VALE * self.mult()
            self.puntos += gan
            ev.append(("gancho", a.x, a.y, gan, a.tipo))
            if self.cadena % 3 == 0 and self.cadena <= 3 * (MULT_MAX - 1):
                ev.append(("mult", self.x, self.y, self.mult()))
        else:
            ev.append(("otra_vez", a.x, a.y))

    def _soltar(self, ev):
        a = self.ancla
        self.vx, self.vy = self.salida()
        self.ancla = None
        self.ultima, self.ultima_t = a, 26
        ev.append(("suelta", self.x, self.y, a.tipo))

    def _girar(self, ev):
        a = self.ancla
        self.t_col += 1
        if self.largo > CUERDA:
            self.largo = max(CUERDA, self.largo - RECOGE)
        elif self.largo < CUERDA:
            self.largo = min(CUERDA, self.largo + RECOGE)
        self.giro += (GIRO_V - self.giro) * 0.05 + G * 0.35 * math.cos(self.ang) * self.lado
        self.giro = max(GIRO_MIN, min(VMAX, self.giro))
        self.ang += self.lado * self.giro / self.largo
        self.x = a.x + math.cos(self.ang) * self.largo
        self.y = a.y + math.sin(self.ang) * self.largo
        if self.x < BORDE + R or self.x > W - BORDE - R:   # la pared te devuelve
            self.x = max(BORDE + R, min(W - BORDE - R, self.x))
            self.ang = math.atan2(self.y - a.y, self.x - a.x)
            self.lado = -self.lado
            ev.append(("pared", self.x, self.y))
        if self.cadena_t and self.t_col > 40:   # colgado mucho rato, se enfría antes
            self.cadena_t = max(1, self.cadena_t - 1)
        if a.tipo == FRAGIL:
            a.vida -= 1
            if a.vida <= 0:
                self._soltar(ev)
                ev.append(("quiebra", a.x, a.y))

    def _volar(self, ev):
        self.vy = min(VMAX, self.vy + G)
        self.x += self.vx
        self.y += self.vy
        if self.y > PISO and self.marea > PISO + R:   # el techo de donde saliste
            self.y, self.vy = PISO, -5.2              # te devuelve, hasta que la
            ev.append(("techo", self.x, self.y))      # marea lo tapa
        if self.x < BORDE + R or self.x > W - BORDE - R:
            self.x = max(BORDE + R, min(W - BORDE - R, self.x))
            self.vx = -self.vx * 0.85
            ev.append(("pared", self.x, self.y))

    def _tomar(self, ev):
        quedan = []
        for q in self.luces:
            if abs(q[1] - self.y) < 17 and abs(q[0] - self.x) < 17:
                self.luces_n += 1
                gan = LUZ_VALE * self.mult()
                self.puntos += gan
                ev.append(("luz", q[0], q[1], gan))
            else:
                quedan.append(q)
        self.luces = quedan
        for q in self.puas:
            dx, dy = self.x - q[0], self.y - q[1]
            if dx * dx + dy * dy < (R + 8) ** 2 and not self.aturdido:
                d = math.hypot(dx, dy) or 1.0
                self.ancla = None
                self.vx, self.vy = dx / d * 3.0, max(-1.5, dy / d * 3.0)
                self.aturdido = 26
                self.cadena = self.cadena_t = 0
                ev.append(("pua", q[0], q[1]))
                break


# --- la piel -----------------------------------------------------------------
(NEGRO, BLANCO, TXT, DIM, PANEL, CIAN, CIAN2, CIAN3, ORO1, ORO2, ORO3, ROSA,
 ROSA2, ROJO, ROJO2, VERDE, VERDE2, MAR0, MAR1, MAR2, ESPUMA, PARED, PARED2,
 LUNA) = range(24)
PAL = [0x05060F, 0xFFFFFF, 0xE8ECF5, 0x7B86B0, 0x10142C, 0x38E8E0, 0x1C8F9C, 0x0F4654,
       0xFFF4B0, 0xFFC93C, 0xB0701A, 0xFF6EC7, 0x8E2C74, 0xFF5A4A, 0x7A1A22, 0x9AE84A,
       0x3C7A2A, 0x7A1450, 0xC4246A, 0xFF4F7A, 0xFFC4D0, 0x1C2350, 0x2E3A7C, 0xC8D4FF]
CIELO0 = len(PAL)
# el cielo de cada tramo, de abajo hacia arriba: el paisaje cuenta cuánto subiste
CIELOS = ((0x1A0F38, 0x120C2C, 0x0B0920), (0x0C2440, 0x0A1A34, 0x081024),
          (0x0A3338, 0x08242C, 0x07151E), (0x34163C, 0x240F30, 0x140A20),
          (0x3A2414, 0x28180F, 0x160E0C))
for _c in CIELOS:
    PAL += _c
TRAMO = 2600                     # px de subida por paisaje
TRAMOS = ("LOS TEJADOS", "LAS ANTENAS", "LA AURORA", "LA IONOSFERA", "EL BORDE DEL SOL")
ANCLA_COL = {NORMAL: (CIAN, CIAN2), MOVIL: (ROSA, ROSA2), FRAGIL: (ROJO, ROJO2),
             ORO: (ORO2, ORO3)}
SON = {"suelta": "vuelo", "luz": "moneda", "pared": "pared", "techo": "salto", "quiebra": "rompe",
       "pua": "dano", "viva": "alerta", "ahogado": "agua", "aguantaste": "vida",
       "cadena_rota": "pierde", "mult": "poder", "otra_vez": "toc"}
PESO = {"pua": 8, "mult": 2, "gancho": 1}


class World:
    def __init__(self):
        self.t = Trepada()
        self.fx = fx.Fx(gravity=0.05, max_parts=260)
        self.cam = self.t.y - H * 0.6
        self.f = 0
        self.cola = []
        self.cartel = None
        self.tramo = 0
        self.golpe = 0               # el bicho se estira al engancharse
        r = random.Random(4)
        self.estrellas = [(r.randrange(W), r.randrange(H * 2), r.choice((0.12, 0.25)))
                          for _ in range(60)]
        self.torres = [(i * 27 - 6, r.randrange(24, 90), r.randrange(17, 27)) for i in range(10)]

    @property
    def over(self):
        return self.t.over

    @property
    def score(self):
        return self.t.score

    @property
    def intensidad(self):
        t = self.t
        return 3 if t.viva else 2 if t.marea - t.y < 90 else 1 if t.cadena >= 6 else 0

    def aprieta(self):
        return pyxel.btn(pyxel.KEY_SPACE) or pyxel.btn(pyxel.MOUSE_BUTTON_LEFT) \
            or pyxel.btn(pyxel.KEY_UP) or pyxel.btn(pyxel.KEY_RETURN)

    def update(self):
        t = self.t
        self.f += 1
        for ev in t.step(self.aprieta()):
            self._efecto(ev)
        if t.ancla is not None:          # la cuerda tira más mientras más rápido giras
            v = min(1.0, abs(t.giro) / (GIRO_V * 1.5))
            mando.cuerda(v)
            mando.fondo(0.06 + 0.2 * v)
        cerca = t.marea - t.y
        if cerca < 90 and self.f % 40 < 6 and not t.over:     # la marea late en las manos
            mando.fondo(0.0, 0.2 + 0.4 * (1 - max(0, cerca) / 90))
        self.cola.append((t.x, t.y))
        if len(self.cola) > 16:
            self.cola.pop(0)
        # la cámara va adelante cuando subes y cede de a poco cuando caes
        meta = t.y - H * 0.6 + (min(0, t.vy) * 7 if t.ancla is None else 0)
        self.cam += (meta - self.cam) * (0.13 if meta < self.cam else 0.07)
        self.golpe = max(0, self.golpe - 1)
        if self.cartel:
            self.cartel[3] -= 1
            if self.cartel[3] <= 0:
                self.cartel = None
        n = min(len(TRAMOS) - 1, int(t.alto // TRAMO))
        if n != self.tramo:
            self.tramo = n
            self._cartel(TRAMOS[n], "%d metros" % (t.alto / 10), ORO2)
            self.fx.destello(BLANCO, 6)
            sonido.son("fase")
        self.fx.update()

    def _cartel(self, s, sub, col, vida=80):
        self.cartel = [s, sub, col, vida]

    def _efecto(self, ev):
        k, t, f = ev[0], self.t, self.fx
        sonido.eventos(SON, ev, sonido.escala(t.cadena % 11) if k == "luz" else
                       1.4 if k == "suelta" and ev[3] == ORO else 1.0)
        if k in PESO:
            f.parar(PESO[k])
        if k == "gancho":
            sonido.son("gancho", sonido.escala(t.cadena - 1))
            col = ANCLA_COL[ev[4]]
            f.burst(ev[1], ev[2], (BLANCO,) + col, n=14, speed=2.2, life=18, gravity=0)
            f.popup(ev[1], ev[2] - 16, "+%d" % ev[3], ORO2 if t.mult() > 1 else TXT)
            self.golpe = 8
        elif k == "suelta":
            f.burst(ev[1], ev[2], (BLANCO, ORO2, ORO3) if ev[3] == ORO else
                    (BLANCO, CIAN, CIAN2), n=20 if ev[3] == ORO else 9, speed=1.8,
                    life=20, angle=math.atan2(-t.vy, -t.vx), spread=1.2)
            if ev[3] == ORO:
                f.shake(3)
        elif k == "mult":
            f.popup(ev[1], ev[2] - 24, "¡CADENA x%d!" % ev[3], ROSA, life=50)
        elif k == "luz":
            f.burst(ev[1], ev[2], (BLANCO, ORO1, ORO2), n=5, speed=1.2, life=12)
        elif k == "pared":
            f.burst(ev[1], ev[2], (BLANCO, PARED2), n=5, speed=1.2, life=10)
        elif k == "quiebra":
            f.burst(ev[1], ev[2], (BLANCO, ROJO, ROJO2), n=24, speed=2.6, life=26)
            f.shake(3)
        elif k == "pua":
            f.burst(ev[1], ev[2], (BLANCO, ROJO, ROJO2), n=26, speed=2.8, life=26)
            f.popup(ev[1], ev[2] - 16, "¡AY!", ROJO)
            f.shake(6)
            f.destello(ROJO, 5)
        elif k == "viva":
            self._cartel("¡MAREA VIVA!", "15 segundos · todo vale doble", MAR2, 100)
            f.shake(5)
            f.destello(MAR2, 7)
        elif k == "cadena_rota":
            f.popup(ev[1], ev[2] - 18, "cadena rota", DIM)
        elif k == "ahogado":
            f.burst(ev[1], ev[2], (BLANCO, ESPUMA, MAR2, MAR1), n=50, speed=3.4, life=40,
                    angle=-math.pi / 2, spread=2.0)
            f.shake(8)
        elif k == "aguantaste":
            self._cartel("¡LLEGASTE!", "la marea se queda abajo", ORO2, 200)

    # --- dibujo --------------------------------------------------------------
    def draw(self):
        t, f = self.t, self.f
        sx, sy = self.fx.offset()
        cam = int(self.cam) - sy
        self._cielo(cam)
        pyxel.camera(-sx, 0)
        for x in (0, W - BORDE):                      # las paredes, con remaches
            pyxel.rect(x, 0, BORDE, H, PARED)
            pyxel.rect(x + (BORDE - 1 if x == 0 else 0), 0, 1, H, PARED2)
            for y in range(-(cam % 40), H, 40):
                pyxel.rect(x + 2, y, 2, 2, PARED2)
        ty = int(PISO) + R - cam                             # el techo de donde saliste
        if ty < H:
            pyxel.rect(0, ty, W, H, PARED)
            pyxel.rect(0, ty, W, 2, CIAN2)
            for x in range(6, W, 24):
                pyxel.rect(x, ty + 8, 12, 3, PARED2)
        for q in t.luces:
            y = int(q[1]) - cam
            if -4 < y < H:
                r = 1 + (f // 10 + int(q[1])) % 2
                pyxel.circ(int(q[0]), y, r, ORO2)
                pyxel.pset(int(q[0]), y, BLANCO)
        for q in t.puas:
            self._pua(int(q[0]), int(q[1]) - cam)
        meta = t.objetivo() if t.ancla is None and not t.over else None
        for a in t.anclas:
            y = int(a.y) - cam
            if -20 < y < H + 20 and a.vida > 0:
                self._ancla(a, int(a.x), y, a is meta)
        if meta is not None:                          # a quién te colgarías
            self._puntos(t.x, t.y - cam, meta.x, meta.y - cam)
        if t.ancla is not None and not t.over:
            self._cuerda(cam)
        self._bicho(cam)
        self._marea(cam)
        self.fx.draw(0, cam)
        pyxel.camera()
        self.fx.draw_flash(0, HUD, W, H - HUD)
        self._hud()
        if self.cartel:
            s, sub, col, v = self.cartel
            if v > 14 or v % 4 < 2:
                k = 3 if big_width(s, 3) < W - 16 else 2
                big_ctext(W / 2, 74, s, col, k, NEGRO)
                ctext(W / 2, 98, sub, BLANCO)

    def _cielo(self, cam):
        c = CIELO0 + self.tramo * 3
        pyxel.cls(c + 1)
        pyxel.rect(0, 0, W, 90, c + 2)
        pyxel.rect(0, 260, W, 100, c)
        pyxel.dither(0.5)
        pyxel.rect(0, 90, W, 34, c + 2)
        pyxel.rect(0, 226, W, 34, c)
        pyxel.dither(1.0)
        for i, (x, y, k) in enumerate(self.estrellas):
            yy = int(y - cam * k) % (H + 20)
            if (self.f // 24 + i) % 7:
                pyxel.pset(x, yy, LUNA if k > 0.2 else DIM)
        ly = int(130 - cam * 0.03) % (H + 120) - 40    # la luna, que casi no se mueve
        pyxel.circ(182, ly, 17, LUNA)
        pyxel.circ(188, ly - 4, 15, c + 2)
        base = int(H - 20 - cam * 0.35)                # los tejados quedan atrás
        if base - 100 < H:
            for x, alto, an in self.torres:
                pyxel.rect(x, base - alto, an, alto + 400, PANEL)
                for j in range(4):
                    if (x + j) % 3:
                        pyxel.rect(x + 4 + (j % 2) * 8, base - alto + 6 + j * 11, 3, 4, ORO3)

    def _ancla(self, a, x, y, meta):
        col, osc = ANCLA_COL[a.tipo]
        late = (self.f // 6) % 2
        if a.usada and self.t.ancla is not a:
            pyxel.circb(x, y, 5, osc)
            pyxel.pset(x, y, col)
            return
        if meta:                                       # la mira que se cierra
            r = 14 - (self.f // 3) % 5
            pyxel.circb(x, y, r, BLANCO)
        jx = (self.f % 3) - 1 if a.tipo == FRAGIL and a.vida < QUIEBRE else 0
        pyxel.circ(x + jx, y, 7, osc)
        pyxel.circ(x + jx, y, 5, col)
        pyxel.circ(x + jx, y, 2 + late, BLANCO)
        if a.tipo == MOVIL:
            pyxel.tri(x - 14, y, x - 10, y - 3, x - 10, y + 3, osc)
            pyxel.tri(x + 14, y, x + 10, y - 3, x + 10, y + 3, osc)
        elif a.tipo == FRAGIL:
            pyxel.line(x - 5, y - 4, x + 1, y, NEGRO)
            pyxel.line(x + 1, y, x - 1, y + 5, NEGRO)
        elif a.tipo == ORO:
            for i in range(4):
                an = self.f * 0.06 + i * math.pi / 2
                pyxel.line(x + math.cos(an) * 9, y + math.sin(an) * 9,
                           x + math.cos(an) * 12, y + math.sin(an) * 12, ORO1)

    def _puntos(self, x0, y0, x1, y1):
        d = math.hypot(x1 - x0, y1 - y0)
        n = max(1, int(d // 7))
        for i in range(1, n):
            k = (i + (self.f % 12) / 12) / n
            if k < 1:
                pyxel.pset(int(x0 + (x1 - x0) * k), int(y0 + (y1 - y0) * k), BLANCO)

    def _cuerda(self, cam):
        t, a = self.t, self.t.ancla
        col = ANCLA_COL[a.tipo][0]
        pyxel.line(a.x, a.y - cam, t.x, t.y - cam, col)
        pyxel.line(a.x + 1, a.y - cam, t.x + 1, t.y - cam, BLANCO)
        # para dónde saldrías si soltaras ya: brilla cuando es hacia arriba
        vx, vy = t.salida()
        x, y = t.x, t.y - cam
        buena = vy < -2.2
        for i in range(26):
            vy += G
            x += vx
            y += vy
            if x < BORDE + R or x > W - BORDE - R:
                vx = -vx * 0.85
            if i % 3 == 2:
                pyxel.circ(int(x), int(y), 1 if buena else 0, ORO2 if buena else DIM)

    def _bicho(self, cam):
        t = self.t
        n = len(self.cola)
        rapido = t.mult() > 1
        for i, (x, y) in enumerate(self.cola):         # la estela
            r = i * 4 // max(1, n)
            pyxel.circ(int(x), int(y) - cam, r, (ROSA2 if rapido else CIAN3)
                       if i < n * 2 // 3 else (ROSA if rapido else CIAN2))
        x, y = int(t.x), int(t.y) - cam
        if t.over and t.causa == "marea":
            return
        ax, ay = (R + 2, R - 1) if self.golpe > 4 else (R, R)
        if t.ancla is None and abs(t.vy) > 3:
            ax, ay = R - 1, R + 2
        cuerpo = ROJO if t.aturdido and self.f % 6 < 3 else VERDE
        pyxel.elli(x - ax - 1, y - ay - 1, ax * 2 + 3, ay * 2 + 3, NEGRO)
        pyxel.elli(x - ax, y - ay, ax * 2 + 1, ay * 2 + 1, cuerpo)
        pyxel.elli(x - ax + 1, y + 1, ax * 2 - 1, ay - 1, VERDE2)
        ox = 1 if t.vx > 0.5 else -1 if t.vx < -0.5 else 0
        for d in (-2, 2):                              # los ojos miran a donde vas
            pyxel.rect(x + d - 1 + ox, y - 3, 3, 3, BLANCO)
            pyxel.pset(x + d + ox, y - 3 + (0 if t.vy < 0 else 2), NEGRO)

    def _pua(self, x, y):
        if not -14 < y < H + 14:
            return
        for i in range(8):
            a = i * math.pi / 4 + self.f * 0.03
            pyxel.line(x, y, x + math.cos(a) * 11, y + math.sin(a) * 11, ROJO)
        pyxel.circ(x, y, 6, ROJO2)
        pyxel.circb(x, y, 6, ROJO)
        pyxel.pset(x - 2, y - 2, BLANCO)

    def _marea(self, cam):
        y0 = int(self.t.marea) - cam
        if y0 < H + 6:
            for x in range(0, W, 4):
                y = y0 + int(math.sin(x * 0.07 + self.f * 0.09) * 3
                             + math.sin(x * 0.021 - self.f * 0.05) * 3)
                pyxel.rect(x, y, 4, 2, ESPUMA)
                pyxel.rect(x, y + 2, 4, 7, MAR2)
                pyxel.rect(x, y + 9, 4, 16, MAR1)
                pyxel.rect(x, y + 25, 4, H, MAR0)
            for i in range(8):
                by = y0 + 60 - (self.f + i * 23) % 56
                pyxel.circb((i * 37 + 11) % W, by, 1 + i % 2, ESPUMA)
        else:                                          # todavía no se ve: cuánto falta
            m = int((self.t.marea - self.t.y) / 10)
            col = MAR2 if (self.f // 12) % 2 or m > 14 else BLANCO
            pyxel.tri(W / 2 - 5, H - 5, W / 2 + 5, H - 5, W / 2, H - 11, col)
            text(W / 2 + 9, H - 11, "marea %d m" % m, col)

    def _hud(self):
        t, f = self.t, self.f
        pyxel.rect(0, 0, W, HUD, NEGRO)
        pyxel.rect(0, HUD - 3, W, 3, PANEL)
        pyxel.rect(0, HUD - 3, int(W * t.time / TIME), 3, MAR2 if t.viva else CIAN)
        s = "%d" % t.score
        big_text(6, 7, s, ORO2 if t.viva else TXT, 2)
        if t.mult() > 1:
            x = 12 + big_width(s, 2)
            big_text(x, 7, "x%d" % t.mult(), ROSA if (f // 6) % 2 else ORO2, 2)
            fx.bar(x, 19, 18, 3, t.cadena_t / CADENA_TTL, ROSA, PANEL)
        m = "%d m" % (t.alto / 10)
        ctext(W / 2 + 28, 4, "altura", DIM)
        ctext(W / 2 + 28, 13, m, TXT)
        seg = (t.time + 59) // 60
        big_text(W - 6 - big_width(str(seg), 2), 7, str(seg),
                 ROJO if seg <= 10 and (f // 10) % 2 else TXT, 2)


class Game:
    def __init__(self):
        Cabinet(
            game_id="gancho", title="GANCHO",
            subtitle="trepa antes de que suba la marea",
            howto=["mantén apretado: te cuelgas y giras",
                   "suelta: sales volando por los puntos",
                   "anclas nuevas seguidas multiplican",
                   "dorada: te lanza lejos · roja: se quiebra",
                   "ojo con las púas y con la marea"],
            width=W, height=H, palette=PAL, scale=2,
            ui=UIColors(bg=PANEL, text=TXT, dim=DIM, accent=CIAN, warn=ROSA,
                        shadow=NEGRO, panel=PARED),
            make_world=lambda: World(),
        ).run()


if __name__ == "__main__":
    Game()
