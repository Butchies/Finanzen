"""Read and write the desktop program's FM1 format."""

import base64
import hashlib
import hmac
import os
import secrets
import sqlite3
from pathlib import Path
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

ROOT = Path(os.environ.get("FINANZ_DATA", "data"))
FILE = ROOT / "FinanzDaten.txt"


from contextvars import ContextVar

current_file = ContextVar("user_vault", default=None)


def user_file():
    return current_file.get() or FILE


def database():
    return user_file().with_name("Gezeiten.sqlite3")


def use_database():
    return os.environ.get("FINANZ_STORAGE") == "sqlite"


def exists():
    return user_file().exists() or (use_database() and database().exists())


def unpack():
    if use_database() and database().exists():
        with sqlite3.connect(database()) as conn:
            record = conn.execute("SELECT payload FROM vault WHERE id=1").fetchone()
        if record:
            return bytes(record[0])
    raw = user_file().read_text(encoding="utf-8-sig")
    if not raw.startswith("FM1:"):
        raise ValueError("Verschlüsselte FM1-Datei erforderlich")
    return base64.b64decode(raw[4:].strip(), validate=True)


def derive(password, salt):
    return hashlib.pbkdf2_hmac("sha1", password.encode(), salt, 600000, 64)


def read(keys):
    data = unpack()
    if not hmac.compare_digest(
        data[-32:], hmac.digest(keys[32:], data[:-32], "sha256")
    ):
        raise ValueError("Passwort oder Datei ungültig")
    decrypt = Cipher(algorithms.AES(keys[:32]), modes.CBC(data[16:32])).decryptor()
    pad = padding.PKCS7(128).unpadder()
    plain = (
        pad.update(decrypt.update(data[32:-32]) + decrypt.finalize()) + pad.finalize()
    )
    return [line.split("\t") for line in plain.decode().splitlines() if line]


def write(keys, salt, rows):
    iv = secrets.token_bytes(16)
    pad = padding.PKCS7(128).padder()
    plain = "\n".join("\t".join(row) for row in rows).encode()
    cipher = Cipher(algorithms.AES(keys[:32]), modes.CBC(iv)).encryptor()
    payload = (
        salt
        + iv
        + cipher.update(pad.update(plain) + pad.finalize())
        + cipher.finalize()
    )
    if use_database():
        encrypted = payload + hmac.digest(keys[32:], payload, "sha256")
        with sqlite3.connect(database()) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS vault(id INTEGER PRIMARY KEY, payload BLOB NOT NULL)")
            conn.execute("INSERT OR REPLACE INTO vault SELECT 2,payload FROM vault WHERE id=1")
            conn.execute("INSERT OR REPLACE INTO vault VALUES(1,?)", (encrypted,))
        return
    encoded = b"FM1:" + base64.b64encode(
        payload + hmac.digest(keys[32:], payload, "sha256")
    )
    if user_file().exists():
        backup = user_file().with_suffix(".bak.tmp")
        backup.write_bytes(user_file().read_bytes())
        backup.replace(user_file().with_suffix(".bak"))
    temp = user_file().with_suffix(".tmp")
    with temp.open("wb") as stream:
        stream.write(encoded)
        stream.flush()
        os.fsync(stream.fileno())
    temp.replace(user_file())
