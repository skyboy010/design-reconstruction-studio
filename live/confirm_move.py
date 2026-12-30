"""Run manually in the same host after checking a pending proposal. Does not save."""
import builtins

def _spatial_confirm_move():
    sessions = [getattr(builtins, "_drs_session_"+host, None) for host in ("blender","max")]
    active = [session for session in sessions if callable(session)]
    if len(active) != 1:
        raise RuntimeError("Open a single Spatial Studio read session in this host first.")
    if active[0] is getattr(builtins, "_drs_session_max", None):
        # Leave the script runner's undo transaction before editing.
        try: from PySide2.QtCore import QTimer
        except ImportError: from PySide6.QtCore import QTimer
        QTimer.singleShot(0, lambda: active[0](True))
    else:
        active[0](True)

_spatial_confirm_move()
