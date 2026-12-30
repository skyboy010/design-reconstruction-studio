#!/usr/bin/env python3
"""Extract representative frames from video using FFmpeg; keeps timestamps in a CSV manifest."""
import argparse, csv, shutil, subprocess, re
from pathlib import Path

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", default="video_frames")
    ap.add_argument("--interval", type=float, default=3.0, help="Seconds between frames")
    ap.add_argument("--scene-threshold", type=float, default=None, help="Optional FFmpeg scene-change threshold, e.g. 0.35")
    ap.add_argument("--max-frames", type=int, default=300)
    args=ap.parse_args()
    ffmpeg=shutil.which("ffmpeg")
    if not ffmpeg: raise SystemExit("FFmpeg not found on PATH. Install FFmpeg or extract frames manually.")
    video=Path(args.video).expanduser().resolve()
    if not video.is_file(): raise SystemExit(f"Video not found: {video}")
    out=Path(args.out).expanduser().resolve(); out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()): ap.error("Use a new, empty output directory")
    if args.max_frames<1 or args.interval<0.05: ap.error("Require max-frames >= 1 and interval >= 0.05s")
    rows=[]
    if args.scene_threshold is not None:
        pattern=str(out/"frame_%06d.jpg")
        vf=f"select='gt(scene,{args.scene_threshold})',showinfo"
        cmd=[ffmpeg,"-nostdin","-n","-hide_banner","-i",str(video),"-vf",vf,"-fps_mode","vfr","-q:v","2","-frames:v",str(args.max_frames),pattern]
        proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8",errors="replace")
        if proc.returncode: raise SystemExit(proc.stderr[-3000:])
        # showinfo timestamps are retained in log; filename ordering is stable.
        files=sorted(out.glob("frame_*.jpg"))
        times=re.findall(r"\bpts_time:\s*([-+.eE\d]+)",proc.stderr)
        for i,p in enumerate(files):
            rows.append({"frame_file":p.name,"frame_index":i,"timestamp_seconds":float(times[i]) if i<len(times) else None,"sampling":"scene_change","timestamp_note":"See FFmpeg showinfo log; exact PTS retained in ffmpeg log."})
        (out/"ffmpeg_scene_log.txt").write_text(proc.stderr,encoding="utf-8")
    else:
        # FFmpeg fps filter uses seconds interval converted to fps.
        fps=1.0/max(args.interval,0.05)
        pattern=str(out/"frame_%06d.jpg")
        cmd=[ffmpeg,"-nostdin","-n","-hide_banner","-i",str(video),"-vf",f"fps={fps:.8f}","-q:v","2","-frames:v",str(args.max_frames),pattern]
        proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding="utf-8",errors="replace")
        if proc.returncode: raise SystemExit(proc.stderr[-3000:])
        for i,p in enumerate(sorted(out.glob("frame_*.jpg"))):
            rows.append({"frame_file":p.name,"frame_index":i,"timestamp_seconds":round(i*args.interval,3),"sampling":"fixed_interval","timestamp_note":"Target time on sample grid; not original frame PTS."})
    if not rows: raise SystemExit("No frames extracted. Review the sample interval or threshold.")
    with (out/"frames.csv").open("x",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=sorted({k for r in rows for k in r.keys()})); w.writeheader(); w.writerows(rows)
    print(f"Extracted {len(rows)} frames into {out}")
    print("Review the frame set and remove redundant frames before using them as independent evidence.")
    return 0
if __name__=="__main__": raise SystemExit(main())
