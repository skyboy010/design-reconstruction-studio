#!/usr/bin/env python3
"""Create a safe project workspace and starter project.json."""
import argparse, json, re, hashlib
from pathlib import Path
from datetime import datetime, timezone

FOLDERS = [
    "sources/product_refs", "sources/cad", "sources/pdfs", "sources/photos", "sources/panoramas",
    "sources/videos", "sources/renders", "sources/scans", "sources/models",
    "project/qa", "scenes/max", "scenes/blender", "assets/textures",
    "assets/models", "renders/reference-matched", "renders/final",
    "scripts", "delivery"
]

def slug(s):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", s.strip()).strip("-").lower() or hashlib.sha256(s.encode()).hexdigest()[:12]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("directory", help="Project directory to create/use")
    ap.add_argument("--name", default=None)
    ap.add_argument("--application", choices=["3ds_max", "blender", "other"], default="3ds_max")
    ap.add_argument("--force", action="store_true", help="Compatibility only. Never replace an existing manifest.")
    ap.add_argument("--mode", choices=["batch", "watch", "live", "hybrid", "interactive"], default="batch",
                    help="Record a preference only; interactive requires 3ds Max 2024 and a user-enabled session.")
    ap.add_argument("--fidelity", choices=["strict", "adapt", "style"], default="strict")
    args = ap.parse_args()
    if args.mode == "interactive" and args.application != "3ds_max":
        ap.error("interactive is available only for --application 3ds_max (Windows, Max 2024)")
    root = Path(args.directory).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    for folder in FOLDERS:
        (root / folder).mkdir(parents=True, exist_ok=True)
    manifest = root / "project" / "project.json"
    if manifest.exists():
        print(f"Existing manifest preserved: {manifest}")
        return 0
    name = args.name or root.name
    data = {
        "schema_version": "1.0",
        "project": {
            "id": "PRJ-" + slug(name).upper()[:24],
            "name": name,
            "status": "intake",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "target_application": args.application,
            "requested_mode": args.mode, "fidelity": args.fidelity,
            "revision": "r01", "calibration": {"source": None, "controls": [], "tolerance_mm": None},
            "clearances": [], "target_version": None,
            "renderer": None,
            "canonical_units": "mm",
            "coordinate_system": {
                "origin": None, "x_axis": "plan-right", "y_axis": "plan-up",
                "z_axis": "vertical", "handedness": None, "rotation_unit": "degrees"
            }
        },
        "sources": [], "buildings": [], "levels": [], "rooms": [],
        "objects": [], "views": [], "decisions": [], "issues": [],
        "outputs": [], "qa": {"status": "not_started", "last_report": None}
    }
    with manifest.open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"Created project workspace: {root}")
    print(f"Created manifest: {manifest}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
