"""arranque: python -m games.rebote. lo levanta el emulador."""
from importlib import import_module

import_module(__package__ + ".game").Game()
