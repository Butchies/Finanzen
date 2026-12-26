import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
import connections
import ledger
import vault


class DailyTest(unittest.TestCase):
    def test_schedule_and_failed_refresh(self):
        with tempfile.TemporaryDirectory() as d, patch.object(vault,"ROOT",Path(d)):
            folder=Path(d)/"feeds/main/paypal"
            connections.configure(folder,{"login":"test","secret":"test-secret"})
            with patch.object(connections,"paypal",return_value=[["2026-12-01","-12.45","Shop","Test"]]) as get:
                for _ in range(2):connections.update(folder/"connection", date(2026,12,10))
                self.assertEqual(get.call_count,1)
            latest=connections.load(folder/"latest")
            rows=[]
            for _ in range(2):ledger.import_csv(rows,{"source":"paypal","text":latest})
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0][:3],["P","2026-12-01","-1245"])
            with patch.object(connections,"paypal",side_effect=ValueError("currency")):
                connections.update(folder/"connection",date(2026,12,11))
            self.assertEqual(connections.load(folder/"latest"),latest)
            self.assertEqual(connections.status(folder)["through"],"2026-12-09")
            connections.disconnect(folder)
            self.assertFalse(connections.status(folder)["connected"])
