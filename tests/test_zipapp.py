import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from ackdrop import __version__, check
from ackdrop.policies import by_request, retry
from tools.build_zipapp import build


class ArchiveTests(unittest.TestCase):
    def test_standalone_matches_source_without_a_checkout(self):
        with tempfile.TemporaryDirectory() as root:
            app = Path(root, "ackdrop.pyz")
            build(app)
            data = app.read_bytes()
            build(app)
            self.assertEqual(app.read_bytes(), data)
            with ZipFile(app) as archive:
                self.assertIn("LICENSE", archive.namelist())
                self.assertEqual(len(archive.namelist()), 6)

            def run(*args):
                return subprocess.run(
                    [sys.executable, "-I", app, *args],
                    capture_output=True,
                    text=True,
                    cwd=root,
                    timeout=10,
                    check=False,
                )

            self.assertEqual(run("--version").stdout.strip(), "ackdrop " + __version__)
            for name, policy, code in [("request", by_request, 0), ("retry", retry, 1)]:
                result = run("check", name, "--case", "twins", "--json")
                self.assertEqual(result.returncode, code, result.stderr)
                self.assertEqual(json.loads(result.stdout), check(policy, "twins"))

    def test_packaged_version(self):
        config = Path(__file__).resolve().parents[1] / "pyproject.toml"
        self.assertIn(f'version = "{__version__}"', config.read_text().splitlines())
