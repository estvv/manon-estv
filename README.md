# manon-estv

Interactive ASCII animations (bouquet, ocean, fireworks, heart, aquarium) on a black page, served on manon.estv.fr. Everything is computed in Python: `server.py` renders each frame from `asciis/*.py` and streams it to the browser (Server-Sent Events, gzip); `web/index.html` only draws the frames and sends clicks/drags back. `/health` answers the deployed commit.

Deploys itself on every push to `main`: see [docs/DEPLOY.md](docs/DEPLOY.md).

## Develop

```sh
pip install -r requirements.txt
python3 server.py            # http://localhost:8000, reloads on every file change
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

- Caddy: paste `Caddyfile.snippet` into `/etc/caddy/Caddyfile`.
- `.env`: `MAX_STREAMS` (visitors at once, default 16; each one costs CPU).
