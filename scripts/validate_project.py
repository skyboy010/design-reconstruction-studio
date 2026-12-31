#!/usr/bin/env python3
"""Validate core project structure and stable IDs without requiring third-party packages."""
import argparse, json
from pathlib import Path

EVIDENCE={"MEASURED","DERIVED","INFERRED","APPROXIMATE","UNKNOWN"}
TOP=["schema_version","project","sources","buildings","levels","rooms","objects","views","decisions","issues","outputs","qa"]
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("project_json")
    args=ap.parse_args()
    p=Path(args.project_json).expanduser().resolve()
    data=json.loads(p.read_text(encoding="utf-8"))
    errors=[]; warnings=[]
    for k in TOP:
        if k not in data: errors.append(f"Missing top-level field: {k}")
    project=data.get("project",{})
    for k in ["id","name","status","target_application","canonical_units","coordinate_system"]:
        if k not in project: errors.append(f"Missing project.{k}")
    if project.get("canonical_units")!="mm": errors.append("canonical_units must be mm; convert at application boundaries.")
    if project.get("target_application") not in {"3ds_max","blender","other"}: errors.append("Invalid target_application.")
    if project.get("requested_mode", "batch") not in ("batch", "watch", "live", "hybrid", "interactive"):
        errors.append("Invalid requested_mode.")
    if project.get("requested_mode") == "interactive" and project.get("target_application") != "3ds_max":
        errors.append("interactive requires target_application=3ds_max (Windows, Max 2024).")
    for group in ["sources","buildings","levels","rooms","objects","views"]:
        arr=data.get(group,[])
        if not isinstance(arr,list): errors.append(f"{group} must be an array."); continue
        seen=set()
        for i,item in enumerate(arr):
            if not isinstance(item,dict): errors.append(f"{group}[{i}] must be an object."); continue
            ident=item.get("id")
            if not ident: errors.append(f"{group}[{i}] has no id."); continue
            if ident in seen: errors.append(f"Duplicate ID in {group}: {ident}")
            seen.add(ident)
            if group=="sources":
                for key in ["path","media_type","roles"]:
                    if key not in item: errors.append(f"Source {ident} missing {key}")
            if group=="objects":
                for key in ["name","category","status"]:
                    if key not in item: errors.append(f"Object {ident} missing {key}")
                ev=item.get("evidence_class")
                if ev not in EVIDENCE: errors.append(f"Object {ident} has invalid/missing evidence_class.")
                if item.get("room_id") and item["room_id"] not in {x.get("id") for x in data.get("rooms",[])}:
                    warnings.append(f"Object {ident} references unknown room_id {item['room_id']}.")
                refs=item.get("source_refs",[])
                known={x.get("id") for x in data.get("sources",[])}
                for ref in refs:
                    if ref not in known: warnings.append(f"Object {ident} references unknown source {ref}.")
    if not project.get("coordinate_system",{}).get("origin"):
        warnings.append("Coordinate origin is not defined.")
    if not project.get("coordinate_system",{}).get("handedness"):
        warnings.append("Coordinate handedness is not defined.")
    for w in warnings: print("WARNING:",w)
    for e in errors: print("ERROR:",e)
    if errors: return 1
    print(f"STRUCTURE ONLY (not scene acceptance): {p}")
    print(f"Sources={len(data.get('sources',[]))}, Buildings={len(data.get('buildings',[]))}, Levels={len(data.get('levels',[]))}, Rooms={len(data.get('rooms',[]))}, Objects={len(data.get('objects',[]))}")
    return 0
if __name__=="__main__": raise SystemExit(main())
