"""Conservative connection planner. Reads metadata only, never starts configured commands."""
import json, os, re, tomllib, hashlib
from pathlib import Path

NAME = "design-reconstruction-studio"
HOSTS = ("blender","max","sketchup","ae","autocad")
FEATURES = set(HOSTS) | {"design_studio","live","interactive","watch","media","vray","corona","skill","batch"}
ALIASES = {"blender":"blender","3dsmax":"max","max":"max","maxmcp":"max","sketchup":"sketchup",
           "autocad":"autocad","aftereffects":"ae","ae":"ae","vray":"vray","corona":"corona",
           "designstudio":"design_studio"}
TOOLS = {"studio_status","inspect_script","run_batch","job_result","run_example","render_check"}
def key(s):
    flat=re.sub("[^a-z0-9]","",s.lower())
    if flat in ALIASES:return ALIASES[flat]
    for prefix in ("mcpserver","mcp","studio"):
        if flat.startswith(prefix): flat=flat[len(prefix):]
    return ALIASES.get(re.sub("(mcpserver|mcp|bridge|server)$","",flat))

def local(p):
    return p.is_absolute() and not str(p).startswith(("\\\\","//")) and p.resolve()==p and not any(
        f.is_symlink() or f.is_junction() for f in [p,*p.parents])

def config_file(p):
    if not p.is_file() or p.stat().st_size>4194304: raise ValueError("Missing or oversized configuration: "+str(p))
    data=p.read_text("utf-8-sig")
    return tomllib.loads(data) if p.suffix.lower()==".toml" else json.loads(data)

def strings(data,allowed=None):
    if not isinstance(data,list) or any(not isinstance(x,str) for x in data):
        raise ValueError("Expected a list of identifiers")
    values=set(data)
    if allowed is not None and values-allowed:raise ValueError("Unknown policy identifiers: "+str(values-allowed))
    return values

def expand_denials(denied):
    if "max" in denied:denied.update(("vray","corona"))
    if "design_studio" in denied:denied.update(("live","batch"))
    # An existing ban on real-time access must also cover the new, broader mode.
    if denied & {"skill","max","live"}:denied.add("interactive")

def inspect_state(args):
    home=Path.home()
    cd=Path(os.environ.get("CODEX_HOME") or home/".codex")
    cfg=cd/"config.toml"
    target=home/".agents"/"skills"/NAME
    sources=[cfg] if cfg.exists() else []
    if args.project:
        if not args.project.is_dir():raise ValueError("Project directory not found")
        project=args.project.resolve()
        chain=[project]
        for parent in project.parents:
            if chain[-1]==home: break
            chain.append(parent)
        for d in reversed(chain):
            f=d/".codex"/"config.toml"
            if f.is_file() and f not in sources:sources.append(f)
    for f in args.client_config:
        if f not in sources:sources.append(f)
    roots={home/".agents"/"skills",home/".codex"/"skills",cd/"skills"}
    if args.project:
        roots.update(d/".agents"/"skills" for d in chain)
    found=[str(p/NAME) for p in sorted(roots) if os.path.lexists(p/NAME)]
    denied=set(); provided=set(); restricted=set(); services=[]; manual=[]; overrides=set()
    policy=cd/(NAME+".json")
    policies=([policy] if policy.exists() else [])+args.policy
    for path in policies:
        data=config_file(path)
        if not isinstance(data,dict) or set(data)-{"blocked","provided","confirmed_missing"}:
            raise ValueError("Only blocked, provided, confirmed_missing are accepted")
        denied.update(strings(data.get("blocked",[]),FEATURES))
        provided.update(strings(data.get("provided",[]),FEATURES))
        overrides.update(strings(data.get("confirmed_missing",[]),set(HOSTS)))
    for path in sources:
        data=config_file(path)
        if not isinstance(data,dict): raise ValueError("Bad client configuration")
        if path in args.client_config and not any(k in data for k in ("mcpServers","mcp_servers","servers")):
            raise ValueError("Unsupported extra client configuration; provide an explicit policy")
        for s in data.get("skills",{}).get("config",[]):
            if s.get("enabled") is not False: continue
            p=Path(s.get("path",""))
            ident=(p.parent.name if p.name.lower()=="skill.md" else p.name).lower()
            k=key(ident)
            if ident==NAME:denied.add("skill")
            if k:denied.add(k)
            if ident in ("design-studio-setup","spatial-reconstruction-studio"):manual.append("Disabled predecessor: "+ident)
        sections=[data.get(k,{}) for k in ("mcp_servers","mcpServers","servers")]
        for plugin in data.get("plugins",{}).values():
            if isinstance(plugin,dict) and "mcp_servers" in plugin:
                sections.append({k:dict(v,enabled=False) if plugin.get("enabled") is False else v for k,v in plugin["mcp_servers"].items()})
        for section in sections:
            if not isinstance(section,dict):raise ValueError("Invalid MCP configuration")
            for name,row in section.items():
                k=key(name)
                if not k and isinstance(row,dict) and isinstance(row.get("args"),list) and any(isinstance(x,str) and x.replace("\\","/").lower().endswith("/studio/studio.py") for x in row.get("args",[]) if isinstance(row.get("args"),list)):
                    k="design_studio"
                if not k:continue
                if not isinstance(row,dict):raise ValueError("Invalid design server configuration")
                if row.get("enabled",True) is not True or row.get("disabled",False) is not False:
                    denied.add(k);continue
                if k!="design_studio":
                    provided.add(k); continue
                restricted.update(strings(row.get("disabled_tools",[])))
                if "enabled_tools" in row: restricted.update(TOOLS-strings(row["enabled_tools"]))
                for n,t in row.get("tools",{}).items():
                    if t.get("enabled") is False or t.get("approval_mode") in ("deny","disabled","never"):restricted.add(n)
                services.append((path,name,row))
    expand_denials(denied)
    if "batch" in provided:provided.add("design_studio")
    if len(services)>1:manual.append("Multiple workstation definitions; no automatic changes")
    return dict(cd=cd,cfg=cfg,target=target,found=found,denied=denied,provided=provided,tools=restricted,
                services=services,manual=manual,overrides=overrides,policies=policies,sources=sources)

def choose(state,detected,root,assets):
    denied,provided=state["denied"],state["provided"]
    services=state["services"]
    manual=list(state["manual"])
    existing={}; allowed_patch=False; current=None
    if services and len(services)==1 and "design_studio" not in denied:
        path,name,row=services[0]
        args=row.get("args",[])
        if (isinstance(args,list) and len(args)>=2 and isinstance(args[-2],str) and
            args[-1]=="serve" and args[-2].replace("\\","/").lower().endswith("/studio/studio.py")):
            exe=Path(args[-2])
            if local(exe) and exe.is_file():
                current=exe.parents[1]
                af=exe.with_name("apps.json")
                if local(af) and af.is_file():
                    existing=config_file(af)
                    if not isinstance(existing,dict):raise ValueError("Expected object in apps.json")
                    stock={"861d0d5b778af94f23300f752e3da9cb6871b9b24239a962c4579070b171dc11",hashlib.sha256((assets/"studio/studio.py").read_bytes()).hexdigest(),
                           "3d119e5e3374b85cd66eb70c8fe825596700c802ff93bb1b17b0a2f508b677dc"}
                    allowed_patch=(path==state["cfg"] and name=="design_studio" and
                        hashlib.sha256(exe.read_bytes()).hexdigest() in stock and not state["tools"])
                    denied.update(strings(existing.get("_blocked",[]),FEATURES))
    expand_denials(denied)
    if not services and "design_studio" not in denied and root.exists():manual.append("Existing runtime without matching registration: keep and inspect")
    if not services and "design_studio" not in denied and (Path(os.environ.get("LOCALAPPDATA",Path.home()))/"DesignStudio/studio/apps.json").is_file():
        manual.append("Existing unregistered DesignStudio installation: review before creating a service")
    changes={}; routes={}
    for h in HOSTS:
        keys=[h]+(["autocad_template"] if h=="autocad" else [])
        if h in denied:route="blocked"
        elif h in provided:route="external: verify in client"
        elif "batch" in denied:route="batch blocked"
        elif services and all(existing.get(k) for k in keys):route="reuse: check studio_status"
        elif manual or "design_studio" in provided:route="preserve / needs review"
        elif services and not allowed_patch:route="preserve configured provider"
        elif services and any(k in existing and not existing[k] for k in keys) and h not in state["overrides"]:
            route="empty setting: confirm missing or keep disabled"
        elif not all(existing.get(k) or detected.get(k) for k in keys):route="not found / unresolved"
        elif services and not (current/"studio/hosts"/h/"run.py").is_file():route="adapter missing: review"
        else:
            route="add missing" if services else "configure"
            changes.update({k:detected[k] for k in keys if not existing.get(k)})
        routes[h]=route
    if not changes:action="keep" if services or "design_studio" in provided else "skill-only"
    else:action="supplement" if services else "create"
    if manual: action="review";changes={}
    if "skill" in denied:action="blocked";changes={}
    return dict(action=action,changes=changes,routes=routes,manual=manual,existing=existing,current=current)
