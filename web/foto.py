"""Fotos auslesen. Die Texterkennung (Tesseract) läuft auf dem NAS, Bilder werden nicht gespeichert."""
import re
import subprocess
from datetime import date

import lohn

MONTHS = ["jan", "feb", "mär", "apr", "mai", "jun", "jul", "aug", "sep", "okt", "nov", "dez"]
DATE = re.compile(r"\b(\d{1,2})\.\s?(?:(\d{1,2})\.(?:\s?(\d{4}|\d{2})(?![\d,]))?|(jan|feb|mär|apr|mai|jun|jul|aug|sep|okt|nov|dez)[a-zä]*\.?(?:\s(\d{4}))?)", re.I)
AMOUNT = re.compile(r"([+\-−–—]\s?)?(?<![\d.,])(\d{1,3}(?:\.\d{3})+|\d+),(\d{2})(?![\d%])\s?(?:€|eur)?\s?([\-−+]|[SH]\b)?", re.I)
SKIP = re.compile(r"saldo|kontostand|verfügbar|summe|gesamt|übertrag|dispo", re.I)


def find_date(m, today):
    day, month, year, name, name_year = m.groups()
    month = int(month) if month else MONTHS.index(name.lower()) + 1
    year = year or name_year
    try:
        if year:
            return date(int(year) + (2000 if len(year) == 2 else 0), month, int(day))
        d = date(today.year, month, int(day))
        return d if d <= today else date(today.year - 1, month, int(day))
    except ValueError:
        return None


def bookings(text, today=None):
    """Zeilen aus Kontoauszug, Banking- oder PayPal-App: [Datum, Betrag, Name]."""
    today = today or date.today()
    found, day, name = [], None, ""
    for line in text.splitlines():
        line = line.strip()
        m = DATE.search(line)
        if m and find_date(m, today):
            day, name = find_date(m, today), ""
            line = (line[:m.start()] + " " + line[m.end():]).strip()
        hit = list(AMOUNT.finditer(line))
        label = re.sub(r"^[^A-Za-zÄÖÜäöü0-9]+|[\s|]+$", "", line[:hit[0].start()] if hit else line)
        if SKIP.search(line):
            name = ""
            continue
        if not hit:
            if len(label) > 2:
                name = name or label
            continue
        h = hit[-1]
        sign = ((h[1] or "") + (h[4] or "")).strip().upper()
        minus = any(c in sign for c in "-−–—S")
        who = label if len(label) > 2 else name
        if day and who:
            found.append([str(day), ("-" if minus else "") + h[2].replace(".", "") + "," + h[3], who[:80]])
        name = ""
    return found


def loan(text, today=None):
    low = text.lower()
    out = {}
    money = r"\D{0,30}?(\d{1,3}(?:\.\d{3})*|\d+),(\d{2})"
    for key, rx in (("sum", r"(?:netto)?(?:darlehens|kredit)(?:summe|betrag)"), ("rate", r"(?:monats|monatliche |darlehens)?rate\b")):
        m = re.search(rx + money, low)
        if m:
            out[key] = m[1].replace(".", "") + "." + m[2]
    m = re.search(r"(?:sollzins\w*|zinssatz)\D{0,30}?(\d{1,2}(?:,\d+)?)\s?%", low)
    if m:
        out["interest"] = m[1].replace(",", ".")
    m = re.search(r"laufzeit\D{0,20}?(\d{1,4})\s?monat", low) or re.search(r"(\d{1,4})\s?(?:monatsraten|monate\b)", low)
    if m:
        out["months"] = m[1]
    m = re.search(r"(?:erste rate|ratenbeginn|fällig ab)\D{0,20}?(\d{1,2})\.(\d{1,2})\.(\d{4})", low)
    if m:
        out["start"] = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"
    return out


TOTAL = re.compile(r"zu zahlen|gesamtbetrag|gesamtsumme|endbetrag|\bsumme\b|\bgesamt\b|\btotal\b", re.I)


def receipt(text, today=None):
    """Kassenbon: eine Ausgabe mit Endbetrag, Datum und Geschäft (erste Textzeile)."""
    today = today or date.today()
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    total = None
    for line in lines:
        if TOTAL.search(line) and not re.search(r"zwischen|netto|mwst|ust|steuer", line, re.I):
            hit = list(AMOUNT.finditer(line))
            if hit:
                total = hit[-1]
                break
    if not total:
        return []
    days = [d for d in (find_date(m, today) for m in DATE.finditer(text) if m[3] or m[5]) if d and d <= today]
    shop = next((re.sub(r"^[^A-Za-zÄÖÜäöü0-9]+", "", line) for line in lines if len(re.findall(r"[A-Za-zÄÖÜäöü]", line)) > 2), "Einkauf")
    return [[str(days[0] if days else today), "-" + total[2].replace(".", "") + "," + total[3], shop[:80]]]


def detect(text):
    """Was wurde fotografiert? lohn, kredit, beleg, paypal oder bank."""
    low = text.lower()
    values = lohn.parse(text)[1]
    if len(values) >= 3 or (values and re.search(r"entgelt|lohnabrechnung|gehaltsabrechnung|verdienst|bezüge", low)):
        return "lohn"
    if re.search(r"darlehen|kredit(?:vertrag|summe|betrag)", low) and len(loan(text)) >= 2:
        return "kredit"
    if (re.search(r"mwst|\bust\b|kassenbon|\bkasse\b|\bbon\b|\bbar\b|kartenzahlung|girocard|quittung|rechnung", low)
            and not re.search(r"kontostand|saldo|buchungstag|kontoauszug|aktivität", low) and receipt(text)):
        return "beleg"
    if bookings(text):
        bank = re.search(r"iban|kontostand|saldo|buchungstag|verwendungszweck|postbank|girokonto", low)
        return "paypal" if "aktivität" in low or ("paypal" in low and not bank) else "bank"
    if values:
        return "lohn"
    raise ValueError("Nichts erkannt. Bitte näher, gerade und heller fotografieren.")


def read(kind, image):
    if not (image.startswith(b"\xff\xd8") or image.startswith(b"\x89PNG")):
        raise ValueError("Bitte ein JPG- oder PNG-Bild verwenden.")
    text = subprocess.run(["tesseract", "stdin", "stdout", "-l", "deu", "--psm", "6"], input=image,
                          capture_output=True, timeout=200, check=True).stdout.decode("utf-8", "replace")
    if kind == "auto":
        kind = detect(text)
    if kind == "lohn":
        month, values = lohn.parse(text)
        return {"kind": kind, "month": month, "values": values}
    if kind == "beleg":
        return {"kind": kind, "rows": receipt(text)}
    if kind in ("bank", "paypal"):
        return {"kind": kind, "rows": bookings(text)}
    if kind == "kredit":
        return {"kind": kind, "values": loan(text)}
    raise ValueError("Unbekannte Art.")
