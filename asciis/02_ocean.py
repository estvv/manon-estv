import math
import random

import numpy as np

from asciis._fx import Input, Particles

TITLE = "Océan et lune"
INTERACTIVE = True  # toucher l'eau : ronds ; toucher le ciel : étoile filante ; glisser : déplacer la lune

MOON = np.array([255, 243, 214])
WATER_DEEP = np.array([12, 34, 82])
WATER_HI = np.array([70, 125, 200])
WAVE = np.array(list("  ..-~~=="))
GLINT = np.array(list("-~=*#"))
MOON_RAMP = np.array(list(".:-=+*#%@"))

_rng = random.Random(7)
_stars = [(_rng.random(), _rng.random(), _rng.random() * 6.28, 0.4 + _rng.random() * 1.8) for _ in range(160)]
_craters = [(-0.35, -0.25, 0.22), (0.25, 0.3, 0.18), (0.1, -0.45, 0.12), (-0.15, 0.4, 0.1), (0.45, -0.1, 0.13)]


def _put(grid, cols, rows, x, y, ch, col):
    if 0 <= x < cols and 0 <= y < rows:
        grid[y * cols + x] = (ch, col)


def _streak(grid, cols, rows, x0, y0, ph, dx, dy):
    """Étoile filante : ph de 0 à 1.1 s, direction (dx, dy) en cellules sur toute sa course."""
    for j in range(14):
        p = ph / 1.1 * 1.4 - j * 0.025
        if 0 <= p <= 1:
            v = int(255 * (1 - j / 14) * max(0.0, 1 - ph / 1.1) ** 0.5)
            _put(grid, cols, rows, int(x0 + p * dx), int(y0 + p * dy), "*" if j == 0 else "-" if j < 5 else ".", (v, v, v))


def _interact(inp, t, cols, rows, hz):
    st = inp.state
    if st.get("size") != (cols, rows):
        st.update(size=(cols, rows), ripples=[], shots=[], moon=[0.64, 0.24], wake=None, fx=Particles())
    for x, y in inp.taps:
        if y >= hz:
            st["ripples"].append((x, y, t, 1.0))
            for _ in range(22):  # gouttelettes
                st["fx"].emit(x, y, st["fx"].rng.uniform(-1, 1) * rows * 0.25, -st["fx"].rng.uniform(0.3, 1) * rows * 0.45,
                              st["fx"].rng.uniform(0.5, 0.9), (220, 240, 255), (80, 130, 200), gravity=rows * 1.6, drag=0.5, chars="o*.")
        else:
            st["shots"].append((x, y, t))
    if inp.dragging and inp.pointer and inp.pointer[1] < hz:   # attraper la lune
        tx = min(0.92, max(0.08, inp.pointer[0] / cols))
        ty = min(hz / rows - 0.12, max(0.1, inp.pointer[1] / rows))
        k = min(1.0, inp.dt * 12)
        st["moon"][0] += (tx - st["moon"][0]) * k
        st["moon"][1] += (ty - st["moon"][1]) * k
    if inp.pointer and inp.pointer[1] >= hz:                    # sillage au survol / au glisser
        w = st["wake"]
        if w is None or math.hypot(inp.pointer[0] - w[0], (inp.pointer[1] - w[1]) * 2) > 2.5:
            st["ripples"].append((inp.pointer[0], inp.pointer[1], t, 0.55))
            st["wake"] = inp.pointer
    st["ripples"] = [r for r in st["ripples"] if t - r[2] < 4.0][-40:]
    st["fx"].step(inp.dt, t)
    st["shots"] = [s for s in st["shots"] if t - s[2] < 1.2]
    return st


def render(t, cols, rows, aspect=2.05, ctl=None):
    grid = {}
    hz = int(rows * 0.56)  # ligne d'horizon
    st = _interact(Input(ctl, t), t, cols, rows, hz)
    mr = min(rows * 0.14, cols * 0.14 / aspect)  # rayon de la lune (en lignes)
    mc, my = cols * st["moon"][0], rows * st["moon"][1]

    # ── étoiles
    for sx, sy, ph, sp in _stars:
        x, y = int(sx * cols), int(sy * (hz - 1))
        if math.hypot((x - mc) / aspect, y - my) < mr * 1.9:
            continue
        tw = math.sin(t * sp + ph)
        if tw > -0.3:
            v = int(70 + 150 * (tw + 0.3) / 1.3)
            _put(grid, cols, rows, x, y, "*" if tw > 0.9 else "+" if tw > 0.55 else ".", (v, v, min(255, v + 25)))

    # ── étoile filante toutes les ~9 s
    k, ph = divmod(t + 3.0, 9.0)
    if ph < 1.1:
        r = random.Random(int(k))
        _streak(grid, cols, rows, r.uniform(0.05, 0.5) * cols, r.uniform(0.04, 0.3) * hz, ph, cols * 0.4, hz * 0.25)
    for x0, y0, t0 in st["shots"]:  # celles lancées au toucher partent vers l'horizon
        side = -1 if x0 > cols / 2 else 1
        _streak(grid, cols, rows, x0, y0, t - t0, side * cols * 0.3, (hz - y0) * 0.6)

    # ── lune : sphère éclairée + cratères + halo
    ys, xs = np.mgrid[0:hz, 0:cols]
    dx = (xs - mc) / aspect / mr
    dy = (ys - my) / mr
    d = np.sqrt(dx * dx + dy * dy)
    disk = d <= 1
    nz = np.sqrt(np.clip(1 - d * d, 0, 1))
    lum = np.clip(0.25 + 0.75 * (0.75 * nz - 0.35 * dx - 0.25 * dy), 0, 1)
    for cx, cy, cr in _craters:
        cd = np.hypot(dx - cx, dy - cy) / cr
        lum = np.where(cd < 1, lum * (0.72 + 0.28 * cd), lum)
    idx = (ys * cols + xs)[disk]
    ci = np.clip((lum[disk] * (len(MOON_RAMP) - 1)).astype(int), 0, len(MOON_RAMP) - 1)
    col = (MOON[None, :] * (0.45 + 0.55 * lum[disk])[:, None]).astype(int)
    for i, ch, c in zip(idx.tolist(), MOON_RAMP[ci].tolist(), col.tolist()):
        grid[i] = (ch, tuple(c))
    halo = (d > 1) & (d < 1.45) & ((xs * 7 + ys * 13) % 3 != 0)
    hv = (1.45 - d[halo]) / 0.45
    for i, v in zip((ys * cols + xs)[halo].tolist(), hv.tolist()):
        if i not in grid:
            c = int(30 + 80 * v * v)
            grid[i] = (".", (c, c, int(c * 0.85)))

    # ── océan : vagues en perspective + reflet de la lune
    oy, ox = np.mgrid[hz:rows, 0:cols]
    p = (oy - hz + 1) / max(1, rows - hz)  # 0 à l'horizon → 1 devant
    z = 1.0 / (p + 0.05)                   # profondeur
    xw = (ox - cols / 2) / cols * z * 3.0
    w = (0.5 * np.sin(0.9 * xw + 1.4 * z + 1.2 * t)
         + 0.3 * np.sin(-1.7 * xw + 2.1 * z + 1.9 * t)
         + 0.2 * np.sin(3.3 * xw + 3.7 * z + 2.7 * t))
    near = 0.35 + 0.65 * p
    level = np.clip(((w + 1) / 2 * near) * (len(WAVE) - 1) + 0.6 * p, 0, len(WAVE) - 1).astype(int)
    shade = np.clip(0.25 + 0.6 * (w + 1) / 2 * near + 0.2 * p, 0, 1)
    wcol = WATER_DEEP[None, :] + (WATER_HI - WATER_DEEP)[None, :] * shade.reshape(-1, 1)

    width = mr * aspect * (0.5 + 2.2 * p)  # le reflet s'élargit en se rapprochant
    ref = np.exp(-(((ox - mc) / width) ** 2) * 1.6)
    flick = 0.5 + 0.5 * np.sin(5.0 * xw + 6.0 * z + 3.1 * t + 2 * w)
    glint = (ref * (0.35 + 0.65 * flick) * np.clip(w + 0.6, 0, 1.6) / 1.6).reshape(-1)

    # ronds dans l'eau (aplatis par la perspective)
    rip = np.zeros_like(p)
    for rx, ry, t0, amp in st["ripples"]:
        a = t - t0
        pr = (ry - hz + 1) / max(1, rows - hz)
        squash = 0.2 + 0.45 * pr
        dist = np.hypot((ox - rx) / aspect, (oy - ry) / squash)
        R = 0.6 + a * rows * 0.05 * (0.4 + pr)
        fade = amp * 1.5 * (1 - a / 4.0)
        rip += fade * (np.exp(-((dist - R) / 0.8) ** 2) + 0.7 * np.exp(-((dist - R * 0.6) / 0.6) ** 2))
    rip = np.clip(rip, 0, 1.2).reshape(-1)

    chars = WAVE[level].reshape(-1)
    gi = glint > 0.18
    chars = np.where(gi, GLINT[np.clip((glint * len(GLINT) * 1.2).astype(int), 0, len(GLINT) - 1)], chars)
    gk = np.clip(glint, 0, 1)[:, None]
    mixed = np.where(gi[:, None], wcol * (1 - gk) + MOON[None, :] * gk, wcol)
    ri = rip > 0.16
    if ri.any():
        chars = np.where(ri, np.where(rip > 0.75, "o", np.where(rip > 0.45, "~", "-")), chars)
        rk = np.clip(rip, 0, 1)[:, None]
        mixed = np.where(ri[:, None], mixed * (1 - rk) + np.array([200, 228, 255])[None, :] * rk, mixed)
    oidx = (oy * cols + ox).reshape(-1)
    keep = chars != " "
    for i, ch, c in zip(oidx[keep].tolist(), chars[keep].tolist(), mixed[keep].astype(int).tolist()):
        grid[i] = (ch, tuple(c))

    st["fx"].draw(grid, cols, rows)

    # ligne d'horizon discrète
    for x in range(cols):
        if (hz - 1) * cols + x not in grid:
            grid[(hz - 1) * cols + x] = ("_", (28, 44, 80))
    return grid
