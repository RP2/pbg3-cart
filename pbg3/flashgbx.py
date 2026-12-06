"""FlashGBX subprocess adapter."""

from __future__ import annotations

import os
import signal
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .saves import BOT_SAVE_SIZE, CART_SAVE_SIZE


class FlashGBXError(RuntimeError):
    """Raised when a FlashGBX action does not produce the required artifact."""


@dataclass(frozen=True)
class FlashGBXResult:
    action: str
    returncode: int | None
    stdout: str
    stderr: str
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and self.error is None

    def summary(self) -> str:
        if self.error:
            return self.error
        text = f"{self.stdout}\n{self.stderr}"
        if "No devices found" in text:
            return (
                "no devices found; close or disconnect the FlashGBX GUI, "
                "replug the reader, then run pbg3 doctor"
            )
        if "Access is denied" in text or "Permission denied" in text:
            return "device access denied; check the udev rule with pbg3 doctor"
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return "\n".join(lines[-5:]) if lines else f"exit {self.returncode}"


class FlashGBX:
    READ_ONLY_ACTIONS = frozenset({"info", "backup-rom", "backup-save"})
    WRITE_ACTIONS = frozenset({"restore-save"})

    def __init__(self, executable: Path, data_dir: Path, device: str | None = None):
        self.executable = Path(executable)
        self.config_home = Path(data_dir) / "flashgbx"
        self.tmp_dir = Path(data_dir) / "tmp"
        self.device = device

    def _run(
        self,
        action: str,
        path: Path | None,
        timeout: int,
        overwrite: bool = False,
        store_rtc: bool = False,
        expected_size: int | None = None,
        progress: Callable[[int, int | None], None] | None = None,
        allow_write: bool = False,
    ) -> FlashGBXResult:
        self.config_home.mkdir(parents=True, exist_ok=True)
        self.tmp_dir.mkdir(parents=True, exist_ok=True)

        if action not in self.READ_ONLY_ACTIONS and not (
            allow_write and action in self.WRITE_ACTIONS
        ):
            raise FlashGBXError(f"refusing FlashGBX action: {action}")

        command = [
            str(self.executable),
            "--cli",
            "--mode",
            "agb",
            "--language",
            "en",
        ]
        if store_rtc:
            command.append("--store-rtc")
        command.extend(["--action", action])
        if overwrite:
            command.append("--overwrite")
        if self.device:
            command.extend(["--device-port", self.device])
        if path is not None:
            command.append(str(path))

        environment = os.environ.copy()
        environment["XDG_CONFIG_HOME"] = str(self.config_home)
        if action == "backup-rom":
            return self._run_with_progress(
                action, command, environment, timeout, path, expected_size, progress
            )
        return self._run_capture(action, command, environment, timeout)

    def _run_capture(
        self, action: str, command: list[str], environment: dict[str, str], timeout: int
    ) -> FlashGBXResult:
        try:
            process = subprocess.Popen(
                command,
                cwd=self.tmp_dir,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
        except OSError as error:
            return FlashGBXResult(action, None, "", "", str(error))

        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except KeyboardInterrupt:
            self._graceful_stop(process)
            raise
        except subprocess.TimeoutExpired:
            self._graceful_stop(process)
            stdout, stderr = process.communicate()
            return FlashGBXResult(action, process.returncode, stdout, stderr, "timed out")
        return FlashGBXResult(action, process.returncode, stdout, stderr)

    def _graceful_stop(self, process: subprocess.Popen) -> None:
        """Ask FlashGBX to stop, then escalate only if it ignores us."""
        if process.poll() is not None:
            return
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGINT)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=10)
            return
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=5)
            return
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait()

    def _run_with_progress(
        self,
        action: str,
        command: list[str],
        environment: dict[str, str],
        timeout: int,
        target: Path | None,
        expected_size: int | None,
        progress: Callable[[int, int | None], None] | None,
    ) -> FlashGBXResult:
        try:
            process = subprocess.Popen(
                command,
                cwd=self.tmp_dir,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=0,
                start_new_session=True,
            )
        except OSError as error:
            return FlashGBXResult(action, None, "", "", str(error))

        captured = bytearray()
        finished = threading.Event()

        def reader() -> None:
            assert process.stdout is not None
            file_descriptor = process.stdout.fileno()
            while True:
                chunk = os.read(file_descriptor, 4096)
                if not chunk:
                    break
                captured.extend(chunk)

        def reporter() -> None:
            if progress is None or target is None:
                return
            last_size = -1
            while not finished.wait(0.5):
                try:
                    size = target.stat().st_size
                except OSError:
                    size = 0
                if size != last_size:
                    progress(size, expected_size)
                    last_size = size
            try:
                size = target.stat().st_size
            except OSError:
                size = 0
            if size != last_size:
                progress(size, expected_size)

        reader_thread = threading.Thread(target=reader, daemon=True)
        reporter_thread = threading.Thread(target=reporter, daemon=True)
        reader_thread.start()
        reporter_thread.start()
        try:
            returncode = process.wait(timeout=timeout)
            error = None
        except KeyboardInterrupt:
            self._graceful_stop(process)
            raise
        except subprocess.TimeoutExpired:
            self._graceful_stop(process)
            returncode = None
            error = "timed out"
        finally:
            finished.set()
            reporter_thread.join(timeout=2)
            reader_thread.join(timeout=2)
            if process.stdout is not None:
                process.stdout.close()
        output = captured.decode("utf-8", errors="replace")
        return FlashGBXResult(action, returncode, output, "", error)

    def info(self) -> FlashGBXResult:
        return self._run("info", None, timeout=60)

    def backup_rom(
        self,
        path: Path,
        timeout: int = 900,
        expected_size: int | None = None,
        progress: Callable[[int, int | None], None] | None = None,
    ) -> FlashGBXResult:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()
        result = self._run(
            "backup-rom",
            path,
            timeout=timeout,
            expected_size=expected_size,
            progress=progress,
        )
        if not path.is_file() or path.stat().st_size == 0:
            raise FlashGBXError(f"ROM dump failed: {result.summary()}")
        if not result.ok:
            raise FlashGBXError(f"ROM dump failed: {result.summary()}")
        return result

    def backup_save(self, path: Path, timeout: int = 180) -> FlashGBXResult:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()
        result = self._run("backup-save", path, timeout=timeout, store_rtc=True)
        if not path.is_file() or path.stat().st_size == 0:
            raise FlashGBXError(f"save dump failed: {result.summary()}")
        if not result.ok:
            raise FlashGBXError(f"save dump failed: {result.summary()}")
        return result

    def restore_save(
        self,
        path: Path,
        timeout: int = 240,
        store_rtc: bool = False,
    ) -> FlashGBXResult:
        path = Path(path)
        if not path.is_file():
            raise FlashGBXError(f"save file does not exist: {path}")
        size = path.stat().st_size
        if size not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
            raise FlashGBXError(
                f"save must be {CART_SAVE_SIZE} or {BOT_SAVE_SIZE} bytes, got {size}"
            )
        if size == CART_SAVE_SIZE:
            store_rtc = False
        result = self._run(
            "restore-save",
            path,
            timeout=timeout,
            overwrite=True,
            store_rtc=store_rtc,
            allow_write=True,
        )
        if not result.ok:
            raise FlashGBXError(f"save restore failed: {result.summary()}")
        return result

