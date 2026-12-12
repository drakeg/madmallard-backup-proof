import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import urllib.request
import urllib.error
import select

ROOT = Path(__file__).resolve().parent

class RecoveryTests(unittest.TestCase):
    def test_restore_does_not_seed_missing_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "restore.db"
            with sqlite3.connect(db) as conn:
                conn.execute("CREATE TABLE checks (id INTEGER PRIMARY KEY, label TEXT NOT NULL)")
            env = dict(os.environ, APP_DB=str(db), APP_BIND="127.0.0.1",
                       APP_PORT="0", APP_RESTORE_ONLY="1")
            with subprocess.Popen([sys.executable, "app/server.py"], cwd=ROOT,
                                  env=env, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True) as proc:
                try:
                    self.assertTrue(select.select([proc.stdout], [], [], 5)[0])
                    port = int(proc.stdout.readline())
                    base = f"http://127.0.0.1:{port}"
                    with urllib.request.urlopen(base + "/api/count?test=1", timeout=2) as response:
                        self.assertEqual(json.load(response), {"count": 0})
                    with self.assertRaises(urllib.error.HTTPError) as error:
                        urllib.request.urlopen(base + "/api/record/1", timeout=2)
                    with error.exception as response:
                        self.assertEqual(response.code, 404)
                finally:
                    proc.terminate()
                    proc.wait(timeout=5)
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM checks").fetchone()[0], 0)

    def test_size_limit_rejects_snapshot(self):
        result = subprocess.run([sys.executable, "scripts/drill.py", "--max-bytes", "1"],
                                cwd=ROOT, capture_output=True, text=True, timeout=15)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Snapshot exceeds approved size cap", result.stderr)

if __name__ == "__main__":
    unittest.main()
