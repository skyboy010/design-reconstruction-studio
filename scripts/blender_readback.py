"""Inline in a reviewed Blender batch script; report tagged mesh/assembly roots after native reopen."""
def sr_readback(dst):
    import bpy, json, math
    from pathlib import Path
    from mathutils import Vector
    sc=bpy.context.scene
    if not bpy.data.filepath or bpy.data.is_dirty or sc.unit_settings.system!="METRIC":
        raise ValueError("Require a clean, re-opened metric scene")
    unit=sc.unit_settings.scale_length*1000
    dg=bpy.context.evaluated_depsgraph_get()
    rows=[]
    for root in sc.objects:
        if not root.get("sr_id"): continue
        obj=root.evaluated_get(dg)
        mat=obj.matrix_world
        loc,rot,scale=mat.decompose()
        if mat.to_3x3().determinant()<=0: raise ValueError("Degenerate/mirrored root: "+root.name)
        # Transform evaluated local bounding corners into the root's unscaled orientation.
        def members(o):
            yield o
            for c in o.children:
                if not c.get("sr_id"): yield from members(c)
        pts=[]; mats=set(); counts={}
        for node in members(root):
            v=node.evaluated_get(dg)
            if v.type!="MESH": continue
            if not v.data.vertices: continue
            pts.extend(rot.inverted() @ (v.matrix_world @ Vector(pt)-loc) for pt in v.bound_box)
            mats.update(x.material.name for x in v.material_slots if x.material)
            part=node.get("sr_part")
            if part: counts[part]=counts.get(part,0)+1
        if not pts: raise ValueError("No evaluated mesh geometry: "+root.name)
        dims=[round((max(axis)-min(axis))*unit,4) for axis in zip(*pts)]
        extents=[(min(axis)*unit,max(axis)*unit) for axis in zip(*pts)]
        anchored=abs(extents[2][0])<.01 and all(abs((a+b)/2)<.01 for a,b in extents[:2])
        rows.append(dict(pivot="bottom_center" if anchored else "unverified",id=root["sr_id"],room_id=root.get("sr_room"),model_id=root.get("sr_model"),
                         material_ids=sorted(mats),part_counts=counts,proxy=root.get("sr_proxy"),
                         dimensions_mm=dict(zip(("width","depth","height"),dims)),
                         transform_mm_deg=dict(position=[round(x*unit,4) for x in loc],
                                               rotation=[round(math.degrees(x),5) for x in rot.to_euler("XYZ")])))
    data=dict(project_id=sc["sr_project"],revision=sc["sr_revision"],units="mm",application="blender",
              native_file=Path(bpy.data.filepath).name,reopened=True,renderer=sc.render.engine,objects=rows)
    with Path(dst).open("x",encoding="utf8") as f: json.dump(data,f,ensure_ascii=False,allow_nan=False,indent=2)
