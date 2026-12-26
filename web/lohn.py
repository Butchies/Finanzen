"""Werte aus dem erkannten Text eines Lohnzettels lesen."""
import re
from decimal import Decimal

MONTHS = "januar februar märz april mai juni juli august september oktober november dezember".split()
MONEY = re.compile(r"(?<![\d.,])(\d{1,3}(?:[. ]\d{3})+|\d+),(\d{2})(?![\d%])(?!\s*%)")

# Reihenfolge zählt: speziellere Begriffe zuerst
RULES = [
    ("Solidaritätszuschlag", r"solidarit\w*|\bsoli\b"),
    ("Steuerfreie Zuschläge (Nacht, Sonntag, Feiertag)", r"(?:nacht|sonntags?|feiertags?)[ -]?(?:zuschl\w*|arbeit)"),
    ("Zuschläge (steuerpflichtig)", r"\w*zuschl(?:a|ä)g\w*(?![ -]?(?:kv|pv|zur))"),
    ("Überstunden", r"(?:ü|ue)berstunden\w*|mehrarbeit\w*"),
    ("Weihnachtsgeld / 13. Gehalt", r"weihnachtsgeld|13\. ?(?:gehalt|monats\w+)"),
    ("Urlaubsgeld", r"urlaubsgeld"),
    ("Prämie / Bonus", r"pr(?:ä|a)mie|bonus"),
    ("AG-Anteil VWL", r"(?:ag|arbeitgeber)[- ]?(?:anteil|zuschuss)? ?(?:zu )?vwl|vwl[- ]?(?:ag|arbeitgeber)\w*"),
    ("VWL-Sparbetrag", r"vwl|verm(?:ö|o)genswirksam\w*"),
    ("Grundgehalt / Stundenlohn", r"grund(?:gehalt|lohn|verg\w+)|stundenlohn|zeitlohn|monatsgehalt|festgehalt|^\W*(?:\d+ )?gehalt\b|^\W*(?:\d+ )?lohn\b"),
    ("Fahrtkosten / Jobticket", r"fahrt(?:kosten|geld)\w*|jobticket"),
    ("Spesen / Verpflegung", r"spesen|verpflegungsmehr\w*"),
    ("Kurzarbeitergeld", r"kurzarbeit\w*"),
    ("Lohnsteuer", r"lohnsteuer(?![- ]?(?:brutto|tage|klasse|karte|jahres))"),
    ("Kirchensteuer", r"kirchensteuer|\bkist\b"),
    ("Krankenversicherung (inkl. Zusatzbeitrag)", r"kranken ?vers\w*(?![- ]?brutto)|\bkv[- ](?:beitrag|an-anteil)"),
    ("Pflegeversicherung", r"pflege ?vers\w*(?![- ]?brutto)|\bpv[- ](?:beitrag|an-anteil)"),
    ("Rentenversicherung", r"renten ?vers\w*(?![- ]?brutto)|\brv[- ](?:beitrag|an-anteil)"),
    ("Arbeitslosenversicherung", r"arbeitslosen ?vers\w*(?![- ]?brutto)|\b(?:av|alv)[- ](?:beitrag|an-anteil)"),
    ("Betriebliche Altersvorsorge", r"betriebl\w* alters\w*|entgeltumwandlung|direktversicherung|pensionskasse"),
    ("Vorschuss / Abschlag", r"vorschuss|abschlag(?:szahlung)?"),
    ("Pfändung", r"pf(?:ä|a)ndung"),
    ("Jobrad / Leasing", r"jobrad|leasing"),
    ("Kantine / Verpflegung", r"kantine|essensgeld"),
]
# Diese dürfen mehrfach vorkommen und werden addiert, sonst zählt der erste Treffer (Jahressummen stehen unten)
ADD = {"Steuerfreie Zuschläge (Nacht, Sonntag, Feiertag)", "Zuschläge (steuerpflichtig)", "Überstunden"}


def parse(text):
    low = text.lower()
    month = None
    m = re.search(r"\b(" + "|".join(MONTHS) + r")\s*[/ ]\s*(20\d\d)", low)
    if m:
        month = f"{m[2]}-{MONTHS.index(m[1]) + 1:02d}"
    else:
        m = re.search(r"(?:abrechnung|abrechnungsmonat|zeitraum|monat)\D{0,20}?\b(0?[1-9]|1[0-2])\s*[./]\s*(20\d\d)", low)
        if m:
            month = f"{m[2]}-{int(m[1]):02d}"
    values = {}
    for line in low.splitlines():
        if re.search(r"jahres|kumuliert|aufgelaufen|ag-anteil (?:kv|pv|rv|av)", line):
            continue
        hits, taken = [], []
        for field, rx in RULES:
            for h in re.finditer(rx, line):
                if not any(h.start() < end and start < h.end() for start, end in taken):
                    taken.append(h.span())
                    hits.append((h.start(), h.end(), field))
        hits.sort()
        for i, (_, end, field) in enumerate(hits):
            part = line[end:hits[i + 1][0] if i + 1 < len(hits) else len(line)]
            amounts = MONEY.findall(part)
            if not amounts:
                continue
            value = Decimal(re.sub(r"[. ]", "", amounts[-1][0]) + "." + amounts[-1][1])
            if field in ADD:
                values[field] = values.get(field, 0) + value
            else:
                values.setdefault(field, value)
    return month, {k: str(v) for k, v in values.items()}

