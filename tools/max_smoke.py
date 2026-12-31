"""Native integration fixture, only for a fresh, owned design_studio Max batch.
Review with the bundled live/ sources, then use a .ms whose body is:
( python.ExecuteFile @"ABSOLUTE_PATH_TO_THIS_FILE" )
Check BOTH job_result and the final "pass" in interactive-smoke.jsonl. Reopen
scene.max separately for delivery review, not inside the working session.
No user window, existing project, simulated clicks or global startup changes.
"""
def schedule(source):
    import builtins
    import json
    import os
    from pathlib import Path
    import shutil
    import time
    import traceback
    import sys

    from PySide2.QtCore import QTimer
    from pymxs import runtime as rt

    out = Path(os.environ["STUDIO_MAX_DIR"]).resolve(strict=True)
    pid = os.getpid()

    def blank_job():
        if (Path(rt.STUDIO_DIR).resolve() != out or int((out / "_owner.txt").read_text()) != pid
                or not os.environ.get("STUDIO_MAX_JOB") or rt.maxFileName or len(rt.objects)):
            raise RuntimeError("Requires an owned, blank test process")

    blank_job()
    live = Path(source).resolve().parents[1] / "live"
    log = out / "interactive-smoke.jsonl"
    with log.open("x"):
        pass

    def record(event, **values):
        with log.open("a", encoding="utf-8") as stream:
            print(json.dumps(dict(event=event, pid=pid, **values)), file=stream)

    def smoke():
        blank_job()
        sys.path.insert(0, str(live))
        panel = None
        try:
            import drs_transport as t
            from drs_panel import connect
            import drs_geometry as geo
            from drs_max import save_new
            copy = save_new(out / "demo.sr-edit.max", switch=True)
            panel = connect()
            assert panel.isVisible() and getattr(builtins, "_drs_interactive_panel") is panel
            s = panel.session
            sid = s.host.session
            assert t.status(sid)["mode"] == "read-only"
            # Test fixture on an empty disposable scene. Never authorize a discovered session.
            s.grant([], True)
            panel.publish()
            record("ready", session=sid, units=s.unit, path=str(s.path))

            def command(action, key, data, ok=True):
                before = time.perf_counter()
                args = dict(key=key, revision=s.revision, payload=data)
                t.submit(sid, action, **args)
                panel.pulse()  # Real dispatch and viewport redraw, without the idle timer wait.
                result = t.result(sid, key)
                duration = time.perf_counter() - before
                assert result["ok"] == ok, result
                assert s.scene.path() == copy and t.status(sid)["pid"] == pid
                assert t.submit(sid, action, **args) == key and not s.host.pending()
                record(key, ms=round(duration * 1000, 2), revision=s.revision,
                       bytes=(s.host.folder / ("result-" + key + ".json")).stat().st_size)
                return result

            created = command("apply", "create", dict(expected={}, ops=[
                dict(op="box", name="Panel", size_mm=[600, 40, 200], position_mm=[0, 0, 0]),
                dict(op="mesh", name="Triangle", vertices_mm=[[0, 0, 0], [1, 0, 0], [0, 0, 1]],
                     faces=[[1, 2, 3]], position_mm=[0, -40, 0])]))
            handles = created["created"]
            assert len(handles) == 2
            assert rt.getFaceSmoothGroup(rt.maxOps.getNodeByHandle(handles[1]).mesh, 1) == 0

            def edit(key, rows, ops, ok=True):
                expected = {str(r["handle"]): r["fingerprint"] for r in rows}
                return command("apply", key, dict(expected=expected, ops=ops), ok)

            rows = edit("finish", created["after"], [
                dict(op="resize_box", handles=handles[:1], size_mm=[600, 40, 210]),
                dict(op="material", handles=handles, name="Sand", rgb=[198, 162, 127])])["after"]
            move = dict(op="move", handles=handles, delta_mm=[0, 0, 10])
            start = time.perf_counter()
            cpu = time.process_time()
            for i in range(10):
                rows = edit("step-%02d" % i, rows, [move])["after"]
                assert all(abs(r["position_mm"][2] - 10 * (i + 1)) < .01 for r in rows)
            record("ten-edits", elapsed=time.perf_counter() - start, cpu=time.process_time() - cpu)
            s.pause()
            box = rt.maxOps.getNodeByHandle(handles[0])
            box.pos = rt.Point3(0, 0, 115 * s.unit["system_units_per_mm"])
            s.pause()
            panel.publish()
            edit("stale", rows, [move], False)
            rows = command("inspect", "read", dict(handles=handles))["objects"]
            assert abs(rows[0]["position_mm"][2] - 115) < .01
            edit("after-manual", rows, [move])
            rt.execute("max undo")  # Only in this owned fixture, immediately after our last edit.
            assert geo.inspect_scene(handles)["objects"] == rows
            version = command("checkpoint", "save", {})["path"]
            assert Path(version).is_file() and Path(s.backup).is_file()
            assert Path(command("screenshot", "preview", {})["path"]).is_file()
            with Path(version).open("rb") as src, (out / "scene.max").open("xb") as dst:
                shutil.copyfileobj(src, dst)
            panel.close()
            assert not t.status(sid)["online"] and len(rt.objects) == 2
            assert s.scene.path() == copy
            read = geo.inspect_scene(handles)["objects"]
            assert all(r["material"] == "Sand" for r in read)
            assert abs(read[0]["box_mm"][2] - 210) < .01
            assert abs(read[0]["position_mm"][2] - 115) < .01
            record("pass", completed=s.completed, objects=len(read))
        except Exception:
            record("failed", trace=traceback.format_exc())
        finally:
            if panel is not None and not panel.stopped:
                panel.close()
            sys.path.remove(str(live))

    # Max can suspend undo during -U startup; don't disable the edit guard.
    QTimer.singleShot(350, smoke)


schedule(__file__)
