import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import lohn


def test_parse():
    month, v = lohn.parse("Abrechnung November 2026\nGrundgehalt 3.200,00\nSolidaritätszuschlag 0,00\n"
                          "Lohnsteuer 412,33\nKrankenversicherung 8,15 % 260,80\nJahressumme Lohnsteuer 4.535,63")
    assert month == "2026-11"
    assert v == {"Grundgehalt / Stundenlohn": "3200.00", "Solidaritätszuschlag": "0.00",
                 "Lohnsteuer": "412.33", "Krankenversicherung (inkl. Zusatzbeitrag)": "260.80"}
