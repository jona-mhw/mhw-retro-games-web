"""empaqueta src/arcade en arcade.pyxapp, que es lo que carga index.html.

    python tools/build.py

un .pyxapp es un zip con el código y un archivo que dice qué script arrancar:
se arma con la biblioteca estándar, sin tener pyxel instalado. hay que correrlo
cada vez que se toca algo de src/. las pruebas no viajan al navegador, pero se
empaquetan aparte (pruebas.zip, fuera de git) para tools/pruebas.html.
"""
import os
import zipfile

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(RAIZ, "src", "arcade")


def archivos():
    for carpeta, dirs, nombres in os.walk(SRC):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for n in sorted(nombres):
            if n.endswith((".py", ".toml")):
                ruta = os.path.join(carpeta, n)
                yield ruta, os.path.relpath(ruta, SRC).replace(os.sep, "/")


def _meter(z, nombre, datos):
    # fecha fija: el mismo código da siempre el mismo paquete
    info = zipfile.ZipInfo(nombre, (2026, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, datos)


def leer(ruta):
    with open(ruta, "rb") as f:
        return f.read().replace(b"\r\n", b"\n")


def main():
    with zipfile.ZipFile(os.path.join(RAIZ, "arcade.pyxapp"), "w") as app, \
            zipfile.ZipFile(os.path.join(RAIZ, "pruebas.zip"), "w") as pru:
        _meter(app, "arcade/.pyxapp_startup_script", b"main.py")
        for ruta, rel in archivos():
            datos = leer(ruta)
            _meter(pru, rel, datos)
            if not os.path.basename(rel).startswith("test_"):
                _meter(app, "arcade/" + rel, datos)
    print("listo: arcade.pyxapp (%d KB)" % (os.path.getsize(os.path.join(RAIZ, "arcade.pyxapp")) // 1024))


if __name__ == "__main__":
    main()
