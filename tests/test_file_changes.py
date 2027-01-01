"""A file that did not exist in a commit is a fact. A file that could not be read is not."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from eai_lim.project import capture, generate_report, main, release
from project_alignment import state_for
from project_config import hash_json, typed
from project_manifests import inventory
from project_multi import load_multi, verified_batches
from project_signal import badge_svg, report_markdown, signal_svg
from tests.test_multi_project import approve, repo

FLOW = "on: {on}\njobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
LEDGER, OUT = ".lim/batch.jsonl", ".lim/out"


def flow(root, name, on="push"):
    path = root/".github/workflows"/name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(FLOW.replace("{on}", on))


def start(root):
    repo(root, "init")
    repo(root, "config", "user.email", "lim@example.invalid")
    repo(root, "config", "user.name", "LIM")
    (root/"package.json").write_text('{"version":"1.0.0","engines":{"node":">=20"},"dependencies":{},"devDependencies":{}}')


def save(root, tag):
    repo(root, "add", "-A")
    repo(root, "commit", "-m", tag)
    repo(root, "tag", tag)


@unittest.skipUnless(importlib.util.find_spec("yaml"), "workflow tests require the config extra")
class FileChanges(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        start(self.root)

    def sources(self, report):
        return {s["id"]: s for s in report["sources"]}

    def test_added_and_removed_workflows_are_reported(self):
        flow(self.root, "keep.yml"); flow(self.root, "old.yml"); save(self.root, "v1.0.0")
        (self.root/".github/workflows/old.yml").unlink()
        flow(self.root, "new.yml", "pull_request_target"); save(self.root, "v1.1.0")
        # Detection reads the current checkout, so old.yml is not a reviewed source.
        config = approve(self.root, "git")
        report = release(config, LEDGER, OUT, "v1.1.0", "v1.0.0")
        self.assertEqual(report["file_changes"], {
            "added": [{"path": ".github/workflows/new.yml", "source": "workflow-new"}],
            "removed": [{"path": ".github/workflows/old.yml", "source": None}],
            "inventory_complete": True})
        sources = self.sources(report)
        self.assertEqual(sources["workflow-new"]["status"], "added")
        self.assertEqual(sources["workflow-keep"]["status"], "unchanged")
        text = report_markdown(report)
        self.assertIn("pull_request_target", text)
        self.assertIn("old.yml", text)
        self.assertNotIn("No differences", text)
        badge = badge_svg(report)
        ElementTree.fromstring(badge)
        self.assertIn("Δ 0/8 +1 −1 files", badge)
        self.assertNotIn("new.yml", badge)
        self.assertIn("1 file added · 1 file removed", signal_svg(report))

    def test_reviewed_source_removed(self):
        flow(self.root, "old.yml"); save(self.root, "v1.0.0")
        config = approve(self.root, "git")
        (self.root/".github/workflows/old.yml").unlink(); save(self.root, "v1.1.0")
        report = release(config, LEDGER, OUT, "v1.1.0", "v1.0.0")
        self.assertEqual(self.sources(report)["workflow-old"]["status"], "removed")
        self.assertEqual(report["file_changes"]["removed"], [{"path": ".github/workflows/old.yml", "source": "workflow-old"}])
        self.assertIn("no file", report_markdown(report))

    def test_file_newer_than_both_versions_does_not_make_the_comparison_incomplete(self):
        save(self.root, "v1.0.0")
        path = self.root/"package.json"
        path.write_text(path.read_text().replace(">=20", ">=22")); save(self.root, "v1.1.0")
        flow(self.root, "later.yml"); save(self.root, "v1.2.0")
        report = release(approve(self.root, "git"), LEDGER, OUT, "v1.1.0", "v1.0.0")
        self.assertEqual(self.sources(report)["workflow-later"]["status"], "not_present")
        self.assertEqual(report["file_changes"]["added"], [])
        self.assertIn("1/4 changed", badge_svg(report))

    def test_malformed_file_stays_unknown(self):
        flow(self.root, "ci.yml"); save(self.root, "v1.0.0")
        (self.root/".github/workflows/ci.yml").write_text("jobs: [broken"); save(self.root, "v1.1.0")
        report = release(approve(self.root, "git"), LEDGER, OUT, "v1.1.0", "v1.0.0")
        self.assertEqual(self.sources(report)["workflow-ci"]["status"], "unknown")
        self.assertEqual(report["file_changes"]["removed"], [])
        self.assertIn("incomplete", badge_svg(report))

    def test_removed_and_restored_file_is_variable_history(self):
        flow(self.root, "ci.yml"); save(self.root, "v1")
        config = approve(self.root, "git")
        c = json.loads(config.read_text()); c["frequency"] = "manual"; config.write_text(json.dumps(c))
        (self.root/".github/workflows/ci.yml").unlink(); save(self.root, "v2")
        flow(self.root, "ci.yml"); save(self.root, "v3")
        for tag in ("v1", "v2", "v3"):
            capture(config, LEDGER, tag)
        report = generate_report(config, LEDGER, OUT)
        self.assertEqual(self.sources(report)["workflow-ci"]["status"], "instability")

    def test_expected_control_file_that_is_absent_stays_unknown(self):
        flow(self.root, "ci.yml"); save(self.root, "v1.0.0")
        config = approve(self.root, "git")
        c = json.loads(config.read_text())
        entry = next(s for s in c["sources"] if s["id"] == "workflow-ci")
        entry["baseline"] = {"mode": "expectations", "values": {"declared/job-ids": ["a"]}}
        config.write_text(json.dumps(c))
        (self.root/".github/workflows/ci.yml").unlink(); save(self.root, "v1.1.0")
        report = release(config, LEDGER, OUT, "v1.1.0", "v1.0.0")
        self.assertEqual(self.sources(report)["workflow-ci"]["status"], "unknown")
        self.assertEqual(len(report["file_changes"]["removed"]), 1)

    def test_link_in_place_of_the_folder_proves_nothing(self):
        flow(self.root, "ci.yml"); save(self.root, "v1.0.0")
        config = approve(self.root, "git")
        folder = self.root/".github/workflows"
        folder.rename(self.root/"moved"); folder.symlink_to("../moved"); save(self.root, "v1.1.0")
        report = release(config, LEDGER, OUT, "v1.1.0", "v1.0.0")
        self.assertEqual(self.sources(report)["workflow-ci"]["status"], "unknown")
        self.assertEqual(report["file_changes"], {"added": [], "removed": [], "inventory_complete": False})
        self.assertIn("incomplete", report_markdown(report))

    def test_nested_project_lists_only_its_own_files(self):
        nested = self.root/"service"; nested.mkdir()
        (nested/"package.json").write_text("{}"); flow(self.root, "ci.yml"); save(self.root, "v1")
        self.assertEqual(inventory(nested, "HEAD"), {"paths": ["package.json"], "omitted": 0})

    def test_ledger_without_inventory_remains_valid_and_tampering_fails(self):
        save(self.root, "v1.0.0")
        config = approve(self.root, "git")
        capture(config, LEDGER)
        _, c, digest = load_multi(config)
        path = self.root/LEDGER
        row = json.loads(path.read_text())
        def write(value):
            value = {k: v for k, v in value.items() if k != "record_sha256"}
            value["record_sha256"] = hash_json(value)
            path.write_text(json.dumps(value)+"\n")
        write({k: v for k, v in row.items() if k != "manifests"})
        self.assertEqual(len(verified_batches(path, c, digest)), 1)
        self.assertFalse(generate_report(config, LEDGER, OUT)["file_changes"]["inventory_complete"])
        write({**row, "manifests": {"paths": ["../outside"], "omitted": 0}})
        with self.assertRaises(ValueError):
            verified_batches(path, c, digest)

    def test_second_run_and_unknown_tag_explain_what_to_do(self):
        save(self.root, "v1.0.0")
        (self.root/"package.json").write_text("{}"); save(self.root, "v1.1.0")
        config = approve(self.root, "git")
        with self.assertRaisesRegex(ValueError, "v9.*git tag --list"):
            release(config, LEDGER, OUT, "v9", "v1.0.0")
        release(config, LEDGER, OUT, "v1.1.0", "v1.0.0")
        with self.assertRaisesRegex(ValueError, "--ledger"):
            release(config, LEDGER, OUT, "v1.1.0", "v1.0.0")

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        before = os.getcwd()
        os.chdir(self.root)
        try:
            with patch.object(sys, "argv", ["project", *args]), redirect_stdout(out), redirect_stderr(err):
                try:
                    main()
                    code = 0
                except SystemExit as exc:
                    code = exc.code
        finally:
            os.chdir(before)
        return code, out.getvalue(), err.getvalue()

    def test_unusual_workflow_names_do_not_block_detection(self):
        flow(self.root, "Code scan.yml"); flow(self.root, "b\u00fcild.yml"); save(self.root, "v1.0.0")
        code, _, err = self.cli("init", "--detect")
        self.assertEqual(code, 0)
        self.assertIn(r"b\u00fcild.yml", err)
        self.assertEqual(self.cli("init", "--approve")[0], 0)
        flow(self.root, "Code scan.yml", "pull_request"); save(self.root, "v1.1.0")
        self.assertEqual(self.cli("release", "--previous", "v1.0.0", "--current", "v1.1.0")[0], 0)
        report = json.loads((self.root/".lim/report/report.json").read_text())
        self.assertEqual(self.sources(report)["workflow-Code-scan"]["status"], "change_detected")
        # The skipped name stays visible as a limit of the comparison.
        self.assertFalse(report["file_changes"]["inventory_complete"])

    def test_missing_configuration_ledger_and_stale_lock_explain_themselves(self):
        save(self.root, "v1.0.0")
        code, _, err = self.cli("capture")
        self.assertEqual(code, 2); self.assertIn("init --detect", err)
        approve(self.root, "git")
        code, _, err = self.cli("verify")
        self.assertEqual(code, 2); self.assertIn("nothing to verify", err)
        (self.root/".lim").mkdir(); lock = self.root/".lim/observations.jsonl.lock"; lock.touch()
        code, _, err = self.cli("capture")
        self.assertEqual(code, 2); self.assertIn("locked", err); self.assertTrue(lock.exists())
        lock.unlink()
        self.assertEqual(self.cli("capture")[0], 0)
        self.assertEqual(self.cli("verify")[0], 0)


class Goals(unittest.TestCase):
    def test_absent_file_is_named_and_never_satisfies_a_criterion(self):
        criterion = {"source": "ci", "field": "declared/x", "value_type": "string"}
        for status in ("absent", "unavailable"):
            result = state_for(criterion, {"sources": {"ci": {"status": status}}}, {"ci": {"declared/x": "string"}}, {})
            self.assertEqual((result["state"], result["reason"]), ("unknown", "current_source_"+status))


class SensitiveNames(unittest.TestCase):
    def test_package_name_with_version_range_is_kept(self):
        for value in ("1.2.1", "^1.2.1", "~3.0", ">=1.2.0 <2", "^1.0.0 || ^2.0.0", "1.x", "*", "workspace:*", "2.0.0-rc.1"):
            packages = {"pbkdf2-password": value, "express": "^4"}
            self.assertEqual(typed(packages, "string_map"), dict(sorted(packages.items())), value)

    def test_other_values_still_withhold_the_map(self):
        for value in ("hunter2", "12345", "1234", "3.14", "1.2.3-hunter2", "s3cr3t 1.2.3", "^1.2.3 hunter2", "https://u:p@example.com/x", "1.2.3\n"):
            self.assertIsNone(typed({"db_password": value, "express": "^4"}, "string_map"), value)


if __name__ == "__main__":
    unittest.main()
