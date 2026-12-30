# Inline after validated PLAN, stage writer and readback. Factory-started background jobs only.
import bpy, math
from pathlib import Path
from mathutils import Vector
if not bpy.app.background or bpy.data.filepath or "STUDIO_DIR" not in globals():
    raise RuntimeError("Use an isolated Design Studio Blender batch")
dst=Path(STUDIO_DIR)
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s["sr_project"]=PLAN["project"]
s["sr_revision"]=PLAN["revision"]
s.unit_settings.system="METRIC"
s.unit_settings.scale_length=1
s.render.engine="CYCLES"
s.cycles.samples=6
s.cycles.max_bounces=3
s.render.resolution_x,s.render.resolution_y,s.render.resolution_percentage=640,400,100
s.render.image_settings.file_format="PNG"
s.world=bpy.data.worlds.new("Neutral")
s.world.color=(.35,.35,.35)
def mm(v): return Vector(v)*.001
def rad(v): return [math.radians(x) for x in v]
def surface(k,values):
    m=bpy.data.materials.new(k)
    m.use_nodes=True
    bs=m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value=(*values[:3],1)
    bs.inputs["Roughness"].default_value=values[3]
    bs.inputs["Metallic"].default_value=values[4]
    return m
mats={k:surface(k,v) for k,v in PLAN["palette"].items()}
to_assign=[]
studio_stage(dst,5,"项目与单位已载入")
for row in PLAN["objects"]:
    bpy.ops.object.empty_add(type="PLAIN_AXES",location=mm(row["position"]))
    root=bpy.context.object
    root.name=row["id"]
    root.rotation_euler=rad(row["rotation"])
    root["sr_id"]=row["id"]
    root["sr_proxy"]=row["proxy"]
    if row["room"]:root["sr_room"]=row["room"]
    for part in row["parts"]:
        if part["type"]=="box":bpy.ops.mesh.primitive_cube_add(size=1)
        else:bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.5,depth=1)
        obj=bpy.context.object
        obj.name=row["id"]+"_"+part["label"]
        obj["sr_part"]=part["label"]
        obj.dimensions=mm(part["size_mm"])
        bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
        obj.parent=root
        obj.location=mm(part["center_mm"])
        obj.rotation_euler=rad(part.get("rotation_deg",[0,0,0]))
        if part.get("bevel_mm"):
            mod=obj.modifiers.new("Edge radius","BEVEL")
            mod.width=part["bevel_mm"]*.001
            mod.segments=4
        to_assign.append((obj,mats[part["material"]]))
bpy.context.view_layer.update()
points=[obj.matrix_world @ Vector(p) for obj,m in to_assign for p in obj.bound_box]
lo=Vector([min(a) for a in zip(*points)])
hi=Vector([max(a) for a in zip(*points)])
center=(lo+hi)*.5
span=max(.1,(hi-lo).length)
def aim(o):o.rotation_euler=(center-o.location).to_track_quat("-Z","Y").to_euler()
bpy.ops.object.camera_add(location=center+Vector((.48,-1.75,.69))*span)
s.camera=bpy.context.object
aim(s.camera)
s.camera.data.lens=48
s.camera.data.clip_start=.001
s.camera.data.clip_end=max(100.,span*10)
bpy.ops.mesh.primitive_plane_add(size=span*24,location=(center.x,center.y,lo.z-.0002))
bpy.context.object.data.materials.append(surface("Ground",(.37,.35,.32,.65,0)))
for name,offset,power in [("Key",(-.6,-.7,1.35),100),("Rim",(.8,.7,1.0),80)]:
    bpy.ops.object.light_add(type="AREA",location=center+Vector(offset)*span)
    key=bpy.context.object
    key.name=name
    key.data.size=span*.85
    key.data.energy=power*span**2
    aim(key)
def preview(file):
    bpy.context.scene.render.filepath=str(dst/file)
    bpy.ops.render.render(write_still=True)
studio_stage(dst,35,"分件与枢轴已建立")
preview("clay.png")
studio_stage(dst,55,"灰模预览 · 核对轮廓与占位","clay.png")
for obj,mat in to_assign:obj.data.materials.append(mat)
s.render.filepath="//preview.png"
path=dst/"pilot.blend"
if path.exists():raise ValueError("Target exists")
bpy.ops.wm.save_as_mainfile(filepath=str(path))
studio_stage(dst,72,"材质已分配，原生工程已保存")
if "FINISHED" not in bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False) or not Path(bpy.data.filepath).samefile(path):
    raise RuntimeError("Native reopen failed")
sr_readback(dst/"readback.json")
studio_stage(dst,85,"重开并回读尺寸、材质与部件")
preview("preview.png")
studio_stage(dst,97,"着色预览 · 等待回执和独立验收","preview.png")
