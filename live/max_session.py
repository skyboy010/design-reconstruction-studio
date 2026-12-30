# Run manually in 3ds Max 2024 on a separately saved *.sr-live.max copy.
import builtins
import math
import ntpath
import pymxs
from pymxs import runtime as _mx
try:
    from PySide2 import QtCore as _Qt
except ImportError:
    from PySide6 import QtCore as _Qt

HOST = "max"


def _max_app():
    app = _Qt.QCoreApplication.instance()
    if app is None or _Qt.QThread.currentThread() != app.thread():
        raise RuntimeError("Run this script on the 3ds Max UI thread")
    return app


def scene_key():
    _max_app()
    path, name = _mx.maxFilePath, _mx.maxFileName
    return ntpath.normpath(ntpath.join(path, name)) if path and name else ""


def _max_selected():
    _max_app()
    sel = _mx.selection
    if len(sel) != 1 or not _mx.isValidNode(sel[0]):
        raise ValueError("Select exactly one scene node")
    return sel[0]


def _max_units():
    unit = float(_mx.units.decodeValue("1mm"))
    if not math.isfinite(unit) or unit <= 0:
        raise ValueError("Invalid scene units")
    return unit


def _max_point(p):
    xyz = tuple(float(v) for v in (p.x, p.y, p.z))
    if not all(map(math.isfinite, xyz)):
        raise ValueError("Invalid transform")
    return xyz


def snapshot():
    n = _max_selected()
    # Always ask for text: the default getUserPropVal mode evaluates MAXScript.
    raw = _mx.getUserPropVal(n, "sr_id", asString=True)
    ident = raw.strip() if isinstance(raw, str) else ""
    if len(ident) >= 2 and ident[0] == ident[-1] == '"':
        ident = ident[1:-1].strip()
    unit = _max_units()
    pivot = _max_point(_mx.getNodeTM(n).row4)  # World node TM, not mesh origin.
    mat = n.material
    return dict(id=ident or str(n.name), name=str(n.name), handle=str(n.handle),
                position_mm=[round(v / unit, 4) for v in pivot],
                materials=[] if mat is None else [str(mat.name)])


def _max_static_position(n):
    # Exact built-in bases only; no procedural plug-ins, XRefs or modifiers.
    allowed = ("Box", "Sphere", "Cylinder", "Cone", "Torus", "Plane", "Teapot",
               "GeoSphere", "Tube", "Pyramid", "Editable_Mesh", "Editable_Poly")
    base = _mx.classOf(n.baseObject)
    if (not any(base == getattr(_mx, cls, None) for cls in allowed)
            or n.isAnimated or n.isSceneXRefNode or n.isFrozen or n.isHidden or n.parent is not None
            or len(n.children) or len(n.modifiers) or _mx.isGroupHead(n)
            or _mx.isGroupMember(n) or _mx.subObjectLevel
            or not _mx.getTransformLockFlags(n).isEmpty):
        raise ValueError("Use one visible, unlocked, unparented primitive or editable mesh/poly")
    # Track wrappers do not expose isAnimated in Max 2024. Refuse keyed or
    # procedural base parameters; transform tracks are checked individually below.
    for i in range(1, n.baseObject.numSubs + 1):
        c = _mx.getSubAnim(n.baseObject, i).controller
        if c is not None and (_mx.classOf(c) not in (_mx.Bezier_Float, _mx.Linear_Float)
                              or _mx.numKeys(c) != 0):
            raise ValueError("Non-static geometry controller")
    seen = set()
    def check(owner, index, expected, leaf=False):
        # One-based track indices are independent of the Max UI language.
        track = _mx.getSubAnim(owner, index)
        c = track.controller
        if c is None or _mx.classOf(c) != expected:
            raise ValueError("Only default static PRS controllers are supported")
        key = _mx.getHandleByAnim(c)
        if key in seen or (leaf and _mx.numKeys(c) != 0):
            raise ValueError("Instanced or keyed transform track")
        seen.add(key)
        if any(dep.handle != n.handle for dep in _mx.refs.dependentNodes(c)):
            raise ValueError("Another node depends on this transform")
        return c

    prs = check(n, 3, _mx.PRS)
    pos = check(prs, 1, _mx.Position_XYZ)
    rot = check(prs, 2, _mx.Euler_XYZ)
    check(prs, 3, _mx.Bezier_Scale, True)
    for ctrl in (pos, rot):
        for axis in (1, 2, 3):
            check(ctrl, axis, _mx.Bezier_Float, True)
    if any(dep.handle != n.handle for dep in _mx.refs.dependentNodes(n)):
        raise ValueError("Another node depends on this object")
    return pos


def translate(delta_mm):
    n = _max_selected()
    if (not isinstance(delta_mm, (list, tuple)) or len(delta_mm) != 3
            or not all(type(v) in (int, float) and math.isfinite(v) for v in delta_mm)
            or not 0 < math.hypot(*delta_mm) <= 100):
        raise ValueError("Expected a finite, nonzero delta of at most 100 mm")
    if _mx.animButtonState or _mx.animateMode or _mx.maxOps.setKeyMode or _mx.isAnimPlaying():
        raise ValueError("Stop playback and turn off Auto Key and Set Key first")
    hold = _mx.theHold
    if (hold.Holding() or hold.IsSuspended() or hold.SuperLevel()
            or hold.RestoreOrRedoing() or hold.getMaxUndoLevels() < 1):
        raise ValueError("Undo unavailable or another edit is in progress")
    pos = _max_static_position(n)
    unit = _max_units()
    before = _max_point(_mx.getNodeTM(n).row4)
    if _max_point(pos.value) != before:
        raise ValueError("Position controller is not in world space")
    target = _mx.Point3(*(v + d * unit for v, d in zip(before, delta_mm)))
    # pymxs.undo rolls back AND may consume the exception; propagate it explicitly.
    error = None
    try:
        with pymxs.undo(True, "Spatial Review: Translate"):
            try:
                with pymxs.animate(False):
                    pos.value = target
                after = _max_point(_mx.getNodeTM(n).row4)
                actual = [(a - b) / unit for a, b in zip(after, before)]
                if (_max_selected().handle != n.handle or _max_units() != unit
                        or math.dist(actual, delta_mm) > min(0.01, math.hypot(*delta_mm) / 100)):
                    raise ValueError("Selection, units or world displacement mismatch")
                _max_static_position(n)
            except Exception as exc:
                error = exc
                raise
    except Exception as exc:
        error = exc
    if error is not None:
        # Never issue a blind global undo: it could undo a user's earlier edit.
        if not _mx.isValidNode(n) or _max_point(_mx.getNodeTM(n).row4) != before:
            raise RuntimeError("Rollback unverified; inspect the copy before continuing") from error
        raise RuntimeError("Movement cancelled: " + str(error)) from error


def schedule(tick):
    app = _max_app()
    key = "_spatial_review_max_timer"
    if getattr(builtins, key, None) is not None:
        raise RuntimeError("A Max review session is already running")
    scene = scene_key()
    if not scene:
        raise ValueError("Save a separate review copy first")
    timer = _Qt.QTimer(app)
    timer.setSingleShot(True)  # No recursive ticks in a nested event loop.
    callback_id = _mx.Name("SpatialReviewMax_" + str(id(timer)))
    closed = False

    def stop():
        nonlocal closed
        if closed:
            return
        closed = True
        timer.stop()
        try:
            _mx.callbacks.removeScripts(id=callback_id)
        except Exception as exc:
            print("Spatial Review callback cleanup:", exc)
        try:
            app.aboutToQuit.disconnect(stop)
        except (RuntimeError, TypeError):
            pass
        timer.deleteLater()
        if getattr(builtins, key, None) is timer:
            delattr(builtins, key)
        close = getattr(tick, "on_stop", None)
        if close is not None:
            close()

    def pulse():
        if closed:
            return
        try:
            if scene_key() != scene or not tick():
                stop()
            elif not closed:
                timer.start(500)
        except Exception as exc:
            stop()
            print("Spatial Review stopped:", exc)

    setattr(builtins, key, timer)
    try:
        timer.timeout.connect(pulse)
        app.aboutToQuit.connect(stop)
        for event in ("filePreOpen", "systemPreNew", "systemPreReset",
                      "postSceneReset", "preSystemShutdown"):
            _mx.callbacks.addScript(_mx.Name(event), stop, id=callback_id, persistent=False)
        timer.start(500)
    except Exception:
        stop()
        raise
    return stop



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
