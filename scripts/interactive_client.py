"""Inspect or edit one explicitly selected interactive Max session. Never launches Max."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "live"))
import drs_transport as transport


def arguments():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="action", required=True)
    commands.add_parser("list", help="List responsive sessions only")
    for name in ("status", "result", *transport.ACTIONS):
        c = commands.add_parser(name)
        c.add_argument("--session", required=True, help="Exact session from list or host panel")
        if name == "status":
            continue
        c.add_argument("--id", required=name != "inspect", help="Stable command ID within this session")
        if name == "result":
            continue
        c.add_argument("--timeout", type=float, default=10, help="Wait in seconds, 0 to submit only")
        c.add_argument("--revision", type=int, required=name in ("apply", "checkpoint"))
        if name == "inspect":
            group = c.add_mutually_exclusive_group()
            group.add_argument("--selected", action="store_true")
            group.add_argument("--handles", nargs="+", type=int)
            c.add_argument("--offset", type=int, default=0)
            c.add_argument("--limit", type=int, default=100)
        elif name == "apply":
            c.add_argument("--file", type=Path, required=True, help="UTF-8 JSON: ops and expected")
    return p.parse_args()


def run(a):
    if a.action == "list":
        return transport.list_sessions()
    if a.action == "status":
        return transport.status(a.session)
    if a.action == "result":
        return transport.result(a.session, a.id)
    if not 0 <= a.timeout <= 120:
        raise ValueError("Timeout must be between 0 and 120 seconds")
    payload = {}
    if a.action == "inspect":
        if a.offset < 0 or not 1 <= a.limit <= 128:
            raise ValueError("Offset must be nonnegative; limit must be 1 to 128")
        if a.handles and (min(a.handles) < 1 or len(a.handles) > 128
                          or len(set(a.handles)) != len(a.handles)):
            raise ValueError("Use up to 128 different positive handles")
        payload = dict(handles=a.handles, selected=a.selected, offset=a.offset, limit=a.limit)
    elif a.action == "apply":
        payload = transport.read_json(a.file)
        if (set(payload) != {"ops", "expected"} or not isinstance(payload["expected"], dict)
                or not isinstance(payload["ops"], list) or not payload["ops"]):
            raise ValueError("Expected JSON object with nonempty ops list and expected map")
    key = transport.submit(a.session, a.action, key=a.id, revision=a.revision, payload=payload)
    return transport.result(a.session, key, timeout=a.timeout)


def main():
    a = arguments()
    try:
        output = run(a)
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        output = dict(ok=False, status="error", error=str(exc))
    print(json.dumps(output, allow_nan=False, ensure_ascii=False, separators=(",", ":")))
    if isinstance(output, dict) and output.get("ok") is False:
        return 3 if output.get("status") in ("pending", "unknown") else 1
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
