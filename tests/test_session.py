"""Lease and failure boundaries, without Max, a real policy or user files."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live"))
import drs_session as sessions


class SessionTests(unittest.TestCase):
    def setUp(self):
        policy = patch.object(sessions, "check_policy")
        self.policy = policy.start()
        self.addCleanup(policy.stop)
        self.clock = Mock(return_value=1)
        self.host = Mock(session="alpha")
        self.lock = Mock()
        self.lock.acquire.return_value = True
        self.scene = Mock(version="test")
        self.scene.path.return_value.name = "demo.sr-edit.max"
        self.scene.path.return_value.is_file.return_value = True
        self.scene.units.return_value = {"mm_per_unit": 1}
        self.scene.inspect_scene.return_value = {"objects": []}
        self.scene.save_copy.side_effect = lambda kind: kind + ".max"
        self.ids = {7: 70, 8: 80}
        self.scene.identity.side_effect = self.ids.__getitem__
        self.scene.matches.side_effect = lambda h, token: self.ids.get(h) == token
        self.scene.apply.return_value = dict(changed=[7], created=[], after=[{"handle": 7}])
        self.s = sessions.Session(self.scene, self.host, self.lock, self.clock)

    def request(self, action="apply", **overrides):
        payload = {"ops": [{"op": "move", "handles": [7], "delta_mm": [0, 0, 1]}],
                   "expected": {"7": "sample"}}
        req = dict(action=action, session="alpha", id="edit", revision=self.s.revision,
                   payload=payload if action == "apply" else {})
        req.update(overrides)
        return self.s.handle(req)

    def test_read_only_and_no_remote_authorization(self):
        self.assertTrue(self.request("inspect")["ok"])
        self.assertTrue(self.request("screenshot")["ok"])
        for verb in ("apply", "checkpoint", "grant", "undo", "quit"):
            self.assertFalse(self.request(verb)["ok"])
        self.scene.path.return_value.name = "original.max"
        with self.assertRaises(ValueError):
            self.s.grant([7], False)
        self.scene.save_copy.assert_not_called()
        self.scene.apply.assert_not_called()

    def test_lock_conflict_or_backup_failure_never_grants(self):
        self.lock.acquire.return_value = False
        with self.assertRaises(ValueError):
            self.s.grant([7], False)
        self.scene.save_copy.assert_not_called()
        self.lock.acquire.return_value = True

        def fail_backup(kind):
            self.lock.release.reset_mock()  # Only count releases after this acquisition.
            raise OSError("disk full")

        self.scene.save_copy.side_effect = fail_backup
        with self.assertRaises(OSError):
            self.s.grant([7], True)
        self.lock.release.assert_called_once()
        self.assertEqual(self.s.mode, "read-only")
        self.assertFalse(self.s.can_create or self.s.allowed or self.request()["ok"])

    def test_pause_renew_expire_and_revoke(self):
        self.s.grant([7], True)
        rev = self.s.revision
        self.s.pause()
        self.assertFalse(self.request()["ok"])
        self.s.pause()
        self.assertFalse(self.request(revision=rev)["ok"])
        self.clock.return_value += 100
        self.s.grant([8], False)
        self.assertEqual(self.s.state()["remaining_seconds"], sessions.LEASE)
        self.assertEqual(self.s.state()["allowed"], [8])
        self.assertFalse(self.s.can_create)
        self.s.pause()
        self.clock.return_value += sessions.LEASE
        self.s.check()
        self.assertEqual(self.s.mode, "read-only")
        self.s.grant([7], True)
        self.s.revoke()
        self.assertFalse(self.s.allowed or self.s.can_create or self.request()["ok"])
        self.scene.apply.assert_not_called()

    def test_changed_units_policy_and_session(self):
        self.s.grant([7], False)
        self.assertFalse(self.request(session="other")["ok"])
        self.policy.side_effect = ValueError("policy changed")
        self.assertFalse(self.request()["ok"])
        self.policy.side_effect = None
        self.scene.units.return_value = {"mm_per_unit": 1000}
        self.assertFalse(self.request()["ok"])
        self.assertEqual(self.s.mode, "read-only")
        self.scene.apply.assert_not_called()

    def test_reused_handle_is_excluded_from_authorized_scope(self):
        self.s.grant([7, 8], False)
        self.ids[7] = 71
        self.scene.apply.side_effect = ValueError("not authorized")
        data = {"ops": [{"op": "move", "handles": [7, 8], "delta_mm": [0, 0, 1]}],
                "expected": {"7": "sample", "8": "sample-2"}}
        self.assertFalse(self.request(payload=data)["ok"])
        self.assertEqual(self.scene.apply.call_args.args[2], {8})

    def test_one_edit_then_safe_undo_and_checkpoint(self):
        self.s.grant([7], False)
        rev = self.s.revision
        self.assertTrue(self.request()["ok"])
        self.scene.redraw.assert_called_once()
        self.assertFalse(self.request(revision=rev)["ok"])
        self.scene.apply.assert_called_once()
        self.scene.undo_if_top.side_effect = ValueError("manual change on top")
        with self.assertRaises(ValueError):
            self.s.undo()
        self.scene.undo_if_top.side_effect = None
        self.s.undo()
        self.scene.undo_if_top.assert_called_with("DRS edit", [{"handle": 7}])
        with self.assertRaises(ValueError):
            self.s.undo()
        self.assertFalse(self.request("checkpoint", payload={"path": "original.max"})["ok"])
        self.assertEqual(self.request("checkpoint")["path"], "version.max")

    def test_rollback_and_ambiguous_failure_are_distinct(self):
        self.s.grant([7], False)
        rev = self.s.revision
        self.scene.apply.side_effect = ValueError("rollback verified")
        self.assertFalse(self.request()["ok"])
        self.assertEqual((self.s.mode, self.s.revision), ("write", rev))
        self.scene.apply.side_effect = RuntimeError("rollback unverified")
        self.assertFalse(self.request()["ok"])
        self.assertEqual(self.s.mode, "blocked")
        self.assertFalse(self.s.allowed or self.s.busy)
        with self.assertRaises(ValueError):
            self.s.grant([7], False)

    def test_readback_failure_after_commit_blocks_more_writes(self):
        self.s.grant([], True)
        self.scene.apply.return_value = dict(created=[9], changed=[], after=[])
        self.scene.identity.side_effect = ValueError("new node disappeared")
        box = dict(op="box", name="demo", size_mm=[1, 1, 1], position_mm=[0, 0, 0])
        self.assertFalse(self.request(payload={"ops": [box], "expected": {}})["ok"])
        self.assertEqual(self.s.mode, "blocked")
        self.assertFalse(self.request()["ok"])
        self.scene.apply.assert_called_once()

    def test_scene_change_disconnects_once(self):
        self.s.grant([7], False)
        self.lock.release.reset_mock()
        self.scene.path.return_value = Path("different.max")
        self.assertFalse(self.request()["ok"])
        self.assertEqual(self.s.mode, "closed")
        self.s.close()
        self.host.close.assert_called_once()
        self.lock.release.assert_called_once()
        self.scene.apply.assert_not_called()


if __name__ == "__main__":
    unittest.main()
