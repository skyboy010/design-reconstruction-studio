"""Plan first. Install one self-contained skill and only missing Windows connections."""
import argparse, hashlib, json, os, runpy, shutil, subprocess, sys, tempfile, tomllib, uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/"assets/workstation"
DIR=ROOT/"scripts"
NAME="design-reconstruction-studio"
HOME=Path.home()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(root):
    f=root/"manifest.json"
    if not f.is_file() or f.is_symlink():raise ValueError("Missing manifest; use a clean release")
    expected=json.loads(f.read_text("utf8"))
    actual={}
    for name in ("scripts","assets","references","templates","agents","live"):
        base=root/name
        if base.is_symlink() or base.is_junction():raise ValueError("Unexpected directory link")
        for p in base.rglob("*"):
            if p.is_symlink() or p.is_junction():raise ValueError("Linked content: "+str(p))
            if p.is_file() and "__pycache__" not in p.parts:
                actual[p.relative_to(root).as_posix()]=sha(p)
    for n in ("SKILL.md","README.md","LICENSE","NOTICE.md","requirements-optional.txt","requirements-win-py312.txt"):
        if (root/n).is_symlink():raise ValueError("Linked metadata")
        actual[n]=sha(root/n)
    if actual!=expected:raise ValueError("Source differs from reviewed manifest; stop, do not overlay")
    return actual

def py(script,*args,timeout=45):
    subprocess.run([sys.executable,"-I","-B","-X","utf8",str(script),*map(str,args)],check=True,timeout=timeout)

def test():
    s=DIR/"compare_readback.py"
    run=subprocess.run([sys.executable,"-I","-B","-X","utf8",str(s),str(ROOT/"templates/qa-target.example.json"),
                        str(ROOT/"templates/qa-readback.example.json")],capture_output=True,encoding="utf8",timeout=25)
    if run.returncode!=1 or {x["field"] for x in json.loads(run.stdout)["issues"]}!={"proxy","size.width","parts.Seat","material_ids"}:
        raise ValueError("Comparator self-test failed")
    print("PASS: 4 intentional defects detected. This is not a DCC or fidelity acceptance test.")

def install_skill(info,manifest,local):
    dest=info["target"]
    if info["found"]:
        if len(info["found"])!=1:raise ValueError("Multiple active copies; review first")
        existing=Path(info["found"][0])
        if not local(existing) or check(existing)!=manifest:raise ValueError("Different skill exists; no overwrite")
        print("Reusing verified skill:",existing)
        return
    if not local(dest) or dest.is_relative_to(ROOT) or ROOT.is_relative_to(dest):
        raise ValueError("Unsafe or overlapping skill directory")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent.parent,prefix=".drs-skill-") as temp:
        copy=Path(temp)/NAME
        for key in [*manifest,"manifest.json"]:
            out=copy/key
            out.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/key,out)
        if check(copy)!=manifest:raise ValueError("Staging failed")
        copy.rename(dest)
    print("Skill added:",dest)

def setup_station(root,plan,info,local,standalone):
    if (not local(root) or root==Path(root.anchor) or root.is_relative_to(ROOT) or ROOT.is_relative_to(root)
        or root.exists() or root.is_relative_to(info["target"]) or info["target"].is_relative_to(root)):
        raise ValueError("Use a separate, unused local workstation directory")
    if not standalone and (not local(info["cfg"]) or not local(info["cd"]/"design-studio-backups")):
        raise ValueError("Linked or non-local client directory; no changes")
    root.parent.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=root.parent,prefix=".drs-") as t:
        stage=Path(t)/"station"
        shutil.copytree(ASSETS,stage,ignore=shutil.ignore_patterns("__pycache__"))
        for folder in ("work","library/assets","library/scripts","library/handoff","reports"):
            (stage/folder).mkdir(exist_ok=True,parents=True)
        settings={**plan["changes"],"_blocked":sorted(info["denied"])}
        with (stage/"studio/apps.json").open("x",encoding="utf8") as f:json.dump(settings,f,ensure_ascii=False,indent=2)
        for p in ASSETS.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and sha(p)!=sha(stage/p.relative_to(ASSETS)):
                raise ValueError("Runtime copy mismatch")
        stage.rename(root)
    print("New runtime:",root,flush=True)
    py(root/"deploy/setup.py","Template")
    py(root/"studio/tests/verify_mcp.py","--standalone")
    if not standalone:py(root/"deploy/setup.py","Install")
    else:print("No client config edited; review",root/"deploy/mcp-config.json")

def supplement(plan,info,local):
    base=plan["current"]
    path=base/"studio/apps.json"
    if not local(path) or not path.is_file():raise ValueError("Invalid application map")
    old=path.read_bytes()
    def no_duplicates(pairs):
        d=dict(pairs)
        if len(d)!=len(pairs):raise ValueError("Ambiguous duplicate keys in application map")
        return d
    original=json.loads(old.decode("utf-8-sig"),object_pairs_hook=no_duplicates)
    if original!=plan["existing"] or any(original.get(k) for k in plan["changes"]):
        raise ValueError("Application map changed or key occupied")
    new={**original,**plan["changes"]}
    suffix=uuid.uuid4().hex
    backup=path.with_name("apps."+suffix+".bak")
    tmp=path.with_name("apps."+suffix+".tmp")
    with backup.open("xb") as f:f.write(old)
    with tmp.open("x",encoding="utf8") as f:json.dump(new,f,ensure_ascii=False,indent=2,allow_nan=False)
    if path.read_bytes()!=old or json.loads(tmp.read_text("utf8"))!=new:raise ValueError("Concurrent change, not replacing")
    os.replace(tmp,path)
    print("Added only missing app paths. Private backup:",backup)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["plan","install","test","media"],nargs="?",default="plan")
    parser.add_argument("--root",type=Path,default=Path(os.environ.get("LOCALAPPDATA",HOME))/"DesignReconstructionStudio/station")
    parser.add_argument("--policy",action="append",type=Path,default=[])
    parser.add_argument("--client-config",action="append",type=Path,default=[])
    parser.add_argument("--project",type=Path,default=Path.cwd())
    parser.add_argument("--set",action="append",default=[],metavar="HOST=EXE")
    parser.add_argument("--skill-only",action="store_true")
    parser.add_argument("--standalone",action="store_true",help="Generate MCP templates for manual integration without changing client config")
    a=parser.parse_args()
    manifest=check(ROOT)
    if a.action=="test":test();return
    if os.name!="nt" or sys.version_info<(3,12) or sys.maxsize<=2**32:raise ValueError("Automatic setup requires Windows and 64-bit Python 3.12+")
    r=runpy.run_path(str(DIR/"route.py"))
    info=r["inspect_state"](a)
    local=r["local"]
    media=Path(os.environ["LOCALAPPDATA"])/"SpatialReconstructionStudio/env-0.3.0"
    if a.action=="media":
        if {"skill","media"} & info["denied"] or info["manual"]:raise ValueError("Blocked or unclear policy; no downloads")
        if "media" in info["provided"] or media.exists():print("Keep existing media environment; verify separately.");return
        if not local(media):raise ValueError("Use a trusted local environment")
        subprocess.run([sys.executable,"-I","-B","-m","venv",str(media)],check=True)
        python=media/"Scripts/python.exe"
        subprocess.run([str(python),"-I","-B","-m","pip","--isolated","install","--index-url","https://pypi.org/simple",
                        "--only-binary=:all:","-r",str(ROOT/"requirements-win-py312.txt")],check=True)
        subprocess.run([str(python),"-I","-B","-m","pip","check"],check=True)
        return
    detected,candidates=({}, {}) if a.skill_only or "skill" in info["denied"] or "batch" in info["denied"] else runpy.run_path(str(DIR/"discovery.py"))["detect"](a.set)
    for host,path in detected.items():
        if path and not local(Path(path)):raise ValueError("Nonlocal application path; resolve manually")
    plan=r["choose"](info,detected,a.root,ASSETS)
    if a.skill_only and plan["action"]!="blocked":plan.update(action="skill-only",changes={},routes={})
    printable=dict(skill=info["found"] or [str(info["target"])],connection=plan["action"],root=str(plan["current"] or a.root),
        blocked=sorted(info["denied"]),provided=sorted(info["provided"]),restricted_tools=sorted(info["tools"]),
        review=plan["manual"],routes=plan["routes"],new_paths=plan["changes"],standalone=a.standalone,
        interactive="blocked" if "interactive" in info["denied"] else
                    "review restrictions" if plan["manual"] or info["tools"] else
                    "external: verify in client" if info["provided"] & {"interactive","max"} else
                    "opt-in only: verify Max 2024 session separately",
        unresolved={h:v for h,v in candidates.items() if len(v)>1 and not detected[h] and h not in info["denied"]},
        media="blocked" if "media" in info["denied"] else "keep" if media.exists() else "optional: media command")
    print(json.dumps(printable,ensure_ascii=False,indent=2),flush=True)
    if a.action=="plan":return
    if plan["action"]=="blocked" or info["manual"]: raise ValueError("Disabled skill or ambiguous policy: review first")
    test()
    install_skill(info,manifest,local)
    if plan["action"] in ("create","supplement"):
        again=r["inspect_state"](a)
        fresh=r["choose"](again,detected,a.root,ASSETS)
        if plan!=fresh or again["denied"]!=info["denied"] or again["tools"]!=info["tools"]:
            raise ValueError("Settings changed; re-plan before connecting")
        if plan["action"]=="create":setup_station(a.root,plan,info,local,a.standalone)
        elif not a.standalone:supplement(plan,info,local)
        else:print("Existing client untouched; standalone never supplements an existing runtime.")
    print("Open a new conversation and invoke $"+NAME+". Check actual runtime capabilities before use.")

if __name__=="__main__":
    try: main()
    except (ValueError,TypeError,AttributeError,OSError,KeyError,subprocess.SubprocessError) as err:
        raise SystemExit("STOP: "+str(err)) from None
