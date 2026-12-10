import math
import random

import numpy as np

from asciis._fx import Input

TITLE = "Aquarium"
INTERACTIVE = True  # toucher : nourriture ; glisser : les poissons fuient + bulles
CURSOR = "pointer"

# poissons orientés vers la droite ; vers la gauche = miroir
SPRITES = ["><>", "><((('>", "><{{{o>", ["  |\\  ", "><|  o>", "  |/  "], "><)))'>", "><(((o>", ">=(o>",
           ["  |\\  ", "><|  o>", "  |/  "]]
EYES = "'o"
COLORS = [(255, 140, 40), (255, 215, 60), (90, 175, 255), (255, 110, 180), (80, 230, 200), (190, 130, 255), (255, 90, 70)]
_MIRROR = str.maketrans("<>(){}[]/\\", "><)(}{][\\/")

SURFACE_ROW = 2
SAND = (194, 160, 100)


def _mirror(lines):
    w = max(map(len, lines))
    return [ln.ljust(w)[::-1].translate(_MIRROR) for ln in lines]


def _put(grid, cols, rows, x, y, ch, col):
    if 0 <= x < cols and 0 <= y < rows and ch != " ":
        grid[y * cols + x] = (ch, col)


def _setup(st, cols, rows):
    r = random.Random(cols * 7919 + rows)
    floor = rows - 3
    n = max(7, min(20, cols * rows // 500))
    fish = []
    for i in range(n):
        spr = SPRITES[i % len(SPRITES)] if i < len(SPRITES) else r.choice(SPRITES)
        spr = [spr] if isinstance(spr, str) else spr
        fish.append(dict(
            x=r.uniform(2, cols - 10), y=r.uniform(SURFACE_ROW + 3, floor - 3), vx=0.0, vy=0.0,
            dir=r.choice((-1, 1)), spr=spr, col=r.choice(COLORS),
            speed=cols * r.uniform(0.035, 0.08) * (1.3 if len(spr[0]) <= 3 else 0.7 if len(spr) > 1 else 1.0),
            ty=r.uniform(SURFACE_ROW + 3, floor - 3), next=0.0, panic=0.0, ph=r.uniform(0, 6.28)))
    weeds = [(int(r.uniform(0.03, 0.97) * cols), r.randint(int(rows * 0.18), int(rows * 0.42)), r.uniform(0, 6.28),
              r.choice([(40, 150, 70), (60, 190, 90), (30, 130, 90)])) for _ in range(max(4, cols // 14))]
    corals = [(int(r.uniform(0.1, 0.9) * cols), r.choice([(255, 120, 110), (255, 150, 200), (255, 180, 90)])) for _ in range(max(2, cols // 40))]
    rocks = [int(r.uniform(0.05, 0.9) * cols) for _ in range(max(2, cols // 45))]
    st.update(size=(cols, rows), floor=floor, fish=fish, food=[], bubbles=[], pp=None,
              weeds=weeds, corals=corals, rocks=rocks, bubbler=int(cols * 0.84), next_bubble=0.0,
              jelly=dict(x=cols * 0.25, y=rows * 0.45, t0=0.0), rng=r)


def _sense(st, inp, t, cols, rows, aspect):
    """Pointeur qui bouge vite = danger ; renvoie (px, py) ou None."""
    p, prev = inp.pointer, st["pp"]
    st["pp"] = p
    if not p or not prev or inp.dt <= 0:
        return None
    speed = math.hypot((p[0] - prev[0]) / aspect, p[1] - prev[1]) / inp.dt
    return p if speed > rows * 0.25 else None


def _update(st, inp, t, cols, rows, aspect, ctl):
    r, dt, floor = st["rng"], inp.dt, st["floor"]
    top, bottom = SURFACE_ROW + 2, floor - 2

    # nourriture au toucher
    for x, y in inp.taps:
        y0 = max(SURFACE_ROW + 1, min(y, floor - 2))
        for _ in range(5):
            st["food"].append([x + r.uniform(-2.5, 2.5), y0 + r.uniform(-0.5, 0.5), t, r.uniform(0, 6.28)])
    # glisser : traînée de bulles
    if inp.drag and inp.pointer and r.random() < 0.8:
        st["bubbles"].append([inp.pointer[0], inp.pointer[1], t, r.uniform(0, 6.28)])

    # bulles du bulleur
    if t >= st["next_bubble"]:
        st["bubbles"].append([st["bubbler"] + r.uniform(-0.5, 0.5), floor - 1, t, r.uniform(0, 6.28)])
        st["next_bubble"] = t + r.uniform(0.15, 0.45)

    # nourriture : coule en se balançant, reste un moment au fond
    for f in st["food"]:
        if f[1] < floor - 0.5:
            f[1] += rows * 0.045 * dt
            f[0] += math.sin(t * 2 + f[3]) * 0.6 * dt
    st["food"] = [f for f in st["food"] if t - f[2] < 14]

    danger = _sense(st, inp, t, cols, rows, aspect)
    for fi in st["fish"]:
        L = max(map(len, fi["spr"]))
        cx = fi["x"] + L / 2
        head = fi["x"] + L - 1 if fi["dir"] > 0 else fi["x"]
        chasing = False

        if danger and math.hypot((cx - danger[0]) / aspect, fi["y"] - danger[1]) < rows * 0.32:
            fi["dir"] = 1 if cx >= danger[0] else -1
            fi["ty"] = min(bottom, max(top, fi["y"] + (rows * 0.2 if fi["y"] >= danger[1] else -rows * 0.2)))
            fi["panic"] = t + 0.9
        elif t > fi["panic"] and st["food"]:
            best = min(st["food"], key=lambda f: math.hypot((f[0] - head) / aspect, f[1] - fi["y"]))
            d = math.hypot((best[0] - head) / aspect, best[1] - fi["y"])
            if d < rows * 0.7:
                chasing = True
                if abs(best[0] - head) > 1:
                    fi["dir"] = 1 if best[0] > head else -1
                fi["ty"] = best[1] + (fi["ph"] - 3.14) * 0.15  # chacun un peu décalé
                if abs(best[0] - head) < 1.6 and abs(best[1] - fi["y"]) < 1.2:  # miam
                    st["food"].remove(best)
                    st["bubbles"].append([head, fi["y"] - 0.5, t, 0.0])
                    fi["next"] = t + 0.4  # repart se balader après la bouchée
                    if ctl is not None:
                        ctl.vibrate(8)
        if not chasing and t > fi["panic"] and t > fi["next"]:  # balade
            fi["ty"] = r.uniform(top, bottom)
            if r.random() < 0.3:
                fi["dir"] *= -1
            fi["next"] = t + r.uniform(2.0, 6.0)

        # murs
        if fi["dir"] > 0 and fi["x"] + L >= cols - 1:
            fi["dir"] = -1
        elif fi["dir"] < 0 and fi["x"] <= 1:
            fi["dir"] = 1

        boost = 3.0 if t < fi["panic"] else 1.7 if chasing else 1.0
        fi["vx"] += (fi["dir"] * fi["speed"] * boost - fi["vx"]) * min(1.0, dt * 3)
        vy = max(-rows * 0.12 * boost, min(rows * 0.12 * boost, (fi["ty"] - fi["y"]) * 1.2))
        fi["vy"] += (vy - fi["vy"]) * min(1.0, dt * 3)
        fi["x"] = max(0.0, min(cols - L - 0.0, fi["x"] + fi["vx"] * dt))
        fi["y"] = max(top, min(bottom, fi["y"] + fi["vy"] * dt + math.sin(t * 2 + fi["ph"]) * 0.15 * dt))
        if r.random() < 0.08 * dt:
            st["bubbles"].append([head, fi["y"] - 0.5, t, r.uniform(0, 6.28)])

    # séparation : deux poissons qui se chevauchent s'écartent verticalement
    fl = st["fish"]
    for a in range(len(fl)):
        for b in range(a + 1, len(fl)):
            fa, fb = fl[a], fl[b]
            la, lb = max(map(len, fa["spr"])), max(map(len, fb["spr"]))
            if fa["x"] < fb["x"] + lb and fb["x"] < fa["x"] + la:
                need = (len(fa["spr"]) + len(fb["spr"])) / 2 + 0.6
                dy = fa["y"] - fb["y"]
                if abs(dy) < need:
                    push = (need - abs(dy)) * 2.5 * dt * (1 if dy >= 0 else -1)
                    fa["y"] = max(top, min(bottom, fa["y"] + push))
                    fb["y"] = max(top, min(bottom, fb["y"] - push))

    # bulles : montent en ondulant, éclatent à la surface
    for b in st["bubbles"]:
        b[1] -= rows * 0.13 * dt
        b[0] += math.sin(t * 4 + b[3]) * 1.2 * dt
    st["bubbles"] = [b for b in st["bubbles"] if b[1] > SURFACE_ROW][-300:]

    # méduse : se contracte, monte, puis redescend doucement
    j = st["jelly"]
    ph = ((t - j["t0"]) % 3.0) / 3.0
    j["y"] += (-rows * 0.11 if ph < 0.2 else rows * 0.018) * dt
    j["x"] += math.sin(t * 0.2) * cols * 0.01 * dt
    if j["y"] < top + 2:
        j["y"] = top + 2
    if j["y"] > floor - 8:
        j["y"] = floor - 8
    j["ph"] = ph


def _draw(st, t, cols, rows, aspect):
    grid = {}
    floor = st["floor"]

    # rayons de lumière (très discrets)
    ys, xs = np.mgrid[SURFACE_ROW + 1:floor, 0:cols]
    ray = np.sin(xs * 0.11 / aspect * 2 + ys * 0.2 - t * 0.35) + 0.6 * np.sin(xs * 0.05 - ys * 0.08 + t * 0.2)
    depth = 1 - (ys - SURFACE_ROW) / max(1, floor - SURFACE_ROW)
    m = (ray > 1.15) & ((xs + ys * 2) % 3 == 0)
    for x, y, d in zip(xs[m].tolist(), ys[m].tolist(), depth[m].tolist()):
        v = int(25 + 45 * d)
        grid[y * cols + x] = (".", (v // 2, v, int(v * 1.6)))

    # surface qui ondule
    for x in range(cols):
        w = math.sin(x * 0.25 - t * 2) + 0.5 * math.sin(x * 0.6 + t * 1.3)
        grid[SURFACE_ROW * cols + x] = ("~" if w > 0 else "-", (110, 185, 255) if w > 0.6 else (60, 120, 200))

    # algues (le haut ondule plus que le bas)
    for x0, h, ph, col in st["weeds"]:
        prev = 0.0
        for k in range(h):
            sway = math.sin(t * 1.1 + ph + k * 0.35) * (k / h) * 2.2
            ch = ")" if sway - prev > 0 else "("
            prev = sway
            g = 0.55 + 0.45 * k / h
            _put(grid, cols, rows, int(round(x0 + sway)), floor - 1 - k, ch, tuple(int(c * g) for c in col))

    # rochers et coraux
    for x0 in st["rocks"]:
        for dy, line in enumerate(["  .--.  ", " /    \\ ", "(______)"]):
            for dx, ch in enumerate(line):
                _put(grid, cols, rows, x0 + dx, floor - 3 + dy, ch, (110, 110, 120))
    for x0, col in st["corals"]:
        for dy, line in enumerate(["\\ | /", " \\|/ ", "  Y  ", "  |  "]):
            for dx, ch in enumerate(line):
                _put(grid, cols, rows, x0 + dx, floor - 4 + dy, ch, col)

    # nourriture
    for x, y, t0, _ in st["food"]:
        _put(grid, cols, rows, int(x), int(y), "*" if (t - t0) < 8 else ".", (230, 190, 120))

    # méduse
    j = st["jelly"]
    jx, jy, ph = int(j["x"]), int(j["y"]), j.get("ph", 0.5)
    bell = ["  ..  ", " (  ) "] if ph < 0.2 else [" .--. ", "(    )"]
    jc = (225, 150, 255)
    for dy, line in enumerate(bell):
        for dx, ch in enumerate(line):
            _put(grid, cols, rows, jx + dx, jy + dy, ch, jc)
    for k in range(4):
        for tx in (1, 3, 4) if ph >= 0.2 else (2, 3):
            sway = int(round(math.sin(t * 2 + k * 0.8 + tx) * 0.6))
            _put(grid, cols, rows, jx + tx + sway, jy + 2 + k, ":" if k % 2 else ";", (170, 100, 210))

    # poissons
    for fi in st["fish"]:
        lines = fi["spr"] if fi["dir"] > 0 else _mirror(fi["spr"])
        L, base = max(map(len, lines)), fi["col"]
        x0, y0 = int(round(fi["x"])), int(round(fi["y"])) - len(lines) // 2
        for dy, line in enumerate(lines):
            for i, ch in enumerate(line):
                tail = (i < 2) if fi["dir"] > 0 else (i >= L - 2)
                if ch in EYES:
                    col = (255, 255, 255)
                elif tail or dy != len(lines) // 2:
                    col = tuple(int(c * 0.65) for c in base)
                else:
                    col = base
                _put(grid, cols, rows, x0 + i, y0 + dy, ch, col)

    # bulles
    for x, y, t0, _ in st["bubbles"]:
        age = t - t0
        ch = "." if age < 0.6 else "o" if age < 2.0 else "O"
        _put(grid, cols, rows, int(x), int(y), ch, (160, 210, 255))

    # sable
    for y in range(floor, rows):
        for x in range(cols):
            hsh = (x * 73856093 ^ y * 19349663) & 7
            ch = "_" if y == floor else ".,:'"[hsh & 3]
            k = 0.55 + 0.08 * hsh
            if (y * cols + x) not in grid or y > floor:
                grid[y * cols + x] = (ch, tuple(int(c * k) for c in SAND))
    return grid


def render(t, cols, rows, aspect=2.05, ctl=None):
    inp = Input(ctl, t)
    st = inp.state
    if st.get("size") != (cols, rows):
        _setup(st, cols, rows)
    _update(st, inp, t, cols, rows, aspect, ctl)
    return _draw(st, t, cols, rows, aspect)
