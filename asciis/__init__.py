import importlib.util
import inspect
import json
import sys
import threading
import time
from pathlib import Path

DIR = Path(__file__).parent
_cache = {}  # nom -> (mtime, module)
_lock = threading.Lock()


def _load(path):
    name = f"asciis.{path.stem}"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def discover():
    """Liste ordonnée de (identifiant, module), rechargée si un fichier a changé."""
    found = []
    with _lock:
        helpers = tuple((h.name, h.stat().st_mtime) for h in sorted(DIR.glob("_*.py")) if h.name != "__init__.py")
        if _cache.get("__helpers__") != helpers:   # outils partagés modifiés : tout recharger
            for name in [m for m in sys.modules if m.startswith("asciis.") and m.split(".")[1].startswith("_")]:
                del sys.modules[name]
            _cache.clear()
            _cache["__helpers__"] = helpers
        for path in sorted(DIR.glob("*.py")):
            if path.name.startswith("_"):
                continue
            mtime = path.stat().st_mtime
            cached = _cache.get(path.stem)
            if cached is None or cached[0] != mtime:
                try:
                    _cache[path.stem] = (mtime, _load(path))
                except Exception as e:  # un fichier cassé affiche son erreur au lieu de tout bloquer
                    print(f"[asciis] {path.name} : {e!r}", file=sys.stderr)
                    _cache[path.stem] = (mtime, _ErrorModule(path.name, e))
            mod = _cache[path.stem][1]
            if callable(getattr(mod, "render", None)):
                found.append((path.stem, mod))
    return found


class _ErrorModule:
    def __init__(self, name, err):
        self.TITLE = f"{name} (erreur)"
        self.lines = [f"Erreur dans {name} :", "", *f"{type(err).__name__}: {err}".splitlines()]

    def render(self, t, cols, rows, aspect=2.05):
        grid = {}
        for y, line in enumerate(self.lines[:rows]):
            for x, ch in enumerate(line[:cols - 2]):
                if ch != " ":
                    grid[(y + 1) * cols + x + 2] = (ch, (255, 95, 95) if y == 0 else (230, 230, 230))
        return grid


def get(ident):
    return dict(discover()).get(ident)


def title(ident, mod):
    return getattr(mod, "TITLE", ident)


def interactive(mod):
    """INTERACTIVE = True : la page envoie le glisser/toucher au lieu de changer d'animation."""
    return bool(getattr(mod, "INTERACTIVE", False))


class Control:
    """Entrées de l'utilisateur pour une session (coordonnées en cellules).

    state    : dict libre, gardé tant que l'animation est affichée
    dragging : un doigt / la souris est appuyé
    drag_x/y : déplacement cumulé depuis le début, en colonnes / lignes
    pointer  : (col, ligne) du pointeur, ou None
    taps()   : liste des clics/tapes (col, ligne) depuis le dernier appel
    vibrate(): fait vibrer le téléphone (ms ou motif), ignoré ailleurs
    """

    TAP_MOVE, TAP_TIME = 1.5, 0.35

    def __init__(self):
        self.state = {}
        self.dragging = False
        self.drag_x = self.drag_y = 0.0
        self.pointer = None
        self._taps = []
        self._down = None
        self._lock = threading.Lock()

    def event(self, kind, x, y):
        with self._lock:
            if kind == "down":
                self.dragging, self.pointer = True, (x, y)
                self._down = (x, y, time.monotonic(), 0.0)
            elif kind == "move":
                if self.dragging and self.pointer:
                    dx, dy = x - self.pointer[0], y - self.pointer[1]
                    self.drag_x += dx
                    self.drag_y += dy
                    if self._down:
                        x0, y0, t0, moved = self._down
                        self._down = (x0, y0, t0, moved + abs(dx) + abs(dy))
                self.pointer = (x, y)
            elif kind == "up":
                if self._down:
                    x0, y0, t0, moved = self._down
                    if moved < self.TAP_MOVE and time.monotonic() - t0 < self.TAP_TIME:
                        self._taps.append((x0, y0))
                self.dragging, self._down = False, None
            elif kind == "leave":
                self.dragging, self._down, self.pointer = False, None, None

    def taps(self):
        with self._lock:
            out, self._taps = self._taps, []
            return out

    def vibrate(self, pattern):
        """Fait vibrer le téléphone : durée en ms ou motif [vibre, pause, vibre, …]."""
        with self._lock:
            self._vibrate = [int(x) for x in (pattern if isinstance(pattern, (list, tuple)) else [pattern])]

    def pop_vibrate(self):
        with self._lock:
            out, self._vibrate = getattr(self, "_vibrate", None), None
            return out


_accepts_ctl = {}


def call_render(mod, t, cols, rows, aspect, ctl):
    """Appelle render ; ctl n'est passé qu'aux modules qui ont un paramètre « ctl »."""
    key = getattr(mod.render, "__func__", mod.render)
    if key not in _accepts_ctl:
        _accepts_ctl[key] = "ctl" in inspect.signature(mod.render).parameters
    if _accepts_ctl[key]:
        return mod.render(t, cols, rows, aspect, ctl=ctl)
    return mod.render(t, cols, rows, aspect)


def frame_json(grid, cols, rows, vibrate=None):
    """Une image -> JSON compact : texte (cols*rows caractères) + couleurs hex des cellules non vides."""
    chars = [" "] * (cols * rows)
    colors = []
    for i in sorted(grid):
        if 0 <= i < cols * rows:
            ch, (r, g, b) = grid[i]
            if ch == " ":
                continue
            chars[i] = ch
            colors.append(f"{int(r):02x}{int(g):02x}{int(b):02x}")
    frame = {"w": cols, "h": rows, "t": "".join(chars), "c": "".join(colors)}
    if vibrate:
        frame["v"] = vibrate
    return json.dumps(frame, ensure_ascii=False)
