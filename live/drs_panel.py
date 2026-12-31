"""A non-modal, process-local Max panel. No startup hook, worker thread or network port."""
import builtins
import os
import time

from PySide2 import QtCore, QtWidgets as W
import qtmax
from pymxs import runtime as rt

from drs_max import MaxScene, prepare_scene
from drs_session import Session, check_policy
from drs_transport import Host, WriterLock

KEY = "_drs_interactive_panel"
MODES = {"read-only": "只读", "write": "已授权", "paused": "暂停写入",
         "blocked": "待恢复", "closed": "已断开"}


class Panel(W.QDialog):
    def __init__(self, parent, session):
        super().__init__(parent, QtCore.Qt.Tool)
        self.setWindowTitle("设计工作站  ·  常驻建模")
        self.setAttribute(QtCore.Qt.WA_DeleteOnClose)
        self.setMinimumWidth(390)
        self.session = session
        self.timer = QtCore.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.pulse)
        self.callback_id = rt.Name("DRS_" + session.host.session)
        self.stopped = False
        self.next_publish = 0
        layout = W.QVBoxLayout(self)
        layout.setSpacing(9)

        def label(text):
            item = W.QLabel(text)
            item.setTextFormat(QtCore.Qt.PlainText)
            item.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            item.setWordWrap(True)
            layout.addWidget(item)
            return item

        label(f"3ds Max 2024   ·   PID {os.getpid()}   ·   世界坐标 / mm")
        path = W.QLineEdit(str(session.path))
        path.setReadOnly(True)
        path.setToolTip(str(session.path))
        layout.addWidget(path)
        label("会话  " + session.host.session)
        self.status = label("")
        self.scope = label("")
        self.create = W.QCheckBox("允许新建 Box 和硬边网格，并编辑这些新对象")
        layout.addWidget(self.create)
        grid = W.QGridLayout()
        layout.addLayout(grid)

        def button(title, handler, row, col):
            item = W.QPushButton(title)
            item.setAutoDefault(False)
            item.clicked.connect(lambda: self.local(handler))
            grid.addWidget(item, row, col)
            return item

        self.enable = button("授权当前选择 / 续期", self.authorize, 0, 0)
        self.pause = button("暂停", session.pause, 0, 1)
        self.undo = button("撤销上一轮", session.undo, 1, 0)
        self.can_verify_undo = bool(getattr(rt.theHold, "getUndoNames", None))
        if not self.can_verify_undo:
            self.undo.setText("请用 Max 撤销菜单")
            self.undo.setToolTip("当前版本无法核验撤销栈顶。在 Max 中确认顶部为 DRS 本轮编号后撤销。")
        self.save = button("另存版本", self.save_version, 1, 1)
        self.stop = button("停止并撤权", session.revoke, 2, 0)
        button("断开连接", self.close, 2, 1)
        self.note = label("")
        label("每轮结束刷新视口。执行中请等待安全停止点。\n断开不关闭 Max，也不自动保存当前工程。")
        if not session.path.name.lower().endswith(".sr-edit.max"):
            self.enable.setEnabled(False)
            self.create.setEnabled(False)
            label("当前工程仅供读取。请另存 *.sr-edit.max，重新运行脚本后再授权。")

    def start(self):
        for event in ("filePreOpen", "systemPreNew", "systemPreReset", "postSceneReset", "preSystemShutdown"):
            rt.callbacks.addScript(rt.Name(event), self.close, id=self.callback_id, persistent=False)
        W.QApplication.instance().aboutToQuit.connect(self.close)
        self.publish()
        self.show()
        self.timer.start(300)

    def publish(self):
        state = self.session.state()
        self.session.host.publish(state)
        self.next_publish = time.monotonic() + 2
        mode = state["mode"]
        self.status.setText("{}  ·  版本 {}  ·  完成 {} 轮  ·  待执行 {}\n1 系统单位 = {:.6g} mm".format(
            MODES[mode], state["revision"], state["completed"], self.session.host.pending(),
            state["units"]["mm_per_unit"]))
        handles = state["allowed"]
        self.scope.setText("授权 {} 个对象{}  ·  剩余 {} 秒".format(
            len(handles), " + 新建" if state["can_create"] else "", state["remaining_seconds"]))
        self.scope.setToolTip(", ".join(map(str, handles)))
        self.pause.setText("继续" if mode == "paused" else "暂停")
        self.pause.setEnabled(mode in ("write", "paused"))
        self.save.setEnabled(mode == "write")
        self.undo.setEnabled(self.can_verify_undo and mode == "write" and self.session.last_edit is not None)
        self.stop.setEnabled(mode in ("write", "paused"))
        self.note.setText(state["last"])

    def local(self, action):
        if self.stopped or self.session.busy:
            return
        self.timer.stop()
        try:
            self.session.check()
            action()
        except Exception as exc:
            self.session.note = str(exc)[:300]
        if not self.stopped:
            self.next_publish = 0
            self.timer.start(1)

    def authorize(self):
        handles = self.session.scene.selection()
        create = self.create.isChecked()
        info = ("本次只授权当前选择的 {} 个对象（移动、Box 改尺寸、赋材质）。\n"
                "允许新建：{}。授权 30 分钟，续期按本次选择重新授权。\n"
                "将先备份，可读取现场、获取视口图并另存新版本。\n"
                "仅在信任当前 Windows 账户及其本地程序时允许。\n\n{}").format(
                    len(handles), "是" if create else "否", self.session.path)
        confirm = W.QMessageBox.question(self, "确认工作副本和范围", info,
                                         W.QMessageBox.Yes | W.QMessageBox.No, W.QMessageBox.No)
        if confirm == W.QMessageBox.Yes and not self.stopped:
            if self.session.scene.selection() != handles:
                raise ValueError("选择已变化，请重新授权")
            self.session.grant(handles, create)

    def save_version(self):
        check_policy()
        if self.session.mode != "write":
            raise ValueError("当前不可写")
        self.session.note = "已另存 " + str(self.session.scene.save_copy("version"))
        self.session.revision += 1

    def dispatch(self, req):
        ops = req.get("payload", {}).get("ops", [])
        if isinstance(ops, list):
            names = [str(o.get("op", ""))[:16] for o in ops[:4] if isinstance(o, dict)]
            self.note.setText("执行中 · {} · {}".format(req["id"], ", ".join(names) or req["action"]))
            self.note.repaint()
        result = self.session.handle(req)
        # Publish the new revision before a waiting client can see the receipt.
        if not self.stopped and req["action"] in ("apply", "checkpoint"):
            self.session.host.publish(self.session.state())
        return result

    def pulse(self):
        if self.stopped:
            return
        try:
            old = self.session.revision
            self.session.check()
            receipt = None
            if W.QApplication.activeModalWidget() is None:
                receipt = self.session.host.poll(self.dispatch)
            if receipt and not receipt["ok"]:
                self.session.note = receipt.get("error", "请先查询执行结果")
            if self.stopped:
                return
            if receipt or old != self.session.revision or time.monotonic() >= self.next_publish:
                self.publish()
            self.timer.start(250 if self.session.mode == "write" else 500)
        except Exception as exc:
            print("DRS disconnected:", exc)
            self.close()

    def closeEvent(self, event):
        if not self.stopped:
            self.stopped = True
            self.timer.stop()
            try:
                self.session.close()
            except Exception as exc:
                print("DRS session cleanup:", exc)
            try:
                rt.callbacks.removeScripts(id=self.callback_id)
            except Exception as exc:
                print("DRS callback cleanup:", exc)
            if getattr(builtins, KEY, None) is self:
                delattr(builtins, KEY)
        event.accept()


def connect():
    app = W.QApplication.instance()
    if app is None or QtCore.QThread.currentThread() != app.thread():
        raise RuntimeError("Use Scripting > Run Script on the Max UI thread")
    current = getattr(builtins, KEY, None)
    if current is not None:
        current.show()
        return current
    if any(getattr(builtins, key, None) is not None for key in
           ("_drs_session_max", "_spatial_studio_max", "_spatial_review_max_timer")):
        raise RuntimeError("Stop the existing manual review session first")
    check_policy()
    path = prepare_scene()
    session = Session(MaxScene(), Host(), WriterLock(path))
    panel = Panel(qtmax.GetQMaxMainWindow(), session)
    setattr(builtins, KEY, panel)
    try:
        panel.start()
    except Exception:
        panel.close()
        raise
    return panel
