"""pokebot profile preparation and session launch."""

from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .cart import CartProfile, load_profile
from .config import Config
from .saves import BOT_SAVE_SIZE, CART_SAVE_SIZE, bot_save_from_cart
from .tools import pokebot_environment


class BotError(RuntimeError):
    """Raised when the bot profile or session cannot be prepared."""


@dataclass(frozen=True)
class BotProfile:
    name: str
    path: Path
    http_port: int
    rom_file: str


@dataclass
class BotRun:
    process: subprocess.Popen
    profile: BotProfile
    log_path: Path
    hit_marker: Path | None = None


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def install_checkpoint_plugin(config: Config) -> Path:
    if config.pokebot is None:
        raise BotError("pokebot is not configured")
    source = Path(__file__).resolve().parents[1] / "plugins" / "pbg3_save_and_quit.py"
    if not source.is_file():
        raise BotError(f"checkpoint plugin not found: {source}")
    target_dir = Path(config.pokebot) / "plugins"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / source.name
    if not target.is_file() or target.read_bytes() != source.read_bytes():
        shutil.copyfile(source, target)
    return target


def install_custom_catch_filters(profile_path: Path) -> Path:
    source = (
        Path(__file__).resolve().parents[1] / "plugins" / "pbg3_custom_catch_filters.py"
    )
    if not source.is_file():
        raise BotError(f"custom catch filter not found: {source}")
    target = Path(profile_path) / "customcatchfilters.py"
    if not target.is_file() or target.read_bytes() != source.read_bytes():
        shutil.copyfile(source, target)
    return target


def install_pause_on_hit_plugin(config: Config) -> Path:
    if config.pokebot is None:
        raise BotError("pokebot is not configured")
    source = Path(__file__).resolve().parents[1] / "plugins" / "pbg3_pause_on_hit.py"
    if not source.is_file():
        raise BotError(f"pause-on-hit plugin not found: {source}")
    target_dir = Path(config.pokebot) / "plugins"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / source.name
    if not target.is_file() or target.read_bytes() != source.read_bytes():
        shutil.copyfile(source, target)
    return target


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)


def _archive(path: Path, archive_dir: Path, suffix: str) -> None:
    if not path.exists():
        return
    archive_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    shutil.move(str(path), str(archive_dir / f"{stamp}_{suffix}"))


def prepare_bot_profile(config: Config, profile: CartProfile) -> BotProfile:
    if config.pokebot is None:
        raise BotError("pokebot is not configured; run pbg3 init")
    bot_root = Path(config.pokebot)
    if not (bot_root / "pokebot.py").is_file():
        raise BotError(f"pokebot.py not found under {bot_root}")
    install_checkpoint_plugin(config)
    install_pause_on_hit_plugin(config)

    roms = bot_root / "roms"
    rom_path = roms / profile.rom_file
    if not rom_path.is_file():
        raise BotError(f"ROM not found in bot roms folder: {rom_path}")

    name = f"pbg3-{profile.label}"
    profile_path = bot_root / "profiles" / name
    profile_path.mkdir(parents=True, exist_ok=True)
    install_custom_catch_filters(profile_path)

    cart_save = Path(config.data_dir) / "carts" / profile.label / "cart-save.sav"
    if not cart_save.is_file():
        raise BotError(f"cart save not found: {cart_save}")
    cart_save_data = cart_save.read_bytes()
    save_size = len(cart_save_data)
    if save_size not in (CART_SAVE_SIZE, BOT_SAVE_SIZE):
        raise BotError(f"cart save has unexpected size {save_size}")
    if save_size == CART_SAVE_SIZE:
        bot_save_data = bot_save_from_cart(cart_save_data)
    else:
        bot_save_data = cart_save_data

    metadata = (
        "version: 1\n"
        "rom:\n"
        f"  file_name: {json.dumps(profile.rom_file)}\n"
        f"  game_code: {profile.game_code[:3]}\n"
        f"  revision: {profile.revision}\n"
        f"  language: {profile.game_code[-1]}\n"
    )
    _write_atomic(profile_path / "metadata.yml", metadata)

    archive_dir = profile_path / "archived"
    _archive(profile_path / "current_state.ss1", archive_dir, "current_state.ss1")
    _archive(profile_path / "current_save.sav", archive_dir, "current_save.sav")
    (profile_path / "current_save.sav").write_bytes(bot_save_data)

    port = free_port()
    http = (
        "http_server:\n"
        "  enable: true\n"
        "  ip: 127.0.0.1\n"
        f"  port: {port}\n"
    )
    _write_atomic(profile_path / "http.yml", http)

    return BotProfile(name=name, path=profile_path, http_port=port, rom_file=profile.rom_file)


def launch_settings(mode: str, speed: int | None) -> tuple[int, bool]:
    """Return (speed, video_enabled). Manual is playable by default."""
    manual = mode.strip().casefold() == "manual"
    if speed is None:
        return (1 if manual else 0), manual
    return speed, manual


def _log_tail(path: Path, lines: int = 20) -> str:
    try:
        content = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(content[-lines:])


def launch_bot(
    config: Config,
    bot_profile: BotProfile,
    *,
    mode: str = "Manual",
    speed: int = 0,
    video: bool = True,
    competitive_filter: bool = False,
    pause_on_hit: bool = True,
) -> BotRun:
    if config.pokebot is None:
        raise BotError("pokebot is not configured")
    python = Path(config.pokebot) / ".venv" / "bin" / "python"
    if not python.is_file():
        raise BotError(f"pokebot Python not found: {python}")

    logs = Path(config.data_dir) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    log_path = logs / f"{bot_profile.name}-{stamp}.log"
    log = log_path.open("a", encoding="utf-8", errors="replace")

    command = [
        str(python),
        "pokebot.py",
        bot_profile.name,
        "-m",
        mode,
        "-s",
        str(speed),
        "-nt",
    ]
    if not video:
        command.append("-nv")
    environment = pokebot_environment(Path(config.pokebot))
    environment["PBG3_COMPETITIVE_FILTER"] = "1" if competitive_filter else "0"
    environment["PBG3_PAUSE_ON_HIT"] = "1" if pause_on_hit else "0"
    hit_marker = None
    if pause_on_hit:
        hit_marker = Path(config.data_dir) / "run" / "hit.json"
        hit_marker.parent.mkdir(parents=True, exist_ok=True)
        hit_marker.unlink(missing_ok=True)
        environment["PBG3_HIT_MARKER"] = str(hit_marker)
    else:
        environment.pop("PBG3_HIT_MARKER", None)
    try:
        process = subprocess.Popen(
            command,
            cwd=config.pokebot,
            env=environment,
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
    except OSError as error:
        log.close()
        raise BotError(f"could not launch pokebot: {error}") from error

    if process.stdin is not None:
        # Answer any unexpected update prompt with "no"; GUI mode does not need stdin.
        process.stdin.write("n\n")
        process.stdin.flush()

    return BotRun(
        process=process,
        profile=bot_profile,
        log_path=log_path,
        hit_marker=hit_marker,
    )


def fetch_emulator(port: int, timeout: float = 2.0) -> dict | None:
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/emulator", timeout=timeout
        ) as response:
            data = json.loads(response.read().decode("utf-8"))
        return data if isinstance(data, dict) else None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return None


def wait_for_fps(port: int, initial: dict, timeout: float = 3.0) -> dict:
    """Return emulator data after pokebot has published a real FPS sample."""
    data = initial
    if data.get("current_fps"):
        return data
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        time.sleep(0.2)
        latest = fetch_emulator(port)
        if latest is not None:
            data = latest
        if data.get("current_fps"):
            return data
    return data


def wait_for_http(bot_run: BotRun, timeout: int = 90) -> dict:
    deadline = time.monotonic() + timeout
    last_error: str | None = None
    url = f"http://127.0.0.1:{bot_run.profile.http_port}/emulator"
    while time.monotonic() < deadline:
        if bot_run.process.poll() is not None:
            raise BotError(
                f"pokebot exited with {bot_run.process.returncode}; "
                f"log: {bot_run.log_path}\n{_log_tail(bot_run.log_path)}"
            )
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                data = json.loads(response.read().decode("utf-8"))
            if isinstance(data, dict) and "bot_mode" in data:
                return data
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as error:
            last_error = str(error)
        time.sleep(0.5)
    raise BotError(
        f"pokebot did not reach HTTP health on port {bot_run.profile.http_port}: "
        f"{last_error}; log: {bot_run.log_path}"
    )


def stop_bot(bot_run: BotRun, timeout: int = 30) -> None:
    if bot_run.process.poll() is not None:
        return
    try:
        os.kill(bot_run.process.pid, signal.SIGCONT)
    except ProcessLookupError:
        return
    bot_run.process.terminate()
    try:
        bot_run.process.wait(timeout=timeout)
        return
    except subprocess.TimeoutExpired:
        pass
    bot_run.process.kill()
    bot_run.process.wait()
