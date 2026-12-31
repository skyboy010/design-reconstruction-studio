"""Native Max 2024 bindings. Called only from Max's Qt UI thread."""
import os
from pathlib import Path
import secrets
import time

from pymxs import runtime as rt

import drs_geometry as geometry
from drs_session import local_path


def save_new(path, *, switch):
    # saveMaxFile itself silently overwrites files. Reserve a new name exclusively.
    with path.open("xb"):
        pass
    ok = rt.saveMaxFile(str(path), quiet=True, useNewFile=switch, clearNeedSaveFlag=switch)
    if not ok or path.stat().st_size == 0:
        raise RuntimeError("Max failed to save a new copy: " + str(path))
    return path


def prepare_scene():
    if int(rt.maxVersion()[0]) != 26000:
        raise ValueError("Only 3ds Max 2024 is supported")
    requested = os.environ.pop("DRS_NEW_COPY", None)
    if requested is not None:
        if rt.maxFileName or len(rt.objects):
            raise ValueError("Startup scene is not empty; nothing was saved")
        dest = local_path(requested, new=True)
        save_new(dest, switch=True)
        if MaxScene.path() != dest:
            raise ValueError("Unexpected startup path; not connecting")
    return local_path(MaxScene.path())


class MaxScene:
    version = "3ds Max 2024"
    units = staticmethod(geometry.units)
    inspect_scene = staticmethod(geometry.inspect_scene)
    apply = staticmethod(geometry.apply)

    @staticmethod
    def path():
        if not rt.maxFilePath or not rt.maxFileName:
            return Path()
        return Path(rt.maxFilePath) / rt.maxFileName

    @staticmethod
    def selection():
        return [int(node.inode.handle) for node in rt.selection]

    @staticmethod
    def identity(handle):
        node = rt.maxOps.getNodeByHandle(handle)
        if node is None or not rt.isValidNode(node):
            raise ValueError("Missing node: " + str(handle))
        return int(rt.getHandleByAnim(node))

    def matches(self, handle, expected):
        try:
            return self.identity(handle) == expected
        except ValueError:
            return False

    @staticmethod
    def redraw():
        rt.completeRedraw()

    def save_copy(self, kind):
        src = local_path(self.path())
        tag = time.strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(5)
        dest = src.with_name(f"{src.stem}.{kind}-{tag}.max")
        save_new(dest, switch=False)
        if self.path() != src:
            raise RuntimeError("Unexpected change of active scene; reconnect")
        return dest

    @staticmethod
    def capture(folder):
        path = folder / ("viewport-" + secrets.token_hex(12) + ".png")
        image = rt.gw.getViewportDib()
        try:
            image.filename = str(path)
            rt.save(image)
        finally:
            rt.close(image)
        if not path.is_file() or not path.stat().st_size:
            raise ValueError("Viewport preview not available")
        return path

    def undo_if_top(self, label, after):
        geometry._ready()
        get_names = getattr(rt.theHold, "getUndoNames", None)
        names = list(get_names()) if get_names else []
        if not names or str(names[0]) != label:
            raise ValueError("无法确认栈顶是上一轮修改。请在 Max 撤销菜单中核对条目")
        for i in range(0, len(after), 128):
            part = after[i:i+128]
            current = self.inspect_scene(handles=[r["handle"] for r in part], limit=128)["objects"]
            if [r["fingerprint"] for r in current] != [r["fingerprint"] for r in part]:
                raise ValueError("对象已手改，拒绝自动撤销")
        rt.execute("max undo")  # Constant native action, never request text.
        self.redraw()
