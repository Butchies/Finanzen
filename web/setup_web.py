"""Ersteinrichtung im Browser mit QR-Code. Läuft nur kurz, nur im Heimnetz, nur mit Einmal-Adresse."""
import fcntl
import hmac
import html
import os
import secrets
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

import pyotp
import segno

import vault

MIN_PASSWORD = 6
PAGE = """<!doctype html><html lang="de"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Gezeiten einrichten</title>
<style>body{font:18px system-ui,sans-serif;background:#eef4fb;margin:0;padding:24px;color:#102a43}
main{max-width:420px;margin:auto;background:#fff;border-radius:14px;padding:24px;box-shadow:0 4px 20px #0002}
input,button{font:inherit;width:100%;box-sizing:border-box;padding:12px;margin:6px 0 14px;border-radius:8px;border:1px solid #9fb3c8}
button{background:#1769c2;color:#fff;border:0}svg{display:block;margin:auto;max-width:100%;height:auto}
.err{color:#b00020}code{word-break:break-all}</style><main>"""


def password_form(error=""):
    return (f'<h2>1. Passwort festlegen</h2><p class="err">{html.escape(error)}</p><form method="post">'
            f'<label>Neues Passwort (mindestens {MIN_PASSWORD} Zeichen)<input type="password" name="pw" required autofocus></label>'
            '<label>Passwort wiederholen<input type="password" name="pw2" required></label><button>Weiter</button></form>')


def code_form(secret, error=""):
    uri = pyotp.TOTP(secret).provisioning_uri(name="Gezeiten", issuer_name="Gezeiten")
    qr = segno.make(uri).svg_inline(scale=6, border=2, light="#fff")
    return (f'<h2>2. QR-Code scannen</h2><p>Am Handy die Authenticator-App öffnen, „+“ und „QR-Code scannen“.</p>{qr}'
            f'<details><summary>Scannen geht nicht?</summary><code>{secret}</code></details>'
            f'<p class="err">{html.escape(error)}</p><form method="post"><label>6-stelliger Code aus der App'
            '<input name="code" inputmode="numeric" autocomplete="off" required autofocus></label><button>Fertig</button></form>')


DONE = "<h2>Fertig ✔</h2><p>Dein Konto ist angelegt. Dieses Fenster kannst du schließen. Öffne jetzt deine Gezeiten-Adresse und melde dich als Benutzer bestand an.</p>"


def make_server(token, port=8000, host="0.0.0.0"):
    state = {}
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, body, status=200):
            data = (PAGE + body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(data)

        def allowed(self):
            return hmac.compare_digest(self.path.encode(), ("/" + token).encode())

        def do_GET(self):
            if not self.allowed():
                return self.send("<p>Nicht gefunden.</p>", 404)
            if state.get("done"):
                return self.send(DONE)
            self.send(code_form(state["secret"]) if "secret" in state else password_form())

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            if not self.allowed() or not 0 < length <= 4096:
                return self.send("<p>Nicht gefunden.</p>", 404)
            form = {k: v[0] for k, v in parse_qs(self.rfile.read(length).decode()).items()}
            with lock:
                if state.get("done"):
                    return self.send(DONE)
                if "secret" not in state:
                    pw = form.get("pw", "")
                    if len(pw) < MIN_PASSWORD or pw != form.get("pw2"):
                        return self.send(password_form("Passwörter zu kurz oder unterschiedlich."))
                    state.update(pw=pw, secret=pyotp.random_base32())
                    return self.send(code_form(state["secret"]))
                code = form.get("code", "").replace(" ", "")
                if not pyotp.TOTP(state["secret"]).verify(code, valid_window=1):
                    return self.send(code_form(state["secret"], "Code stimmt nicht. Bitte den aktuellen Code eingeben."))
                salt = secrets.token_bytes(16)
                vault.write(vault.derive(state.pop("pw"), salt), salt, [["2", state["secret"]]])
                state["done"] = True
                self.send(DONE)
            threading.Thread(target=self.server.shutdown).start()

    return ThreadingHTTPServer((host, port), Handler)


def main():
    token = sys.argv[1]
    if len(token) < 16:
        raise SystemExit("Einmal-Adresse fehlt.")
    os.umask(0o077)
    for name in (signal.SIGHUP, signal.SIGINT, signal.SIGTERM):
        signal.signal(name, lambda *_: sys.exit(1))
    vault.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (vault.ROOT / ".server.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if vault.exists():
            raise SystemExit("Konto ist bereits eingerichtet.")
        server = make_server(token, port=int(sys.argv[2]) if len(sys.argv) > 2 else 8000)
        timer = threading.Timer(900, server.shutdown)
        timer.daemon = True
        timer.start()
        server.serve_forever()
        server.server_close()
        print("Konto eingerichtet." if vault.exists() else "Zeit abgelaufen, nichts gespeichert.")


if __name__ == "__main__":
    main()
