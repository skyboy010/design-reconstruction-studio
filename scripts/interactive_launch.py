"""Explicitly start ONE visible Max with a new blank working copy. Never used by the client."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

LIVE = Path(__file__).resolve().parents[1] / "live"
sys.path.insert(0, str(LIVE))
from drs_session import check_policy, local_path


def launch(exe, copy):
    check_policy()
    if (os.name != "nt" or not exe.is_absolute() or exe.name.lower() != "3dsmax.exe"
            or str(exe).startswith("\\\\") or not exe.is_file()):
        raise ValueError("Choose the trusted installed 3ds Max 2024 executable")
    copy = local_path(copy, new=True)
    script = LIVE / "start_interactive.ms"
    if not script.is_file():
        raise ValueError("Missing Max bootstrap")
    proc = subprocess.Popen([str(exe), "-U", "MAXScript", str(script)],
                            cwd=exe.parent, env=dict(os.environ, DRS_NEW_COPY=str(copy)))
    return dict(pid=proc.pid, requested=str(copy), status="starting",
                next="Check the visible host panel and list sessions. Do not relaunch.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-exe", required=True, type=Path)
    parser.add_argument("--copy", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(launch(args.max_exe, args.copy)))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
