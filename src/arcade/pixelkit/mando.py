"""el mando físico (DualSense u otro), visto desde los juegos.

los botones llegan como teclas y los golpes salen de los sonidos (mando.js),
así que casi ningún juego necesita esto. queda para lo que no cabe ahí: el
stick analógico, lo que se siente de forma continua y los textos de ayuda.
fuera del navegador, o sin mando, todo devuelve "nada" y no hace nada.
"""
from pixelkit import web

# cómo se juega con el mando: la pantalla de título lo muestra en vez de las teclas
AYUDA = {
    "asteroides": "stick gira · R2 empuja · L2 frena · ✕ tira · □ nova",
    "autos": "stick dobla · R2 acelera · L2 + doblar = derrape",
    "bloques": "✕ gira · ▲ o R2 cae · L1 guarda · □ ítem",
    "cruzar": "stick o cruceta saltan · ✕ adelante",
    "culebra": "stick, cruceta o los cuatro botones",
    "esquiva": "stick mueve · mantén R2 para disparar",
    "gancho": "mantén R2 o ✕ para colgarte · suelta para volar",
    "neon": "stick mueve · L2 preciso · R2 bomba",
    "pong": "stick mueve · R2 o ✕ justo al pegar: SMASH",
    "powder": "stick mueve · R2 pinta · L2 borra · R1 material",
    "rebote": "stick apunta · R2 o ✕ lanza",
}


def _m():
    if web.ACTIVE:
        import js
        return getattr(js.window, "mhwMando", None)
    return None


def activo():
    """¿lo último que tocaron fue el mando?"""
    try:
        m = _m()
        return bool(m is not None and m.activo)
    except Exception:
        return False


def palanca():
    """(x, y, r2) del stick izquierdo y el gatillo, o None sin mando."""
    try:
        m = _m()
        s = str(m.palanca()) if m is not None else ""
        return tuple(float(v) for v in s.split(",")) if s else None
    except Exception:
        return None


def fondo(fino, grueso=0.0):
    """una vibración continua. dura un suspiro: hay que pedirla en cada cuadro."""
    m = _m()
    if m is not None:
        m.fondo(fino, grueso)


def cuerda(fuerza):
    """cuánto tira la cuerda: endurece los gatillos (gancho)."""
    m = _m()
    if m is not None:
        m.cuerda(fuerza)


def texto(s):
    """el mismo texto, con los botones del mando en vez de las teclas."""
    for a, b in (("una tecla para volver", "✕ para volver"), ("esc / clic", "○"), ("enter", "✕"), ("esc", "○"),
                 ("flechas", "cruceta")):
        s = s.replace(a, b)
    return s
