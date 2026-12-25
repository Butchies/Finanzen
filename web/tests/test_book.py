import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ledger
import vault


class BookTests(unittest.TestCase):
    def test_import_preserves_repeated_bookings_and_is_idempotent(self):
        rows = []
        batch = {
            "action": "import",
            "text": "Datum;Betrag;Name\n01.12.2026;-32,10;A\n01.12.2026;-32,10;A",
        }
        ledger.change(rows, batch)
        ledger.change(rows, batch)
        self.assertEqual(len(rows), 2)
        self.assertEqual(ledger.view(rows)["transactions"][0][1], -3210)

    def test_vault_keeps_backup_and_rejects_wrong_password(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(vault, "FILE", Path(folder) / "FinanzDaten.txt"),
        ):
            salt = os.urandom(16)
            keys = vault.derive("test-password", salt)
            rows = [["T", "2026-12-01", "123", "Partner", "Zweck"]]
            vault.write(keys, salt, rows)
            previous = vault.FILE.read_bytes()
            vault.write(keys, salt, rows + [["K", "Partner", "Einkaufen"]])
            self.assertEqual(vault.FILE.with_suffix(".bak").read_bytes(), previous)
            self.assertEqual(vault.read(keys)[0], rows[0])
            with self.assertRaises(ValueError):
                vault.read(os.urandom(64))

    def test_paypal_matches_each_bank_transaction_once(self):
        bank = ["T", "2026-12-06", "-700", "PayPal", "Shop"]
        paypal = ["P", "2026-12-05", "-700", "Shop", ""]
        matches = ledger.view([bank, paypal, paypal])["paypal"]
        self.assertCountEqual([row[-1] for row in matches], ["2026-12-06", "Offen"])
