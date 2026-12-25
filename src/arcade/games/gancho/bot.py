"""bots de gancho: para calibrar los récords y comprobar que se puede subir.

`habil` (0 a 1): cuánto le achunta al momento de soltar. con 1 suelta justo
cuando saldría hacia el ancla siguiente; con menos, suelta con error."""
from games.gancho.game import BORDE, G, R, W


def _llega(t, a):
    """si soltara ahora, ¿pasaría cerca del ancla `a`, y subiendo?"""
    vx, vy = t.salida()
    x, y = t.x, t.y
    for _ in range(46):
        vy += G
        x += vx
        y += vy
        if x < BORDE + R or x > W - BORDE - R:
            vx = -vx * 0.85
        if (x - a.x) ** 2 + (y - a.y) ** 2 < 62 ** 2 and y < t.ancla.y + 6:
            return True
    return False


class Bot:
    def __init__(self, rng, habil=1.0):
        self.rng, self.habil = rng, habil
        self.espera = None

    def __call__(self, t):
        if t.ancla is None:
            self.espera = None
            return True
        if self.espera is not None:
            self.espera -= 1
            return self.espera > 0
        sig = [a for a in t.anclas if a.y < t.ancla.y - 20 and a.vida > 0][:2]
        if t.t_col > 5 and any(_llega(t, a) for a in sig[::-1]):
            self.espera = int(self.rng.random() * (1 - self.habil) * 22) + 1
        return True


def jugar(rng, habil=1.0):
    from games.gancho.game import Trepada
    t, b = Trepada(rng=rng), Bot(rng, habil)
    n = 0
    while not t.over and n < 20000:
        t.step(b(t))
        n += 1
    return t, n
