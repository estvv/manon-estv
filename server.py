#!/usr/bin/env python3
"""Sert le site : la page, le worker et les fichiers asciis/*.py.

Usage : python3 server.py [--port 8000] [--no-reload]
Puis ouvrir http://localhost:8000

Les images sont calculées dans le navigateur : web/worker.js exécute les
fichiers asciis/*.py avec Pyodide (Python compilé en WebAssembly). Le serveur
ne calcule rien ; il prévient seulement les pages ouvertes quand un fichier
change (rechargement auto).
"""
import argparse
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
WEB = ROOT / "web"
ASCIIS = ROOT / "asciis"
APP_COMMIT = os.environ.get("APP_COMMIT", "dev")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".py": "text/x-python; charset=utf-8"}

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
    if path.name == "server.py":
        return "server"
    # __init__.py est le chargeur lui-même : on recharge toute la page
    return "web" if WEB in path.parents or path.name == "__init__.py" else "ascii"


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
        path = urlparse(self.path).path
        if path == "/health":
            return self.send(200, json.dumps({"status": "ok", "commit": APP_COMMIT}), "application/json")
        if path in ("/", "/index.html"):
            return self.file(WEB / "index.html")
        if path == "/worker.js":
            return self.file(WEB / "worker.js")
        if path == "/api/files":  # ce que le worker doit charger (__init__ et outils _*.py compris)
            files = [{"name": p.name, "mtime": p.stat().st_mtime} for p in sorted(ASCIIS.glob("*.py"))]
            return self.send(200, json.dumps(files), "application/json")
        if path.startswith("/asciis/"):
            name = path[len("/asciis/"):]
            if "/" not in name and name.endswith(".py"):
                return self.file(ASCIIS / name)
        if path == "/live":
            return self.live()
        self.send(404, "not found", "text/plain")

    def file(self, p):
        try:
            data = p.read_bytes()
        except (FileNotFoundError, IsADirectoryError):
            return self.send(404, "not found", "text/plain")
        self.send(200, data, TYPES.get(p.suffix, "application/octet-stream"))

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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-reload", action="store_true", help="désactive le rechargement auto")
    args = ap.parse_args()
    names = ", ".join(p.stem for p in sorted(ASCIIS.glob("[!_]*.py"))) or "aucune"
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
