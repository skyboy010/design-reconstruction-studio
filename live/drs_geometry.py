"""Bounded, main-thread 3ds Max edits. No file access, script evaluation or UI commands."""
import hashlib
import json
import math
from itertools import islice

import pymxs
from pymxs import runtime as rt


def units():
    scale = float(rt.units.decodeValue("1mm"))
    if not math.isfinite(scale) or scale <= 0:
        raise ValueError("Invalid system units")
    return dict(system_units_per_mm=scale, mm_per_unit=1 / scale,
                system_type=str(rt.units.SystemType), system_scale=float(rt.units.SystemScale))


def _xyz(p, unit=1):
    result = [float(v) / unit for v in (p.x, p.y, p.z)]
    if not all(map(math.isfinite, result)):
        raise ValueError("Invalid scene coordinates")
    return result


def _handle(node):
    return int(node.inode.handle)  # A base object can have its own 'handle' property.


def _node(handle):
    n = rt.maxOps.getNodeByHandle(handle)
    if n is None or not rt.isValidNode(n) or _handle(n) != handle:
        raise ValueError("Node no longer exists: %s" % handle)
    return n


def _handles(items):
    if (not isinstance(items, list) or not 1 <= len(items) <= 128 or
            any(type(h) is not int or not 0 < h < 2**32 for h in items) or
            len(set(items)) != len(items)):
        raise ValueError("Expected 1..128 distinct positive integer node handles")
    return items


def _snapshot(n, unit):
    tm = rt.getNodeTM(n)
    low, high = rt.nodeGetBoundingBox(n, rt.Matrix3(1))
    material = n.material
    base = n.baseObject
    row = dict(handle=_handle(n), name=str(n.name), layer=str(n.layer.name),
               parent=_handle(n.parent) if n.parent is not None else None,
               children=len(n.children), object_class=str(rt.classOf(base)),
               position_mm=_xyz(tm.row4, unit), bounds_mm=[_xyz(low, unit), _xyz(high, unit)],
               size_mm=_xyz(high - low, unit),
               basis=[_xyz(tm.row1), _xyz(tm.row2), _xyz(tm.row3)],
               hidden=bool(n.isHidden), frozen=bool(n.isFrozen),
               modifiers=[str(rt.classOf(mod)) for mod in n.modifiers],
               material=None if material is None else str(material.name))
    if rt.classOf(base) == rt.Box:
        row["box_mm"] = [float(v) / unit for v in (base.width, base.length, base.height)]
    if material is not None and rt.classOf(material) == rt.StandardMaterial:
        color = material.diffuse
        row["rgb"] = [float(v) for v in (color.r, color.g, color.b)]
    # Hash identities as well as values: delete/recreate, material swaps, and
    # replacement of a base with the same bounds must invalidate an old read.
    identities = [int(rt.getHandleByAnim(item)) for item in (n, base, material) if item is not None]
    data = json.dumps([row, unit, identities], sort_keys=True, allow_nan=False)
    row["fingerprint"] = hashlib.sha256(data.encode("utf-8")).hexdigest()
    return row


def inspect_scene(handles=None, selected=False, offset=0, limit=100):
    if (type(selected) is not bool or (selected and handles is not None) or
            type(offset) is not int or offset < 0 or offset > 2**31 - 1 or
            type(limit) is not int or not 1 <= limit <= 128):
        raise ValueError("Choose handles or selected; use offset >= 0 and limit 1..128")
    info = units()
    if handles is None:
        group = rt.selection if selected else rt.objects
        page = islice(group, offset, offset + limit)
    else:
        group = _handles(handles)
        page = map(_node, group[offset:offset + limit])
    return dict(objects=[_snapshot(n, info["system_units_per_mm"]) for n in page],
                offset=offset, total=len(group), units=info)


_FIELDS = {
    "move": {"handles", "delta_mm"},
    "resize_box": {"handles", "size_mm"},
    "material": {"handles", "name", "rgb"},
    "box": {"name", "size_mm", "position_mm"},
    "mesh": {"name", "vertices_mm", "faces", "position_mm"},
}


def _vec(value):
    if (not isinstance(value, list) or len(value) != 3 or
            any(type(v) not in (int, float) or not -1e6 <= v <= 1e6 for v in value)):
        raise ValueError("Expected three finite millimetre values within +/- 1,000,000")


def _validate(ops, allowed, can_create):
    if not isinstance(ops, list) or not 1 <= len(ops) <= 32:
        raise ValueError("Expected 1..32 operations")
    targets = []
    nv = nf = 0
    for item in ops:
        op = item.get("op") if isinstance(item, dict) else None
        if not isinstance(op, str) or op not in _FIELDS or item.keys() != _FIELDS[op] | {"op"}:
            raise ValueError("Unknown operation or invalid fields")
        if "handles" in item:
            targets.extend(_handles(item["handles"]))
            if len(targets) > 128 or any(h not in allowed for h in targets):
                raise ValueError("Out of scope or more than 128 targets")
        elif can_create is not True:
            raise ValueError("Creation was not authorized in Max")
        if "name" in item:
            name = item["name"]
            if not isinstance(name, str) or not 1 <= len(name) <= 100 or not name.strip() or not name.isprintable():
                raise ValueError("Expected a printable 1..100 character name")
        for key in ("position_mm", "size_mm", "delta_mm"):
            if key in item:
                _vec(item[key])
        if "size_mm" in item and min(item["size_mm"]) <= 0:
            raise ValueError("Dimensions must be positive")
        if op == "move" and not any(item["delta_mm"]):
            raise ValueError("Empty movement")
        if op == "material":
            rgb = item["rgb"]
            if (not isinstance(rgb, list) or len(rgb) != 3 or
                    any(type(v) is not int or not 0 <= v <= 255 for v in rgb)):
                raise ValueError("RGB requires three integers in 0..255")
        if op == "mesh":
            vertices, faces = item["vertices_mm"], item["faces"]
            if not isinstance(vertices, list) or not isinstance(faces, list) or not faces:
                raise ValueError("Expected vertices_mm and triangular faces")
            nv += len(vertices)
            nf += len(faces)
            if nv > 4096 or nf > 8192:
                raise ValueError("Split the edit: at most 4096 vertices / 8192 faces")
            for v in vertices:
                _vec(v)
            for face in faces:
                if (not isinstance(face, list) or len(face) != 3 or
                        any(type(i) is not int or not 1 <= i <= len(vertices) for i in face)
                        or len(set(face)) != 3):
                    raise ValueError("Faces use three distinct one-based vertex indices")
                a, b, c = (vertices[i - 1] for i in face)
                u, v = ([p - q for p, q in zip(end, a)] for end in (b, c))
                if not any(u[i] * v[i-1] != u[i-1] * v[i] for i in range(3)):
                    raise ValueError("Degenerate triangle")
    return list(dict.fromkeys(targets))


def _ready():
    if (rt.animButtonState or rt.animateMode or rt.maxOps.setKeyMode or
            rt.isAnimPlaying() or rt.subObjectLevel):
        raise ValueError("Stop playback, Auto Key, Set Key and sub-object editing")
    hold = rt.theHold
    if (hold.Holding() or hold.IsSuspended() or hold.SuperLevel() or
            hold.RestoreOrRedoing() or hold.getMaxUndoLevels() < 1):
        raise ValueError("Undo unavailable or an edit is in progress")


def _static_position(n):
    # As in max_session.py, whitelist exact classes and default PRS tracks.
    supported = ("Box", "Sphere", "Cylinder", "Cone", "Torus", "Plane", "Teapot",
                 "GeoSphere", "Tube", "Pyramid", "Editable_Mesh", "Editable_Poly")
    if (not any(rt.classOf(n.baseObject) == getattr(rt, cls, None) for cls in supported)
            or n.isAnimated or n.isSceneXRefNode or n.isFrozen or n.isHidden
            or n.parent is not None or len(n.children) or len(n.modifiers)
            or rt.isGroupHead(n) or rt.isGroupMember(n) or not rt.getTransformLockFlags(n).isEmpty):
        raise ValueError("Requires standalone visible unlocked static geometry: %s" % _handle(n))

    def independent(obj):
        if any(_handle(other) != _handle(n) for other in rt.refs.dependentNodes(obj)):
            raise ValueError("Instanced or dependent node: %s" % _handle(n))

    independent(n)
    independent(n.baseObject)
    for i in range(1, n.baseObject.numSubs + 1):
        ctrl = rt.getSubAnim(n.baseObject, i).controller
        if ctrl is not None:
            # Even an unanimated Editable Mesh has a point-controller container.
            # Permit only the empty built-in container, not vertex animation.
            empty_points = (rt.classOf(n.baseObject) == rt.Editable_Mesh
                            and rt.classOf(ctrl) == rt.Point_Controller_Container
                            and ctrl.numSubs == 0)
            if (not empty_points and rt.classOf(ctrl) not in (rt.Bezier_Float, rt.Linear_Float)
                    or rt.numKeys(ctrl) != 0):
                raise ValueError("Non-static geometry controller")
            independent(ctrl)
    seen = set()

    def check(owner, i, kind, leaf=False):
        ctrl = rt.getSubAnim(owner, i).controller
        if ctrl is None or rt.classOf(ctrl) != kind:
            raise ValueError("Only default static PRS controllers are supported")
        key = rt.getHandleByAnim(ctrl)
        if key in seen or (leaf and rt.numKeys(ctrl) != 0):
            raise ValueError("Instanced or keyed transform track")
        seen.add(key)
        independent(ctrl)
        return ctrl

    prs = check(n, 3, rt.PRS)
    pos = check(prs, 1, rt.Position_XYZ)
    rot = check(prs, 2, rt.Euler_XYZ)
    check(prs, 3, rt.Bezier_Scale, True)
    for ctrl in (pos, rot):
        for axis in (1, 2, 3):
            check(ctrl, axis, rt.Bezier_Float, True)
    if _xyz(pos.value) != _xyz(rt.getNodeTM(n).row4):
        raise ValueError("Position controller is not world-aligned")
    return pos


def _check(actual, requested):
    if math.dist(actual, requested) > min(0.01, math.hypot(*requested) * 0.01):
        raise ValueError("Native readback differs from request (check scale/precision)")


def _create(item, unit):
    def point(v):
        return rt.Point3(*(x * unit for x in v))

    if item["op"] == "box":
        w, d, h = (x * unit for x in item["size_mm"])
        node = rt.Box(name=item["name"], width=w, length=d, height=h)
    else:
        node = rt.mesh(name=item["name"], vertices=[point(v) for v in item["vertices_mm"]],
                       faces=[rt.Point3(*f) for f in item["faces"]])
        tri = node.mesh
        if tri.numverts != len(item["vertices_mm"]) or tri.numfaces != len(item["faces"]):
            raise ValueError("Mesh topology mismatch")
        for i in range(1, tri.numfaces + 1):
            rt.setFaceSmoothGroup(tri, i, 0)
        node.mesh = tri
        rt.update(node)
    _static_position(node).value = point(item["position_mm"])
    _check(_xyz(rt.getNodeTM(node).row4, unit), item["position_mm"])
    if item["op"] == "box":
        _check(_snapshot(node, unit)["box_mm"], item["size_mm"])
    return _handle(node)


def _edit(item, nodes, positions, unit):
    op = item["op"]
    if op == "material":
        # Allocate a fresh material; never edit a shared map or material in place.
        mat = rt.StandardMaterial(name=item["name"], diffuse=rt.Color(*item["rgb"]))
    for h in item["handles"]:
        n = nodes[h]
        if op == "move":
            start = _xyz(rt.getNodeTM(n).row4)
            delta = item["delta_mm"]
            positions[h].value = rt.Point3(*(s + d * unit for s, d in zip(start, delta)))
            end = _xyz(rt.getNodeTM(n).row4)
            _check([(b - a) / unit for a, b in zip(start, end)], delta)
        elif op == "resize_box":
            n.width, n.length, n.height = (x * unit for x in item["size_mm"])
            _check(_snapshot(n, unit)["box_mm"], item["size_mm"])
        elif op == "material":
            n.material = mat
            if rt.getHandleByAnim(n.material) != rt.getHandleByAnim(mat):
                raise ValueError("Material assignment failed")


def _summary(rows):
    keys = ("handle", "name", "position_mm", "bounds_mm", "box_mm", "material", "rgb", "fingerprint")
    return [{key: row[key] for key in keys if key in row} for row in rows]


def apply(ops, expected, allowed, can_create, label):
    """One main-thread command = one native undo record. Never blindly undo prior work."""
    targets = _validate(ops, allowed, can_create)
    if not isinstance(expected, dict) or any(str(h) not in expected for h in targets):
        raise ValueError("Read the fingerprints of all targets first")
    _ready()
    info = units()
    unit = info["system_units_per_mm"]
    nodes = {h: _node(h) for h in targets}
    before = [_snapshot(n, unit) for n in nodes.values()]
    for row in before:
        if expected[str(row["handle"])] != row["fingerprint"]:
            raise ValueError("Stale target %s; inspect again" % row["handle"])
    positions = {h: _static_position(n) for h, n in nodes.items()}
    for item in ops:
        if item["op"] == "resize_box" and any(rt.classOf(nodes[h].baseObject) != rt.Box
                                               for h in item["handles"]):
            raise ValueError("resize_box targets must be native boxes")

    def selection():
        return [_handle(n) for n in rt.selection]

    count, selected = len(rt.objects), selection()
    created = []
    error = None
    try:
        with pymxs.undo(True, label):
            try:
                with pymxs.animate(False):
                    for item in ops:
                        if "handles" in item:
                            _edit(item, nodes, positions, unit)
                        else:
                            created.append(_create(item, unit))
                if units() != info or len(rt.objects) != count + len(created) or selection() != selected:
                    raise ValueError("Units, node count or selection changed unexpectedly")
                after = [_snapshot(_node(h), unit) for h in targets + created]
            except Exception as exc:
                error = exc  # pymxs.undo may suppress the error after native rollback.
                raise
    except Exception as exc:
        error = exc
    if error is not None:
        try:
            restored = (units() == info and len(rt.objects) == count and selection() == selected
                        and all(rt.maxOps.getNodeByHandle(h) is None for h in created)
                        and [_snapshot(_node(h), unit) for h in targets] == before)
        except Exception:
            restored = False
        if not restored:
            raise RuntimeError("Rollback unverified; inspect the working copy before continuing") from error
        raise ValueError("Edit cancelled: %s" % error) from error
    return dict(changed=targets, created=created, before=_summary(before), after=_summary(after))
