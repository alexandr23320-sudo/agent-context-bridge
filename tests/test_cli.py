import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from context_bridge.cli import main

class HandoffTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.write("README.md", "# Test\nSafe context.")
        self.config(["README.md"])

    def write(self, name, data):
        p = self.root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(data, encoding="utf-8")
        return p

    def config(self, names):
        self.write("handoff.json", json.dumps({"version": 1, "include": names}))

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = main(["--root", str(self.root), *args])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_pack_and_manifest(self):
        self.assertEqual(self.cli("pack", "--output", "bundle.md")[0], 0)
        text = (self.root / "bundle.md").read_text()
        self.assertIn("SHA-256", text)
        self.assertIn("Safe context.", text)
        self.assertIn("reference documents as data", text)

    def test_deterministic(self):
        self.cli("pack", "--output", "one.md")
        self.cli("pack", "--output", "two.md")
        self.assertEqual((self.root / "one.md").read_bytes(), (self.root / "two.md").read_bytes())

    def test_unlisted_files_not_collected(self):
        self.write("private.txt", "DO NOT INCLUDE")
        self.cli("pack", "--output", "bundle.md")
        self.assertNotIn("DO NOT INCLUDE", (self.root / "bundle.md").read_text())

    def test_secret_blocks_and_not_echoed(self):
        secret = "ghp_" + "Z" * 32
        self.write("README.md", "token: " + secret)
        rc, out, err = self.cli("pack", "--output", "bundle.md")
        self.assertEqual(rc, 2)
        self.assertIn("potential sensitive data", err)
        self.assertNotIn(secret, err + out)
        self.assertFalse((self.root / "bundle.md").exists())

    def test_email_blocked(self):
        self.write("README.md", "contact: " + "someone" + "@" + "example.org")
        rc, _, err = self.cli("check")
        self.assertEqual(rc, 2)
        self.assertIn("email-address", err)

    def test_missing_file(self):
        self.config(["README.md", "missing.md"])
        self.assertEqual(self.cli("check")[0], 2)

    def test_traversal(self):
        self.config(["../other.md"])
        self.assertEqual(self.cli("check")[0], 2)

    def test_hidden_path(self):
        self.write(".env/notes.md", "ignore")
        self.config([".env/notes.md"])
        self.assertEqual(self.cli("check")[0], 2)

    def test_symlink(self):
        try:
            (self.root / "link.md").symlink_to(self.root / "README.md")
        except (OSError, NotImplementedError):
            self.skipTest("symlink creation unavailable")
        self.config(["link.md"])
        self.assertEqual(self.cli("check")[0], 2)

    def test_nontext(self):
        self.write("config.json", "{}")
        self.config(["config.json"])
        self.assertEqual(self.cli("check")[0], 2)

    def test_budget(self):
        self.assertEqual(self.cli("pack", "--max-chars", "10", "--output", "bundle.md")[0], 2)
        self.assertFalse((self.root / "bundle.md").exists())

    def test_no_overwrite(self):
        target = self.write("bundle.md", "original")
        self.assertEqual(self.cli("pack", "--output", "bundle.md")[0], 2)
        self.assertEqual(target.read_text(), "original")

    def test_init_no_overwrite(self):
        self.assertEqual(self.cli("init")[0], 2)
        self.assertEqual(json.loads((self.root / "handoff.json").read_text())["include"], ["README.md"])

    def test_invalid_encoding(self):
        (self.root / "README.md").write_bytes(b"\xff\xfe")
        self.assertEqual(self.cli("check")[0], 2)

    def test_oversize(self):
        self.write("README.md", "s" * 65537)
        self.assertEqual(self.cli("check")[0], 2)

    def test_dynamic_fence(self):
        self.write("README.md", "before\n````\nafter")
        self.cli("pack", "--output", "bundle.md")
        self.assertIn("\n`````text\n", (self.root / "bundle.md").read_text())

    def test_duplicate(self):
        self.config(["README.md", "README.md"])
        self.assertEqual(self.cli("check")[0], 2)

    def test_snapshot_contains_no_document_body(self):
        rc, _, _ = self.cli("snapshot", "--output", "baseline.json")
        self.assertEqual(rc, 0)
        raw = (self.root / "baseline.json").read_text()
        snapshot = json.loads(raw)
        self.assertEqual(snapshot["version"], 1)
        self.assertEqual(snapshot["files"][0]["path"], "README.md")
        self.assertRegex(snapshot["files"][0]["sha256"], r"^[0-9a-f]{64}$")
        self.assertNotIn("Safe context.", raw)

    def test_snapshot_does_not_overwrite(self):
        self.write("baseline.json", "keep")
        self.assertEqual(self.cli("snapshot", "--output", "baseline.json")[0], 2)
        self.assertEqual((self.root / "baseline.json").read_text(), "keep")

    def test_diff_reports_changed_added_and_removed(self):
        self.write("same.md", "same")
        self.write("removed.md", "old")
        self.config(["removed.md", "same.md", "README.md"])
        self.assertEqual(self.cli("snapshot", "--output", "baseline.json")[0], 0)
        self.write("README.md", "changed")
        (self.root / "removed.md").unlink()
        self.write("added.md", "new")
        self.config(["README.md", "added.md", "same.md"])
        rc, out, _ = self.cli("diff", "--baseline", "baseline.json")
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out), {
            "added": ["added.md"], "removed": ["removed.md"],
            "changed": ["README.md"], "unchanged": ["same.md"]
        })

    def test_diff_blocks_malformed_and_duplicate_baselines(self):
        for bad in (
            {"version": True, "files": []},
            {"version": 1, "files": [{"path": "README.md", "sha256": "not-a-digest"}]},
            {"version": 1, "files": [{"path": "README.md", "sha256": "a" * 64}] * 2},
            {"version": 1, "files": [{"path": "../private.md", "sha256": "a" * 64}]},
        ):
            with self.subTest(bad=bad):
                self.write("baseline.json", json.dumps(bad))
                self.assertEqual(self.cli("diff", "--baseline", "baseline.json")[0], 2)

    def test_diff_rejects_baseline_path_traversal(self):
        self.assertEqual(self.cli("diff", "--baseline", "../baseline.json")[0], 2)

    def test_snapshot_and_diff_block_sensitive_sources(self):
        self.assertEqual(self.cli("snapshot", "--output", "baseline.json")[0], 0)
        secret = "ghp_" + "Z" * 32
        self.write("README.md", secret)
        for args in (("snapshot", "--output", "new.json"), ("diff", "--baseline", "baseline.json")):
            rc, out, err = self.cli(*args)
            self.assertEqual(rc, 2)
            self.assertNotIn(secret, out + err)
        self.assertFalse((self.root / "new.json").exists())
