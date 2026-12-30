# Run from Blender's Scripting editor on a saved *.sr-live.blend copy.
import bpy
from mathutils import Vector
HOST = "blender"

def scene_key():
    return bpy.data.filepath if bpy.data.is_saved else ""

def _selected():
    selected = bpy.context.selected_objects
    if len(selected) != 1 or bpy.context.mode != "OBJECT":
        raise ValueError("Select ONE object in Object Mode")
    return selected[0]

def _factor():
    us = bpy.context.scene.unit_settings
    if us.system != 'METRIC' or us.scale_length <= 0:
        raise ValueError("Set and verify metric units on this copy first")
    return 1000.0 * us.scale_length

def snapshot():
    o = _selected()
    return dict(id=str(o.get("sr_id") or o.name), name=o.name,
                handle=str(o.as_pointer()), position_mm=[round(x*_factor(), 4) for x in o.matrix_world.translation],
                materials=[s.material.name for s in o.material_slots if s.material])

def translate(delta_mm):
    o = _selected()
    if (len(delta_mm)!=3 or not 0 < sum(x*x for x in delta_mm) <= 100**2
        or bpy.context.screen is None or bpy.context.screen.is_animation_playing):
        raise ValueError("Stop playback; require a single displacement up to 100 mm")
    if (o.type != 'MESH' or o.library or o.override_library or o.parent or o.children or
        o.constraints or o.animation_data or o.rigid_body or any(o.lock_location) or
        o.instance_type != 'NONE' or o.hide_select or
        bpy.context.scene.tool_settings.use_keyframe_insert_auto or
        not bpy.context.preferences.edit.use_global_undo or not bpy.ops.ed.undo_push.poll()):
        raise ValueError("Only local, independent, unlocked static meshes with Undo enabled and Auto Key off")
    old = o.location.copy()
    target = o.matrix_world.translation.copy() + Vector(delta_mm) / _factor()
    if 'FINISHED' not in bpy.ops.ed.undo_push(message="Before spatial nudge"):
        raise ValueError("Could not establish undo checkpoint")
    try:
        o.location += Vector(delta_mm) / _factor()
        bpy.context.view_layer.update()
        if (o.matrix_world.translation - target).length * _factor() > 0.02:
            raise ValueError("World-space movement mismatch")
        if 'FINISHED' not in bpy.ops.ed.undo_push(message="Spatial nudge"):
            raise ValueError("Undo commit failed")
    except Exception:
        o.location = old
        bpy.context.view_layer.update()
        raise

def schedule(tick):
    def on_load(*_):
        tick.on_stop()
        if on_load in bpy.app.handlers.load_pre:
            bpy.app.handlers.load_pre.remove(on_load)
    def timer():
        if tick(): return 0.5
        on_load()
    bpy.app.handlers.load_pre.append(on_load)
    try: bpy.app.timers.register(timer, first_interval=0.5, persistent=False)
    except Exception:
        on_load()
        raise


# No sockets, remote script execution, persistence, file save, or background edits.
import builtins, hashlib, json, math, os, secrets, time
from pathlib import Path

def _start_session(get_scene, inspect, move, schedule_tick, host):
    scene = get_scene()
    ext = ".sr-live.blend" if host == "blender" else ".sr-live.max"
    if not scene or not scene.lower().endswith(ext) :
        raise ValueError("First Save As a separate, local *" + ext + " copy")
    if not os.path.isabs(scene) or scene.startswith(("//","\\\\")):
        raise ValueError("Local working copy required")
    import ctypes
    if ctypes.windll.kernel32.GetDriveTypeW(str(Path(scene).anchor)) != 3 or not os.path.isfile(scene):
        raise ValueError("Saved copy on a fixed local disk required")
    root = Path(os.environ["LOCALAPPDATA"]) / "DesignReconstructionStudio" / "live"
    if not root.is_absolute() or str(root).startswith(("//","\\\\")):
        raise ValueError("Local session directory required")
    session = secrets.token_hex(12)
    d = root / session
    d.mkdir(parents=True, exist_ok=False)
    status = d / "state.json"
    request = d / "request.json"
    start = time.monotonic()
    key = "_drs_session_" + host
    closed = False
    pending = None
    result = "READ ONLY: waiting for one selection"
    def publish(payload):
        tmp = d / (secrets.token_hex(8) + ".tmp")
        with tmp.open("x",encoding="utf8") as f:
            json.dump(payload,f,ensure_ascii=False,allow_nan=False)
        os.replace(tmp,status)
    def close():
        nonlocal closed
        if closed: return False
        closed = True
        if getattr(builtins,key,None) is confirm:
            delattr(builtins,key)
        for f in (request,status):
            try: f.unlink()
            except OSError: pass
        try: d.rmdir()
        except OSError: pass
        return False
    def read():
        if closed or get_scene()!=scene or time.monotonic()-start>600 or not os.path.isfile(scene):
            raise ValueError("Session expired or scene changed")
        try:
            obj = inspect()
            error = None
        except Exception as exc:
            obj,error = None,str(exc)
        fingerprint = hashlib.sha256(json.dumps([session,scene,obj],sort_keys=True,allow_nan=False).encode()).hexdigest()
        return obj, error, fingerprint
    def tick():
        nonlocal pending, result
        try:
            obj,err,fp = read()
            if pending and (pending["target"]!=fp or pending["expires"]<time.time()):
                pending=None
                result="Proposal invalidated: selection changed or expired"
            if request.is_file():
                if request.stat().st_size>2048: return close()
                req=json.loads(request.read_text(encoding="utf8"))
                request.unlink()
                if req.get("action")=="stop": return close()
                delta=req.get("delta_mm")
                if (not pending and obj and req.get("action")=="propose" and
                    req.get("target")==fp and isinstance(delta,list) and len(delta)==3 and
                    all(type(x) in (int,float) and math.isfinite(x) for x in delta) and
                    0 < sum(x*x for x in delta) <= 100**2 and
                    time.time() < req["expires"] <= time.time()+65):
                    pending=dict(target=fp,delta_mm=delta,expires=req["expires"])
                    result="Preview only. Verify object and delta, then run confirm_move.py manually."
                else:
                    pending=None
                    result="Rejected stale or invalid proposal"
            publish(dict(session=session,host=host,scene=scene,pid=os.getpid(),timestamp=time.time(),
                         object=obj,selection_error=err,target=fp,pending=pending,result=result))
            return True
        except Exception:
            return close()
    def confirm(apply=False):
        nonlocal pending, result
        # No timer or external request calls this function. Only confirm_move.py requests the local prompt.
        if apply and not pending:
            print("No pending proposal")
            return
        if not apply:
            close()
            print("Stopped. No scene change.")
            return
        item,pending=pending,None
        try:
            obj,err,fp=read()
            if not obj or fp!=item["target"] or item["expires"]<time.time():
                raise ValueError("Expired or changed proposal")
            message = "Only move this selection? / 仅移动以下对象？\n%s\n%s [%s]\nXYZ (mm): %s\nNo auto-save / 不自动保存" % (scene, obj["name"], obj["handle"], item["delta_mm"])
            if ctypes.windll.user32.MessageBoxW(None,message,"Spatial Studio",0x00000134)!=6:
                result="Cancelled"
                tick()
                return
            if read()[2]!=item["target"] or time.time()>item["expires"]:
                raise ValueError("Re-read selection and propose again")
            move(item["delta_mm"])
            result="Moved once; scene NOT saved. Inspect before keeping."
        except Exception as exc:
            result="Move not confirmed: "+str(exc)
        print(result)
        tick()
    if not tick():
        raise ValueError("Could not establish read-only session")
    setattr(builtins,key,confirm)
    tick.on_stop=close
    try: schedule_tick(tick)
    except Exception:
        close()
        raise
    print("Spatial session:",session,"(10 min). Rerun to stop.")
    return tick

def run_spatial():
    old=getattr(builtins,"_drs_session_"+HOST,None)
    if old is not None:
        old()
        return
    if getattr(builtins,"_spatial_studio_"+HOST,None) is not None:
        raise RuntimeError("Previous Spatial Studio bridge is active; keep it or stop it explicitly first")
    policy=Path(os.environ.get("CODEX_HOME") or Path.home()/".codex")/"design-reconstruction-studio.json"
    if policy.exists():
        rules=json.loads(policy.read_text("utf-8-sig"))
        if set(rules.get("blocked",[])) & {"live",HOST,"skill","design_studio"}:
            raise RuntimeError("Manual live mode blocked by local policy")
    return _start_session(scene_key,snapshot,translate,schedule,HOST)

run_spatial()
