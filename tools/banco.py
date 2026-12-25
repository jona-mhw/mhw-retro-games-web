"""lo que corre dentro de tools/banco.html: abre un juego, le aprieta teclas de
mentira, lo adelanta y entrega el cuadro como png en base64."""
import base64
import importlib
import random

import pyxel

from pixelkit import arcade, capture, web

web.ACTIVE = False
CAB = None
_teclas, _nuevas = set(), set()
_real_run = pyxel.run


def abrir(gid, touch=True):
    """deja el juego en su título. devuelve el Cabinet."""
    global CAB
    if CAB is not None:
        pyxel._reset_statics()
    web._touch = touch
    pyxel.run = lambda u, d: None
    pyxel.btn = lambda k: k in _teclas
    pyxel.btnp = lambda k, *a: k in _nuevas
    pyxel.frame_count = 0
    random.seed(7)
    antes = arcade.Cabinet.run

    def run(self):
        global CAB
        CAB = self
        antes(self)
    arcade.Cabinet.run = run
    try:
        mod = importlib.import_module("games." + gid + ".game")
        if gid == "powder":
            mod.main() if hasattr(mod, "main") else mod.Game()
        else:
            mod.Game()
    finally:
        arcade.Cabinet.run = antes
    return CAB


def paso(teclas=(), nuevas=()):
    _teclas.clear(); _teclas.update(teclas)
    _nuevas.clear(); _nuevas.update(nuevas)
    CAB.update()
    pyxel.frame_count += 1


def jugar():
    """del título a la partida, saltándose la cuenta."""
    CAB._start()
    CAB.scene = arcade.PLAY
    CAB.go = 0


def foto():
    CAB.draw()
    capture.screenshot("/tmp/f.png")
    with open("/tmp/f.png", "rb") as f:
        return base64.b64encode(f.read()).decode()
