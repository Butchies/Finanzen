import re
import sys
import threading
import urllib.parse
import urllib.request
from pathlib import Path

import pyotp

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import setup_web


def test_setup_in_browser(monkeypatch):
    saved = []
    monkeypatch.setattr(setup_web.vault, "write", lambda *a: saved.append(a))
    server = setup_web.make_server("t" * 32, port=0, host="127.0.0.1")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/" + "t" * 32

    def post(**data):
        return urllib.request.urlopen(url, urllib.parse.urlencode(data).encode()).read().decode()

    assert "mindestens 6" in urllib.request.urlopen(url).read().decode()
    assert "zu kurz" in post(pw="12345", pw2="12345")
    page = post(pw="abc123", pw2="abc123")
    assert "<svg" in page
    secret = re.search(r"<code>([A-Z2-7]+)</code>", page).group(1)
    assert "stimmt nicht" in post(code="x")
    assert not saved
    assert "Fertig" in post(code=pyotp.TOTP(secret).now())
    assert len(saved) == 1 and saved[0][2] == [["2", secret]]
    server.server_close()
