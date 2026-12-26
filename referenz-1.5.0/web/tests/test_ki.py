import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ki


def test_learns_from_corrections():
    book = [["2026-10-01", -500, "Blumen Meyer", "Strauss", "Einkaufen"],
            ["2026-10-02", -900, "Pizzeria Roma", "Abendessen", "Lebensmittel"],
            ["2026-11-02", -700, "Roma Lieferdienst", "Pizza", "Sonstiges"],
            ["2026-11-03", -100, "Unbekannt AG", "xyz", "Sonstiges"]]
    ki.learn(book, {"Pizzeria Roma": "Lebensmittel"})
    assert book[2][4] == "Lebensmittel"
    assert book[3][4] == "Sonstiges"
