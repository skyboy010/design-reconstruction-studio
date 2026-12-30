#!/usr/bin/env python3
"""Inventory files without modifying them; emits JSON with relative paths and hashes."""
import argparse, json, hashlib, mimetypes, os
from pathlib import Path

TYPES = {
    ".dwg":"cad_dwg", ".dxf":"cad_dxf", ".pdf":"pdf",
    ".png":"image", ".jpg":"image", ".jpeg":"image", ".webp":"image", ".tif":"image", ".tiff":"image",
    ".mp4":"video", ".mov":"video", ".mkv":"video", ".avi":"video", ".m4v":"video",
    ".max":"3d_scene", ".blend":"3d_scene", ".fbx":"3d_asset", ".obj":"3d_asset", ".glb":"3d_asset", ".gltf":"3d_asset", ".ifc":"bim",
    ".e57":"point_cloud", ".las":"point_cloud", ".laz":"point_cloud", ".ply":"geometry_or_point_cloud", ".pts":"point_cloud",
    ".html":"web_or_comparison", ".htm":"web_or_comparison", ".json":"structured_data", ".csv":"table", ".xlsx":"spreadsheet", ".docx":"document"
}
def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024), b""): h.update(chunk)
    return h.hexdigest()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("directory")
    ap.add_argument("--output", help="New file outside the source tree. Default: JSON to stdout.")
    ap.add_argument("--hash", action="store_true")
    args=ap.parse_args()
    root=Path(args.directory).expanduser().resolve()
    if not root.is_dir():
        raise SystemExit(f"Not a directory: {root}")
    rows=[]
    def files():
        for folder, children, filenames in os.walk(root, followlinks=False):
            base=Path(folder)
            children[:]=sorted(x for x in children if x not in {".git",".venv","node_modules","__pycache__"}
                                and not (base/x).is_junction() and not (base/x).is_symlink())
            for name in sorted(filenames): yield base/name
    for p in files():
        if p.is_symlink() or not p.is_file() or not p.resolve().is_relative_to(root): continue
        if any(part in {".git",".venv","node_modules","__pycache__"} for part in p.parts): continue
        ext=p.suffix.lower()
        row={"path":str(p.relative_to(root)).replace("\\","/"),"extension":ext,"detected_type":TYPES.get(ext,"other"),
             "size_bytes":p.stat().st_size,"mime_type":mimetypes.guess_type(p.name)[0]}
        if args.hash: row["sha256"]=sha256(p)
        rows.append(row)
    payload={"root":str(root),"file_count":len(rows),"files":rows}
    if not args.output:
        print(json.dumps(payload,ensure_ascii=False,indent=2))
        return 0
    out=Path(args.output).expanduser().resolve()
    if out.is_relative_to(root): ap.error("Choose an output outside the source directory")
    with out.open("x",encoding="utf-8") as dest: json.dump(payload,dest,ensure_ascii=False,indent=2)
    print(f"Inventoried {len(rows)} files -> {out}")
    for row in rows: print(f'{row["detected_type"]:24} {row["size_bytes"]:>10} {row["path"]}')
    return 0
if __name__=="__main__": raise SystemExit(main())
