"""Audit a reconstruction plan, then its native readback and independent view records."""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

# Python -I ignores the script's directory. Only import our installed sibling.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from compare_readback import compare, finite, index

DIMS = ("width", "depth", "height")
VISUAL_FIELDS = ("camera", "shape", "surface", "placement")


def nonempty(s):
    return isinstance(s, str) and bool(s.strip())


def strings(seq):
    return isinstance(seq, list) and bool(seq) and all(map(nonempty, seq))


def valid(n, minimum=0):
    return finite(n) and n >= minimum


def load(path):
    raw = path.read_bytes()
    obj = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(obj, dict):
        raise ValueError(f"Expected a JSON object: {path.name}")
    return obj, hashlib.sha256(raw).hexdigest()


def preflight(plan, objects, sources, views, add):
    p = plan["project"]
    if p.get("canonical_units") != "mm":
        raise ValueError("Convert to mm first")
    if not objects:
        add("PROJECT", "scope", "先登记要核对的对象 ID。")
    for field in ("id", "revision", "target_application"):
        if not nonempty(p.get(field)):
            add("PROJECT", field, "填写项目标识、制作版和实际目标宿主。")
    cs = p.get("coordinate_system", {})
    if (not all(nonempty(cs.get(k)) for k in ("origin", "x_axis", "y_axis", "z_axis"))
            or cs.get("handedness") not in ("right", "left") or cs.get("rotation_unit") != "degrees"):
        add("PROJECT", "datum", "锁定世界原点、XYZ 轴、左右手系和角度单位 degrees。")
    cal = p.get("calibration", {})
    source = sources.get(cal.get("source"), {})
    if "BASE_GEOMETRY" not in source.get("roles", []) or not nonempty(source.get("path")):
        add("PROJECT", "calibration.source", "指定有路径的目标底图 BASE_GEOMETRY，不能用软装照片定标。")
    controls = cal.get("controls", [])
    labels = set()
    tol = cal.get("tolerance_mm")
    if not valid(tol):
        add("PROJECT", "calibration.tolerance_mm", "按测量精度指定标尺复核容差。")
    for row in controls:
        name = row.get("label")
        ref, seen = row.get("reference_mm"), row.get("observed_mm")
        if not nonempty(name) or not all(finite(x) and x > 0 for x in (ref, seen)):
            add("PROJECT", "control", "登记控制段名称、可靠标注与换算后的复测长度。")
            continue
        labels.add(name.strip())
        if valid(tol) and abs(seen - ref) > tol + 1e-7:
            add("PROJECT", "control." + name, "重做单位或底图比例校准，勿缩放单件补偿。",
                "FIX", expected=ref, observed=seen, delta_mm=seen-ref)
    if len(labels) < 2:
        add("PROJECT", "controls", "补两条不同控制段，优先互相垂直，一条定标一条独立复测。")

    for key, obj in objects.items():
        refs = obj.get("source_refs", [])
        if not strings(refs) or any(not nonempty(sources.get(r, {}).get("path")) for r in refs):
            add(key, "source_refs", "补登记来源和文件路径。")
        if obj.get("fidelity", p.get("fidelity", "strict")) not in ("strict", "adapt", "style"):
            add(key, "fidelity", "明确还原要求 strict、adapt 或 style。")
        if not strings(obj.get("visible_features")):
            add(key, "visible_features", "列出可判错的轮廓、分件、表面特征；不能只填类别或型号。")
        if not nonempty(obj.get("model_id")):
            parts = obj.get("required_parts", {})
            if not parts or not all(nonempty(k) and type(v) is int and v > 0 for k, v in parts.items()):
                add(key, "required_parts", "按参考拆件计数；整件建模也登记一个主体。")
            if not strings(obj.get("material_ids")):
                add(key, "material_ids", "登记目标材质槽，并另核纹理方向和尺度。")
        requested = obj.get("source_view_refs", [])
        if not strings(requested) or len(set(requested)) != len(requested):
            add(key, "source_view_refs", "绑定该件的唯一视图 ID 列表。")
        else:
            for vid in requested:
                view = views.get(vid, {})
                sid = view.get("source")
                if sid not in sources or sid not in refs or not nonempty(view.get("locator")):
                    add(key, "view." + vid, "补物件对应来源及裁片、页码或时码。")
        if obj.get("unknown_features"):
            add(key, "unknown_features", "补证或明确缩小验收范围，不将遮挡面视为已还原。",
                observed=obj["unknown_features"])
        for dim in DIMS:
            field = "size." + dim
            value = obj.get("dimensions_mm", {}).get(dim)
            ev = obj.get("provenance", {}).get(field, {})
            if not finite(value) or value <= 0:
                add(key, field, "补目标局部尺寸 mm；不确定时保留未知，不要填零。")
            if (ev.get("class") not in ("MEASURED", "DERIVED")
                    or ev.get("source") not in sources or ev.get("source") not in refs
                    or not nonempty(ev.get("note"))):
                add(key, "provenance." + field, "补可靠尺寸来源和标注位置或推导过程；估计仍待核。",
                    observed=ev)
        for field in ("position", "rotation"):
            values = obj.get("transform_mm_deg", {}).get(field, [])
            if not isinstance(values, list) or len(values) != 3 or not all(map(finite, values)):
                add(key, field, "记录同一世界枢轴的 XYZ 三元组。")
        for field in ("tolerance_mm", "tolerance_deg"):
            if not valid(obj.get(field, p.get(field))):
                add(key, field, "按证据精度设定非负容差。")


def bounds(obj):
    """Read a right-angle, upright box in world mm; never infer a missing pivot."""
    if obj.get("pivot") != "bottom_center":
        return None
    t = obj.get("transform_mm_deg", {})
    pos, rot = t.get("position", []), t.get("rotation", [])
    size = [obj.get("dimensions_mm", {}).get(k) for k in DIMS]
    if (len(pos) != 3 or len(rot) != 3 or not all(map(finite, [*pos, *rot, *size]))
            or min(size) <= 0):
        return None
    rx, ry, rz = rot
    if any(abs(math.remainder(v, step)) > 1e-6 for v, step in zip(rot, (360, 360, 90))):
        return None
    x, y, z = pos
    w, d, h = size
    if round(rz / 90) % 2:
        w, d = d, w
    return ((x-w/2, x+w/2), (y-d/2, y+d/2), (z, z+h))


def check_pairs(p, objects, observed, add):
    result = []
    pairs = p.get("clearances", [])
    if len(objects) > 1 and not pairs:
        add("PROJECT", "clearances", "列出须筛查的相邻件对及最小水平净距。")
    seen = set()
    for pair in pairs:
        a, b, limit = (pair.get(k) for k in ("a", "b", "min_mm"))
        identity = frozenset((a, b))
        if a == b or a not in objects or b not in objects or not valid(limit) or identity in seen:
            raise ValueError("Invalid or duplicate clearance pair")
        seen.add(identity)
        row = dict(a=a, b=b, min_mm=limit, status="UNVERIFIED")
        result.append(row)
        if any(objects[k].get("pivot") != "bottom_center" for k in (a, b)):
            add(a, "pivot", "先确认两件的底面中心与实际包围盒对齐。", neighbor=b)
            continue
        if observed is None:
            row["status"] = "PLANNED"
            continue
        left, right = (bounds(observed.get(k, {})) for k in (a, b))
        if left is None or right is None:
            add(a, "bounds", "枢轴、尺寸或角度不适用；改用宿主评估网格复测。", neighbor=b)
            continue
        gaps = [max(lo1, lo2) - min(hi1, hi2) for (lo1, hi1), (lo2, hi2) in zip(left, right)]
        row["signed_axis_gaps_mm"] = gaps
        if gaps[2] >= -1e-7:
            add(a, "height_band", "无共同高度区间，不能据此确认水平通行净空。", neighbor=b)
            continue
        dist = math.hypot(max(0, gaps[0]), max(0, gaps[1]))
        row["horizontal_mm"] = dist
        if max(gaps) < -1e-7:
            row["status"] = "POSSIBLE_INTERSECTION"
        elif dist + 1e-7 < limit:
            row["status"] = "POSSIBLE_SHORTFALL"
        else:
            row["status"] = "BOX_SCREEN_CLEAR"
            continue
        add(a, "clearance", "用实际网格复测两件边界与通道，先排除包围盒误报。", neighbor=b,
            expected=limit, observed=dist, reason=row["status"])
    return result


def checked_image(root, record):
    # Explicit flat proof directory only; no path traversal or URLs from review records.
    name = record.get("file")
    if (not nonempty(name) or any(c in name for c in "/\\:")
            or name in (".", "..") or Path(name).suffix.lower() not in (".jpg", ".jpeg", ".png")):
        return False
    path = root / name
    if path.is_symlink() or not path.is_file() or path.resolve().parent != root:
        return False
    with path.open("rb") as f:
        head = f.read(24)
        if len(head) != 24:
            return False
        f.seek(-12, 2)
        tail = f.read(12)
        if path.suffix.lower() == ".png":
            if (head[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                    or min(int.from_bytes(head[i:i+4], "big") for i in (16, 20)) <= 0
                    or tail != b"\x00\x00\x00\x00IEND\xaeB`\x82"):
                return False
        elif not (head.startswith(b"\xff\xd8\xff") and tail.endswith(b"\xff\xd9")):
            return False
        f.seek(0)
        return hashlib.file_digest(f, "sha256").hexdigest() == record.get("sha256")


def check_visual(p, objects, visual, hashes, root, add):
    expected = {(k, v) for k, o in objects.items() for v in o.get("source_view_refs", [])}
    if visual is None:
        add("PROJECT", "visual", "提交本版同机位对照图、逐视图记录和复核人。")
        return
    binding = dict(project_id=p["id"], revision=p["revision"],
                   target_sha256=hashes["target"], readback_sha256=hashes["readback"])
    if any(visual.get(k) != v for k, v in binding.items()):
        add("PROJECT", "visual.binding", "资料不属于本版目标和回读，重新对照并签收。")
        return
    if not nonempty(visual.get("reviewer")):
        add("PROJECT", "reviewer", "记录实际复核人。")
    seen = set()
    for row in visual.get("reviews", []):
        key, vid = row["id"], row["view"]
        if (key, vid) not in expected or (key, vid) in seen:
            raise ValueError("Unexpected or duplicate object/view review")
        seen.add((key, vid))
        ref, preview = row.get("reference", {}), row.get("preview", {})
        if (not checked_image(root, ref) or not checked_image(root, preview)
                or ref.get("sha256") == preview.get("sha256")):
            add(key, "visual.files", "补可读取、不同且哈希匹配的参考和预览 PNG/JPEG。", view=vid)
        for field in VISUAL_FIELDS:
            item = row.get(field, {})
            if item.get("result") != "MATCH" or not nonempty(item.get("note")):
                fail = item.get("result") == "DIFFERENT"
                add(key, "visual." + field, "按本视图差异局部返修。" if fail else "补充逐项观察依据。",
                    "FIX" if fail else "REVIEW", view=vid, observed=item)
    for key, vid in sorted(expected - seen):
        add(key, "visual.missing", "补该物件指定机位的复核记录。", view=vid)


def review(target, readback=None, visual=None, evidence_dir=None):
    plan, digest = load(target)
    p = plan["project"]
    hashes = {"target": digest}
    objects = index(plan["objects"], "objects")
    sources = index(plan["sources"], "sources")
    views = index(plan.get("views", []), "views")
    actions = []

    def add(key, field, action, severity="REVIEW", **detail):
        actions.append(dict(id=key, field=field, severity=severity, action=action, **detail))

    preflight(plan, objects, sources, views, add)
    report = dict(project_id=p.get("id"), revision=p.get("revision"), input_sha256=hashes,
                  scope_count=len(objects), actions=actions, final_acceptance=False,
                  limitation="只核登记对象、指定件对与复核记录；不验证宿主回执真伪、像素内容或实际网格。")
    observed = None
    if readback:
        actual, hashes["readback"] = load(readback)
        numeric = compare(plan, actual)
        report["numeric_status"] = numeric["status"]
        report["native_file"] = numeric["native_file"]
        observed = index(actual["objects"], "readback")
        for issue in numeric["issues"]:
            field = issue["field"]
            action = "查对目标及回读依据。"
            if issue["severity"] == "FIX":
                action = ("修正该件局部尺寸并复测。" if field.startswith("size.") else
                          "复核该件世界枢轴与朝向。" if field.startswith(("position.", "rotation.")) else
                          "按锁定目标修正此项，另存后重开复测。")
            actions.append(dict(**issue, action=action))
        record = None
        if visual:
            record, hashes["visual"] = load(visual)
        check_visual(p, objects, record, hashes, evidence_dir, add)
    report["pairs"] = check_pairs(p, objects, observed, add)
    status = "CHECKS_CLEAR" if readback else "PREFLIGHT_CLEAR"
    if actions:
        status = "REVISE" if any(a["severity"] == "FIX" for a in actions) else "INCOMPLETE"
    report["status"] = status
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("target", type=Path)
    ap.add_argument("readback", type=Path, nargs="?")
    ap.add_argument("--visual", type=Path)
    ap.add_argument("--evidence-dir", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    if bool(a.visual) != bool(a.evidence_dir) or (a.visual and not a.readback):
        ap.error("--visual requires READBACK and --evidence-dir together")
    try:
        root = a.evidence_dir.resolve(strict=True) if a.evidence_dir else None
        if root and not root.is_dir():
            raise ValueError("Evidence root must be a directory")
        result = review(a.target, a.readback, a.visual, root)
        data = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
        if a.out:
            with a.out.open("x", encoding="utf-8") as dst:
                dst.write(data + "\n")
            print(result["status"], "actions:", len(result["actions"]), a.out.resolve())
        else:
            print(data)
        return {"REVISE": 1, "INCOMPLETE": 3}.get(result["status"], 0)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, ArithmeticError) as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    raise SystemExit(main())
