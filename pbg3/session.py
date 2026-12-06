"""Session lock and state for one cartridge-backed run."""

from __future__ import annotations

import fcntl
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


class SessionError(RuntimeError):
    """Raised when another session already owns the cartridge."""


@dataclass(frozen=True)
class SessionState:
    label: str
    wrapper_pid: int
    bot_pid: int | None
    mode: str
    http_port: int | None
    bot_profile: str | None
    log_path: str | None
    started_at: str

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "SessionState":
        try:
            return cls(
                label=str(data["label"]),
                wrapper_pid=int(data["wrapper_pid"]),
                bot_pid=int(data["bot_pid"]) if data.get("bot_pid") is not None else None,
                mode=str(data.get("mode", "Manual")),
                http_port=int(data["http_port"]) if data.get("http_port") is not None else None,
                bot_profile=data.get("bot_profile"),
                log_path=data.get("log_path"),
                started_at=str(data["started_at"]),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise SessionError(f"invalid session state: {error}") from error


def run_dir(data_dir: Path) -> Path:
    return Path(data_dir) / "run"


def state_path(data_dir: Path) -> Path:
    return run_dir(data_dir) / "session.json"


def lock_path(data_dir: Path) -> Path:
    return run_dir(data_dir) / "session.lock"


def read_state(data_dir: Path) -> SessionState | None:
    path = state_path(data_dir)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    try:
        return SessionState.from_dict(data)
    except SessionError:
        return None


def write_state(data_dir: Path, state: SessionState) -> None:
    directory = run_dir(data_dir)
    directory.mkdir(parents=True, exist_ok=True)
    path = state_path(data_dir)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(state.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def is_pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class SessionLock:
    """Exclusive lock held for the lifetime of a cart-backed command."""

    def __init__(self, data_dir: Path, label: str):
        self.data_dir = Path(data_dir)
        self.label = label
        self._fd: int | None = None

    def acquire(self) -> None:
        directory = run_dir(self.data_dir)
        directory.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            lock_path(self.data_dir),
            os.O_RDWR | os.O_CREAT,
            0o600,
        )
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            active = read_state(self.data_dir)
            if active is not None:
                raise SessionError(
                    f"cartridge is busy with {active.label} "
                    f"(wrapper pid {active.wrapper_pid})"
                ) from None
            raise SessionError("cartridge is busy with another session") from None
        self._fd = descriptor
        # The lock is free, so any leftover state is stale.
        state_path(self.data_dir).unlink(missing_ok=True)

    def release(self) -> None:
        if self._fd is None:
            return
        try:
            fcntl.flock(self._fd, fcntl.LOCK_UN)
        finally:
            os.close(self._fd)
            self._fd = None
        state_path(self.data_dir).unlink(missing_ok=True)

    def __enter__(self) -> "SessionLock":
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.release()


class CartLock:
    """Short-lived lock around one cartridge read or write operation."""

    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self._fd: int | None = None

    def acquire(self) -> None:
        directory = run_dir(self.data_dir)
        directory.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(
            directory / "cart.lock",
            os.O_RDWR | os.O_CREAT,
            0o600,
        )
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            raise SessionError("cartridge is busy with another cartridge operation") from None
        self._fd = descriptor

    def release(self) -> None:
        if self._fd is None:
            return
        try:
            fcntl.flock(self._fd, fcntl.LOCK_UN)
        finally:
            os.close(self._fd)
            self._fd = None

    def __enter__(self) -> "CartLock":
        self.acquire()
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.release()
