import calendar
import csv
import hashlib
import imaplib
import io
import json
import os
import re
import ssl
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from email import policy
from email.parser import BytesParser
from pathlib import Path
from fastapi import HTTPException
import ki

schema = json.loads(Path(__file__).with_name("schema.json").read_text())
cats = schema["cats"]
fields = schema["fields"]


def clean(text):
    return " ".join(str(text).replace("\t", " ").splitlines()).strip()[:2000]


def money(text):
    s = re.sub(r"[€\s']|EUR", "", str(text)).replace("−", "-")
    sign = -1 if s.endswith(("-", "S")) else 1
    s = s.rstrip("+-SH")
    if s.rfind(",") > s.rfind("."):
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"[+-]?\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    else:
        s = s.replace(",", "")
    n = Decimal(s) * sign
    if not n.is_finite() or abs(n) > 10**12:
        raise ValueError("Betrag außerhalb des Bereichs.")
    return n.quantize(Decimal(".01"))


def add_month(d, n):
    m = d.year * 12 + d.month - 1 + n
    y, month = divmod(m, 12)
    return date(y, month + 1, min(d.day, calendar.monthrange(y, month + 1)[1]))


def version(rows):
    return hashlib.sha256(
        json.dumps([r for r in rows if r[0] in "TKPLS"], ensure_ascii=False).encode()
    ).hexdigest()


def view(rows):
    book = [r[1:5] for r in rows if r[0] == "T"]
    custom = {r[1]: r[2] for r in rows if r[0] == "K"}
    for r in book:
        r[1] = int(r[1])
        r.append(
            custom.get(r[2] or r[3])
            or next(name for name, rx in cats if re.search(rx, r[2] + " " + r[3], re.I))
        )
    ki.learn(book, custom)
    book.sort(reverse=True)
    loans = [r[1:] for r in rows if r[0] == "L"]
    slips = defaultdict(dict)
    for r in rows:
        if r[0] == "S":
            slips[r[1]][r[2]] = r[3]
    bank = sorted([r for r in book if r[1] < 0 and "paypal" in (r[2] + r[3]).lower()])
    pp = []
    for _, day, amount, name, note in sorted(
        r for r in rows if r[0] == "P" and int(r[2]) < 0
    ):
        match = next(
            (
                x
                for x in bank
                if x[1] == int(amount)
                and -1 <= (date.fromisoformat(x[0]) - date.fromisoformat(day)).days <= 7
            ),
            None,
        )
        if match:
            bank.remove(match)
        pp.append([day, name or note, int(amount), match[0] if match else "Offen"])
    pp.extend([r[0], r[2] or r[3], r[1], "PayPal-Eintrag fehlt"] for r in bank)
    today = date.today()
    due = []

    def upcoming(d, amount, name, source):
        if today <= d <= today + timedelta(days=45):
            due.append([str(d), name, amount, source])

    for name, search, total, interest, rate, months, start in loans:
        start = date.fromisoformat(start)
        rest = Decimal(total)
        for i in range(min(int(months), 1200)):
            if rest <= 0:
                break
            rest += (rest * Decimal(interest) / 1200).quantize(Decimal(".01"))
            payment = min(rest, Decimal(rate)) if i + 1 < int(months) else rest
            upcoming(add_month(start, i), int(payment * 100), name, "Kreditrate")
            rest -= payment
    groups = defaultdict(list)
    for r in book:
        if r[1] < 0:
            groups[r[2] or r[3]].append(r)
    for name, group in groups.items():
        last = group[0]
        d = date.fromisoformat(last[0])
        if (
            len(group) < 2
            or (today - d).days > 40
            or len({r[0][:7] for r in group}) != len(group)
        ):
            continue
        if any(l[1] and l[1].lower() in (last[2] + last[3]).lower() for l in loans):
            continue
        if (
            25 <= (d - date.fromisoformat(group[1][0])).days <= 35
            and abs(last[1] - group[1][1]) <= abs(last[1]) * 0.1
        ):
            for i in (1, 2, 3):
                upcoming(add_month(d, i), -last[1], name, "Geschätzt")
    return dict(
        version=version(rows),
        transactions=book,
        loans=loans,
        slips=slips,
        paypal=pp,
        due=sorted(due),
        categories=[c[0] for c in cats],
        fields=fields,
    )


def import_csv(rows, b):
    text = b["text"].lstrip("\ufeff")
    patterns = [
        r"buchungstag|buchungsdatum|buchung$|booking date|datum|date$|valuta|wertstellung",
        r"betrag|umsatz|amount|brutto|gross|netto|net$",
        r"begünstigt|beguenstigt|auftraggeber|zahlungsbeteiligt|empfänger|partner name|name$|zahlungsempfänger",
        r"verwendungszweck|reference|buchungstext|beschreibung|betreff|subject|artikelbezeichnung",
        r"soll$|ausgang|belastung",
        r"haben$|eingang|gutschrift$",
        r"soll ?/ ?haben|s/h",
        r"zahlungspflichtige",
    ]
    for sep in (";", ",", "\t"):
        reader = csv.reader(io.StringIO(text), delimiter=sep)
        for _, header in zip(range(40), reader):
            ix = [
                next(
                    (i for i, k in enumerate(header) if re.search(p, k.strip(), re.I)),
                    None,
                )
                for p in patterns
            ]
            if ix[0] is not None and (
                ix[1] is not None or all(i is not None for i in ix[4:6])
            ):
                break
        else:
            continue
        break
    else:
        raise ValueError(
            "CSV-Kopf nicht erkannt. Datum, Betrag und Name oder Verwendungszweck verwenden."
        )
    typ = "P" if b.get("source") == "paypal" else "T"
    seen = Counter(tuple(r) for r in rows if r[0] == typ)
    added = skipped = bad = 0
    for row in reader:
        if not any(row):
            continue

        def get(k):
            i = ix[k]
            return clean(row[i]) if i is not None and i < len(row) else ""

        try:
            d = None
            for fmt in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y", "%m/%d/%Y"):
                try:
                    d = datetime.strptime(get(0), fmt).date()
                    break
                except ValueError:
                    pass
            if not d or not (get(1) or get(4) or get(5)):
                raise ValueError()
            amount = (
                money(get(1))
                if ix[1] is not None
                else abs(money(get(5) or 0)) - abs(money(get(4) or 0))
            )
            if get(6).upper().startswith("S"):
                amount = -abs(amount)
            if get(6).upper().startswith("H"):
                amount = abs(amount)
            item = (
                typ,
                str(d),
                str(int(amount * 100)),
                (get(7) if amount > 0 else "") or get(2),
                get(3),
            )
        except (ValueError, ArithmeticError):
            bad += 1
            continue
        if seen[item]:
            seen[item] -= 1
            skipped += 1
        else:
            rows.append(list(item))
            added += 1
    return f"{added} übernommen · {skipped} bereits vorhanden · {bad} unlesbar"


def change(rows, b):
    action = b["action"]
    if action == "import":
        return import_csv(rows, b)
    if action == "category":
        who = clean(b["who"])
        category = b["category"]
        if category not in [c[0] for c in cats]:
            raise ValueError("Kategorie ungültig.")
        rows[:] = [r for r in rows if r[:2] != ["K", who]]
        rows.append(["K", who, category])
    elif action == "slip":
        month = b["month"]
        date.fromisoformat(month + "-01")
        allowed = {f[2:] for f in fields}
        vals = b["values"]
        if not set(vals) <= allowed:
            raise ValueError("Unbekanntes Lohnfeld.")
        rows[:] = [r for r in rows if not (r[:2] == ["S", month] and r[2] in allowed)]
        rows.extend(["S", month, k, str(money(v))] for k, v in vals.items() if v != "")
    elif action in ("loan", "deleteLoan"):
        original = b.get("original")
        if original is not None:
            rows.remove(["L", *original])
        if action == "loan":
            name = clean(b["name"])
            total = money(b["sum"])
            rate = money(b["rate"])
            interest = money(b["interest"])
            months = int(b["months"])
            start = date.fromisoformat(b["start"])
            if not name or not (
                1 <= months <= 1200 and total > 0 and rate > 0 and 0 <= interest <= 100
            ):
                raise ValueError("Kreditdaten überprüfen.")
            rows.append(
                [
                    "L",
                    name,
                    clean(b["search"]),
                    str(total),
                    str(interest),
                    str(rate),
                    str(months),
                    str(start),
                ]
            )
    else:
        raise ValueError("Unbekannte Aktion.")
    return "Gespeichert"


def mail(b):
    host = os.environ.get("FINANZ_IMAP_HOST", "")
    if not host:
        raise HTTPException(400, "IMAP-Server beim Betreiber einrichten.")
    try:
        with imaplib.IMAP4_SSL(
            host, 993, ssl_context=ssl.create_default_context(), timeout=12
        ) as client:
            client.login(b["user"], b["password"])
            client.select("INBOX", readonly=True)
            status, ids = client.search(None, "ALL")
            if status != "OK":
                raise ValueError()
            result = []
            for uid in reversed(ids[0].split()[-30:]):
                status, data = client.fetch(
                    uid, "(BODY.PEEK[HEADER.FIELDS (DATE FROM SUBJECT)])"
                )
                if status != "OK":
                    continue
                message = BytesParser(policy=policy.default).parsebytes(
                    next(x[1] for x in data if isinstance(x, tuple))
                )
                result.append(
                    [str(message.get(k, "")) for k in ("Date", "From", "Subject")]
                )
            return result
    except (OSError, imaplib.IMAP4.error, ValueError, KeyError, StopIteration):
        raise HTTPException(400, "Postfach konnte nicht gelesen werden.")
