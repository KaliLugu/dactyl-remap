#!/usr/bin/env python3
"""Petit serveur local pour l'outil de remappage du Dactyl Pico.

Sert index.html et permet à la page de lire / écrire
firmware/source/keymaps/<nom>/keymap.c (compilé ensuite par flash.py).
N'écoute que sur 127.0.0.1.

    python3 serve.py
    python3 serve.py --port 9000 --no-browser
"""
import argparse
import datetime
import http.server
import json
import pathlib
import re
import shutil
import urllib.parse
import webbrowser

HERE = pathlib.Path(__file__).resolve().parent
KB_ROOT = HERE / "firmware" / "source"  # dossier du clavier (copié dans vial-qmk par flash.py)
KEYMAPS = KB_ROOT / "keymaps"
BACKUPS = HERE / "build" / "keymap-backups"
LAYOUT = HERE / "layout.json"  # câblage et placement des pouces choisis dans l'interface
NAME_RE = re.compile(r"^[A-Za-z0-9_-]+$")
MAX_BODY = 1024 * 1024


def keymap_path(name):
    if not name or not NAME_RE.match(name):
        return None
    path = KEYMAPS / name / "keymap.c"
    return path if path.parent.is_dir() else None


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "DactylRemap/1.0"

    def log_message(self, fmt, *args):
        print("  " + fmt % args)

    def send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, code, obj):
        self.send(code, json.dumps(obj, ensure_ascii=False))

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)
        if url.path in ("/", "/index.html"):
            self.send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/api/keymaps":
            names = sorted(p.parent.name for p in KEYMAPS.glob("*/keymap.c"))
            self.send_json(200, {"keymaps": names})
        elif url.path == "/api/layout":
            if LAYOUT.is_file():
                self.send(200, LAYOUT.read_bytes())
            else:
                self.send_json(404, {"error": "pas encore de layout.json"})
        elif url.path == "/api/keymap":
            path = keymap_path(query.get("name", [""])[0])
            if not path or not path.is_file():
                self.send_json(404, {"error": "keymap introuvable"})
                return
            self.send_json(200, {"text": path.read_text(encoding="utf-8")})
        else:
            self.send_json(404, {"error": "introuvable"})

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)
        # Refuse les requêtes venant d'une autre origine que la page elle-même
        origin = self.headers.get("Origin")
        host = self.headers.get("Host", "")
        if origin and urllib.parse.urlparse(origin).netloc != host:
            self.send_json(403, {"error": "origine refusée"})
            return
        if url.path == "/api/layout":
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 65536:
                self.send_json(400, {"error": "contenu vide ou trop gros"})
                return
            try:
                data = json.loads(self.rfile.read(length).decode("utf-8"))
            except ValueError:
                self.send_json(400, {"error": "JSON invalide"})
                return
            LAYOUT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"  -> écrit {LAYOUT.relative_to(HERE)}")
            self.send_json(200, {"ok": True})
            return
        if url.path != "/api/keymap":
            self.send_json(404, {"error": "introuvable"})
            return
        path = keymap_path(query.get("name", [""])[0])
        if not path:
            self.send_json(400, {"error": "nom de keymap invalide"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0 or length > MAX_BODY:
            self.send_json(400, {"error": "contenu vide ou trop gros"})
            return
        text = self.rfile.read(length).decode("utf-8")
        backup = None
        if path.is_file():
            BACKUPS.mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            backup = BACKUPS / f"{path.parent.name}-{stamp}.c"
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  -> écrit {path.relative_to(HERE)}")
        self.send_json(200, {
            "ok": True,
            "path": str(path.relative_to(HERE)),
            "backup": str(backup.relative_to(HERE)) if backup else None,
        })


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Remappage Dactyl Pico : {url}  (Ctrl+C pour arrêter)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
