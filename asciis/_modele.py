import math

TITLE = "Exemple"


def render(t, cols, rows, aspect=2.05):
    grid = {}
    cx, cy = cols / 2, rows / 2
    r = min(rows * 0.4, cols * 0.4 / aspect)
    for i in range(200):
        a = i / 200 * math.tau + t
        x = int(cx + math.cos(a) * r * aspect)
        y = int(cy + math.sin(a) * r)
        if 0 <= x < cols and 0 <= y < rows:
            v = int(128 + 127 * math.sin(a * 3))
            grid[y * cols + x] = ("@", (255, v, 180))
    return grid
