"""Doctor checks for a Linux workstation."""

from __future__ import annotations

import os
import platform
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from .config import Config
from .tools import (
    find_serial_devices,
    has_serial_access,
    probe_flashgbx,
    probe_pokebot,
    serial_port_users,
    usb_ids,
    udev_rule,
)

MIN_FREE_BYTES = 512 * 1024 * 1024


@dataclass(frozen=True)
class Check:
    status: str
    label: str
    detail: str = ""


def run_checks(config: Config) -> list[Check]:
    checks: list[Check] = []

    checks.append(
        Check(
            "ok" if sys.platform.startswith("linux") else "fail",
            "platform",
            f"{platform.platform()} / Python {sys.version.split()[0]}",
        )
    )
    checks.append(
        Check(
            "ok" if sys.version_info >= (3, 11) else "fail",
            "python",
            f"{sys.version.split()[0]} (need 3.11+)",
        )
    )

    if config.flashgbx is None:
        checks.append(Check("fail", "FlashGBX", "not found; run pbg3 init --flashgbx PATH"))
    else:
        result = probe_flashgbx(config.flashgbx)
        checks.append(
            Check(
                "ok" if result.ok else "fail",
                "FlashGBX",
                f"{config.flashgbx} ({result.detail})" if result.ok else f"{config.flashgbx}: {result.detail}",
            )
        )

    if config.pokebot is None:
        checks.append(Check("fail", "pokebot", "not found; run pbg3 init --pokebot PATH"))
    else:
        result = probe_pokebot(config.pokebot)
        checks.append(
            Check(
                "ok" if result.ok else "fail",
                "pokebot",
                f"{config.pokebot} ({result.detail})" if result.ok else f"{config.pokebot}: {result.detail}",
            )
        )

    try:
        config.data_dir.mkdir(parents=True, exist_ok=True)
        probe = config.data_dir / ".pbg3-write-test"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        checks.append(Check("ok", "data", str(config.data_dir)))
    except OSError as error:
        checks.append(Check("fail", "data", f"{config.data_dir}: {error}"))

    if not config.config_path.is_file():
        checks.append(Check("warn", "config", f"{config.config_path} missing; run pbg3 init"))

    devices = find_serial_devices()
    if not devices:
        checks.append(Check("warn", "reader", "no /dev/ttyUSB* or /dev/ttyACM*; plug in the reader"))
    for device in devices:
        ids = usb_ids(device)
        identity = f"{ids[0]}:{ids[1]}" if ids else "unknown USB id"
        if has_serial_access(device):
            checks.append(Check("ok", "reader", f"{device} ({identity})"))
        else:
            detail = f"{device} ({identity}) not readable/writable"
            if ids:
                detail += f"\n       add: {udev_rule(*ids)}"
            checks.append(Check("fail", "reader", detail))
        users = serial_port_users(device)
        if users:
            checks.append(
                Check(
                    "warn",
                    "reader in use",
                    f"{device} is open by PID(s) {', '.join(str(pid) for pid in users)}; "
                    "close or disconnect the FlashGBX GUI",
                )
            )

    if not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        checks.append(Check("warn", "display", "no DISPLAY/WAYLAND_DISPLAY; the bot GUI needs one"))

    try:
        free = shutil.disk_usage(config.data_dir).free
        checks.append(
            Check(
                "ok" if free >= MIN_FREE_BYTES else "warn",
                "disk",
                f"{free // (1024 * 1024)} MiB free",
            )
        )
    except OSError as error:
        checks.append(Check("fail", "disk", str(error)))

    return checks


def render(checks: list[Check]) -> None:
    for check in checks:
        print(f"[{check.status}] {check.label}: {check.detail}")


def exit_code(checks: list[Check]) -> int:
    return 1 if any(check.status == "fail" for check in checks) else 0
