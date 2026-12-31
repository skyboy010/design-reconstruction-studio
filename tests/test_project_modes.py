"""Project preferences must not start a host, silently change mode or replace prior work."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


class TestProjectModes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "工作副本"
        self.manifest = self.root / "project" / "project.json"

    def call(self, script, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPTS / script), *args],
            capture_output=True, encoding="utf8", timeout=20,
        )
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def test_default_and_existing_project_preserved(self):
        self.call("init_project.py", self.root)
        previous = self.manifest.read_bytes()
        self.assertEqual(json.loads(previous)["project"]["requested_mode"], "batch")
        self.call("init_project.py", self.root, "--mode", "interactive", "--force")
        self.assertEqual(self.manifest.read_bytes(), previous)

    def test_record_modes(self):
        for mode in ("batch", "watch", "live", "hybrid", "interactive"):
            with self.subTest(mode=mode):
                path = self.root / mode
                self.call("init_project.py", path, "--mode", mode)
                manifest = path / "project" / "project.json"
                project = json.loads(manifest.read_text("utf8"))["project"]
                self.assertEqual(project["requested_mode"], mode)
                self.assertEqual(project["target_application"], "3ds_max")
                self.call("validate_project.py", manifest)

    def test_unsupported_interactive_host_rejected_before_creation(self):
        for host in ("other", "blender"):
            message = self.call("init_project.py", self.root, "--application", host,
                                "--mode", "interactive", code=2)
            self.assertIn("3ds_max", message)
            self.assertFalse(self.root.exists())
        self.call("init_project.py", self.root, "--application", "blender", "--mode", "live")
        data = json.loads(self.manifest.read_text("utf8"))
        data["project"]["requested_mode"] = "interactive"
        self.manifest.write_text(json.dumps(data), "utf8")
        self.assertIn("interactive", self.call("validate_project.py", self.manifest, code=1))


if __name__ == "__main__":
    unittest.main()
