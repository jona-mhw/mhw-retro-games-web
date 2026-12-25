"""el sonido, visto desde los juegos: nombres y nada más.

los timbres y las canciones viven en sonido.js (WebAudio). acá un juego dice
qué pasó y la página decide cómo suena y cuánto vibra el teléfono. fuera del
navegador todo esto no hace nada, así que la lógica y las pruebas no se enteran.

    sonido.son("moneda", 1.2)          # un efecto, un poco más agudo
    sonido.escala(3)                   # el tono de la 3ª nota de una racha
    sonido.nivel(2)                    # la música se pone intensa (0 a 3)

la tabla de cada juego: evento de la lógica -> sonido. `eventos()` la aplica.
"""
from pixelkit import web

# una pentatónica: cualquier racha que suba por acá suena bien
_ESCALA = (0, 2, 4, 7, 9, 12, 14, 16, 19, 21, 24)
registro = None       # las pruebas ponen una lista y ven qué habría sonado
_nivel = 0
_id = None
_baja = False


def _js():
    if web.ACTIVE:
        import js
        return js.window
    return None


def escala(n):
    """el tono (multiplicador) del n-ésimo paso de una racha."""
    return 2.0 ** (_ESCALA[max(0, min(len(_ESCALA) - 1, int(n)))] / 12.0)


def son(nombre, tono=1.0):
    if registro is not None:
        registro.append(nombre)
    w = _js()
    if w is not None:
        try:
            w.mhwSon(nombre, tono)
        except Exception:
            pass


def eventos(tabla, ev, tono=1.0):
    """toca lo que le corresponde al evento `ev` según la tabla del juego."""
    n = tabla.get(ev[0])
    if n:
        son(n, tono)


def _musica():
    w = _js()
    if w is not None:
        try:
            w.mhwMusica(_id or "", _nivel, _baja)
        except Exception:
            pass


def musica(game_id, nivel=0, baja=False):
    """qué canción suena. `baja` la deja de fondo (título, pausa)."""
    global _id, _nivel, _baja
    if (game_id, nivel, baja) == (_id, _nivel, _baja):
        return
    _id, _nivel, _baja = game_id, nivel, baja
    _musica()


def nivel(n):
    """la intensidad de la canción que ya suena: de 0 (calma) a 3 (final)."""
    n = max(0, min(3, int(n)))
    if n != _nivel:
        musica(_id, n, _baja)


def motor(rev, derrape=False, sirena=0):
    """el ronroneo continuo de un auto. rev de 0 a 1; negativo lo apaga."""
    w = _js()
    if w is not None:
        try:
            w.mhwMotor(rev, bool(derrape), sirena)
        except Exception:
            pass
