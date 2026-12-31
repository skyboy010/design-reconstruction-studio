"""Single-flight local mailbox. No sockets, worker threads or fallbacks to batch.

Call Host.poll only on the host UI thread. Session directories are never reused.
The trust boundary is the current OS account; this is not a sandbox for other
programs running under that account. The host must still authorize each command.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import stat
import time

HEARTBEAT_TTL = 10
REQUEST_TTL = 15
MAX_REQUEST = 1024 * 1024
MAX_RESULT = 4 * MAX_REQUEST
ACTIONS = ("inspect", "apply", "checkpoint", "screenshot")


def _check_path(path, directory=False):
    info = path.lstat()
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not (stat.S_ISDIR if directory else stat.S_ISREG)(info.st_mode)):
        raise ValueError("Expected a local directory/file without redirects")


def _root():
    root = Path(os.environ.get("LOCALAPPDATA", ""))
    if not root.is_absolute() or str(root).startswith(("\\\\", "//")):
        raise ValueError("Local absolute LOCALAPPDATA required")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(root.anchor) != 3 or root.resolve() != root:
            raise ValueError("Use LOCALAPPDATA on a fixed local drive without redirects")
    _check_path(root, True)
    for name in ("DesignReconstructionStudio", "interactive"):
        root /= name
        root.mkdir(mode=0o700, exist_ok=True)
        _check_path(root, True)
    return root


def _folder(session):
    if not isinstance(session, str) or not re.fullmatch("[a-f0-9]{32}", session):
        raise ValueError("Invalid session ID")
    folder = _root() / session
    _check_path(folder, True)
    return folder


def _key(value):
    if not isinstance(value, str) or not re.fullmatch("[a-z0-9][a-z0-9_-]{0,63}", value):
        raise ValueError("Invalid request ID: use [a-z0-9][a-z0-9_-]{0,63}")
    return value


def _unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return data


def _encode(data, limit):
    raw = json.dumps(data, allow_nan=False, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":")).encode("utf-8")
    if len(raw) > limit:
        raise ValueError("JSON exceeds size limit")
    return raw


def read_json(path, limit=MAX_REQUEST):
    path = Path(path)
    if str(path).startswith(("\\\\", "//")):
        raise ValueError("Local JSON file required")
    _check_path(path)
    with path.open("rb") as f:
        raw = f.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("JSON exceeds size limit")
    obj = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    if not isinstance(obj, dict):
        raise ValueError("JSON object required")
    _encode(obj, limit)  # Also rejects NaN, infinity and overflowed JSON floats.
    return obj


def _write(path, data, *, replace=False, limit=MAX_REQUEST):
    raw = _encode(data, limit)
    tmp = path.with_name(secrets.token_hex(16) + ".tmp")
    stream = tmp.open("xb")
    try:
        with stream:
            stream.write(raw)
        if replace:
            try:
                os.replace(tmp, path)
            except PermissionError:
                # A concurrent short-lived Windows reader can deny delete sharing.
                time.sleep(.005)
                os.replace(tmp, path)
        elif os.name == "nt":
            os.rename(tmp, path)  # Atomic, fail if destination exists on Windows.
        else:
            os.link(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


class WriterLock:
    """Exclusive OS lock, released on process exit. Never delete an active lock file."""
    def __init__(self, path):
        path = Path(path)
        if not path.is_absolute():
            raise ValueError("Absolute project path required")
        key = os.path.normcase(os.path.realpath(path))
        self.file = _root() / ("lock-" + hashlib.sha256(os.fsencode(key)).hexdigest())
        self._stream = None

    def acquire(self):
        if self._stream is not None:
            return True
        try:
            self.file.touch(exist_ok=False)
        except FileExistsError:
            pass
        _check_path(self.file)
        stream = self.file.open("r+b")
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            stream.close()
            return False
        self._stream = stream
        return True

    def release(self):
        if self._stream is not None:
            self._stream.close()
            self._stream = None


def status(session):
    info = read_json(_folder(session) / "state.json")
    if info.get("session") != session:
        raise ValueError("Session mismatch")
    info["online"] = (info.get("mode") != "closed"
                      and 0 <= time.time() - info["timestamp"] < HEARTBEAT_TTL)
    return info


def list_sessions():
    sessions = []
    for item in _root().iterdir():
        try:
            st = status(item.name)
            if st["online"]:
                sessions.append({k: st[k] for k in ("session", "host", "pid", "path",
                                                    "mode", "revision") if k in st})
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            continue
    return sessions


def _validate(req, session, state):
    if req["session"] != session or req["action"] not in ACTIONS:
        raise ValueError("Invalid session/action")
    revision = req["revision"]
    if not isinstance(req["payload"], dict):
        raise ValueError("Invalid payload")
    if req["action"] in ("apply", "checkpoint"):
        if state.get("mode") != "write":
            raise ValueError("Enable writing in the host panel first")
        if revision is None:
            raise ValueError("Revision required")
    if revision is not None and (type(revision) is not int or revision != state.get("revision")):
        raise ValueError("Stale revision; inspect the current scene")


def submit(session, action, *, key=None, revision=None, payload=None):
    """Submit once; identical retries return the same ID, never refresh its TTL."""
    folder = _folder(session)
    key = _key(secrets.token_hex(12) if key is None and action == "inspect" else key)
    req = dict(session=session, id=key, action=action, revision=revision,
               payload={} if payload is None else payload)
    pending = folder / "pending.json"
    # A claim is immutable and is always published BEFORE calling the host.
    # Checking both sides of a handoff is for convenience, not the lock:
    # the authoritative duplicate guard is exclusive claim creation in poll().
    for path in (pending, folder / ("claim-" + key + ".json")):
        try:
            existing = read_json(path)
        except FileNotFoundError:
            continue
        if existing["id"] == key:
            existing.pop("submitted")
            if _encode(existing, MAX_REQUEST) != _encode(req, MAX_REQUEST):
                raise ValueError("ID reused with different command; check result first")
            return key
        raise ValueError("Host busy; check the previous result first")
    state = status(session)
    if not state["online"]:
        raise ValueError("Session offline or stale; reconnect in the host")
    _validate(req, session, state)
    try:
        _write(pending, dict(req, submitted=time.time()))
    except FileExistsError:
        raise ValueError("Host busy; check result before retrying") from None
    return key


def result(session, key, *, timeout=0):
    """Wait for a receipt only, never resubmitting or polling full scene state."""
    if not 0 <= timeout <= 120:
        raise ValueError("Timeout must be between 0 and 120 seconds")
    folder = _folder(session)
    key = _key(key)
    path = folder / ("result-" + key + ".json")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline and not path.is_file():
        time.sleep(.1)
    try:
        receipt = read_json(path, MAX_RESULT)
    except FileNotFoundError:
        phase = "unknown"
        try:
            if (status(session)["online"]
                    and read_json(folder / "pending.json")["id"] == key):
                phase = "pending"
        except FileNotFoundError:
            pass
        return dict(ok=False, id=key, session=session, status=phase)
    if receipt.get("id") != key or receipt.get("session") != session:
        raise ValueError("Receipt mismatch")
    return receipt


class Host:
    def __init__(self):
        self.session = secrets.token_hex(16)
        self.folder = _root() / self.session
        self.folder.mkdir(mode=0o700)
        self._state = dict(pid=os.getpid(), host="max", mode="read-only", revision=0)
        self._busy = self._closed = False
        self._pending = self.folder / "pending.json"

    def publish(self, state):
        self._state.update(state)
        if self._closed:
            self._state["mode"] = "closed"
        _check_path(self.folder, True)
        self._state["timestamp"] = time.time()
        _write(self.folder / "state.json", dict(self._state, session=self.session), replace=True)

    def pending(self):
        return int(self._pending.is_file())

    def poll(self, handler):
        if self._busy or self._closed or not self.pending():
            return None
        _check_path(self.folder, True)
        self._busy = True
        try:
            req = read_json(self._pending)
            key = _key(req["id"])
            claim = self.folder / ("claim-" + key + ".json")
            try:
                _write(claim, req)
            except FileExistsError:
                return result(self.session, key)  # Never dispatch a second time.
            try:
                _validate(req, self.session, self._state)
                if not 0 <= time.time() - self._state["timestamp"] < HEARTBEAT_TTL:
                    raise ValueError("Host stalled before dispatch; inspect again")
                if not 0 <= time.time() - req["submitted"] < REQUEST_TTL:
                    raise ValueError("Request expired before dispatch; inspect again")
            except (ValueError, KeyError, TypeError) as exc:
                reply = dict(ok=False, status="rejected", error=str(exc))
            else:
                try:
                    reply = handler(req)
                    if type(reply.get("ok")) is not bool:
                        raise ValueError("Invalid host receipt")
                except Exception as exc:
                    reply = dict(ok=False, status="unknown", error=str(exc)[:500])
            receipt = dict(reply, id=key, session=self.session)
            receipt.setdefault("status", "completed" if receipt["ok"] else "failed")
            receipt.setdefault("revision", self._state.get("revision"))
            _write(self.folder / ("result-" + key + ".json"), receipt, limit=MAX_RESULT)
            return receipt
        finally:
            try:
                _check_path(self.folder, True)
                self._pending.unlink(missing_ok=True)
            finally:
                self._busy = False

    def close(self):
        self._closed = True
        self.publish({})
