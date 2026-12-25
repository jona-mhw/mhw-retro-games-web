"""bots de rebote: prueban varios ángulos de cabeza y tiran el mejor, con error.

`mira`: cuántos ángulos compara antes de tirar. `error`: cuánto le tiembla la
mano, en radianes. `piensa`: frames entre un tiro y otro."""
import math

from games.rebote.game import ANG_MIN, Mesa, simular


def jugar(rng, mira=40, error=0.01, piensa=70):
    m = Mesa(rng=rng)
    n = espera = 0
    while not m.over and n < 20000:
        if m.bala is None and not m.respiro:
            espera -= 1
            if espera <= 0:
                angs = [rng.uniform(ANG_MIN, math.pi - ANG_MIN) for _ in range(mira)]
                a = max(angs, key=lambda q: len(simular(q, m.bloques, m.dianas)))
                m.tirar(a + rng.gauss(0, error), [])
                espera = piensa
        m.step()
        n += 1
    return m, n
