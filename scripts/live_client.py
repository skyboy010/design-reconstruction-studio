"""List/read a manually opened local session or stage a single movement. Cannot execute or save."""
import argparse, json, math, os, re, time, secrets
from pathlib import Path

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("list")
    for cmd in ("read","propose","stop"):
        c=sub.add_parser(cmd)
        c.add_argument("session")
        if cmd=="propose":
            c.add_argument("--target",required=True,help="Copy the exact target fingerprint from read")
            c.add_argument("--delta-mm",nargs=3,type=float,required=True)
    a=p.parse_args()
    root=Path(os.environ["LOCALAPPDATA"])/"DesignReconstructionStudio"/"live"
    if not root.is_absolute() or str(root).startswith(("//","\\\\")): p.error("Local session directory required")
    def read(sid):
        if not re.fullmatch("[a-f0-9]{24}",sid): raise ValueError("Invalid session id")
        d=root/sid
        f=d/"state.json"
        if d.is_symlink() or d.is_junction() or f.is_symlink() or not f.is_file() or f.stat().st_size>65536:
            raise ValueError("No session")
        st=json.loads(f.read_text(encoding="utf8"))
        if st["session"]!=sid or not 0<=time.time()-st["timestamp"]<5: raise ValueError("Stale session")
        return st
    if a.action=="list":
        sessions=[]
        if root.is_dir():
            for f in root.iterdir():
                try: sessions.append({k:v for k,v in read(f.name).items() if k in ("session","host","scene","pid")})
                except (OSError,KeyError,TypeError,ValueError): pass
        print(json.dumps(sessions,ensure_ascii=False,indent=2))
        return
    try: st=read(a.session)
    except (OSError,KeyError,TypeError,ValueError) as e: p.error(str(e))
    if a.action=="read":
        print(json.dumps(st,ensure_ascii=False,indent=2))
        return
    req=dict(action=a.action)
    if a.action=="propose":
        if not st["object"] or st["pending"] or a.target!=st["target"]: p.error("Select one object and read fresh state first")
        if not 0 < math.hypot(*a.delta_mm) <= 100: p.error("World displacement must be > 0 and <= 100 mm")
        req.update(target=a.target,delta_mm=a.delta_mm,expires=time.time()+60)
    d=root/a.session
    tmp=d/(secrets.token_hex(8)+".tmp")
    with tmp.open("x",encoding="utf8") as f: json.dump(req,f,allow_nan=False)
    try: os.link(tmp,d/"request.json")
    except FileExistsError: p.error("Request in progress; read again")
    finally: tmp.unlink(missing_ok=True)
    print("Request staged only. Re-read host state; no automatic movement or save.")

if __name__=="__main__": main()
