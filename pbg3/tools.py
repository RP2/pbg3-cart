"""External tool discovery and probes."""

from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProbeResult:
    ok: bool
    detail: str


def _first_line(text: str) -> str:
    for line in text.splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def _last_line(text: str) -> str:
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line:
            return line
    return ""


def pokebot_environment(path: Path) -> dict[str, str]:
    """Return a pokebot subprocess environment with its local libmgba path first."""
    environment = os.environ.copy()
    library_dir = Path(path) / "mgba"
    if not library_dir.is_dir():
        return environment
    existing = environment.get("LD_LIBRARY_PATH")
    entries = [str(library_dir)]
    if existing:
        entries.append(existing)
    environment["LD_LIBRARY_PATH"] = os.pathsep.join(entries)
    return environment


def _run(
    command: list[str],
    cwd: Path | None = None,
    timeout: int = 20,
    env: dict[str, str] | None = None,
):
    try:
        return (
            subprocess.run(
                command,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
                env=env,
            ),
            "",
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, str(error)


def probe_flashgbx(path: Path) -> ProbeResult:
    if not path.is_file():
        return ProbeResult(False, "not a file")
    if not os.access(path, os.X_OK):
        return ProbeResult(False, "not executable")

    result, error = _run([str(path), "--help"], timeout=20)
    if result is None:
        return ProbeResult(False, error)
    output = f"{result.stdout}\n{result.stderr}"
    if result.returncode != 0:
        return ProbeResult(False, f"exit {result.returncode}: {_first_line(output)}")
    for line in output.splitlines():
        if "FlashGBX v" in line:
            return ProbeResult(True, line.strip())
    return ProbeResult(True, "FlashGBX (version string not found)")


def probe_pokebot(path: Path) -> ProbeResult:
    entry = path / "pokebot.py"
    python = path / ".venv" / "bin" / "python"
    if not entry.is_file():
        return ProbeResult(False, f"missing {entry}")
    if not python.is_file():
        return ProbeResult(False, f"missing {python}; create the bot with uv")

    result, error = _run(
        [str(python), "pokebot.py", "--help"],
        cwd=path,
        timeout=30,
        env=pokebot_environment(path),
    )
    if result is None:
        return ProbeResult(False, error)
    output = f"{result.stdout}\n{result.stderr}"
    if result.returncode != 0:
        return ProbeResult(False, f"exit {result.returncode}: {_last_line(output)}")
    for line in output.splitlines():
        if "Pokebot" in line or "PokéBot" in line or "Pokebot Gen3" in line:
            return ProbeResult(True, line.strip())
    return ProbeResult(True, "pokebot (version string not found)")


def find_serial_devices() -> list[Path]:
    devices = list(Path("/dev").glob("ttyUSB*")) + list(Path("/dev").glob("ttyACM*"))
    return sorted(device for device in devices if device.is_char_device())


def serial_port_users(path: Path) -> list[int]:
    """Return PIDs with an open file descriptor for a serial device."""
    target = str(path)
    users: list[int] = []
    try:
        entries = Path("/proc").iterdir()
    except OSError:
        return users
    for entry in entries:
        if not entry.name.isdigit():
            continue
        try:
            descriptors = (entry / "fd").iterdir()
        except OSError:
            continue
        try:
            for descriptor in descriptors:
                try:
                    if os.readlink(descriptor) == target:
                        users.append(int(entry.name))
                        break
                except OSError:
                    continue
        except OSError:
            continue
    return sorted(users)


def has_serial_access(path: Path) -> bool:
    return os.access(path, os.R_OK | os.W_OK)


def usb_ids(path: Path) -> tuple[str, str] | None:
    device = (Path("/sys/class/tty") / path.name / "device").resolve()
    for candidate in (device, device.parent, device.parent.parent):
        try:
            vendor = (candidate / "idVendor").read_text(encoding="ascii").strip()
            product = (candidate / "idProduct").read_text(encoding="ascii").strip()
        except OSError:
            continue
        if vendor and product:
            return vendor.lower(), product.lower()
    return None


def udev_rule(vendor: str, product: str) -> str:
    return (
        f'SUBSYSTEM=="tty", ATTRS{{idVendor}}=="{vendor}", '
        f'ATTRS{{idProduct}}=="{product}", TAG+="uaccess"'
    )
