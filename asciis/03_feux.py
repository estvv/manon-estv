import math
import random

from asciis._fx import Particles

TITLE = "Feux d'artifice"
INTERACTIVE = True  # toucher : lancer une fusée ; glisser : cierge magique

PALETTES = [
    [(255, 80, 150), (255, 170, 220)],
    [(255, 210, 60), (255, 250, 200)],
    [(90, 200, 255), (210, 240, 255)],
    [(170, 110, 255), (230, 200, 255)],
    [(255, 90, 60), (255, 200, 120)],
    [(110, 255, 140), (220, 255, 220)],
]
GOLD = (255, 190, 80)
KINDS = ["pivoine", "pivoine", "anneau", "saule", "coeur", "crepitant"]


def _launch(st, cols, rows, x=None, target=None, user=False):
    r = st["rng"]
    sky = rows - st["city_h"] - 2
    x = r.uniform(0.12, 0.88) * cols if x is None else x
    target = r.uniform(0.1, 0.38) * rows if target is None else min(target, sky - 3)
    y0 = rows - 1.0
    g = rows * 0.55
    vy = -math.sqrt(2 * g * max(4.0, y0 - target))
    st["rockets"].append(dict(x=x, y=y0, vy=vy, vx=r.uniform(-1, 1), kind=r.choice(KINDS), pal=r.choice(PALETTES), user=user))


def _explode(st, rk, rows, aspect):
    r = st["rng"]
    V = rows * 0.34
    kind, (c1, c2) = rk["kind"], rk["pal"]
    parts = st["parts"]

    def add(vx, vy, life, col, col2=None, drag=1.6, trail=False):
        parts.append([rk["x"], rk["y"], vx * aspect, vy, 0.0, life, col, col2 or col, drag, trail])

    if kind == "pivoine" or kind == "crepitant":
        for _ in range(130):
            u, v = r.uniform(0, math.tau), math.acos(r.uniform(-1, 1))
            s = V * r.uniform(0.85, 1.0)
            add(s * math.sin(v) * math.cos(u), s * math.cos(v), r.uniform(1.3, 2.0), c1,
                (255, 255, 255) if kind == "crepitant" else c2)
    elif kind == "anneau":
        tilt = r.uniform(0.3, 0.8)
        for i in range(80):
            a = i / 80 * math.tau
            add(V * math.cos(a), V * math.sin(a) * tilt, r.uniform(1.4, 1.8), c1, c2)
        for _ in range(25):
            a = r.uniform(0, math.tau)
            add(V * 0.3 * math.cos(a), V * 0.3 * math.sin(a), 1.0, c2)
    elif kind == "saule":
        for _ in range(100):
            u, v = r.uniform(0, math.tau), math.acos(r.uniform(-1, 1))
            s = V * r.uniform(0.7, 0.95)
            add(s * math.sin(v) * math.cos(u), s * math.cos(v), r.uniform(2.6, 3.4), GOLD, (140, 80, 20), drag=2.2, trail=True)
    elif kind == "coeur":
        for i in range(110):
            a = i / 110 * math.tau
            hx = 16 * math.sin(a) ** 3
            hy = -(13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a))
            add(V * 0.9 * hx / 17, V * 0.9 * hy / 17, r.uniform(1.6, 1.9), (255, 70, 140), (255, 180, 210), drag=1.9)
    st["flash"] = (rk["x"], c1, st["t"])


def _city(cols, rows, h_max):
    r = random.Random(cols * 1000 + rows)
    heights, x = [0] * cols, 0
    while x < cols:
        w, h = r.randint(4, 11), r.randint(2, h_max)
        for i in range(x, min(cols, x + w)):
            heights[i] = h
        x += w + r.randint(0, 2)
    windows = {(x, y) for x in range(cols) for y in range(rows) if r.random() < 0.18}
    return heights, windows


def render(t, cols, rows, aspect=2.05, ctl=None):
    st = ctl.state if ctl is not None else render.__dict__.setdefault("state", {})
    if st.get("size") != (cols, rows):
        h_max = max(3, int(rows * 0.13))
        st.clear()
        st.update(size=(cols, rows), rng=random.Random(), rockets=[], parts=[], t=t, next=t + 0.3,
                  city=_city(cols, rows, h_max), city_h=h_max, flash=None)
    dt = min(0.1, max(0.0, t - st["t"]))
    st["t"] = t
    r = st["rng"]

    # lancements : automatiques + au toucher
    if t >= st["next"]:
        for _ in range(3 if r.random() < 0.15 else 1):
            _launch(st, cols, rows)
        st["next"] = t + r.uniform(0.5, 1.4)
    if ctl is not None:
        for x, y in ctl.taps():
            _launch(st, cols, rows, x=x, target=y, user=True)
            ctl.vibrate(12)  # petit « clic » au lancement

    grid = {}

    # fusées qui montent
    g = rows * 0.55
    alive = []
    for rk in st["rockets"]:
        rk["vy"] += g * dt
        rk["y"] += rk["vy"] * dt
        rk["x"] += rk["vx"] * dt
        if rk["vy"] >= -rows * 0.05:
            _explode(st, rk, rows, aspect)
            if ctl is not None and rk["user"]:  # boum dans la main : seulement pour ses propres fusées
                ctl.vibrate([45, 35, 25, 30, 12] if rk["kind"] != "coeur" else [30, 80, 45])
            continue
        alive.append(rk)
        st["parts"].append([rk["x"], rk["y"], r.uniform(-1, 1), 2.0, 0.08, 0.45, (255, 170, 90), (120, 60, 20), 3.0, False])
    st["rockets"] = alive

    # particules
    gp = rows * 0.22
    parts = []
    for p in st["parts"]:
        x, y, vx, vy, age, life, c1, c2, drag, trail = p
        age += dt
        if age >= life:
            continue
        k = math.exp(-drag * dt)
        vx, vy = vx * k, vy * k + gp * dt
        x, y = x + vx * dt, y + vy * dt
        p[:5] = x, y, vx, vy, age
        parts.append(p)
        if trail and r.random() < 0.25:
            parts.append([x, y, 0.0, 0.5, 0.08, 0.7, (200, 120, 40), (80, 40, 10), 2.0, False])
    st["parts"] = parts[-4000:]

    for x, y, vx, vy, age, life, c1, c2, drag, trail in st["parts"]:
        f = 1 - age / life
        q = min(1.0, age / life * 1.3)
        base = tuple(c1[i] + (c2[i] - c1[i]) * q for i in range(3))
        if age < 0.07:
            ch, col = "@", (255, 255, 255)
        else:
            if f < 0.35 and r.random() < 0.3:  # scintillement en fin de vie
                continue
            ch = "*" if f > 0.65 else "+" if f > 0.35 else "."
            col = tuple(int(c * (0.3 + 0.7 * f)) for c in base)
        xi, yi = int(x), int(y)
        if 0 <= xi < cols and 0 <= yi < rows:
            grid[yi * cols + xi] = (ch, col)
            tx, ty = int(x - vx * 0.05), int(y - vy * 0.05)
            if (tx, ty) != (xi, yi) and 0 <= tx < cols and 0 <= ty < rows and ty * cols + tx not in grid and f > 0.3:
                grid[ty * cols + tx] = (".", tuple(int(c * 0.35 * f) for c in base))

    # cierge magique : des étincelles suivent le doigt pendant qu'on glisse
    fx = st.setdefault("fx", Particles())
    if ctl is not None and ctl.dragging and ctl.pointer:
        px, py = ctl.pointer
        for _ in range(10):
            a, sp = r.uniform(0, math.tau), r.uniform(2, rows * 0.2)
            fx.emit(px, py, math.cos(a) * sp * aspect, math.sin(a) * sp, r.uniform(0.35, 0.9),
                    (255, 245, 190), (255, 150, 50), gravity=rows * 0.35, drag=2.5, chars="@*+.")
    fx.step(dt, t)
    fx.draw(grid, cols, rows)

    # têtes des fusées
    for rk in st["rockets"]:
        xi, yi = int(rk["x"]), int(rk["y"])
        if 0 <= xi < cols and 0 <= yi < rows:
            grid[yi * cols + xi] = ("^", (255, 230, 190))

    # ville en silhouette, éclairée brièvement par la dernière explosion
    heights, windows = st["city"]
    glow = 0.0
    if st["flash"]:
        fx, fcol, ft = st["flash"]
        glow = max(0.0, 1 - (t - ft) / 0.6)
    for x in range(cols):
        for y in range(rows - heights[x], rows):
            lit = (x, y) in windows
            if glow > 0 and st["flash"]:
                fx, fcol, _ = st["flash"]
                near = glow * max(0.0, 1 - abs(x - fx) / (cols * 0.5))
            else:
                near, fcol = 0.0, (0, 0, 0)
            if lit:
                col = (int(150 + 60 * near), int(120 + 50 * near), 50)
                grid[y * cols + x] = ("'", col)
            else:
                col = tuple(int(22 + fcol[i] * 0.25 * near) for i in range(3))
                grid[y * cols + x] = (":" if y > rows - heights[x] else "_", col)
    return grid
