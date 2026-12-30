"""Compile an explicit parts recipe and locked plan into ONE reviewable batch script; never launches Blender."""
import argparse, ast, json, math, secrets
from pathlib import Path

def vec(v,n,limit=1e6,positive=False):
    if (type(v)!=list or len(v)!=n or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>limit or
        (positive and x<=0) for x in v)): raise ValueError("Invalid vector or size")
    return v

def prepare(plan,recipe):
    p=plan["project"]
    if p["target_application"]!="blender" or p["canonical_units"]!="mm" or p.get("renderer") not in (None,"CYCLES"):
        raise ValueError("Requires a millimetre plan for Blender Cycles")
    if p["id"]!=recipe["project_id"] or p["revision"]!=recipe["revision"]:raise ValueError("Wrong recipe revision")
    data={"project":p["id"],"revision":p["revision"],"objects":[],"palette":recipe["palette"]}
    if len(recipe["palette"])>128:raise ValueError("Too many materials")
    for k,v in recipe["palette"].items():
        if not k or len(k.encode())>60 or min(vec(v,5,1))<0:raise ValueError("Invalid material")
    ids=set();total=0
    for o in plan["objects"]:
        k=o["id"]
        if k in ids or not k or len(k.encode())>50 or o.get("pivot")!="bottom_center":
            raise ValueError("Require unique short IDs and a bottom_center pivot")
        ids.add(k)
        r=recipe["objects"][k]
        t=o["transform_mm_deg"]
        if t.get("scale",[1,1,1])!=[1,1,1]:raise ValueError("Use baked recipe dimensions")
        row=dict(id=k,room=o.get("room_id"),position=vec(t["position"],3),rotation=vec(t["rotation"],3,3600),
                 parts=r["parts"],proxy=r.get("proxy",True))
        if not r["parts"] or type(row["proxy"])!=bool:raise ValueError("Specify parts and a boolean proxy")
        for part in r["parts"]:
            total+=1
            if total>500 or part["type"] not in ("box","cylinder") or part["material"] not in data["palette"]:
                raise ValueError("Unsupported part or excessive pilot size")
            if type(part["label"])!=str or not part["label"].strip():raise ValueError("Missing part label")
            size=vec(part["size_mm"],3,50000,True)
            if part["type"]=="cylinder" and size[0]!=size[1]: raise ValueError("Round cylinders only")
            vec(part["center_mm"],3)
            vec(part.get("rotation_deg",[0,0,0]),3,3600)
            bevel=part.get("bevel_mm",0)
            if type(bevel) not in (int,float) or not 0<=bevel<min(size)/2:raise ValueError("Invalid bevel")
        data["objects"].append(row)
    if not ids or set(recipe["objects"])!=ids: raise ValueError("Plan and recipe must cover the same scope")
    here=Path(__file__).resolve().parent
    watch=(here/"watch_job.py").read_text("utf8")
    stage=next(x for x in ast.parse(watch).body if isinstance(x,ast.FunctionDef) and x.name=="studio_stage")
    source="\n".join(("# Isolated pilot "+secrets.token_hex(8),"import json",
        "PLAN=json.loads("+repr(json.dumps(data,ensure_ascii=True,allow_nan=False))+")",
        ast.get_source_segment(watch,stage),(here/"blender_readback.py").read_text("utf8"),
        (here.parent/"assets"/"pilot_blender.py").read_text("utf8")))
    compile(source,"pilot","exec")
    if len(source.encode())>2097152:raise ValueError("Payload too large")
    return source

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan",type=Path)
    parser.add_argument("recipe",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    a=parser.parse_args()
    source=prepare(*(json.loads(f.read_text("utf-8-sig")) for f in (a.plan,a.recipe)))
    with a.out.open("x",encoding="utf8",newline="\n") as f:f.write(source)
    print("Prepared only. Review all code, inspect_script, then authorize run_batch:",a.out)
