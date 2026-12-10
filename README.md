# manon-estv

Interactive ASCII animations (bouquet, ocean, fireworks, heart, aquarium) on a black page, served on manon.estv.fr. Everything is computed in Python, in the browser: `web/worker.js` runs `asciis/*.py` with Pyodide (Python in WebAssembly, numpy included), so touches react instantly and the VPS computes nothing. `server.py` only serves the files and tells open pages when one changes; `web/index.html` draws the frames. `/health` answers the deployed commit.

Deploys itself on every push to `main`: see [docs/DEPLOY.md](docs/DEPLOY.md).

## Develop

```sh
pip install -r requirements.txt
python3 server.py            # http://localhost:8000, reloads on every file change (needs no numpy)
python3 terminal.py 04_coeur # or play one animation in the terminal
deploy/test.sh               # what the CI checks: every animation renders
```

## Add an animation

One file per animation in `asciis/`, shown in file-name order (`06_…`). Files starting with `_` are ignored (`_modele.py` is a template, `_fx.py` holds shared helpers).

```python
TITLE = "Name"
INTERACTIVE = True                      # optional: clicks/drags go to it
def render(t, cols, rows, aspect, ctl): # ctl optional: taps, drag, pointer, state, vibrate
    return {row * cols + col: ("@", (255, 80, 150))}
```

See `asciis/__init__.py` (`Control`) and `asciis/_fx.py` (`Input`, `Particles`).

## Production

```sh
make up      # docker compose up -d
make update  # deploy latest main (backup, switch, check, rollback)
```

The first visit downloads Pyodide and numpy from jsDelivr (about 13 MB, then cached by the browser).


- Caddy: paste `Caddyfile.snippet` into `/etc/caddy/Caddyfile`.
