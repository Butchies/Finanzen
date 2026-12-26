from threading import Lock
import subprocess
import base64
import asyncio
import fcntl
import json
import os
import secrets
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import pyotp
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from webauthn import (
    generate_registration_options,
    generate_authentication_options,
    verify_registration_response,
    verify_authentication_response,
    options_to_json,
)
from webauthn.helpers import bytes_to_base64url as encode, base64url_to_bytes as decode
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    AuthenticatorAttachment,
    UserVerificationRequirement,
    PublicKeyCredentialDescriptor,
)
from webauthn.helpers.exceptions import WebAuthnException

import ledger
import foto
import vault

ORIGIN = os.environ.get("FINANZ_ORIGIN", "http://localhost:8000")
url = urlsplit(ORIGIN)
if (
    not url.hostname
    or url.path
    or url.query
    or url.fragment
    or url.username
    or (url.scheme != "https" and ORIGIN != "http://localhost:8000")
):
    raise RuntimeError("FINANZ_ORIGIN muss eine HTTPS-Adresse ohne Pfad sein.")
RP = url.hostname
secure = url.scheme == "https"
cookie = "__Host-finanzen" if secure else "finanzen-local"
mutex = threading.RLock()
sessions = {}
attempts = {}
last_step = -1
static = Path(__file__).parent / "static"


async def expire_sessions():
    while True:
        await asyncio.sleep(30)
        with mutex:
            for token in list(sessions):
                if sessions[token]["expires"] <= time.monotonic():
                    del sessions[token]


@asynccontextmanager
async def lifespan(app):
    os.umask(0o077)
    vault.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (vault.ROOT / ".server.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        cleanup = asyncio.create_task(expire_sessions())
        try:
            yield
        finally:
            cleanup.cancel()
            sessions.clear()


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


@app.middleware("http")
async def guard(req: Request, next_handler):
    if req.method == "POST" and (
        req.headers.get("origin") != ORIGIN
        or req.headers.get("content-type", "").split(";")[0] != "application/json"
    ):
        return Response(status_code=403)
    try:
        if (
            req.method == "POST"
            and not 0 <= int(req.headers.get("content-length", "-1")) <= 8_000_000
        ):
            return Response(status_code=413)
    except ValueError:
        return Response(status_code=400)
    res = await next_handler(req)
    res.headers.update(
        {
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        }
    )
    return res


def issue(req, res, s, active):
    sessions.pop(req.cookies.get(cookie), None)
    now = time.monotonic()
    for token in list(sessions):
        if sessions[token]["expires"] <= now:
            del sessions[token]
    token = secrets.token_urlsafe(32)
    ttl = 1200 if active else 120
    sessions[token] = dict(s, active=active, expires=now + ttl)
    res.set_cookie(
        cookie,
        token,
        max_age=ttl,
        httponly=True,
        secure=secure,
        samesite="strict",
        path="/",
    )


def session(req, active=True):
    s = sessions.get(req.cookies.get(cookie))
    if not s or s["expires"] <= time.monotonic() or s["active"] != active:
        raise HTTPException(401, "Bitte erneut anmelden.")
    return s


def throttle(req):
    # Je Absender zählen. Der Server ist nur über den Proxy erreichbar, der die
    # echte Adresse als letzten Eintrag in X-Forwarded-For anhängt.
    who = req.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    who = who or (req.client.host if req.client else "?")
    now = time.monotonic()
    for key in list(attempts):
        while attempts[key] and attempts[key][0] < now - 900:
            attempts[key].popleft()
        if not attempts[key]:
            del attempts[key]
    queue = attempts.setdefault(who, deque())
    if len(queue) >= 15:
        raise HTTPException(429, "Zu viele Versuche. Bitte 15 Minuten warten.")
    queue.append(now)


def check_code(rows, code):
    global last_step
    otp = pyotp.TOTP(next(r[1] for r in rows if r[0] == "2"))
    now = int(time.time()) // 30
    for step in (now, now - 1, now + 1):
        if step > last_step and secrets.compare_digest(otp.generate_otp(step), code):
            last_step = step
            return
    raise HTTPException(403, "Code ungültig oder bereits verwendet.")


class Password(BaseModel):
    password: str = Field(max_length=1024)


class Code(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Credential(BaseModel):
    credential: dict


@app.post("/api/login")
def login(req: Request, res: Response, body: Password):
    with mutex:
        throttle(req)
        if not vault.exists():
            raise HTTPException(
                503, "Das Konto muss zuerst am Server eingerichtet werden."
            )
        try:
            salt = vault.unpack()[:16]
            keys = vault.derive(body.password, salt)
            rows = vault.read(keys)
        except (ValueError, UnicodeError):
            raise HTTPException(403, "Anmeldung fehlgeschlagen.")
        if not any(r[0] == "2" and r[1] for r in rows):
            raise HTTPException(
                403, "Authenticator-Einrichtung in der Desktopversion abschließen."
            )
        issue(req, res, dict(keys=keys, salt=salt), False)
        return {"passkey": any(r[0] == "W" for r in rows)}


@app.post("/api/code")
def second(req: Request, res: Response, body: Code):
    with mutex:
        s = session(req, False)
        throttle(req)
        check_code(vault.read(s["keys"]), body.code)
        issue(req, res, s, True)
        return {"ok": True}


@app.post("/api/passkey/{mode}/begin")
def begin(mode: str, req: Request):
    with mutex:
        if mode not in ("register", "login"):
            raise HTTPException(404)
        register = mode == "register"
        s = session(req, register)
        rows = vault.read(s["keys"])
        ids = [
            PublicKeyCredentialDescriptor(id=decode(r[1])) for r in rows if r[0] == "W"
        ]
        if register:
            options = generate_registration_options(
                rp_id=RP,
                rp_name="Finanz-Monitor",
                user_id=s["salt"],
                user_name="Finanzkonto",
                exclude_credentials=ids,
                authenticator_selection=AuthenticatorSelectionCriteria(
                    authenticator_attachment=AuthenticatorAttachment.PLATFORM,
                    user_verification=UserVerificationRequirement.REQUIRED,
                ),
            )
        else:
            if not ids:
                raise HTTPException(400, "Kein Passkey eingerichtet.")
            options = generate_authentication_options(
                rp_id=RP,
                allow_credentials=ids,
                user_verification=UserVerificationRequirement.REQUIRED,
            )
        s["challenge"] = (mode, options.challenge, time.monotonic() + 90)
        return json.loads(options_to_json(options))


@app.post("/api/passkey/{mode}/finish")
def finish(mode: str, req: Request, res: Response, body: Credential):
    with mutex:
        if mode not in ("register", "login"):
            raise HTTPException(404)
        register = mode == "register"
        s = session(req, register)
        challenge = s.pop("challenge", None)
        if not challenge or challenge[0] != mode or challenge[2] < time.monotonic():
            raise HTTPException(400, "Bitte neu starten.")
        rows = vault.read(s["keys"])
        args = dict(
            credential=body.credential,
            expected_challenge=challenge[1],
            expected_rp_id=RP,
            expected_origin=ORIGIN,
            require_user_verification=True,
        )
        try:
            if register:
                v = verify_registration_response(**args)
                cid = encode(v.credential_id)
                if any(r[:2] == ["W", cid] for r in rows):
                    raise ValueError()
                rows.append(
                    ["W", cid, encode(v.credential_public_key), str(v.sign_count)]
                )
            else:
                r = next(r for r in rows if r[:2] == ["W", body.credential["id"]])
                v = verify_authentication_response(
                    **args,
                    credential_public_key=decode(r[2]),
                    credential_current_sign_count=int(r[3]),
                )
                r[3] = str(v.new_sign_count)
        except (WebAuthnException, ValueError, StopIteration, KeyError, TypeError):
            raise HTTPException(403, "Gerätebestätigung fehlgeschlagen.")
        vault.write(s["keys"], s["salt"], rows)
        if not register:
            issue(req, res, s, True)
        return {"ok": True}


@app.post("/api/passkey/reset")
def reset_passkeys(req: Request, body: Code):
    with mutex:
        s = session(req)
        throttle(req)
        rows = vault.read(s["keys"])
        check_code(rows, body.code)
        vault.write(s["keys"], s["salt"], [r for r in rows if r[0] != "W"])
        current = req.cookies.get(cookie)
        for token in list(sessions):
            if token != current:
                del sessions[token]
        return {"ok": True}


@app.post("/api/logout")
def logout(req: Request, res: Response):
    with mutex:
        sessions.pop(req.cookies.get(cookie), None)
    res.delete_cookie(cookie, path="/", secure=secure, httponly=True, samesite="strict")
    return {"ok": True}


@app.get("/api/book")
def book(req: Request):
    with mutex:
        s = session(req)
        rows = vault.read(s["keys"])
        return dict(
            ledger.view(rows),
            expiresIn=max(0, int(s["expires"] - time.monotonic())),
            passkeys=sum(r[0] == "W" for r in rows),
        )


@app.post("/api/book")
def change(req: Request, body: dict):
    with mutex:
        s = session(req)
        rows = vault.read(s["keys"])
        if body.get("version") != ledger.version(rows):
            raise HTTPException(409, "Daten wurden geändert. Ansicht aktualisieren.")
        try:
            message = ledger.change(rows, body)
        except (ValueError, IndexError, KeyError, TypeError, ArithmeticError) as err:
            raise HTTPException(400, str(err) or "Ungültige Eingabe.")
        vault.write(s["keys"], s["salt"], rows)
        return {"message": message}


@app.post("/api/mail")
def mail(req: Request, body: dict):
    with mutex:
        session(req)
    return ledger.mail(body)


ocr_busy = Lock()


@app.post("/api/foto")
def photo(req: Request, body: dict):
    with mutex:
        session(req)
    if not ocr_busy.acquire(blocking=False):
        raise HTTPException(429, "Ein Foto wird gerade ausgewertet. Bitte kurz warten.")
    try:
        return foto.read(body.get("kind"), base64.b64decode(str(body.get("image", "")), validate=True))
    except ValueError as err:
        raise HTTPException(400, str(err) or "Bild ungültig.")
    except (OSError, subprocess.SubprocessError):
        raise HTTPException(500, "Texterkennung fehlgeschlagen.")
    finally:
        ocr_busy.release()


@app.get("/")
def index():
    return FileResponse(static / "index.html")


app.mount("/assets", StaticFiles(directory=static), name="assets")
