#!/usr/bin/env python3
"""Read-only DXF audit using ezdxf; does not infer architectural meaning automatically."""
import argparse, json
from pathlib import Path
from collections import Counter

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("dxf")
    ap.add_argument("--out",default="dxf_audit.json")
    args=ap.parse_args()
    try: import ezdxf; from ezdxf import bbox
    except ImportError: raise SystemExit("ezdxf is required. Install in a dedicated venv: pip install ezdxf")
    path=Path(args.dxf).expanduser().resolve()
    if not path.is_file(): raise SystemExit(f"DXF not found: {path}")
    doc=ezdxf.readfile(path); msp=doc.modelspace()
    by_layer=Counter(); by_type=Counter(); samples=[]
    for ent in msp:
        typ=ent.dxftype(); layer=ent.dxf.layer
        by_layer[layer]+=1; by_type[typ]+=1
        if len(samples)<100:
            sample={"type":typ,"layer":layer,"handle":ent.dxf.handle}
            if typ in {"LINE"}:
                sample["start"]=list(ent.dxf.start); sample["end"]=list(ent.dxf.end)
            elif typ in {"LWPOLYLINE"}:
                sample["closed"]=bool(ent.closed); sample["vertices"]=[list(v[:2]) for v in ent.get_points("xy")]
            elif typ in {"CIRCLE","ARC"}:
                sample["center"]=list(ent.dxf.center); sample["radius"]=float(ent.dxf.radius)
            samples.append(sample)
    units=doc.header.get("$INSUNITS",0)
    try:
        ext=bbox.extents(msp,fast=True)
        bounds={"extmin":list(ext.extmin),"extmax":list(ext.extmax),"size":list(ext.size)}
    except Exception: bounds=None
    report={"file":str(path),"dxf_version":doc.dxfversion,"insunits_code":units,"insunits_note":"Interpret using DXF INSUNITS table; verify against known dimensions.",
            "entity_count":len(msp),"entities_by_type":dict(by_type),"entities_by_layer":dict(by_layer),"modelspace_bounds":bounds,"sample_entities":samples,
            "limitations":["Layer names and entity types do not prove semantic meaning.","This audit does not reconstruct walls/doors/windows automatically.","Verify units and geometry against labelled dimensions and source drawing."]}
    out=Path(args.out).expanduser().resolve()
    with out.open("x",encoding="utf-8") as f: json.dump(report,f,ensure_ascii=False,indent=2)
    print(f"Audited {len(msp)} entities -> {out}")
    return 0
if __name__=="__main__": raise SystemExit(main())
