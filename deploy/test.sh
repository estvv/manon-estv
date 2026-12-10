#!/usr/bin/env bash
# Vérifications du projet (lancées par la CI avant de construire l'image) :
# chaque animation de asciis/ se charge et rend quelques images, avec et sans
# interactions, sans erreur.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

VENV="${TMPDIR:-/tmp}/manon-estv-venv"
[[ -x "$VENV/bin/python" ]] || python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet -r requirements.txt

"$VENV/bin/python" - <<'PY'
import sys
import asciis

found = asciis.discover()
assert found, "aucune animation dans asciis/"
failed = []
for ident, mod in found:
    if type(mod).__name__ == "_ErrorModule":
        failed.append(f"{ident}: {mod.lines[2:]}")
        continue
    for cols, rows, aspect in ((126, 66, 2.05), (84, 88, 2.0)):  # ordinateur, téléphone
        ctl = asciis.Control()
        try:
            for i in range(90):
                t = i / 30
                if i == 20: ctl.event("down", cols / 2, rows / 2); ctl.event("up", cols / 2, rows / 2)
                if i == 40: ctl.event("down", cols / 3, rows / 3)
                if 40 < i < 60: ctl.event("move", cols / 3 + i - 40, rows / 3)
                if i == 60: ctl.event("up", cols / 3 + 20, rows / 3)
                grid = asciis.call_render(mod, t, cols, rows, aspect, ctl)
                for k, (ch, col) in grid.items():
                    assert isinstance(k, int) and len(ch) == 1 and len(col) == 3, f"cellule invalide {k}: {ch!r} {col!r}"
                    break
                ctl.pop_vibrate()
        except Exception as e:
            failed.append(f"{ident} ({cols}x{rows}): {e!r}")
            break
    print(("✗ " if failed and failed[-1].startswith(ident) else "✓ ") + ident)
if failed:
    print("\n".join(failed), file=sys.stderr)
    sys.exit(1)
PY
