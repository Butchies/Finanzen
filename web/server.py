import asyncio
import base64
import fcntl
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit

import pyotp
import segno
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

import connections
import foto
import ledger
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
last_steps = {}
enrollments = {}
static = Path(__file__).parent / "static"


async def expire_sessions():
    while True:
        await asyncio.sleep(30)
        with mutex:
            for token in list(enrollments):
                if enrollments[token]["expires"] <= time.monotonic():
                    del enrollments[token]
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
        daily=asyncio.create_task(connections.worker())
        try:
            yield
        finally:
            daily.cancel()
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
            "Content-Security-Policy": "default-src 'self'; media-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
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
    vault.current_file.set(s["file"])
    return s


def throttle(req, name=""):
    # Je Absender und Benutzer zählen, damit niemand andere aussperren kann.
    # Apache hängt die echte Adresse als letzten Eintrag an X-Forwarded-For an.
    who = req.headers.get("x-forwarded-for", "").split(",")[-1].strip()
    who = who or (req.client.host if req.client else "?")
    now = time.monotonic()
    for key in list(attempts):
        while attempts[key] and attempts[key][0] < now - 60:
            attempts[key].popleft()
        if not attempts[key]:
            del attempts[key]
    queue = attempts.setdefault((who, name), deque())
    if len(queue) >= 15:
        raise HTTPException(429, "Zu viele Versuche. Bitte eine Minute warten.")
    queue.append(now)


def unlock_feeds(s, rows):
    key = next((r[1] for r in rows if r[0] == "Y"), None)
    if key is None:
        key = connections.new_key()
        rows.append(["Y", key])
        vault.write(s["keys"], s["salt"], rows)
    connections.unlock(s["file"], key)


def check_code(rows, code):
    identity = str(vault.user_file())
    otp = pyotp.TOTP(next(r[1] for r in rows if r[0] == "2"))
    now = int(time.time()) // 30
    for step in (now, now - 1, now + 1):
        if step > last_steps.get(identity, -1) and secrets.compare_digest(otp.generate_otp(step), code):
            last_steps[identity] = step
            return
    raise HTTPException(403, "Code ungültig oder bereits verwendet.")


class Password(BaseModel):
    password: str = Field(max_length=1024)
    username: str = Field(default="bestand", pattern=r"^[a-zA-Z0-9_-]{3,48}$")


class Code(BaseModel):
    code: str = Field(pattern=r"^[0-9]{6}$")


class Credential(BaseModel):
    credential: dict


def profile_file(name):
    if name == "bestand":
        return vault.FILE
    return vault.ROOT / "accounts" / name / "FinanzDaten.txt"


MAX_PENDING = 10


def waiting(profile):
    return profile != vault.FILE and (profile.parent / "pending").exists()


@app.post("/api/register")
def register(req: Request, body: Password):
    with mutex:
        throttle(req, "register")
        name = body.username.lower()
        target = profile_file(name)
        if name == "bestand" or target.parent.exists():
            raise HTTPException(409, "Benutzername bereits vergeben.")
        if len(body.password) < 6:
            raise HTTPException(400, "Mindestens sechs Zeichen als Passwort wählen.")
        if sum(1 for _ in vault.ROOT.glob("accounts/*/pending")) >= MAX_PENDING:
            raise HTTPException(429, "Zu viele offene Anfragen. Bitte den Besitzer informieren.")
        token, secret, salt = secrets.token_urlsafe(32), pyotp.random_base32(), secrets.token_bytes(16)
        enrollments[token] = dict(file=target, secret=secret, salt=salt,
            keys=vault.derive(body.password, salt), expires=time.monotonic()+300)
        uri = pyotp.TOTP(secret).provisioning_uri(name=name, issuer_name="Gezeiten")
        qr = ["".join(str(bit) for bit in line) for line in segno.make(uri, micro=False).matrix]
        return {"token":token, "secret":secret, "qr":qr}


class Confirm(Code):
    token: str = Field(max_length=128)


@app.post("/api/register/confirm")
def confirm(req: Request, res: Response, body: Confirm):
    with mutex:
        throttle(req, "confirm")
        entry=enrollments.get(body.token)
        if not entry or entry["expires"] <= time.monotonic():
            raise HTTPException(400,"Einrichtung abgelaufen.")
        target=entry["file"]
        vault.current_file.set(target)
        rows=[["2",entry["secret"]]]
        if target.parent.exists():
            raise HTTPException(409,"Name bereits vergeben.")
        check_code(rows,body.code)
        target.parent.mkdir(parents=True,mode=0o700)
        (target.parent/"pending").touch()
        vault.write(entry["keys"],entry["salt"],rows)
        del enrollments[body.token]
        return {"ok":True,"pending":True}


@app.post("/api/login")
def login(req: Request, res: Response, body: Password):
    with mutex:
        throttle(req, body.username.lower())
        target = profile_file(body.username.lower())
        vault.current_file.set(target)
        if not vault.exists():
            raise HTTPException(
                403, "Anmeldung fehlgeschlagen."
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
        if waiting(target):
            raise HTTPException(403, "Konto wartet auf Freigabe durch den Besitzer.")
        issue(req, res, dict(keys=keys, salt=salt,file=target), False)
        return {"passkey": any(r[0] == "W" for r in rows)}


@app.post("/api/code")
def second(req: Request, res: Response, body: Code):
    with mutex:
        s = session(req, False)
        throttle(req, str(s["file"]))
        rows = vault.read(s["keys"])
        check_code(rows, body.code)
        unlock_feeds(s, rows)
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
            unlock_feeds(s, rows)
            issue(req, res, s, True)
        return {"ok": True}


@app.post("/api/passkey/reset")
def reset_passkeys(req: Request, body: Code):
    with mutex:
        s = session(req)
        throttle(req, str(s["file"]))
        rows = vault.read(s["keys"])
        check_code(rows, body.code)
        vault.write(s["keys"], s["salt"], [r for r in rows if r[0] != "W"])
        current = req.cookies.get(cookie)
        for token in list(sessions):
            if token != current and sessions[token]["file"] == s["file"]:
                del sessions[token]
        return {"ok": True}


@app.post("/api/logout")
def logout(req: Request, res: Response):
    with mutex:
        sessions.pop(req.cookies.get(cookie), None)
    res.delete_cookie(cookie, path="/", secure=secure, httponly=True, samesite="strict")
    return {"ok": True}


def owner_session(req):
    s = session(req)
    if s["file"] != vault.FILE:
        raise HTTPException(403, "Nur der Besitzer darf das.")
    return s


class UserAction(BaseModel):
    name: str = Field(pattern=r"^[a-z0-9_-]{3,48}$")
    action: str = Field(pattern=r"^(approve|delete)$")


@app.get("/api/users")
def users(req: Request):
    with mutex:
        owner_session(req)
        return {"users": [{"name": p.name, "pending": waiting(p / "x")}
                          for p in sorted(vault.ROOT.glob("accounts/*")) if p.is_dir()]}


@app.post("/api/users")
def manage_user(req: Request, body: UserAction):
    with mutex:
        owner_session(req)
        target = profile_file(body.name)
        if target == vault.FILE or not target.parent.is_dir():
            raise HTTPException(404, "Benutzer unbekannt.")
        if body.action == "approve":
            (target.parent / "pending").unlink(missing_ok=True)
        else:
            with connections.lock:
                shutil.rmtree(target.parent)
                connections.keys.pop(str(target.parent), None)
            for token in list(sessions):
                if sessions[token]["file"] == target:
                    del sessions[token]
        return {"ok": True}


def accounts(rows):
    return [["main","Hauptkonto","Bankkonto",""]] + [r[1:] for r in rows if r[0]=="A"]


def selected(rows,account):
    if not any(item[0]==account for item in accounts(rows)):
        raise HTTPException(404,"Bankkonto unbekannt.")
    if account=="main":
        return [r for r in rows if r[0] in ("T","K","P","L","S")]
    return [r[2:] for r in rows if r[:2]==["B",account]]


class Bank(BaseModel):
    name: str = Field(min_length=1,max_length=64)
    kind: str = Field(pattern=r"^(Bankkonto|Girokonto|Sparkonto|Visa|Mastercard)$")
    suffix: str = Field(pattern=r"^[A-Z0-9]{4}$")


@app.post("/api/accounts")
def add_bank(req:Request,body:Bank):
    with mutex:
        s=session(req)
        rows=vault.read(s["keys"])
        name=" ".join(body.name.split())
        if not name or len(accounts(rows))>=100:
            raise HTTPException(400,"Kontoname oder Anzahl ungültig.")
        key=secrets.token_hex(12)
        rows.append(["A",key,name,body.kind,body.suffix])
        vault.write(s["keys"],s["salt"],rows)
        return {"id":key}


class Feed(BaseModel):
    login: str = Field(min_length=1,max_length=512)
    secret: str = Field(min_length=1,max_length=1024)
    iban: str = Field(default="",max_length=40)


def feed_dir(s,rows,account,provider):
    if provider not in connections.providers:
        raise HTTPException(404)
    selected(rows,account)
    return connections.location(s["file"],account,provider)


@app.post("/api/feed/{provider}/connect")
def configure_feed(req:Request,provider:str,body:Feed,account:str="main"):
    with mutex:
        s=session(req)
        path=feed_dir(s,vault.read(s["keys"]),account,provider)
        iban=body.iban.replace(" ","").upper()
        if provider=="postbank":
            if not os.environ.get("FINTS_PRODUCT_ID"):
                raise HTTPException(400,"FinTS-Produkt-ID am Server fehlt. Bitte CSV-Export verwenden.")
            if not re.fullmatch(r"DE[0-9]{20}",iban):
                raise HTTPException(400,"Deutsche Postbank-IBAN eingeben.")
        try:
            connections.configure(path,dict(login=body.login.strip(),secret=body.secret,iban=iban))
        except FileExistsError:
            raise HTTPException(409,"Zuerst die bestehende Verbindung trennen.")
        return {"ok":True}


@app.get("/api/feed/{provider}/file")
def latest_feed(req:Request,provider:str,account:str="main"):
    with mutex, connections.lock:
        s=session(req)
        path=feed_dir(s,vault.read(s["keys"]),account,provider)/"latest"
        if not path.exists(): raise HTTPException(404,"Noch keine Umsatzdatei vorhanden.")
        try:return {"text":connections.load(path)}
        except connections.InvalidToken:raise HTTPException(409,"Datei nicht lesbar. Verbindung neu einrichten.")


@app.post("/api/feed/{provider}/disconnect")
def disconnect_feed(req:Request,provider:str,account:str="main"):
    with mutex:
        s=session(req)
        connections.disconnect(feed_dir(s,vault.read(s["keys"]),account,provider))
        return {"ok":True}


@app.get("/api/book")
def book(req: Request, account: str="main"):
    with mutex:
        s = session(req)
        rows = vault.read(s["keys"])
        subset=selected(rows,account)
        feeds={}
        with connections.lock:
            pending=[]
            for provider in connections.providers:
                folder=connections.location(s["file"],account,provider)
                feeds[provider]=connections.status(folder)
                for file in sorted(folder.glob("*.feed")):
                    try:text=connections.load(file)
                    except connections.InvalidToken:continue
                    ledger.import_csv(subset,{"source":provider,"text":text})
                    pending.append(file)
            if pending:
                rows=replace_book(rows,account,subset)
                vault.write(s["keys"],s["salt"],rows)
                for file in pending:file.unlink()
        return dict(
            ledger.view(subset), feeds=feeds, fintsReady=bool(os.environ.get("FINTS_PRODUCT_ID")),
            accounts=accounts(rows), account=account, owner=s["file"] == vault.FILE,
            expiresIn=max(0, int(s["expires"] - time.monotonic())),
            passkeys=sum(r[0] == "W" for r in rows),
        )


def replace_book(rows,account,subset):
    if account=="main":
        return [r for r in rows if r[0] not in ("T","K","P","L","S")]+subset
    return [r for r in rows if r[:2]!=["B",account]]+[["B",account,*r] for r in subset]


@app.post("/api/book")
def change(req: Request, body: dict, account: str="main"):
    with mutex:
        s = session(req)
        rows = vault.read(s["keys"])
        subset=selected(rows,account)
        if body.get("version") != ledger.version(subset):
            raise HTTPException(409, "Daten wurden geändert. Ansicht aktualisieren.")
        try:
            message = ledger.change(subset, body)
        except (ValueError, IndexError, KeyError, TypeError, ArithmeticError) as err:
            raise HTTPException(400, str(err) or "Ungültige Eingabe.")
        rows=replace_book(rows,account,subset)
        vault.write(s["keys"], s["salt"], rows)
        return {"message": message}


@app.post("/api/mail")
def mail(req: Request, body: dict):
    with mutex:
        session(req)
    return ledger.mail(body)


class Photo(BaseModel):
    image: str = Field(max_length=7_900_000)


ocr_busy = threading.Lock()


@app.post("/api/foto")
def photo(req: Request, body: Photo):
    with mutex:
        session(req)
    if not ocr_busy.acquire(blocking=False):
        raise HTTPException(429, "Ein Foto wird gerade ausgewertet. Bitte kurz warten.")
    try:
        return foto.read("auto", base64.b64decode(body.image, validate=True))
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
