# Effets réutilisables par les animations (from asciis._fx import Particles, Input)
import math
import random


class Input:
    """Lit ctl une fois par image et donne ce qui s'est passé depuis la dernière.

    inp = Input(ctl, t)       # ctl peut être None (terminal) : tout reste vide
    inp.dt                    # secondes depuis l'image précédente
    inp.taps                  # [(col, ligne), …] clics / tapes
    inp.drag                  # (dx, dy) glissé pendant cette image, ou None
    inp.pointer               # (col, ligne) du doigt / de la souris, ou None
    inp.dragging              # appui en cours
    inp.state                 # dict gardé entre les images (ctl.state)
    """

    def __init__(self, ctl, t):
        st = ctl.state if ctl is not None else {}
        prev = st.get("_in", {"t": t, "dx": 0.0, "dy": 0.0})
        self.state = st
        self.dt = min(0.1, max(0.0, t - prev["t"]))
        self.taps = ctl.taps() if ctl is not None else []
        self.pointer = ctl.pointer if ctl is not None else None
        self.dragging = bool(ctl and ctl.dragging)
        dx = (ctl.drag_x if ctl else 0.0) - prev["dx"]
        dy = (ctl.drag_y if ctl else 0.0) - prev["dy"]
        self.drag = (dx, dy) if self.dragging and (dx or dy) else None
        st["_in"] = {"t": t, "dx": ctl.drag_x if ctl else 0.0, "dy": ctl.drag_y if ctl else 0.0}


class Particles:
    """Petites particules en coordonnées de cellules (x = colonne, y = ligne)."""

    def __init__(self, limit=3000):
        self.p = []
        self.limit = limit
        self.rng = random.Random()

    def emit(self, x, y, vx, vy, life, color, color2=None, gravity=0.0, drag=1.0, chars="*+.", sway=0.0):
        self.p.append([x, y, vx, vy, 0.0, life, color, color2 or color, gravity, drag, chars, sway, self.rng.random() * 6.28])
        if len(self.p) > self.limit:
            del self.p[: len(self.p) - self.limit]

    def burst(self, x, y, n, speed, aspect, colors, life=(0.8, 1.5), gravity=0.0, drag=1.6, chars="*+.", sway=0.0, spread=1.0):
        """Gerbe ronde (corrigée de l'aspect des cellules)."""
        r = self.rng
        for _ in range(n):
            a = r.uniform(0, math.tau)
            s = speed * r.uniform(0.3, 1.0) * spread
            c = r.choice(colors)
            self.emit(x, y, math.cos(a) * s * aspect, math.sin(a) * s, r.uniform(*life), c, None, gravity, drag, chars, sway)

    def step(self, dt, t=0.0):
        alive = []
        for p in self.p:
            p[4] += dt
            if p[4] >= p[5]:
                continue
            k = math.exp(-p[9] * dt)
            p[2] *= k
            p[3] = p[3] * k + p[8] * dt
            p[0] += (p[2] + p[11] * math.sin(t * 3 + p[12])) * dt
            p[1] += p[3] * dt
            alive.append(p)
        self.p = alive

    def draw(self, grid, cols, rows):
        for x, y, vx, vy, age, life, c1, c2, g, d, chars, sway, ph in self.p:
            xi, yi = int(x), int(y)
            if not (0 <= xi < cols and 0 <= yi < rows):
                continue
            f = age / life
            ch = chars[min(len(chars) - 1, int(f * len(chars)))]
            k = 1 - f * 0.75
            grid[yi * cols + xi] = (ch, tuple(int((c1[i] + (c2[i] - c1[i]) * f) * k) for i in range(3)))
