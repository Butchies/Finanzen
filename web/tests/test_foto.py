import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import foto


def test_bookings():
    rows = foto.bookings("Kontostand 1.234,56 €\n23.12.2026\nREWE Markt\n-45,90 €\n"
                         "24. Dez. Netflix -12,99 €\n01.12.2026 Gehalt Musterfirma 2.413,47 H\n", date(2026, 12, 26))
    assert rows == [["2026-12-23", "-45,90", "REWE Markt"], ["2026-12-24", "-12,99", "Netflix"],
                    ["2026-12-01", "2413,47", "Gehalt Musterfirma"]]


def test_loan():
    v = foto.loan("Darlehensbetrag 10.000,00 EUR\nSollzins 5,49 %\nLaufzeit 48 Monate\nMonatliche Rate 232,48 EUR")
    assert v == {"sum": "10000.00", "rate": "232.48", "interest": "5.49", "months": "48"}


def test_detect():
    assert foto.detect("Entgeltabrechnung\nLohnsteuer 1,00\n") == "lohn"
    assert foto.detect("Postbank Kontostand\n23.12.2026 PayPal -5,00 €") == "bank"
    assert foto.detect("Aktivitäten\n23.12.2026 Steam -5,00 €") == "paypal"
    assert foto.detect("Darlehensbetrag 10.000,00\nMonatliche Rate 232,48") == "kredit"


def test_receipt():
    text = "REWE Markt GmbH\nMusterstr. 1\nMilch 1,29 A\nBrot 2,49 A\nSUMME EUR 3,78\nBar EUR 5,00\nMwSt 7% 0,25\n23.12.2026 14:02"
    assert foto.detect(text) == "beleg"
    assert foto.receipt(text, date(2026, 12, 26)) == [["2026-12-23", "-3,78", "REWE Markt GmbH"]]
