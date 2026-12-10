import math
import threading

import numpy as np

from asciis._fx import Input, Particles

TITLE = "Cœur"
INTERACTIVE = True  # glisser : tourner ; toucher : il s'emballe ; rester appuyé : sentir les battements
CURSOR = "pointer"

RAMP = np.array(list(".,-~:;=!*#$@"))
LIGHT = np.array([-0.62, 0.5, -0.6]) / np.linalg.norm([-0.62, 0.5, -0.6])
DEEP, MID, HIGH = np.array([150, 10, 45]), np.array([255, 40, 95]), np.array([255, 185, 210])
REST_BPM, MAX_BPM = 62, 170

_model = None
_lock = threading.Lock()


def _f(x, y, z):
    """Surface du cœur (z vers le haut, y = épaisseur) : f < 0 à l'intérieur."""
    a = x * x + 2.25 * y * y + z * z - 1
    return a * a * a - x * x * z ** 3 - 0.1125 * y * y * z ** 3


def _build():
    """Nuage de points sur la surface : on part du centre dans chaque direction et on cherche le bord."""
    nt, npp = 150, 300  # ≈ 45 000 points : assez dense pour un écran, 3× moins cher que 135 000
    th = np.linspace(0.01, math.pi - 0.01, nt)[:, None]
    ph = np.linspace(0, math.tau, npp, endpoint=False)[None, :] + (np.arange(nt)[:, None] % 2) * (math.pi / npp)
    d = np.stack([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph) * np.ones_like(ph), np.cos(th) * np.ones_like(ph)], -1).reshape(-1, 3)
    lo, hi = np.zeros(len(d)), np.full(len(d), 1.6)
    for _ in range(32):
        mid = (lo + hi) / 2
        p = d * mid[:, None]
        inside = _f(p[:, 0], p[:, 1], p[:, 2]) < 0
        lo, hi = np.where(inside, mid, lo), np.where(inside, hi, mid)
    p = d * ((lo + hi) / 2)[:, None]
    e = 1e-4
    g = np.stack([(_f(p[:, 0] + e, p[:, 1], p[:, 2]) - _f(p[:, 0] - e, p[:, 1], p[:, 2])),
                  (_f(p[:, 0], p[:, 1] + e, p[:, 2]) - _f(p[:, 0], p[:, 1] - e, p[:, 2])),
                  (_f(p[:, 0], p[:, 1], p[:, 2] + e) - _f(p[:, 0], p[:, 1], p[:, 2] - e))], -1)
    g /= np.linalg.norm(g, axis=1, keepdims=True).clip(1e-12)
    # repère écran : X = x, Y = z (haut), Z = y (profondeur) ; centré verticalement
    pos = np.stack([p[:, 0], p[:, 2] - 0.12, p[:, 1]], -1)
    nrm = np.stack([g[:, 0], g[:, 2], g[:, 1]], -1)
    return pos, nrm


def _pulse(u):
    """Battement « poum-poum » : u = phase dans le cycle (0..1)."""
    return math.exp(-((u - 0.06) / 0.05) ** 2) + 0.55 * math.exp(-((u - 0.27) / 0.05) ** 2)


def _project(pos, nrm, angle, tilt, scale, cols, rows, aspect):
    cA, sA, cB, sB = math.cos(angle), math.sin(angle), math.cos(tilt), math.sin(tilt)
    K2 = 5.0
    sy = min(rows * 0.3, cols * 0.3 / aspect) * scale
    sx = sy * aspect
    x, y, z = pos[:, 0], pos[:, 1], pos[:, 2]
    x1, z1 = x * cA + z * sA, -x * sA + z * cA
    y2, z2 = y * cB - z1 * sB, y * sB + z1 * cB
    ooz = 1 / (z2 + K2)
    X = (cols / 2 + x1 * ooz * K2 * sx).astype(np.int64)
    Y = (rows * 0.5 - y2 * ooz * K2 * sy).astype(np.int64)
    ok = (X >= 0) & (X < cols) & (Y >= 0) & (Y < rows)
    idx, ooz, sub = (Y * cols + X)[ok], ooz[ok], np.nonzero(ok)[0]
    order = np.lexsort((ooz, idx))
    s_idx = idx[order]
    last = np.r_[s_idx[1:] != s_idx[:-1], True]
    pick, cells = sub[order[last]], s_idx[last]
    n = nrm[pick]
    nx1, nz1 = n[:, 0] * cA + n[:, 2] * sA, -n[:, 0] * sA + n[:, 2] * cA
    ny2, nz2 = n[:, 1] * cB - nz1 * sB, n[:, 1] * sB + nz1 * cB
    lum = np.clip(nx1 * LIGHT[0] + ny2 * LIGHT[1] + nz2 * LIGHT[2], 0, 1)
    spec = np.clip(-nz2, 0, 1) ** 60 * 0.55  # petit reflet brillant face caméra
    return cells, lum, spec


def render(t, cols, rows, aspect=2.05, ctl=None):
    global _model
    with _lock:
        if _model is None:
            _model = _build()
    pos, nrm = _model

    inp = Input(ctl, t)
    st = inp.state
    if "phase" not in st:
        st.update(phase=0.0, bpm=REST_BPM, angle=0.0, vel=0.0, tilt=0.0, fx=Particles(), ambient=0.0)
    fx, dt = st["fx"], inp.dt

    # entrées
    for x, y in inp.taps:
        st["bpm"] = min(MAX_BPM, st["bpm"] + 22)
        for _ in range(14):
            a = fx.rng.uniform(-2.6, -0.5)
            sp = fx.rng.uniform(0.3, 1) * rows * 0.35
            fx.emit(x, y, math.cos(a) * sp * aspect, math.sin(a) * sp, fx.rng.uniform(1.2, 2.2),
                    (255, 90, 150), (120, 20, 60), gravity=-rows * 0.05, drag=1.8, chars="♥♥♥♥.", sway=3)
        if ctl is not None:
            ctl.vibrate(15)
    if inp.drag:
        turn = 6.0 / max(cols, 1)
        st["angle"] += inp.drag[0] * turn
        if dt > 0:
            st["vel"] = 0.6 * st["vel"] + 0.4 * inp.drag[0] * turn / dt
        st["tilt"] = max(-0.6, min(0.6, st["tilt"] - inp.drag[1] * 3.0 / max(rows, 1)))
    elif not inp.dragging:
        # ressort : il revient de face en se balançant doucement
        a = (st["angle"] + math.pi) % math.tau - math.pi
        target = 0.45 * math.sin(t * 0.6)
        st["vel"] += ((target - a) * 4.0 - st["vel"] * 2.2) * dt
        st["angle"] = a + st["vel"] * dt
        st["tilt"] *= max(0.0, 1 - dt * 1.2)
    held = inp.dragging and not inp.drag  # doigt posé sans bouger
    if held:
        st["bpm"] = min(MAX_BPM, st["bpm"] + 18 * dt)  # le cœur s'emballe quand on le tient
    else:
        st["bpm"] += (REST_BPM - st["bpm"]) * min(1.0, dt * 0.25)

    # battement
    prev = st["phase"]
    st["phase"] = (prev + st["bpm"] / 60 * dt) % 1.0
    new_beat = st["phase"] < prev
    if new_beat and inp.dragging and ctl is not None:
        ctl.vibrate([28, 120, 40])  # « poum-poum » dans la main
    b = _pulse(st["phase"])
    scale = 1 + 0.075 * b * (0.8 + 0.4 * (st["bpm"] - REST_BPM) / (MAX_BPM - REST_BPM))

    # petits cœurs qui montent doucement dans le fond
    st["ambient"] += dt * (0.8 + st["bpm"] / 60)
    while st["ambient"] > 1:
        st["ambient"] -= 1
        fx.emit(fx.rng.uniform(0, cols), rows + 1, 0, -fx.rng.uniform(0.05, 0.12) * rows, fx.rng.uniform(5, 9),
                (110, 25, 55), (40, 5, 20), drag=0, chars="♥♥♥.", sway=2)
    fx.step(dt, t)

    grid = {}
    fx.draw(grid, cols, rows)  # derrière le cœur

    cells, lum, spec = _project(pos, nrm, st["angle"], 0.05 + st["tilt"], scale, cols, rows, aspect)
    glow = 0.85 + 0.3 * b
    shade = np.clip(lum ** 1.4 * glow, 0, 1)
    col = np.where(shade[:, None] < 0.5,
                   DEEP + (MID - DEEP) * (shade[:, None] / 0.5),
                   MID + (HIGH - MID) * ((shade[:, None] - 0.5) / 0.5))
    col = np.clip(col + spec[:, None] * 255, 0, 255).astype(int)
    ci = np.minimum(len(RAMP) - 1, 1 + (shade * (len(RAMP) - 1)).astype(int))
    for i, ch, c in zip(cells.tolist(), RAMP[ci].tolist(), col.tolist()):
        grid[i] = (ch, tuple(c))

    # halo qui pulse au battement
    if b > 0.25:
        k = int(60 * b)
        for i in range(0, len(cells), 7):
            c = cells[i]
            x, y = c % cols, c // cols
            for dx in (-2, 2):
                j = y * cols + x + dx
                if 0 <= x + dx < cols and j not in grid:
                    grid[j] = (".", (k + 40, 10, 30))

    # rythme cardiaque discret en bas
    label = f"{int(st['bpm'])} bpm"
    for k, ch in enumerate(label):
        grid[(rows - 2) * cols + (cols - len(label)) // 2 + k] = (ch, (130, 40, 70) if b < 0.4 else (255, 90, 140))
    return grid
