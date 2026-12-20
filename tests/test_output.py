import contextlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from forge_audit.cli import main


class TestInventoryOutput(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "PRIVATE.json"
        self.path.write_text("previous")

    def invoke(self, response, expected):
        output = io.StringIO()
        if isinstance(response, str):
            response = subprocess.CompletedProcess([], 0, response)
        with (
            patch("forge_audit.cli.subprocess.run", side_effect=[response]) as provider,
            contextlib.redirect_stdout(output),
            contextlib.redirect_stderr(output),
        ):
            code = main(["list", "gh", "--org", "example", "-o", str(self.path)])
        self.assertTrue(provider.call_args.kwargs["check"])
        self.assertEqual(code, expected)
        self.assertNotIn("PRIVATE", output.getvalue())
        if expected:
            self.assertEqual(self.path.read_text(), "previous")

    def test_collection_errors_preserve_snapshot(self):
        for error in (
            FileNotFoundError(),
            subprocess.CalledProcessError(1, "gh", stderr="PRIVATE"),
            subprocess.TimeoutExpired("gh", 120),
            "ok\ttime\nPRIVATE",
            "a\tnull",
            "a\t1\na\t2",
        ):
            with self.subTest(error=error):
                self.invoke(error, 1)

    def test_write_error_preserves_snapshot(self):
        with patch.object(Path, "replace", side_effect=OSError("PRIVATE")):
            self.invoke("a\t2026-06-01T00:00:00Z", 1)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_success_does_not_depend_on_directory_cleanup(self):
        with (
            patch.object(tempfile, "TemporaryDirectory", side_effect=OSError),
            patch.object(Path, "unlink", side_effect=AssertionError),
        ):
            self.invoke("", 0)
        self.assertEqual(json.loads(self.path.read_text()), {})
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_refuses_symlink(self):
        original = self.path
        self.path = original.with_suffix(".link")
        self.path.symlink_to(original)
        self.invoke("", 1)
        self.assertTrue(self.path.is_symlink())

    def test_successful_inventory_and_empty_response(self):
        for value in ("a\t2026-06-01T00:00:00Z", ""):
            self.invoke(value, 0)
            self.assertEqual(
                json.loads(self.path.read_text()),
                {"a": "2026-06-01T00:00:00Z"} if value else {},
            )
            if os.name == "posix":
                self.assertEqual(self.path.stat().st_mode & 0o077, 0)
