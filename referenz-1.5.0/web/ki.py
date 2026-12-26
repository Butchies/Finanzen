"""Kleine lernende Zuordnung (Naive Bayes). Läuft auf dem NAS, keine Daten verlassen das Gerät."""
import math
import re
from collections import Counter, defaultdict

OTHER = "Sonstiges"


def words(text):
    return [w for w in re.findall(r"[a-zäöüß]{3,}", text.lower())
            if w not in {"gmbh", "und", "der", "die", "das", "vom", "von", "sepa", "lastschrift", "kartenzahlung"}]


def learn(book, custom):
    """book: [Datum, Cent, Name, Zweck, Kategorie]; custom: eigene Korrekturen Name -> Kategorie.
    Ersetzt nur 'Sonstiges', und nur wenn ein bekanntes Wort klar für eine Kategorie spricht."""
    counts, docs = defaultdict(Counter), Counter()
    for r in book:
        who = r[2] or r[3]
        if r[4] == OTHER:
            continue
        weight = 5 if who in custom else 1  # deine Korrekturen zählen mehr als feste Regeln
        counts[r[4]].update({w: weight for w in set(words(r[2] + " " + r[3]))})
        docs[r[4]] += weight
    vocabulary = {w for c in counts.values() for w in c}
    for r in book:
        if r[4] != OTHER or (r[2] or r[3]) in custom:
            continue
        known = [w for w in set(words(r[2] + " " + r[3])) if w in vocabulary]
        if not known:
            continue
        score = {}
        for cat, c in counts.items():
            total = sum(c.values()) + len(vocabulary)
            score[cat] = math.log(docs[cat]) + sum(math.log((c[w] + 1) / total) for w in known)
        best = max(score, key=score.get)
        sure = 1 / sum(math.exp(min(v - score[best], 0)) for v in score.values())
        if sure >= 0.7 and any(counts[best][w] >= 2 for w in known):
            r[4] = best
