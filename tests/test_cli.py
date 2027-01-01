import subprocess
import sys
import unittest
from eai_lim import __version__,VectorStore,CoordinateIndex,Archive

class PublicInterface(unittest.TestCase):
    def test_version(self):
        r=subprocess.run([sys.executable,"-m","eai_lim","--version"],capture_output=True,text=True,check=True)
        self.assertEqual(r.stdout.strip(),__version__)
    def test_commands(self):
        for command in ["project","vector","coordinates","semantics","suggest","ingest"]:
            r=subprocess.run([sys.executable,"-m","eai_lim",command,"--help"],capture_output=True,text=True)
            self.assertEqual(r.returncode,0)
        self.assertTrue(VectorStore and CoordinateIndex and Archive)
