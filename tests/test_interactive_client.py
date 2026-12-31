"""Local mailbox tests. Use a private temporary LOCALAPPDATA and no design host."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "live"))
import drs_transport as t


class InteractiveClientTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        env = patch.dict(os.environ, LOCALAPPDATA=str(self.folder))
        env.start()
        self.addCleanup(env.stop)
        self.host = t.Host()
        self.session = self.host.session
        self.host.publish(dict(mode="write", revision=3, path="demo.max"))

    def cli(self, action, *args, code=0):
        cmd = [sys.executable, "-I", "-B", str(ROOT / "scripts" / "interactive_client.py"), action]
        if action != "list":
            cmd.extend(("--session", self.session))
        run = subprocess.run(cmd + list(args), capture_output=True, encoding="utf-8", timeout=10)
        self.assertEqual(run.returncode, code, (run.stderr, run.stdout))
        return json.loads(run.stdout)

    def test_cli_roundtrip_after_timeout(self):
        self.assertEqual(self.cli("list")[0]["session"], self.session)
        self.assertEqual(self.cli("status")["revision"], 3)
        data = dict(ops=[dict(op="box", name="示例")], expected={})
        job = self.folder / "编辑.json"
        job.write_text(json.dumps(data, ensure_ascii=False), "utf-8-sig")
        args = ("--revision", "3", "--id", "box-001", "--file", str(job), "--timeout", "0")
        self.assertEqual(self.cli("apply", *args, code=3)["status"], "pending")
        calls = []

        def handle(req):
            calls.append(req["payload"])
            self.assertIsNone(self.host.poll(self.fail))
            self.host.publish(dict(revision=4))
            return dict(ok=True, revision=4, changed=[7])

        receipt = self.host.poll(handle)
        self.assertEqual(self.cli("result", "--id", "box-001"), receipt)
        self.assertEqual(self.cli("apply", *args), receipt)
        self.assertEqual(calls, [data])
        self.assertFalse(self.host.pending())
        self.host.close()
        self.assertEqual(self.cli("list"), [])
        self.assertEqual(self.cli("result", "--id", "box-001"), receipt)

    def test_cli_inspect_and_readonly(self):
        self.host.publish({"mode": "read-only"})
        pending = self.cli("inspect", "--handles", "23", "42", "--timeout", "0", code=3)
        self.assertEqual(pending["status"], "pending")
        receipt = self.host.poll(lambda req: dict(ok=True, echo=req["payload"]))
        self.assertEqual(receipt["echo"]["handles"], [23, 42])
        self.assertEqual(receipt["id"], pending["id"])
        self.assertIn("writing", self.cli("checkpoint", "--revision", "3", "--id", "v1",
                                         code=1)["error"])
        self.assertFalse(self.host.pending())

    def test_cli_waits_for_exact_receipt(self):
        cmd = [sys.executable, "-I", "-B", str(ROOT / "scripts" / "interactive_client.py"),
               "screenshot", "--session", self.session, "--id", "view", "--timeout", "4"]
        with subprocess.Popen(cmd, stdout=subprocess.PIPE, encoding="utf-8") as process:
            deadline = time.monotonic() + 3
            while not self.host.pending() and time.monotonic() < deadline:
                time.sleep(.01)
            reply = self.host.poll(lambda req: dict(ok=True, path="view.png"))
            output, _ = process.communicate(timeout=5)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(json.loads(output), reply)
        self.assertEqual(reply["id"], "view")

    def test_session_scoping_and_stale_commands(self):
        other = t.Host()
        other.publish(dict(mode="write", revision=3, path="demo.max"))
        self.assertEqual(len(t.list_sessions()), 2)
        t.submit(self.session, "checkpoint", revision=3, key="v1")
        self.assertIsNone(other.poll(self.fail))
        with self.assertRaises(ValueError):
            t.submit(self.session, "inspect")
        self.host.publish({"revision": 4})
        self.assertEqual(self.host.poll(self.fail)["status"], "rejected")
        self.assertEqual(t.result(other.session, "v1")["status"], "unknown")
        t.submit(self.session, "apply", revision=4, key="edit")
        self.host.publish({"mode": "paused"})
        self.assertEqual(self.host.poll(self.fail)["status"], "rejected")
        with patch.object(t.time, "time", return_value=time.time() + t.HEARTBEAT_TTL + 1):
            self.assertEqual(t.list_sessions(), [])
            with self.assertRaises(ValueError):
                t.submit(self.session, "inspect")
        t.submit(other.session, "screenshot", key="view")
        with patch.object(t.time, "time", return_value=time.time() + t.REQUEST_TTL + 1):
            self.assertEqual(other.poll(self.fail)["status"], "rejected")

    def test_no_replay_after_lost_receipt_or_heartbeat(self):
        calls = []
        args = dict(key="move", revision=3, payload={"ops": [1]})
        t.submit(self.session, "apply", **args)
        old = (self.host.folder / "pending.json").read_bytes()
        write = t._write

        def failing_output(path, *args, **kwargs):
            if path.name.startswith("result-") or path.name == "state.json":
                raise OSError("disk unavailable")
            return write(path, *args, **kwargs)

        def handle(req):
            calls.append(req["id"])
            self.host.publish({"revision": 4})
            return dict(ok=True)

        with patch.object(t, "_write", side_effect=failing_output):
            with self.assertRaises(OSError):
                self.host.poll(handle)
        self.assertEqual(t.submit(self.session, "apply", **args), "move")
        self.assertFalse(self.host.pending())
        self.assertEqual(t.result(self.session, "move")["status"], "unknown")
        with self.assertRaises(ValueError):
            t.submit(self.session, "apply", key="move", revision=3, payload={})
        (self.host.folder / "pending.json").write_bytes(old)
        self.host.poll(handle)
        self.assertEqual(calls, ["move"])

    def test_busy_host_must_not_execute_after_heartbeat_loss(self):
        t.submit(self.session, "apply", revision=3, key="waiting")
        with patch.object(t.time, "time", return_value=time.time() + t.HEARTBEAT_TTL + 1):
            receipt = self.host.poll(self.fail)
        self.assertEqual(receipt["status"], "rejected")
        self.assertIn("stalled", receipt["error"])

    def test_invalid_input_is_never_executed(self):
        with self.assertRaises(ValueError):
            t.status("../session")
        for key in ("", "a:b", "../bad", "x" * 65):
            with self.assertRaises(ValueError):
                t.submit(self.session, "inspect", key=key)
        for payload in ({"x": float("inf")}, {"x": "a" * t.MAX_REQUEST}):
            with self.assertRaises(ValueError):
                t.submit(self.session, "apply", revision=3, key="edit", payload=payload)
        with self.assertRaises(ValueError):
            t.submit(self.session, "execute", key="bad")
        self.assertFalse(self.host.pending())
        job = self.folder / "bad.json"
        for contents in ('{"x": 1e999}', '{"x":1,"x":2}', '[]'):
            job.write_text(contents, "utf-8")
            with self.assertRaises(ValueError):
                t.read_json(job)

    def test_lock_across_processes(self):
        path = self.folder / "demo.max"
        path.touch()
        parent = t.WriterLock(path)
        self.assertTrue(parent.acquire())
        self.addCleanup(parent.release)
        child = [sys.executable, "-I", "-B", "-c",
                 "import sys; sys.path.insert(0,sys.argv[1]); import drs_transport as t;"
                 "print(t.WriterLock(sys.argv[2]).acquire())", str(ROOT / "live"), str(path)]
        self.assertEqual(subprocess.check_output(child, timeout=5).strip(), b"False")
        parent.release()
        self.assertEqual(subprocess.check_output(child, timeout=5).strip(), b"True")


if __name__ == "__main__":
    unittest.main()
