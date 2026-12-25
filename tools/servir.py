"""sirve el sitio en este pc, sin caché, para probar antes de publicar.

    python tools/servir.py [puerto] [--red]      (8940 por defecto)

--red lo abre a la red de la casa, para jugarlo desde el celular.
"""
import functools
import http.server
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class SinCache(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    nums = [a for a in sys.argv[1:] if a.isdigit()]
    puerto = int(nums[0]) if nums else 8940
    host = "0.0.0.0" if "--red" in sys.argv else "127.0.0.1"
    print("jugar en http://localhost:%d/" % puerto, flush=True)
    http.server.ThreadingHTTPServer((host, puerto), functools.partial(SinCache, directory=RAIZ)).serve_forever()
