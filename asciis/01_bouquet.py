import math
import random
import threading

import numpy as np

from asciis._fx import Particles

TITLE = "Bouquet"
INTERACTIVE = True  # glisser : tourner ; toucher : gerbe de pétales ; survol : paillettes
CURSOR = "grab"
PETALS = [(255, 120, 200), (255, 70, 150), (255, 216, 40), (186, 112, 255), (255, 140, 40), (246, 246, 250), (255, 58, 52)]
SPEED = 0.55  # vitesse de rotation (rad/s)

rng = random.Random(1337)
H = 0.013

def norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
    return (v[0] / l, v[1] / l, v[2] / l)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def basis(d):
    a = (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0)
    u = norm(cross(a, d))
    return u, cross(d, u)


def comb(*pairs):
    """Somme de (scalaire, vecteur)."""
    return tuple(sum(s * v[i] for s, v in pairs) for i in range(3))


def mix(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def shade(c, k):
    return tuple(x * k for x in c)


# ───────────────────────── palette ─────────────────────────
C = dict(
    paper=(228, 231, 238), paper2=(196, 202, 214),
    green=(96, 222, 92), dgreen=(52, 168, 72), stem=(70, 205, 90),
    ribbon=(255, 92, 170), hot=(255, 70, 150),
    white=(246, 246, 250), yellow=(255, 216, 40), gold=(255, 186, 30),
    brown=(160, 95, 30), orange=(255, 140, 40), red=(255, 58, 52),
    pink=(255, 120, 200), purple=(186, 112, 255), lilac=(214, 160, 255),
)

NECK = -0.55   # hauteur du ruban
BASE = -1.30   # bas des tiges
RIM = 0.16     # bord du papier

PTS = []  # (x, y, z, nx, ny, nz, r, g, b, naissance, type)


def add(p, n, c, birth, kind=0):
    PTS.append((p[0], p[1], p[2], n[0], n[1], n[2], c[0], c[1], c[2], birth, kind))


# ───────────────────────── géométrie ─────────────────────────
def stem(p0, p1, p2, b0, b1, r=0.009):
    length = math.dist(p0, p2)
    n = math.ceil(length / (H * 0.7))
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        p = comb((u * u, p0), (2 * u * t, p1), (t * t, p2))
        d = norm(comb((2 * u, p1), (-2 * u, p0), (2 * t, p2), (-2 * t, p1)))
        U, V = basis(d)
        for a in range(6):
            th = a / 6 * math.tau
            nn = comb((math.cos(th), U), (math.sin(th), V))
            add(comb((1, p), (r, nn)), nn, C["stem"], b0 + (b1 - b0) * t)


def wrap():
    """Papier d'emballage en cône plissé, bord festonné."""
    y0, y1 = NECK, RIM + 0.07
    r_lo, r_hi = 0.09, 0.55
    slope = (r_hi - r_lo) / (RIM - y0)
    y = y0
    while y <= y1:
        r0 = r_lo + (y - y0) * slope
        n = max(16, math.ceil(math.tau * r0 / H))
        for i in range(n):
            th = i / n * math.tau
            if y > RIM + 0.07 * abs(math.sin(th * 4)):
                continue
            fold = math.sin(th * 9 + y * 3)
            r = r0 * (1 + 0.07 * fold)
            cs, sn = math.cos(th), math.sin(th)
            dfold = 0.07 * 9 * math.cos(th * 9 + y * 3)
            nrm = (cs + sn * dfold, -0.3 * slope, sn - cs * dfold)
            col = C["paper"] if fold > 0.2 else C["paper2"]
            add((r * cs, y, r * sn), nrm, col, 0.55 + (y - y0) / (y1 - y0))
        y += H


def ribbon():
    b = 0.75
    # anneau autour du col
    a = 0.0
    while a < math.tau:
        for j in range(18):
            k = j / 18 * math.tau
            R = 0.105 + 0.03 * math.cos(k)
            add((R * math.cos(a), NECK + 0.03 * math.sin(k), R * math.sin(a)),
                (math.cos(k) * math.cos(a), math.sin(k), math.cos(k) * math.sin(a)), C["ribbon"], b)
        a += H / 0.11
    for s in (-1, 1):
        # boucles du nœud (devant = z négatif)
        for i in range(160):
            a = i / 160 * math.tau
            cx = s * (0.12 + 0.11 * math.cos(a))
            cy = NECK + 0.02 + 0.065 * math.sin(a)
            for w in np.arange(-0.028, 0.029, H * 0.8):
                add((cx, cy, -0.14 + w), (math.cos(a) * s, math.sin(a), -0.4), C["ribbon"], b + 0.1)
        # pans courts
        for i in range(30):
            t = i / 29
            for w in np.arange(-0.022, 0.023, H * 0.8):
                add((s * (0.02 + 0.1 * t) + w, NECK - 0.02 - 0.13 * t, -0.15), (0, 0, -1), C["hot"], b + 0.15)
    # nœud central
    for _ in range(220):
        u, v = rng.random() * math.tau, math.acos(2 * rng.random() - 1)
        n = (math.sin(v) * math.cos(u), math.cos(v), math.sin(v) * math.sin(u))
        add((n[0] * 0.035, NECK + n[1] * 0.035, -0.14 + n[2] * 0.035), n, C["hot"], b + 0.1)


def leaf(p0, direction, length, width, birth):
    d = norm(direction)
    side = norm(cross((0, 1, 0), d))
    up = cross(d, side)
    light = mix(C["green"], (180, 255, 160), 0.3)
    t = 0.0
    while t <= 1:
        w = width * math.sin(math.pi * t) ** 0.8
        s = -w
        while s <= w:
            p = list(comb((1, p0), (length * t, d), (s, side), (0.25 * abs(s), up)))
            p[1] -= 0.35 * length * t * t
            sg = 1 if s > 0 else -1
            nrm = comb((1, up), (-0.25 * sg, side), (0.25 * t, d))
            col = C["dgreen"] if abs(s) < H else (light if abs(s) > w * 0.75 else C["green"])
            add(p, nrm, col, birth + t * 0.6)
            s += H
        t += H / length


def daisy(c, d, R, petal, center, n_pet, pet_w, birth, center_r=0.26, layers=1, curl=0.22):
    """Fleur à pétales : marguerite, tournesol, cosmos, aster, gerbera…"""
    d = norm(d)
    U, V = basis(d)
    cr = center_r * R
    rr = 0.0
    while rr <= cr:
        n = max(1, math.ceil(math.tau * rr / (H * 0.8)))
        for i in range(n):
            th = i / n * math.tau
            cs, sn = math.cos(th), math.sin(th)
            h = 0.14 * R * (1 - (rr / cr) ** 2)
            p = comb((1, c), (rr * cs, U), (rr * sn, V), (h, d))
            nrm = comb((1, d), (cs * rr / cr * 0.9, U), (sn * rr / cr * 0.9, V))
            add(p, nrm, shade(center, 0.7) if rng.random() < 0.3 else center, birth)
        rr += H * 0.8
    for L in range(layers):
        length = R * (1 - L * 0.22)
        off = L * math.pi / n_pet
        cu = curl * (-0.6 if L else 1)
        for k in range(n_pet):
            ph = k / n_pet * math.tau + off + (rng.random() - 0.5) * 0.15
            e = comb((math.cos(ph), U), (math.sin(ph), V))
            f = comb((-math.sin(ph), U), (math.cos(ph), V))
            t = cr * 0.9
            while t <= length:
                u = (t - cr) / (length - cr)
                w = pet_w * R * max(0.0, math.sin(math.pi * min(1.0, u * 0.95 + 0.05))) ** 0.6
                lift = -cu * R * u * u + L * 0.05 * R
                nrm = comb((1, d), (2 * cu * u, e))
                s = -w
                while s <= w:
                    p = comb((1, c), (t, e), (s, f), (lift, d))
                    if u < 0.15:
                        col = mix(petal, center, 0.35)
                    elif abs(s) > w * 0.7:
                        col = shade(petal, 0.85)
                    else:
                        col = petal
                    add(p, nrm, col, birth + 0.15 + 0.6 * u)
                    s += H
                t += H


def cup(c, d, R, col, layers, n_pet, birth, open_=0.0):
    """Fleur en coupe : tulipe, rose."""
    d = norm(d)
    U, V = basis(d)
    tip = mix(col, (255, 255, 255), 0.15)
    for L in range(layers - 1, -1, -1):
        sc = 1 - L * 0.24
        op = open_ * (layers - L) / layers
        span = (math.tau / n_pet) * 0.62
        for k in range(n_pet):
            ph0 = k / n_pet * math.tau + L * 0.9
            h = 0.0
            while h <= 1:
                r = R * sc * (0.28 + 0.62 * math.sin(math.pi * 0.72 * h) + op * h * h)
                a = -span
                while a <= span:
                    q = a / span
                    if h <= 1 - 0.3 * q * q:
                        ph = ph0 + a
                        e = comb((math.cos(ph), U), (math.sin(ph), V))
                        p = comb((1, c), (r, e), (h * R * 1.15 * sc - 0.15 * R, d))
                        cc = tip if h > 0.85 else (shade(col, 0.8) if h < 0.2 else col)
                        add(p, comb((1, e), (-0.4, d)), cc, birth + 0.2 + 0.7 * h)
                    a += H / max(r, 0.02)
                h += H / (R * 1.2)


def babys_breath(c, spread, n, birth):
    """Gypsophile : petits points blancs qui scintillent."""
    for _ in range(n):
        p = (c[0] + (rng.random() - 0.5) * spread, c[1] + (rng.random() - 0.3) * spread,
             c[2] + (rng.random() - 0.5) * spread)
        add(p, (0, 0, -1), C["white"], birth + rng.random() * 0.8, kind=1)


def build():
    # types de fleurs (c = centre, d = direction, R = rayon, b = instant d'éclosion)
    kinds = [
        lambda c, d, R, b: daisy(c, d, R, C["white"], C["yellow"], 12, 0.13, b, center_r=0.3),
        lambda c, d, R, b: cup(c, d, R, C["red"], 2, 3, b),
        lambda c, d, R, b: daisy(c, d, R, C["pink"], C["gold"], 8, 0.2, b, curl=0.12),
        lambda c, d, R, b: daisy(c, d, R, C["yellow"], C["brown"], 18, 0.09, b, center_r=0.34),
        lambda c, d, R, b: daisy(c, d, R, C["purple"], C["yellow"], 20, 0.07, b),
        lambda c, d, R, b: daisy(c, d, R, C["pink"], C["hot"], 22, 0.06, b, layers=2, center_r=0.2),
        lambda c, d, R, b: daisy(c, d, R, C["orange"], C["gold"], 14, 0.1, b, layers=2),
        lambda c, d, R, b: daisy(c, d, R, C["hot"], C["yellow"], 10, 0.16, b, curl=0.15),
        lambda c, d, R, b: daisy(c, d, R, C["red"], C["gold"], 9, 0.18, b, curl=0.1),
        lambda c, d, R, b: daisy(c, d, R, C["lilac"], C["gold"], 12, 0.12, b),
        lambda c, d, R, b: daisy(c, d, R, C["white"], C["gold"], 16, 0.08, b),
        lambda c, d, R, b: daisy(c, d, R, C["orange"], C["brown"], 16, 0.09, b),
    ]
    # les têtes forment un dôme au-dessus du papier : (élévation°, azimut°, rayon)
    dome_c, dome_r = (0.0, 0.40, 0.0), 0.6
    layout = [(90, 0, 0.30)] + [(50, i * 72 + 10, 0.27) for i in range(5)] + [(12, i * 60 + 40, 0.30) for i in range(6)]
    flowers = []
    for (el, az, R), kind in zip(layout, kinds):
        el, az = math.radians(el), math.radians(az)
        out = (math.cos(el) * math.cos(az), math.sin(el), math.cos(el) * math.sin(az))
        c = comb((1, dome_c), (dome_r, out))
        d = norm((out[0], out[1] + 0.35, out[2]))
        flowers.append((c, R, kind, d))
        ox, oz = (rng.random() - 0.5) * 0.1, (rng.random() - 0.5) * 0.1
        stem((ox, BASE, oz), (ox * 0.3, NECK, oz * 0.3), comb((1, c), (-0.05, d)), 0.0, 1.6)

    wrap()
    ribbon()

    for i in range(9):
        th = i / 9 * math.tau + 0.3
        r = 0.42
        leaf((r * math.cos(th), RIM - 0.02 + (i % 2) * 0.08, r * math.sin(th)),
             (math.cos(th), 0.55 + (i % 3) * 0.12, math.sin(th)), 0.42 + (i % 3) * 0.05, 0.1, 1.4 + i * 0.06)

    for i, (c, R, f, d) in enumerate(flowers):
        f(c, d, R, 2.0 + i * 0.12)

    babys_breath((0.05, 1.15, 0.25), 0.6, 30, 3.0)
    babys_breath((0.10, 0.95, -0.35), 0.7, 30, 3.1)
    babys_breath((0.95, 0.85, 0.20), 0.25, 8, 3.2)
    babys_breath((-0.95, 0.85, 0.00), 0.25, 8, 3.2)

    a = np.array(PTS, dtype=np.float64)
    n = a[:, 3:6]
    a[:, 3:6] = n / np.linalg.norm(n, axis=1, keepdims=True).clip(1e-9)
    return a


# ───────────────────────── rendu ─────────────────────────
RAMP = np.array(list(".,-~:;=!*#$@"))
LIGHT = np.array(norm((-0.3, 0.6, -0.8)))
K2 = 4.2            # distance caméra


def _render(M, t, angle, cols, rows, stars, aspect, tilt_off=0.0):
    vis = M[:, 9] <= t
    P = M[vis]
    ids = np.nonzero(vis)[0]
    if len(P) == 0:
        return draw_stars({}, t, cols, rows, stars)

    cA, sA = math.cos(angle), math.sin(angle)
    tilt = -0.3 + 0.04 * math.sin(t * 0.7) + tilt_off  # caméra légèrement au-dessus
    cB, sB = math.cos(tilt), math.sin(tilt)

    sy = rows * 0.86 / 2.7
    if 1.15 * sy * aspect > cols * 0.48:
        sy = cols * 0.48 / (1.15 * aspect)
    sx = sy * aspect
    cx, cy, ymid = cols / 2, rows / 2, 0.0

    x, y, z = P[:, 0], P[:, 1] - ymid, P[:, 2]
    x1 = x * cA + z * sA
    z1 = -x * sA + z * cA
    y2 = y * cB - z1 * sB
    z2 = y * sB + z1 * cB
    ooz = 1.0 / (z2 + K2)
    X = (cx + x1 * ooz * K2 * sx).astype(np.int64)
    Y = (cy - y2 * ooz * K2 * sy).astype(np.int64)
    ok = (X >= 0) & (X < cols) & (Y >= 0) & (Y < rows)
    idx = (Y * cols + X)[ok]
    ooz, sub = ooz[ok], np.nonzero(ok)[0]

    # z-buffer : pour chaque cellule, le point le plus proche
    order = np.lexsort((ooz, idx))
    idx_s = idx[order]
    last = np.r_[idx_s[1:] != idx_s[:-1], True]
    pick = sub[order[last]]
    cells = idx_s[last]

    Q = P[pick]
    nx, ny, nz = Q[:, 3], Q[:, 4], Q[:, 5]
    nx1 = nx * cA + nz * sA
    nz1 = -nx * sA + nz * cA
    ny2 = ny * cB - nz1 * sB
    nz2 = ny * sB + nz1 * cB
    flip = np.where(nz2 > 0, -1.0, 1.0)
    lum = np.clip((nx1 * LIGHT[0] + ny2 * LIGHT[1] + nz2 * LIGHT[2]) * flip, 0, 1)

    ci = np.minimum(len(RAMP) - 1, 2 + (lum * (len(RAMP) - 2)).astype(np.int64))
    chars = RAMP[ci]
    k = 0.6 + 0.5 * lum

    sparkle = Q[:, 10] == 1
    if sparkle.any():
        tw = np.sin(t * 4 + ids[pick][sparkle] * 0.37)
        chars[sparkle] = np.where(tw > 0.6, "*", np.where(tw > -0.2, "+", "."))
        k[sparkle] = 0.7 + 0.3 * tw

    age = t - Q[:, 9]
    young = age < 0.25
    k[young] *= age[young] / 0.25
    chars[age < 0.12] = "."

    rgb = np.clip(Q[:, 6:9] * k[:, None], 0, 255).astype(np.int64)
    grid = dict(zip(cells.tolist(), zip(chars.tolist(), map(tuple, rgb.tolist()))))
    return draw_stars(grid, t, cols, rows, stars)


def draw_stars(grid, t, cols, rows, stars):
    if t > 3:
        for (sx, sy, ph, sp) in stars:
            tw = math.sin(t * sp + ph)
            if tw < 0.2:
                continue
            i = int(sy * rows) * cols + int(sx * cols)
            if i not in grid:
                v = int(60 + 120 * tw)
                grid[i] = ("*" if tw > 0.85 else "+" if tw > 0.5 else ".", (v, v, v + 20))
    return grid


# ───────────────────────── interface du module ─────────────────────────
_model = None
_lock = threading.Lock()
_stars = [(random.random(), random.random(), random.random() * 6.28, 0.5 + random.random() * 2) for _ in range(70)]


def render(t, cols, rows, aspect=2.05, ctl=None):
    """Image à l'instant t : {indice de cellule: (caractère, (r, g, b))}."""
    global _model
    with _lock:
        if _model is None:
            _model = build()
    if ctl is None:
        return _render(_model, t, t * SPEED, cols, rows, _stars, aspect)

    # glisser : rotation + inclinaison, avec inertie puis retour à la rotation auto
    st = ctl.state
    if "angle" not in st:
        st.update(angle=0.0, vel=SPEED, t=t, dx=ctl.drag_x, tilt=0.0, dy=ctl.drag_y)
    dt = min(0.1, max(0.0, t - st["t"]))
    st["t"] = t
    ddx, st["dx"] = ctl.drag_x - st["dx"], ctl.drag_x
    ddy, st["dy"] = ctl.drag_y - st["dy"], ctl.drag_y
    turn = 6.0 / max(cols, 1)  # tout l'écran ≈ 6 rad
    if ctl.dragging:
        st["angle"] += ddx * turn
        if dt > 0:
            st["vel"] = 0.6 * st["vel"] + 0.4 * (ddx * turn / dt)
        st["tilt"] = max(-0.5, min(0.5, st["tilt"] - ddy * 3.0 / max(rows, 1)))
    else:
        st["vel"] += (SPEED - st["vel"]) * min(1.0, dt * 1.5)
        st["angle"] += st["vel"] * dt
        st["tilt"] *= max(0.0, 1 - dt * 1.2)
    grid = _render(_model, t, st["angle"], cols, rows, _stars, aspect, st["tilt"])

    fx = st.setdefault("fx", Particles())
    for x, y in ctl.taps():
        fx.burst(x, y, 70, rows * 0.45, aspect, PETALS, life=(1.8, 3.0), gravity=rows * 0.22, drag=2.2, chars="@*+.", sway=4.0)
    if ctl.pointer and not ctl.dragging and fx.rng.random() < dt * 25:
        px, py = ctl.pointer
        fx.emit(px + fx.rng.uniform(-2, 2), py + fx.rng.uniform(-1, 1), 0, -rows * 0.03, 0.7, (255, 240, 200), (255, 150, 220), chars="*+.")
    fx.step(dt, t)
    fx.draw(grid, cols, rows)
    return grid
