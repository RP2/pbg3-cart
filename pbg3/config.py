"""Configuration and tool discovery."""

from __future__ import annotations

import json
import os
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path


class ConfigError(RuntimeError):
    """Raised when configuration is invalid or incomplete."""


@dataclass(frozen=True)
class Config:
    flashgbx: Path | None
    pokebot: Path | None
    config_path: Path
    data_dir: Path


def _xdg_config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def _xdg_data_home() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def default_config_path() -> Path:
    return Path(os.environ.get("PBG3_CONFIG") or _xdg_config_home() / "pbg3-cart" / "config.toml")


def default_data_dir() -> Path:
    return Path(os.environ.get("PBG3_DATA") or _xdg_data_home() / "pbg3-cart")


def _expand(value: str | os.PathLike[str] | None) -> Path | None:
    return Path(value).expanduser() if value else None


def _newest(paths: list[Path]) -> Path | None:
    existing = [path for path in paths if path.exists()]
    return max(existing, key=lambda path: path.stat().st_mtime, default=None)


def detect_flashgbx() -> Path | None:
    found = shutil.which("flashgbx") or shutil.which("FlashGBX")
    if found:
        return Path(found)

    home = Path.home()
    patterns = (
        "Desktop/FlashGBX-*.appimage",
        "Desktop/FlashGBX-*.AppImage",
        "Downloads/FlashGBX-*.appimage",
        "Downloads/FlashGBX-*.AppImage",
        "FlashGBX-*.appimage",
        "FlashGBX-*.AppImage",
    )
    return _newest([path for pattern in patterns for path in home.glob(pattern)])


def detect_pokebot() -> Path | None:
    home = Path.home()
    patterns = (
        "Desktop/pokebot-*/pokebot.py",
        "Desktop/pokebot-gen3/pokebot.py",
        "Downloads/pokebot-*/pokebot.py",
        "pokebot-gen3/pokebot.py",
        "Projects/*/pokebot*/pokebot.py",
    )
    found = _newest([path for pattern in patterns for path in home.glob(pattern)])
    return found.parent if found else None


def load_config(path: Path | None = None) -> Config:
    """Load config, falling back to environment overrides and auto-detection."""
    config_path = Path(path) if path is not None else default_config_path()
    flashgbx = _expand(os.environ.get("PBG3_FLASHGBX"))
    pokebot = _expand(os.environ.get("PBG3_POKEBOT"))

    if config_path.is_file():
        try:
            document = tomllib.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, tomllib.TOMLDecodeError) as error:
            raise ConfigError(f"cannot read {config_path}: {error}") from error

        paths = document.get("paths", {})
        if not isinstance(paths, dict):
            raise ConfigError(f"{config_path}: [paths] must be a table")
        if flashgbx is None:
            flashgbx = _expand(paths.get("flashgbx"))
        if pokebot is None:
            pokebot = _expand(paths.get("pokebot"))

    if flashgbx is None:
        flashgbx = detect_flashgbx()
    if pokebot is None:
        pokebot = detect_pokebot()

    return Config(
        flashgbx=flashgbx,
        pokebot=pokebot,
        config_path=config_path,
        data_dir=Path(os.environ.get("PBG3_DATA") or default_data_dir()).expanduser(),
    )


def write_config(path: Path, flashgbx: Path, pokebot: Path) -> None:
    """Write a minimal config file atomically."""
    path = Path(path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    text = (
        "# pbg3-cart configuration\n"
        "[paths]\n"
        f"flashgbx = {json.dumps(str(flashgbx))}\n"
        f"pokebot = {json.dumps(str(pokebot))}\n"
    )
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    os.replace(temporary, path)
