"""corre las pruebas de todos los juegos a la vez, sin abrir ventana.

    python tools/pruebas.py [juego ...]

la lógica no usa pyxel, así que si no está instalado (o windows no lo deja
cargar) se usa uno de mentira: constantes de teclas y funciones que no hacen
nada. lo que se dibuja se prueba con el de verdad en tools/pruebas.html.
"""
import concurrent.futures as cf
import os
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "src", "arcade")

ARRANQUE = r'''
import runpy, sys, types, zlib
try:
    import pyxel
except ImportError:
    for m in [m for m in sys.modules if m.startswith("pyxel")]:
        del sys.modules[m]
    class Imagen:
        def __init__(self, w=8, h=8): self.width, self.height = w, h
        def __getattr__(self, n): return lambda *a, **k: 0
    class Falso(types.ModuleType):
        def __getattr__(self, n):
            if n.startswith("__"):
                raise AttributeError(n)
            if n.isupper():
                return 100000 + zlib.crc32(n.encode()) % 100000
            return Imagen if n == "Image" else (lambda *a, **k: 0)
    p = Falso("pyxel"); p.width, p.height, p.frame_count, p.colors = 240, 360, 0, [0] * 256
    sys.modules["pyxel"] = p
i, n = int(sys.argv[2]), int(sys.argv[3])
if n == 1:
    runpy.run_module(sys.argv[1], run_name="__main__", alter_sys=True)
else:                       # las suites largas se reparten entre procesos
    import importlib, random
    mod = importlib.import_module(sys.argv[1])
    for k, f in enumerate([k for k in vars(mod) if k.startswith("test_")]):
        if k % n == i:
            random.seed(1234)
            vars(mod)[f]()
    print("=== %d FALLAS ===" % len(mod.FALLAS) if mod.FALLAS else "=== TODO OK ===")
'''
PARTES = {"powder": 4}


def modulos():
    out = []
    for g in sorted(os.listdir(os.path.join(SRC, "games"))):
        if os.path.isfile(os.path.join(SRC, "games", g, "test_%s.py" % g)):
            n = PARTES.get(g, 1)
            out += [(g, "games.%s.test_%s" % (g, g), str(i), str(n)) for i in range(n)]
    if os.path.isfile(os.path.join(SRC, "pixelkit", "test_pixelkit.py")):
        out.append(("pixelkit", "pixelkit.test_pixelkit", "0", "1"))
    return out


def correr(par):
    t = time.time()
    env = dict(os.environ, PYTHONPATH=SRC, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-c", ARRANQUE, *par[1:]], cwd=SRC, env=env,
                       capture_output=True, text=True, encoding="utf-8")
    ok = "=== TODO OK ===" in r.stdout and r.returncode == 0
    return par[0], ok, time.time() - t, r.stdout + r.stderr


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    quiero = sys.argv[1:]
    mods = [m for m in modulos() if not quiero or m[0] in quiero]
    malas = 0
    with cf.ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as ex:
        for g, ok, s, txt in ex.map(correr, mods):
            print("%-6s %-11s %4.1f s" % ("OK" if ok else "FALLA", g, s))
            if not ok:
                malas += 1
                print("\n".join(txt.strip().splitlines()[-25:]))
    sys.exit(1 if malas else 0)
