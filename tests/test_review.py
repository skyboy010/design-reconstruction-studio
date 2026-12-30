"""Offline synthetic regression tests; no DCC, installed app, or network required."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import struct
import zlib

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "review_scene.py"


def sample(name):
    return json.loads((ROOT / "templates" / ("review-" + name + ".example.json")).read_text("utf-8"))


def fixture_png(gray):
    # Two valid 1px test files. The CLI never judges pixels.
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    header = struct.pack(">IIBBBBB", 1, 1, 8, 0, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes((0, gray)))) + chunk(b"IEND", b""))


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.plan = sample("target")
        self.actual = sample("readback")
        self.visual = sample("visual")
        self.plan_file = self.folder / "plan.json"
        self.read_file = self.folder / "read.json"
        self.visual_file = self.folder / "visual.json"

    def invoke(self, code, *args):
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(SCRIPT), *args],
                                capture_output=True, encoding="utf-8", cwd=self.folder)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if result.stdout.startswith("{"):
            return json.loads(result.stdout)

    @staticmethod
    def write(file, obj):
        raw = json.dumps(obj).encode()
        file.write_bytes(raw)
        return hashlib.sha256(raw).hexdigest()

    def prepare(self):
        self.visual["target_sha256"] = self.write(self.plan_file, self.plan)
        self.visual["readback_sha256"] = self.write(self.read_file, self.actual)

    def signed(self, code):
        self.write(self.visual_file, self.visual)
        return self.invoke(code, self.plan_file, self.read_file, "--visual", self.visual_file,
                           "--evidence-dir", self.folder)

    def mock_signoff(self):
        self.prepare()
        self.visual["reviewer"] = "Synthetic test only"
        for row in self.visual["reviews"]:
            for key in ("reference", "preview"):
                raw = fixture_png(0 if key == "reference" else 200)
                (self.folder / row[key]["file"]).write_bytes(raw)
                row[key]["sha256"] = hashlib.sha256(raw).hexdigest()
            for field in ("camera", "shape", "surface", "placement"):
                row[field] = dict(result="MATCH", note="Synthetic observation: " + field)

    def test_preflight_and_provenance(self):
        self.prepare()
        self.assertEqual(self.invoke(0, self.plan_file)["status"], "PREFLIGHT_CLEAR")
        self.plan["objects"][0]["provenance"]["size.width"]["class"] = "INFERRED"
        self.prepare()
        self.assertEqual(self.invoke(3, self.plan_file)["actions"][0]["field"], "provenance.size.width")
        self.plan["project"]["calibration"]["controls"][0]["observed_mm"] += 4
        self.prepare()
        self.assertEqual(self.invoke(1, self.plan_file)["status"], "REVISE")

    def test_clearance_and_drift(self):
        self.prepare()
        r = self.invoke(3, self.plan_file, self.read_file)
        self.assertEqual(r["pairs"][0]["horizontal_mm"], 800)
        self.assertEqual(r["numeric_status"], "NUMERIC_CHECKS_CLEAR")
        second = self.actual["objects"][1]["transform_mm_deg"]
        for x, expected in [(1390, "POSSIBLE_SHORTFALL"), (300, "POSSIBLE_INTERSECTION")]:
            second["position"][0] = x
            self.prepare()
            r = self.invoke(1, self.plan_file, self.read_file)
            self.assertEqual(r["pairs"][0]["status"], expected)
            self.assertIn("position.x", [item["field"] for item in r["actions"]])
        second["rotation"][2] = 45
        self.prepare()
        self.assertEqual(self.invoke(1, self.plan_file, self.read_file)["pairs"][0]["status"], "UNVERIFIED")
        second["rotation"][2] = 90
        second["position"][0] = 1400
        self.prepare()
        self.assertEqual(self.invoke(1, self.plan_file, self.read_file)["pairs"][0]["horizontal_mm"], 900)

    def test_records_and_edition(self):
        self.mock_signoff()
        report = self.signed(0)
        self.assertEqual(report["status"], "CHECKS_CLEAR")
        self.assertFalse(report["final_acceptance"])
        row = self.visual["reviews"][0]
        row["surface"]["result"] = "DIFFERENT"
        self.assertEqual(self.signed(1)["actions"][0]["field"], "visual.surface")
        row["surface"]["result"] = "MATCH"
        self.visual["reviews"].pop()
        self.assertEqual(self.signed(3)["actions"][0]["field"], "visual.missing")
        self.read_file.write_bytes(self.read_file.read_bytes() + b" ")
        self.assertEqual(self.signed(3)["actions"][0]["field"], "visual.binding")

    def test_proof_files(self):
        self.mock_signoff()
        (self.folder / "preview.png").write_bytes(b"bad")
        self.assertEqual(self.signed(3)["actions"][0]["field"], "visual.files")
        row = self.visual["reviews"][0]
        row["preview"] = dict(row["reference"])
        self.assertEqual(self.signed(3)["actions"][0]["field"], "visual.files")

    def test_wrong_revision_and_no_clobber(self):
        self.actual["revision"] = "old"
        self.prepare()
        self.invoke(2, self.plan_file, self.read_file)
        original = self.plan_file.read_bytes()
        self.invoke(2, self.plan_file, "--out", self.plan_file)
        self.assertEqual(self.plan_file.read_bytes(), original)

    def test_legacy(self):
        old = ROOT / "templates" / "qa-target.example.json"
        actual = ROOT / "templates" / "qa-readback.example.json"
        report = self.invoke(1, old, actual)
        self.assertEqual(sum(a["severity"] == "FIX" for a in report["actions"]), 4)


if __name__ == "__main__":
    unittest.main()
