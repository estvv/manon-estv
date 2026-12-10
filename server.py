#!/usr/bin/env python3
"""Sert les animations du dossier asciis/ dans le navigateur.

Usage : python3 server.py [--port 8000] [--fps 30] [--no-reload]
Puis ouvrir http://localhost:8000

Rechargement auto : toute modification dans asciis/, web/ ou server.py est
appliquée dans la page ouverte, sans rafraîchir.

Tout le rendu est fait ici en Python ; la page web ne fait qu'afficher les
images reçues (flux Server-Sent Events).
"""
import argparse
import json
import os
import sys
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import asciis

ROOT = Path(__file__).parent
WEB = ROOT / "web"
FPS = 30
SESSIONS = {}  # sid -> asciis.Control
APP_COMMIT = os.environ.get("APP_COMMIT", "dev")
MAX_STREAMS = int(os.environ.get("MAX_STREAMS", "16"))  # chaque flux coûte du CPU
_streams = threading.BoundedSemaphore(MAX_STREAMS)

# ───── rechargement auto ─────
BOOT = str(time.time())      # change à chaque démarrage du serveur
_live = {"version": 0, "kind": "hello"}
_live_cond = threading.Condition()


def _snapshot():
    files = list((ROOT / "asciis").glob("*.py")) + [p for p in WEB.rglob("*") if p.is_file()] + [ROOT / "server.py"]
    snap = {}
    for p in files:
        try:
            snap[p] = p.stat().st_mtime
        except FileNotFoundError:
            pass
    return snap


def _kind(path):
    if path.name == "server.py" or path == ROOT / "asciis" / "__init__.py":
        return "server"
    return "web" if WEB in path.parents else "ascii"


def watch():
    """Surveille les fichiers ; prévient les pages ouvertes, redémarre si le serveur change."""
    old = _snapshot()
    while True:
        time.sleep(0.4)
        new = _snapshot()
        changed = {p for p in old.keys() | new.keys() if old.get(p) != new.get(p)}
        old = new
        if not changed:
            continue
        kinds = {_kind(p) for p in changed}
        names = ", ".join(sorted(p.name for p in changed))
        if "server" in kinds:
            print(f"↻ {names} modifié : redémarrage du serveur", flush=True)
            os.execv(sys.executable, [sys.executable] + sys.argv)
        print(f"↻ {names} modifié", flush=True)
        with _live_cond:
            _live["version"] += 1
            _live["kind"] = "web" if "web" in kinds else "ascii"
            _live_cond.notify_all()


def encode(grid, cols, rows, vibrate=None):
    """Une image -> texte (cols*rows caractères) + couleurs hex des cellules non vides."""
    chars = [" "] * (cols * rows)
    colors = []
    for i in sorted(grid):
        if 0 <= i < cols * rows:
            ch, (r, g, b) = grid[i]
            if ch == " ":
                continue
            chars[i] = ch
            colors.append(f"{r:02x}{g:02x}{b:02x}")
    frame = {"w": cols, "h": rows, "t": "".join(chars), "c": "".join(colors)}
    if vibrate:
        frame["v"] = vibrate
    return json.dumps(frame, ensure_ascii=False)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, ctype):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/health":
            return self.send(200, json.dumps({"status": "ok", "commit": APP_COMMIT}), "application/json")
        if url.path in ("/", "/index.html"):
            return self.send(200, (WEB / "index.html").read_bytes(), "text/html; charset=utf-8")
        if url.path == "/api/list":
            items = [{"id": i, "title": asciis.title(i, m), "interactive": asciis.interactive(m),
                      "cursor": getattr(m, "CURSOR", None)} for i, m in asciis.discover()]
            return self.send(200, json.dumps(items), "application/json")
        if url.path == "/stream":
            return self.stream(parse_qs(url.query))
        if url.path == "/live":
            return self.live()
        self.send(404, "not found", "text/plain")

    def do_POST(self):
        url = urlparse(self.path)
        if url.path != "/input":
            return self.send(404, "not found", "text/plain")
        q = parse_qs(url.query)
        ctl = SESSIONS.get(q.get("sid", [""])[0])
        size = min(int(self.headers.get("Content-Length") or 0), 65536)
        body = self.rfile.read(size) if size else b"[]"
        if ctl is not None:
            try:
                for k, x, y in json.loads(body)[:500]:  # lot d'événements [type, col, ligne]
                    ctl.event(str(k), float(x), float(y))
            except (ValueError, TypeError):
                pass
        self.send(204, b"", "text/plain")

    def live(self):
        """Canal de rechargement : un message à chaque modification de fichier."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        try:
            with _live_cond:
                seen = _live["version"]
            self.wfile.write(f"data: {json.dumps({'boot': BOOT, 'kind': 'hello'})}\n\n".encode())
            self.wfile.flush()
            while True:
                with _live_cond:
                    _live_cond.wait_for(lambda: _live["version"] != seen, timeout=15)
                    changed, seen, kind = _live["version"] != seen, _live["version"], _live["kind"]
                msg = json.dumps({"boot": BOOT, "kind": kind}) if changed else None
                self.wfile.write((f"data: {msg}\n\n" if msg else ": ping\n\n").encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass
        self.close_connection = True

    def stream(self, q):
        ident = q.get("id", [""])[0]
        mod = asciis.get(ident)
        if mod is None:
            return self.send(404, "animation inconnue", "text/plain")
        if not _streams.acquire(blocking=False):
            return self.send(503, "trop de visiteurs, réessaie dans un instant", "text/plain")
        try:
            self._stream(ident, mod, q)
        finally:
            _streams.release()

    def _stream(self, ident, mod, q):
        cols = max(10, min(400, int(q.get("cols", ["120"])[0])))
        rows = max(5, min(200, int(q.get("rows", ["40"])[0])))
        aspect = max(0.5, min(4.0, float(q.get("aspect", ["2.05"])[0])))
        sid = q.get("sid", [""])[0][:64]
        ctl = asciis.Control()
        if sid:
            SESSIONS[sid] = ctl
        gz = "gzip" in self.headers.get("Accept-Encoding", "")
        comp = zlib.compressobj(6, zlib.DEFLATED, 31) if gz else None

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        if gz:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Connection", "close")
        self.end_headers()

        start = time.perf_counter()
        try:
            while True:
                t0 = time.perf_counter()
                try:
                    grid = asciis.call_render(mod, t0 - start, cols, rows, aspect, ctl)
                except Exception as e:
                    grid = {}
                    msg = f"erreur dans {ident}: {e!r}"[:cols]
                    for k, ch in enumerate(msg):
                        grid[k] = (ch, (255, 90, 90))
                msg = f"data: {encode(grid, cols, rows, ctl.pop_vibrate())}\n\n".encode()
                if comp:
                    msg = comp.compress(msg) + comp.flush(zlib.Z_SYNC_FLUSH)
                self.wfile.write(msg)
                self.wfile.flush()
                time.sleep(max(0.0, 1 / FPS - (time.perf_counter() - t0)))
        except (BrokenPipeError, ConnectionResetError):
            pass  # le navigateur a changé d'animation ou fermé la page
        finally:
            if SESSIONS.get(sid) is ctl:
                del SESSIONS[sid]
        self.close_connection = True


def main():
    global FPS
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--no-reload", action="store_true", help="désactive le rechargement auto")
    args = ap.parse_args()
    FPS = args.fps
    names = ", ".join(i for i, _ in asciis.discover()) or "aucune"
    print(f"Animations : {names}")
    print(f"→ http://{'localhost' if args.host == '127.0.0.1' else args.host}:{args.port}")
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    srv.daemon_threads = True
    if not args.no_reload:
        threading.Thread(target=watch, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
