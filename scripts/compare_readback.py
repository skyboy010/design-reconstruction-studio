"""Compare a declared scope of scene objects to a fresh native readback. No DCC or image inference."""
from pathlib import Path
import argparse, json, math, hashlib

def finite(x):
    return type(x) in (int,float) and math.isfinite(x)

def index(rows,label):
    result={}
    if not isinstance(rows,list): raise ValueError(label+" must be an array")
    for row in rows:
        key=row["id"]
        if not isinstance(key,str) or not key.strip() or key in result:
            raise ValueError(label+": empty or duplicate id "+repr(key))
        result[key]=row
    return result

def compare(plan,actual):
    p=plan["project"]
    if p["canonical_units"]!="mm" or actual["units"]!="mm": raise ValueError("Explicit mm conversion required")
    if not p["id"] or p["id"]!=actual["project_id"]: raise ValueError("Wrong project")
    if not p.get("revision") or p["revision"]!=actual.get("revision"): raise ValueError("Missing or mismatched revision")
    if actual.get("application")!=p["target_application"]: raise ValueError("Unexpected host")
    if not actual.get("native_file") or actual.get("reopened") is not True:
        raise ValueError("Reopen the saved native file and export fresh measurements first")
    sources=index(plan["sources"],"sources")
    objects=index(plan["objects"],"objects")
    observed=index(actual["objects"],"readback")
    if not objects: raise ValueError("Empty comparison scope")
    issues=[]; visual=[]
    def issue(k,level,field,expected,seen):
        issues.append(dict(id=k,severity=level,field=field,expected=expected,observed=seen))
    if not any("BASE_GEOMETRY" in src["roles"] for src in sources.values()):
        issue("PROJECT","REVIEW","base","calibrated base source",None)
    coords=p["coordinate_system"]
    if not coords.get("origin") or not coords.get("handedness"):
        issue("PROJECT","REVIEW","datum","origin and handedness",coords)
    if p.get("renderer") and p["renderer"]!=actual.get("renderer"):
        issue("PROJECT","FIX","renderer",p["renderer"],actual.get("renderer"))
    for k in sorted(observed.keys()-objects.keys()): issue(k,"FIX","inventory","not in locked scope","extra tracked object")
    counters={"measured_values_checked":0,"other_values_checked":0}
    for k,o in objects.items():
        if k not in observed:
            issue(k,"FIX","inventory","required","missing")
            continue
        a=observed[k]
        refs=o.get("source_refs",[])
        if not refs or any(x not in sources for x in refs):
            issue(k,"REVIEW","source_refs","registered IDs",refs)
        if a.get("proxy") is not False:
            issue(k,"FIX" if a.get("proxy") else "REVIEW","proxy",False,a.get("proxy"))
        for key in ("model_id","room_id"):
            if o.get(key) and o[key]!=a.get(key): issue(k,"FIX",key,o[key],a.get(key))
        if o.get("material_ids") and set(o["material_ids"])!=set(a.get("material_ids",[])):
            issue(k,"FIX","material_ids",o["material_ids"],a.get("material_ids"))
        if o.get("required_parts"):
            for key,n in o["required_parts"].items():
                seen=a.get("part_counts",{}).get(key,0)
                if seen!=n: issue(k,"FIX","parts."+key,n,seen)
        tolerance=o.get("tolerance_mm",p.get("tolerance_mm"))
        angle=o.get("tolerance_deg",p.get("tolerance_deg"))
        def check(field,expected,seen,tol,angular=False):
            if expected is None:
                issue(k,"REVIEW",field,"unverified target",seen)
                return
            if not finite(expected) or (field.startswith("size") and expected<=0): raise ValueError(k+" invalid "+field)
            if not finite(tol) or tol<0:
                issue(k,"REVIEW",field+" tolerance","set per evidence",tol)
                return
            if not finite(seen):
                issue(k,"FIX",field,expected,seen)
                return
            diff=abs((seen-expected+180)%360-180) if angular else abs(seen-expected)
            ev=o.get("provenance",{}).get(field,{})
            measured=ev.get("class")=="MEASURED" and ev.get("source") in refs and ev.get("source") in sources
            counters["measured_values_checked" if measured else "other_values_checked"]+=1
            if diff>tol+1e-7: issue(k,"FIX",field,{"value":expected,"tolerance":tol},{"value":seen,"delta":round(diff,5)})
        for dim in ("width","depth","height"):
            check("size."+dim,o.get("dimensions_mm",{}).get(dim),a.get("dimensions_mm",{}).get(dim),tolerance)
        for name in ("position","rotation"):
            expected=o.get("transform_mm_deg",{}).get(name,[None]*3)
            seen=a.get("transform_mm_deg",{}).get(name,[None]*3)
            if len(expected)!=3 or len(seen)!=3: raise ValueError("Require XYZ triplets: "+k)
            for axis,x,y in zip("xyz",expected,seen):
                check(name+"."+axis,x,y,angle if name=="rotation" else tolerance,name=="rotation")
        fidelity=o.get("fidelity",p.get("fidelity","strict"))
        if fidelity not in ("strict","adapt","style"): raise ValueError("Unknown fidelity: "+str(fidelity))
        if fidelity=="strict" and not o.get("visible_features") and not o.get("model_id"):
            issue(k,"REVIEW","identity","specific visible features or model ID",None)
        visual.append(dict(id=k,fidelity=fidelity,source_refs=refs,reference_views=o.get("source_view_refs",[]),
                           inspect=o.get("visible_features",[]),unknown=o.get("unknown_features",[]),
                           status="VISUAL_REVIEW_REQUIRED"))
    status="REVISE" if any(i["severity"]=="FIX" for i in issues) else ("INCOMPLETE" if issues else "NUMERIC_CHECKS_CLEAR")
    return dict(status=status,project_id=p["id"],revision=p["revision"],native_file=actual["native_file"],
                scope_count=len(objects),**counters,issues=issues,visual_review=visual,
                remaining="Compare matched views, shape, surface, textures, occlusions and collisions separately. Not final acceptance.")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("manifest",type=Path)
    ap.add_argument("readback",type=Path)
    ap.add_argument("--out",type=Path)
    a=ap.parse_args()
    try:
        raw=[f.read_bytes() for f in (a.manifest,a.readback)]
        r=compare(*(json.loads(x.decode("utf-8-sig")) for x in raw))
        r["input_sha256"]=[hashlib.sha256(x).hexdigest() for x in raw]
        data=json.dumps(r,ensure_ascii=False,allow_nan=False,indent=2)
        if a.out:
            with a.out.open("x",encoding="utf8") as f: f.write(data)
            print(r["status"],"issues:",len(r["issues"]),a.out.resolve())
        else: print(data)
        return {"REVISE":1,"INCOMPLETE":3,"NUMERIC_CHECKS_CLEAR":0}[r["status"]]
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e: ap.error(str(e))

if __name__=="__main__": raise SystemExit(main())
