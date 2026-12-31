"""Verify the explicit visible launch contract without running an installed DCC."""
import importlib.util
import sys
from pathlib import Path
import unittest
from unittest.mock import patch


class VisibleLaunch(unittest.TestCase):
    def test_exactly_one_visible_process_and_no_fallback(self):
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location("launcher", root / "scripts" / "interactive_launch.py")
        module = importlib.util.module_from_spec(spec)
        with patch.object(sys, "path", sys.path.copy()):
            spec.loader.exec_module(module)
        exe = root / "3dsmax.exe"
        dest = root / "中文副本.sr-edit.max"
        with (patch.object(module, "check_policy") as policy,
              patch.object(module, "local_path", return_value=dest) as local,
              patch.object(module.os, "name", "nt"), patch.object(type(exe), "is_file", return_value=True),
              patch.object(module.subprocess, "Popen") as popen):
            policy.side_effect = ValueError("blocked")
            with self.assertRaises(ValueError):
                module.launch(exe, dest)
            popen.assert_not_called()
            policy.side_effect = None
            popen.return_value.pid = 42
            self.assertEqual(module.launch(exe, dest)["pid"], 42)
            local.assert_called_once_with(dest, new=True)
            popen.assert_called_once()
            self.assertEqual(popen.call_args.args[0], [str(exe), "-U", "MAXScript",
                                                       str(module.LIVE / "start_interactive.ms")])
            self.assertEqual(popen.call_args.kwargs["env"]["DRS_NEW_COPY"], str(dest))
