"""Show a real report from two synthetic local observations."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .project import capture, generate_report, init


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    with TemporaryDirectory(prefix="lim-demo-") as directory:
        root = Path(directory)
        init("configuration", root)
        config = root / "lim.yaml"
        settings = root / "settings.json"
        ledger = ".lim/ledger.jsonl"
        try:
            capture(config, ledger)
            data = json.loads(settings.read_text(encoding="utf-8"))
            before = data["features"]["enabled"]
            data["features"]["enabled"] = not before
            settings.write_text(json.dumps(data), encoding="utf-8")
            capture(config, ledger)
            generate_report(config, ledger, ".lim/report")
            print("Synthetic configuration in a temporary directory.")
            print(f"features.enabled: {json.dumps(before)} -> {json.dumps(not before)}")
            print("Two captures show a declared change. Runtime behavior remains unknown.\n")
            print((root / ".lim/report/report.md").read_text(encoding="utf-8"))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
