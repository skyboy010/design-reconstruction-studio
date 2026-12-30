"""From the repository root: --refresh after deliberate changes, --build for a new archive."""
import argparse,hashlib,json,re,sys,zipfile,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[1]
ap=argparse.ArgumentParser()
ap.add_argument('--refresh',action='store_true')
ap.add_argument('--build',action='store_true')
a=ap.parse_args()
files=[root/n for n in ("SKILL.md","README.md","LICENSE","NOTICE.md","requirements-optional.txt","requirements-win-py312.txt")]
for n in ("scripts","assets","agents","references","templates","live"):
    for f in (root/n).rglob("*"):
        if f.is_symlink() or f.is_junction():raise ValueError(str(f))
        if f.is_file() and "__pycache__" not in f.parts:files.append(f)
manifest={}
for f in sorted(files):
    key=f.relative_to(root).as_posix()
    data=f.read_bytes()
    text=data.decode("utf-8-sig")
    if b"\r" in data:raise ValueError("Use LF: "+key)
    if f.suffix==".py":compile(data,key,"exec")
    if f.suffix==".json":json.loads(text)
    if f.suffix==".md":
        for link in re.findall(r'\]\(([^)]+)\)',text):
            if "://" not in link and not link.startswith("#") and not (f.parent/link.split("#")[0]).is_file():
                raise ValueError("Broken link "+key+" -> "+link)
    manifest[key]=hashlib.sha256(data).hexdigest()
f=root/"manifest.json"
if a.refresh:f.write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n","utf8",newline="\n")
if json.loads(f.read_text("utf8"))!=manifest:raise ValueError("Stale manifest")
print("Checked files:",len(manifest))
if a.build:
    v=re.search(r'(?m)^  version: "([0-9.]+)"',(root/"SKILL.md").read_text("utf8"))[1]
    name="design-reconstruction-studio"
    dist=root/"dist"
    dist.mkdir(exist_ok=True)
    out=dist/(name+"-"+v+".zip")
    keys=sorted([*manifest,"manifest.json"])
    with zipfile.ZipFile(out,"x") as z:
        for key in keys:
            item=zipfile.ZipInfo(name+"/"+key,date_time=(2026,1,1,0,0,0))
            item.external_attr=0o100644<<16
            item.create_system=3
            z.writestr(item,(root/key).read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None and all(z.read(name+"/"+k)==(root/k).read_bytes() for k in keys)
    digest=hashlib.sha256(out.read_bytes()).hexdigest()
    with out.with_suffix(".zip.sha256").open("x",encoding="ascii",newline="\n") as f:f.write(digest+"  "+out.name+"\n")
    print(digest,out)
