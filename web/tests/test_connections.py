import json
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
            connections.unlock(Path(d)/"FinanzDaten.txt",connections.new_key())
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

    def test_key_only_in_memory_and_migration(self):
        with tempfile.TemporaryDirectory() as d, patch.object(vault,"ROOT",Path(d)), patch.dict(connections.keys,clear=True):
            root=Path(d); old=connections.Fernet.generate_key(); (root/".sync-key").write_bytes(old)
            state=dict(config={"login":"x","secret":"geheime-pin"},generation="1",attempted="",through="",status="Aktuell")
            for profile in (root,root/"accounts/anna"):
                folder=profile/"feeds/main/postbank"; folder.mkdir(parents=True)
                (folder/"connection").write_bytes(connections.Fernet(old).encrypt(json.dumps(state).encode()))
            key=connections.new_key(); connections.unlock(root/"FinanzDaten.txt",key)
            self.assertTrue((root/".sync-key").exists())
            connections.unlock(root/"accounts/anna/FinanzDaten.txt",connections.new_key())
            self.assertFalse((root/".sync-key").exists())
            path=root/"feeds/main/postbank/connection"
            self.assertEqual(connections.load(path)["config"]["secret"],"geheime-pin")
            for f in root.rglob("*"):
                if f.is_file(): self.assertNotIn(key.encode(),f.read_bytes())
            connections.keys.clear()   # Neustart
            with patch.object(connections,"update") as run: connections.tick(); run.assert_not_called()
            connections.unlock(root/"FinanzDaten.txt",key)
            with patch.object(connections,"update") as run: connections.tick(); self.assertEqual(run.call_count,1)
