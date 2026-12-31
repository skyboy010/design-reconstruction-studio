"""Interactive editing state machine. Only the host UI can grant or renew a lease."""
import ctypes
import json
import os
from pathlib import Path
import time

LEASE = 30 * 60
BLOCKS = {"skill", "design_studio", "max", "live", "interactive"}


def check_policy():
    root = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    policy = root / "design-reconstruction-studio.json"
    if policy.exists():
        flags = json.loads(policy.read_text("utf-8-sig")).get("blocked", [])
        if not isinstance(flags, list) or BLOCKS.intersection(flags):
            raise ValueError("Interactive Max editing is blocked by local policy")


def local_path(value, *, new=False):
    p = Path(value)
    if (not p.is_absolute() or len(p.drive) != 2 or ":" in str(p)[2:]
            or p.is_reserved() or ctypes.windll.kernel32.GetDriveTypeW(p.anchor) != 3
            or p.resolve(strict=False) != p or not p.parent.is_dir()):
        raise ValueError("Use an absolute path on a fixed local drive, without links")
    if new:
        if os.path.lexists(p) or not p.name.lower().endswith(".sr-edit.max"):
            raise ValueError("Choose a NEW file ending in .sr-edit.max")
    elif not p.is_file() or p.suffix.lower() != ".max":
        raise ValueError("Open a saved local .max file first")
    return p


class Session:
    """All methods run serially on the Max UI thread, including transport dispatch."""

    def __init__(self, scene, host, lock, clock=time.monotonic):
        self.scene, self.host, self.lock, self.clock = scene, host, lock, clock
        self.path = scene.path()
        self.unit = scene.units()
        self.mode = "read-only"
        self.revision = self.completed = 0
        self.deadline = 0
        self.allowed = {}
        self.can_create = False
        self.last_edit = None
        self.backup = None
        self.note = "只读 · 仅在独立工作副本中授权"
        self.busy = False

    def check(self):
        if self.mode == "closed":
            raise ValueError("Disconnected")
        if self.scene.path() != self.path or not self.path.is_file():
            self.close()
            raise ValueError("Scene changed; connect again")
        units = self.scene.units()
        if self.mode in ("write", "paused"):
            if self.clock() >= self.deadline or units != self.unit:
                self.revoke("授权过期或单位已变更，请重新核对后授权")
        self.unit = units

    def state(self):
        return dict(pid=os.getpid(), path=str(self.path), host="max", version=self.scene.version,
                    mode=self.mode, revision=self.revision, units=self.unit, completed=self.completed,
                    allowed=sorted(self.allowed), can_create=self.can_create,
                    capabilities=["inspect", "screenshot", "checkpoint", "box", "mesh",
                                  "move", "resize_box", "material"],
                    remaining_seconds=max(0, int(self.deadline - self.clock())),
                    backup=self.backup, last=self.note)

    def grant(self, handles, create):
        self.check()
        check_policy()
        if self.mode not in ("read-only", "write", "paused") or self.busy:
            raise ValueError("Cannot authorize this session")
        if not self.path.name.lower().endswith(".sr-edit.max"):
            raise ValueError("请另存为独立的 *.sr-edit.max 工作副本，再运行脚本")
        if not handles and not create:
            raise ValueError("请选择可编辑对象，或勾选允许新建")
        if len(handles) > 512:
            raise ValueError("每次授权最多 512 个对象")
        scope = {h: self.scene.identity(h) for h in handles}
        self.revoke("正在验证写入范围")
        if not self.lock.acquire():
            raise ValueError("另一个窗口已获该工程的写权限")
        try:
            backup = self.scene.save_copy("backup")
            self.check()
            if scope != {h: self.scene.identity(h) for h in handles}:
                raise ValueError("Selection changed during backup")
            self.backup = str(backup)
            self.unit = self.scene.units()
            self.allowed, self.can_create = scope, create
            self.deadline = self.clock() + LEASE
            self.mode = "write"
            self.note = "已备份 · 先读取对象，再按句柄提交修改"
        except Exception:
            self.lock.release()
            raise

    def pause(self):
        self.check()
        if self.mode not in ("write", "paused") or self.busy:
            raise ValueError("No active lease")
        self.revision += 1  # Invalidate any pending edit, including on resume.
        self.mode = "paused" if self.mode == "write" else "write"
        self.note = "已暂停写入" if self.mode == "paused" else "已继续 · 请重新读取现场"

    def revoke(self, reason="已停止并撤销写权限"):
        if self.mode in ("closed", "blocked"):
            return
        self.mode = "read-only"
        self.revision += 1
        self.allowed.clear()
        self.can_create = False
        self.last_edit = None
        self.deadline = 0
        self.lock.release()
        self.note = reason

    def close(self):
        if self.mode != "closed":
            self.revoke()
            self.mode = "closed"
            self.host.close()

    def undo(self):
        self.check()
        check_policy()
        if self.mode != "write" or not self.last_edit or self.busy:
            raise ValueError("没有可安全撤销的本轮修改")
        self.scene.undo_if_top(*self.last_edit)
        self.last_edit = None
        self.revision += 1
        self.note = "已撤销上一轮 · 请重新读取现场"

    def handle(self, req):
        """Whitelist only. There are no remote grant, undo, open, save-over or quit verbs."""
        try:
            self.check()
            if req.get("session") != self.host.session or self.busy:
                raise ValueError("Wrong session or host busy")
            check_policy()
            data = req.get("payload", {})
            if not isinstance(data, dict):
                raise ValueError("Expected JSON object")
            action = req["action"]
            if action == "inspect":
                if data.keys() - {"handles", "selected", "offset", "limit"}:
                    raise ValueError("Invalid inspect options")
                result = self.scene.inspect_scene(**data)
            elif action == "screenshot" and not data:
                result = {"path": str(self.scene.capture(self.host.folder))}
            elif action in ("apply", "checkpoint"):
                if (self.mode != "write" or type(req.get("revision")) is not int
                        or req["revision"] != self.revision):
                    raise ValueError("Read-only, paused or stale revision; inspect again")
                self.busy = True
                try:
                    result = self._write(req, data)
                finally:
                    self.busy = False
            else:
                raise ValueError("Unsupported request")
            return dict(ok=True, revision=self.revision, **result)
        except Exception as exc:
            self.note = str(exc)[:300]
            return dict(ok=False, revision=self.revision, error=self.note)

    def _write(self, req, data):
        if req["action"] == "checkpoint":
            if data:
                raise ValueError("Checkpoint location is controlled by the host")
            path = self.scene.save_copy("version")
            self.note = "已另存 " + str(path)
            self.revision += 1
            return {"path": str(path)}
        if set(data) != {"ops", "expected"} or not isinstance(data["expected"], dict):
            raise ValueError("Provide ops and expected fingerprints")
        valid = {h for h, identity in self.allowed.items()
                 if str(h) in data["expected"] and self.scene.matches(h, identity)}
        label = "DRS " + req["id"]
        committed = False
        try:
            result = self.scene.apply(data["ops"], data["expected"], valid, self.can_create, label)
            committed = True
            self.revision += 1
            self.completed += 1
            for h in result["created"]:
                self.allowed[h] = self.scene.identity(h)
            self.last_edit = label, result["after"]
            names = [str(r.get("name", ""))[:32] for r in result["after"][:3]]
            self.note = "{} · 已修改 {}，新建 {}\n{}".format(
                label, len(result["changed"]), len(result["created"]), "、".join(names))
            self.scene.redraw()
            return result
        except Exception as exc:
            if not committed and isinstance(exc, ValueError):
                raise  # No change, or a verified rollback.
            self.revoke()
            self.mode = "blocked"
            raise RuntimeError("状态未确认：已锁定写入，请核对现场或使用备份恢复 · " + str(exc)) from exc
