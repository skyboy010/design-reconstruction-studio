#!/usr/bin/env python3
"""Create rectilinear perspective crops from an equirectangular panorama."""
import argparse, math

def vertical_fov(hfov, width, height):
    if not 0 < hfov < 180 or min(width, height) < 1:
        raise ValueError("Require 0 < fov < 180 and positive dimensions")
    return math.degrees(2 * math.atan(math.tan(math.radians(hfov)/2) * height / width))
from pathlib import Path

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("panorama")
    ap.add_argument("--out",default="panorama_crops")
    ap.add_argument("--yaw",type=float,default=0.0,help="Degrees")
    ap.add_argument("--pitch",type=float,default=0.0,help="Degrees")
    ap.add_argument("--fov",type=float,default=90.0,help="Horizontal FOV degrees")
    ap.add_argument("--width",type=int,default=1200)
    ap.add_argument("--height",type=int,default=800)
    args=ap.parse_args()
    try:
        from PIL import Image
        import py360convert
        import numpy as np
    except ImportError as e:
        raise SystemExit("Missing optional dependencies. Install in a dedicated venv: pip install pillow py360convert numpy")
    src=Path(args.panorama).expanduser().resolve()
    if not src.is_file(): raise SystemExit(f"Panorama not found: {src}")
    img=np.asarray(Image.open(src).convert("RGB"))
    vfov=vertical_fov(args.fov,args.width,args.height)
    crop=py360convert.e2p(img,fov_deg=(args.fov,vfov),u_deg=args.yaw,v_deg=args.pitch,out_hw=(args.height,args.width),mode="bilinear")
    out=Path(args.out).expanduser().resolve(); out.mkdir(parents=True,exist_ok=True)
    stem=f"{src.stem}_yaw{args.yaw:g}_pitch{args.pitch:g}_fov{args.fov:g}.jpg"
    dest=out/stem
    meta=dest.with_suffix(".txt")
    if meta.exists(): ap.error("Choose a fresh output directory")
    with dest.open("xb") as f: Image.fromarray(crop).save(f,format="JPEG",quality=95)
    with meta.open("x",encoding="utf-8") as f: f.write(f"source={src}\nyaw_deg={args.yaw}\npitch_deg={args.pitch}\nhorizontal_fov_deg={args.fov}\nvertical_fov_deg={vfov}\nprojection=equirectangular_to_rectilinear\n")
    print(dest)
    return 0
if __name__=="__main__": raise SystemExit(main())
