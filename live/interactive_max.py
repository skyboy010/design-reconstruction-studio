"""Run this file via Scripting > Run Script in the intended 3ds Max 2024 window."""
def _start_drs_panel(entry):
    import sys
    from pathlib import Path

    folder = Path(entry).resolve().parent
    sys.path.insert(0, str(folder))
    try:
        for name in ("drs_panel", "drs_max", "drs_geometry", "drs_transport", "drs_session"):
            module = sys.modules.get(name)
            if module and Path(module.__file__).resolve().parent != folder:
                raise RuntimeError("A different DRS installation is loaded in this Max process")
        from drs_panel import connect
        connect()
    finally:
        sys.path.remove(str(folder))


_start_drs_panel(__file__)
