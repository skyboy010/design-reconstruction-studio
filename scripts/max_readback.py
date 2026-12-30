"""Inline in reviewed pymxs code after loadMaxFile; single, unscaled upright nodes, one material."""
def sr_max_readback(dst,project_id,revision,renderer):
    import json, math
    from pathlib import Path
    from pymxs import runtime as rt
    if not rt.maxFileName: raise ValueError("Reopen a saved scene")
    def prop(o,key):
        v=rt.getUserPropVal(o,key,asString=True)
        return v.strip().strip('"') if isinstance(v,str) else None
    unit=float(rt.units.decodeValue("1mm"))
    rows=[]
    for n in rt.objects:
        ident=prop(n,"sr_id")
        if not ident: continue
        tm=n.transform
        if n.parent is not None or len(n.children) or any(abs(float(x)-1)>1e-5 for x in (n.scale.x,n.scale.y,n.scale.z)):
            raise ValueError("Only independent, unscaled nodes; implement assembly readback separately")
        if abs(tm.row3.z-1)>1e-5: raise ValueError("Only upright, Z-rotated nodes")
        bounds=rt.nodeGetBoundingBox(n,tm)
        size=bounds[1]-bounds[0]
        flag=prop(n,"sr_proxy")
        center=(bounds[0]+bounds[1])*0.5
        anchored=max(abs(center.x),abs(center.y),abs(bounds[0].z))/unit<0.01
        rows.append(dict(pivot="bottom_center" if anchored else "unverified",id=ident,model_id=prop(n,"sr_model"),room_id=prop(n,"sr_room"),
                         material_ids=[] if n.material is None else [str(n.material.name)],
                         proxy={"true":True,"false":False}.get(str(flag).lower()),
                         dimensions_mm=dict(width=size.x/unit,depth=size.y/unit,height=size.z/unit),
                         transform_mm_deg=dict(position=[x/unit for x in (tm.row4.x,tm.row4.y,tm.row4.z)],
                                               rotation=[0,0,math.degrees(math.atan2(tm.row1.y,tm.row1.x))])))
    data=dict(project_id=project_id,revision=revision,units="mm",application="3ds_max",
              native_file=str(rt.maxFileName),reopened=True,renderer=renderer,objects=rows)
    with Path(dst).open("x",encoding="utf8") as f: json.dump(data,f,ensure_ascii=False,allow_nan=False,indent=2)
