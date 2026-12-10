#!/usr/bin/env python3
"""Joue une animation du dossier asciis/ directement dans le terminal.

Usage : python3 terminal.py [nom]      (ex. python3 terminal.py 01_bouquet)
Sans nom : la première animation. Ctrl+C pour quitter.
"""
import shutil
import sys
import time

import asciis

FPS = 30
ASPECT = 2.05  # hauteur / largeur d'une cellule de terminal


def to_ansi(grid, cols, rows):
    out, cur = [], None
    for r in range(rows):
        out.append(f"\x1b[{r + 1};1H")
        line = []
        for c in range(cols):
            cell = grid.get(r * cols + c)
            if cell is None:
                line.append(" ")
                continue
            ch, col = cell
            if col != cur:
                line.append(f"\x1b[38;2;{col[0]};{col[1]};{col[2]}m")
                cur = col
            line.append(ch)
        out.append("".join(line))
    return "".join(out)


def main():
    found = asciis.discover()
    if not found:
        sys.exit("Aucune animation dans asciis/")
    want = sys.argv[1] if len(sys.argv) > 1 else found[0][0]
    mod = dict(found).get(want)
    if mod is None:
        sys.exit(f"Inconnue : {want}. Disponibles : {', '.join(i for i, _ in found)}")

    w = sys.stdout.write
    w("\x1b[?1049h\x1b[?25l\x1b[48;2;0;0;0m\x1b[2J")
    start, size, ctl = time.perf_counter(), None, asciis.Control()
    try:
        while True:
            t0 = time.perf_counter()
            cols, rows = shutil.get_terminal_size((120, 40))
            if (cols, rows) != size:
                size = (cols, rows)
                w("\x1b[48;2;0;0;0m\x1b[2J")
            w(to_ansi(asciis.call_render(mod, t0 - start, cols, rows, ASPECT, ctl), cols, rows))
            sys.stdout.flush()
            time.sleep(max(0.0, 1 / FPS - (time.perf_counter() - t0)))
    except KeyboardInterrupt:
        pass
    finally:
        w("\x1b[0m\x1b[2J\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
