"""Read-only daily feeds. Network calls run outside the vault lock."""
import asyncio
import base64
import csv
import io
import json
import logging
import os
import re
import secrets
import threading
import time
from datetime import date, datetime, timedelta, timezone
from functools import partial
from pathlib import Path
from zoneinfo import ZoneInfo

import requests
from cryptography.fernet import Fernet, InvalidToken
import vault

lock = threading.RLock()
providers = ("postbank", "paypal")
BERLIN = ZoneInfo("Europe/Berlin")


def atomic(path, data):
    tmp = path.with_name("." + secrets.token_hex(12))
    with tmp.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


# Schlüssel je Profil, nur im Arbeitsspeicher. Dauerhaft liegt er allein im Tresor,
# den erst das Anmeldepasswort öffnet. Nach einem Neustart ruht der Abruf bis zur Anmeldung.
keys = {}
PREFIX = b"v2:"


def profile_of(path):
    return str(next(p.parent for p in path.parents if p.name == "feeds"))


def new_key():
    return Fernet.generate_key().decode()


def load(path):
    raw = path.read_bytes()
    if not raw.startswith(PREFIX) or profile_of(path) not in keys:
        raise InvalidToken()
    return json.loads(keys[profile_of(path)].decrypt(raw[len(PREFIX):]))


def save(path, value):
    atomic(path, PREFIX + keys[profile_of(path)].encrypt(json.dumps(value).encode()))


def unlock(profile, key):
    """Nach der Anmeldung: Schlüssel bereitstellen und Dateien aus 2.1 umschlüsseln."""
    old = vault.ROOT / ".sync-key"
    with lock:
        keys[str(profile.parent)] = Fernet(key.encode())
        if not old.exists():
            return
        def legacy(folder):
            return [p for p in folder.glob("feeds/*/*/*") if p.is_file()
                    and not p.name.startswith(".") and not p.read_bytes().startswith(PREFIX)]
        for path in legacy(profile.parent):
            try:
                save(path, json.loads(Fernet(old.read_bytes()).decrypt(path.read_bytes())))
            except (InvalidToken, ValueError):
                path.unlink()
        # Der alte Schlüssel verschwindet, sobald ihn kein Benutzer mehr braucht
        if not any(legacy(p) for p in [vault.ROOT, *vault.ROOT.glob("accounts/*")]):
            old.unlink()


def location(profile, account, provider):
    return profile.parent / "feeds" / account / provider


def configure(folder, config):
    with lock:
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        if (folder/"connection").exists():
            raise FileExistsError("Verbindung bereits eingerichtet.")
        save(folder/"connection", dict(config=config, generation=secrets.token_hex(12),
                                      attempted="", through="", status="Abruf vorgemerkt"))


def status(folder):
    with lock:
        if not (folder/"connection").exists():
            return {"connected":False}
        try:
            state=load(folder/"connection")
        except InvalidToken:
            return {"connected":True, "status":"Bitte trennen und neu einrichten.", "through":""}
        return {"connected":True, "status":state["status"], "through":state["through"]}


def disconnect(folder):
    with lock:
        (folder/"connection").unlink(missing_ok=True)
        (folder/"latest").unlink(missing_ok=True)
        for p in folder.glob("*.feed"):
            p.unlink()


def paypal(config, start, end):
    base="https://api-m.paypal.com"
    auth=requests.post(base+"/v1/oauth2/token",auth=(config["login"],config["secret"]),
        data={"grant_type":"client_credentials"},timeout=25,allow_redirects=False)
    auth.raise_for_status()
    headers={"Authorization":"Bearer "+auth.json()["access_token"]}
    rows=[]
    page=1
    while True:
        params={"start_date":datetime.combine(start,datetime.min.time(),BERLIN).isoformat(),
                "end_date":datetime.combine(end,datetime.max.time().replace(microsecond=0),BERLIN).isoformat(),
                "fields":"transaction_info,payer_info","balance_affecting_records_only":"Y","page_size":500,"page":page}
        response=requests.get(base+"/v1/reporting/transactions",headers=headers,params=params,
                              timeout=30,allow_redirects=False)
        response.raise_for_status()
        result=response.json()
        for item in result["transaction_details"]:
            info=item["transaction_info"]
            if info.get("transaction_status")!="S": continue
            amt=info["transaction_amount"]
            if amt["currency_code"]!="EUR": raise ValueError("currency")
            day=datetime.fromisoformat(re.sub(r"([+-]\d\d)(\d\d)$",r"\1:\2",info["transaction_initiation_date"].replace("Z","+00:00"))).astimezone(BERLIN).date()
            payer=item.get("payer_info",{}); name=payer.get("payer_name",{})
            rows.append([str(day),amt["value"],name.get("alternate_full_name") or payer.get("email_address",""),
                         info.get("transaction_subject") or info.get("transaction_id","")])
        if page>=int(result["total_pages"]):return rows
        page+=1


def postbank(config,start,end):
    from fints.client import FinTS3PinTanClient, NeedTANResponse
    product=os.environ.get("FINTS_PRODUCT_ID","").strip()
    if not product:raise ValueError("product")
    c=FinTS3PinTanClient(config["iban"][4:12], config["login"], config["secret"],
        "https://hbci.postbank.de/banking/hbci.do",product_id=product,
        from_data=base64.b64decode(config["state"]) if config.get("state") else None)
    c.connection.session.post=partial(c.connection.session.post,timeout=30,allow_redirects=False)
    def approved(value):
        for poll in range(13):
            if not isinstance(value,NeedTANResponse): return value
            if not value.decoupled or poll==12: raise ValueError("approval")
            time.sleep(5)
            value=c.send_tan(value,"")
    with c:
        approved(c.init_tan_response)
        accounts=approved(c.get_sepa_accounts())
        target=next((a for a in accounts if a.iban==config["iban"]),None)
        if target is None: raise ValueError("account")
        records=approved(c.get_transactions(target,start,end))
        if isinstance(records,tuple):
            from fints.camt_parser import camt053_to_dict
            records=[record for stream in records[0] for record in camt053_to_dict(stream)]
        rows=[]
        for entry in records:
            item=entry if isinstance(entry,dict) else entry.data
            amount=item["amount"]
            if amount.currency!="EUR": raise ValueError("currency")
            rows.append([str(item.get("entry_date") or item["date"]),str(amount.amount),
                        item.get("applicant_name") or "",item.get("purpose") or ""])
    config["state"]=base64.b64encode(c.deconstruct(including_private=True)).decode()
    return rows


def update(path,today):
    with lock:
        state=load(path)
        if state["attempted"]==str(today):return
        state.update(attempted=str(today),status="Abruf läuft")
        save(path,state)
    end=today-timedelta(days=1)
    start=(min(date.fromisoformat(state["through"])+timedelta(days=1),end-timedelta(days=27))
           if state["through"] else end-timedelta(days=27))
    try:
        # Keep each query inside both providers' supported reporting windows.
        while start<=end:
            until=min(end,start+timedelta(days=27))
            records=(paypal if path.parent.name=="paypal" else postbank)(state["config"],start,until)
            buf=io.StringIO();writer=csv.writer(buf,delimiter=";")
            writer.writerow(["Datum","Betrag","Name","Verwendungszweck"])
            writer.writerows(records)
            with lock:
                if not path.exists() or load(path)["generation"]!=state["generation"]:return
                save(path.parent/(str(until)+".feed"),buf.getvalue())
                save(path.parent/"latest",buf.getvalue())
                state.update(through=str(until),status="Aktuell")
                save(path,state)
            start=until+timedelta(days=1)
    except Exception as exc:
        reason={"currency":"Fremdwährung enthalten – EUR-CSV manuell importieren.",
                "account":"IBAN für diesen Zugang nicht gefunden.",
                "product":"FinTS-Produkt-ID am Server fehlt.",
                "approval":"Bankfreigabe erforderlich – BestSign prüfen oder CSV verwenden."}.get(str(exc),
                "Abruf fehlgeschlagen. Zugang, Berechtigung und Anbieterfreigabe prüfen.")
        with lock:
            if path.exists() and load(path)["generation"]==state["generation"]:
                state["status"]=reason
                save(path,state)


def tick():
    today=datetime.now(BERLIN).date()
    for pattern in ("feeds/*/*/connection","accounts/*/feeds/*/*/connection"):
        for path in vault.ROOT.glob(pattern):
            if profile_of(path) not in keys:continue
            try:update(path,today)
            except Exception:logging.warning("Abrufkonfiguration nicht lesbar.")


async def worker():
    while True:
        await asyncio.to_thread(tick)
        await asyncio.sleep(60)
