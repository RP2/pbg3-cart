"""Command-line entry point."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .config import ConfigError, detect_flashgbx, detect_pokebot, load_config, write_config
from .doctor import exit_code, render, run_checks


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pbg3", description="Safe cartridge-backed pokebot sessions.")
    parser.add_argument("--config", type=Path, help="config file (default: XDG config path)")
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("doctor", help="check tools, reader access, and the workstation")

    init = subparsers.add_parser("init", help="write the tool paths to config")
    init.add_argument("--flashgbx", type=Path, help="FlashGBX AppImage or binary")
    init.add_argument("--pokebot", type=Path, help="pokebot-gen3 directory")
    init.add_argument("--force", action="store_true", help="overwrite an existing config")

    subparsers.add_parser("version", help="print the pbg3-cart version")
    return parser


def _resolve_paths(args: argparse.Namespace, config) -> tuple[Path | None, Path | None]:
    flashgbx = args.flashgbx.expanduser() if args.flashgbx else config.flashgbx
    pokebot = args.pokebot.expanduser() if args.pokebot else config.pokebot
    if flashgbx is None:
        flashgbx = detect_flashgbx()
    if pokebot is None:
        pokebot = detect_pokebot()
    return flashgbx, pokebot


def _validate_paths(flashgbx: Path | None, pokebot: Path | None) -> list[str]:
    errors = []
    if flashgbx is None:
        errors.append("FlashGBX not found; pass --flashgbx PATH")
    elif not flashgbx.is_file():
        errors.append(f"FlashGBX is not a file: {flashgbx}")
    elif not os.access(flashgbx, os.X_OK):
        errors.append(f"FlashGBX is not executable: {flashgbx}")

    if pokebot is None:
        errors.append("pokebot not found; pass --pokebot PATH")
    elif not (pokebot / "pokebot.py").is_file():
        errors.append(f"pokebot.py not found under: {pokebot}")
    elif not (pokebot / ".venv" / "bin" / "python").is_file():
        errors.append(f"pokebot .venv not found under: {pokebot}; create it with uv")
    return errors


def cmd_init(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.config_path.exists() and not args.force:
        print(f"error: {config.config_path} already exists (use --force)", file=sys.stderr)
        return 2

    flashgbx, pokebot = _resolve_paths(args, config)
    errors = _validate_paths(flashgbx, pokebot)
    if errors:
        for error in errors:
            print(f"error: {error}", file=sys.stderr)
        return 2

    write_config(config.config_path, flashgbx, pokebot)
    print(f"wrote {config.config_path}")
    print(f"  flashgbx = {flashgbx}")
    print(f"  pokebot  = {pokebot}")
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    checks = run_checks(config)
    render(checks)
    return exit_code(checks)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "version":
        print(f"pbg3 {__version__}")
        return 0

    try:
        if args.command == "init":
            return cmd_init(args)
        if args.command == "doctor":
            return cmd_doctor(args)
    except ConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(f"unknown command: {args.command}", file=sys.stderr)
    return 2
