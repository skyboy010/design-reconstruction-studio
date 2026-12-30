#!/usr/bin/env python3
"""Create a review contact sheet for extracted frames or image references."""
import argparse, math
from pathlib import Path
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("directory")
    ap.add_argument("--out",default="contact_sheet.jpg")
    ap.add_argument("--cols",type=int,default=4)
    ap.add_argument("--thumb-width",type=int,default=360)
    args=ap.parse_args()
    try: from PIL import Image, ImageOps, ImageDraw
    except ImportError: raise SystemExit("Pillow required: pip install pillow")
    root=Path(args.directory); files=[]
    for p in sorted(root.iterdir()):
        if p.suffix.lower() in {".jpg",".jpeg",".png",".webp",".tif",".tiff"}:
            try: files.append((p,Image.open(p).convert("RGB")))
            except Exception: pass
    if not files: raise SystemExit("No readable images found.")
    thumbs=[]; cell_h=0
    for p,img in files:
        h=max(1,int(img.height*args.thumb_width/img.width))
        im=img.resize((args.thumb_width,h))
        cell_h=max(cell_h,h+36); thumbs.append((p.name,im))
    rows=math.ceil(len(thumbs)/args.cols)
    sheet=Image.new("RGB",(args.cols*args.thumb_width,rows*cell_h),(245,245,245))
    draw=ImageDraw.Draw(sheet)
    for i,(name,img) in enumerate(thumbs):
        x=(i%args.cols)*args.thumb_width; y=(i//args.cols)*cell_h
        sheet.paste(img,(x,y)); draw.text((x+6,y+img.height+5),name,fill=(20,20,20))
    out=Path(args.out)
    with out.open("xb") as f: sheet.save(f,format=Image.registered_extensions()[out.suffix.lower()],quality=90)
    print(out.resolve())
    return 0
if __name__=="__main__": raise SystemExit(main())
