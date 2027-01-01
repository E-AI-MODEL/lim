import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Demo(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec("yaml"), "requires config extra")
    def test_isolated_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            settings = root / "settings.json"
            settings.write_text("existing project")
            env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1]))
            run = subprocess.run([sys.executable, "-m", "eai_lim", "demo"],
                                 cwd=root, env=env, text=True, capture_output=True, check=True)
            self.assertIn("features.enabled: true -> false", run.stdout)
            self.assertIn("changed: **1** | unchanged: **2** | unknown: **0**", run.stdout)
            self.assertIn('"declared/feature-enabled" | true | false | "changed"', run.stdout)
            self.assertIn("## Evidence", run.stdout)
            self.assertEqual(list(root.iterdir()), [settings])
            self.assertEqual(settings.read_text(), "existing project")
