"""Interactive terminal menu used when pbg3.py is run without a subcommand."""

from __future__ import annotations

import signal
import subprocess
import sys
from pathlib import Path

from .cart import list_profiles, load_profile
from .config import ConfigError, load_config
from .session import is_pid_alive, read_state

CLEAR = "\033[2J\033[H"
BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
RED = "\033[31m"
RESET = "\033[0m"

ENTRYPOINT = Path(__file__).resolve().parents[1] / "pbg3.py"


def _clear() -> None:
    sys.stdout.write(CLEAR)
    sys.stdout.flush()


def _pause() -> None:
    try:
        input("\nPress Enter to return...")
    except (EOFError, KeyboardInterrupt):
        pass


def _run(*args: str, config_path: Path | None = None) -> int:
    command = [sys.executable, str(ENTRYPOINT)]
    if config_path is not None:
        command.extend(["--config", str(config_path)])
    command.extend(args)
    process = subprocess.Popen(
        command,
        cwd=ENTRYPOINT.parent,
        start_new_session=True,
    )
    try:
        return process.wait()
    except KeyboardInterrupt:
        print("\nInterrupt received; stopping safely...")
        try:
            process.send_signal(signal.SIGINT)
            return process.wait(timeout=60)
        except subprocess.TimeoutExpired:
            print("Command did not exit within 60s; leaving it running.")
            return 130


def _status_line(data_dir: Path) -> str:
    state = read_state(data_dir)
    if state is None:
        return f"{DIM}no active session{RESET}"
    alive = is_pid_alive(state.wrapper_pid)
    color = GREEN if alive else RED
    label = "running" if alive else "stale"
    return f"{color}{state.label}{RESET} | {state.mode} | pid {state.wrapper_pid} | {label}"


def _choose_profile(data_dir: Path) -> str | None:
    profiles = list_profiles(data_dir)
    if not profiles:
        print("No cartridge profiles. Use 'Add cartridge' first.")
        return None
    for index, profile in enumerate(profiles, start=1):
        game = profile.game_name or profile.game_title
        print(f"  {index}) {profile.label:<16} {profile.game_code}  {game}")
    choice = input("Cartridge number or label: ").strip()
    if not choice:
        return None
    if choice.isdigit():
        index = int(choice) - 1
        if 0 <= index < len(profiles):
            return profiles[index].label
        return None
    return choice


def _choose_mode() -> str:
    modes = [
        ("Manual", "start idle at 1x with video on; choose a hunt in the GUI"),
        ("Starters", "starter shiny hunt, unthrottled"),
        ("Static Soft Resets", "legendary/static soft resets, unthrottled"),
        ("Static Run Away", "static encounters, run away"),
        ("Static Gift Resets", "gift/static resets"),
        ("Level Grind", "level grinding"),
        ("EV Train", "EV training"),
        ("Sweet Scent", "wild encounters via Sweet Scent"),
        ("Fishing", "fishing encounters"),
        ("Custom...", "type an exact pokebot mode name"),
    ]
    print("Initial bot mode (you can change it later in the pokebot GUI):")
    for index, (name, description) in enumerate(modes, start=1):
        print(f"  {index:2}) {name:<22} {description}")
    while True:
        choice = input("Mode [1 = Manual]: ").strip()
        if not choice:
            return "Manual"
        if choice.isdigit():
            index = int(choice) - 1
            if 0 <= index < len(modes):
                name = modes[index][0]
                if name == "Custom...":
                    custom = input("Exact pokebot mode name: ").strip()
                    return custom or "Manual"
                return name
            print("Invalid mode number.")
            continue
        return choice


def _run_command(config_path: Path | None, *args: str) -> int:
    if config_path is None:
        return _run(*args)
    return _run(*args, config_path=config_path)


def _start_run(
    data_dir: Path,
    label: str,
    mode: str,
    config_path: Path | None = None,
) -> int:
    state = read_state(data_dir)
    if state is not None and is_pid_alive(state.wrapper_pid):
        print(f"Session already active: {state.label} (pid {state.wrapper_pid})")
        return 1
    print(f"Starting {label} in {mode}.")
    print("The pokebot GUI shows live stats. Press Ctrl+C here to stop and return to the menu.")
    return _run_command(config_path, "run", "--cart", label, "--mode", mode)


def _menu_text(config_path: Path | None) -> tuple[Path, str]:
    try:
        config = load_config(config_path)
        data_dir = config.data_dir
        status = _status_line(data_dir)
    except ConfigError as error:
        data_dir = Path.home() / ".local" / "share" / "pbg3-cart"
        status = f"{RED}config error: {error}{RESET}"
    return data_dir, status


def _advanced_menu(data_dir: Path, config_path: Path | None = None) -> None:
    while True:
        _clear()
        print(f"{BOLD}Advanced{RESET}")
        print()
        print("  1) Write test")
        print("  2) Remove cartridge")
        print("  3) Toggle competitive catch filter")
        print("  4) Toggle pause on hit")
        print("  b) Back")
        try:
            choice = input("\nSelect: ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if choice in {"b", "back", "q", "quit", ""}:
            return
        if choice == "1":
            label = _choose_profile(data_dir)
            if label:
                print("This restores the identical save core; it consumes a flash write cycle.")
                if input("Type WRITE to continue: ").strip() == "WRITE":
                    _run_command(config_path, "write-test", "--cart", label, "--confirm")
            _pause()
        elif choice == "2":
            label = _choose_profile(data_dir)
            if label:
                print(f"This removes local profile, backups, logs, and bot profile for {label}.")
                print("The physical cartridge is not touched. Shared ROMs stay.")
                if input(f"Type {label} to confirm: ").strip() == label:
                    _run_command(config_path, "remove", "--cart", label, "--confirm")
                else:
                    print("Canceled.")
            _pause()
        elif choice == "3":
            label = _choose_profile(data_dir)
            if label:
                profile = load_profile(data_dir, label)
                flag = "--off" if profile.competitive_filter else "--on"
                _run_command(config_path, "catch-filter", "--cart", label, flag)
            _pause()
        elif choice == "4":
            label = _choose_profile(data_dir)
            if label:
                profile = load_profile(data_dir, label)
                flag = "--off" if profile.pause_on_hit else "--on"
                _run_command(config_path, "pause-on-hit", "--cart", label, flag)
            _pause()


def _one_round(config_path: Path | None) -> str:
    data_dir, status = _menu_text(config_path)
    _clear()
    print(f"{BOLD}pbg3-cart{RESET}")
    print(f"Session: {status}")
    print(f"{DIM}Data: {data_dir}{RESET}")
    print()
    print("  1) Doctor")
    print("  2) Carts")
    print("  3) Add cartridge")
    print("  4) Refresh cartridge")
    print("  5) Run session")
    print("  6) Status")
    print("  7) Stop session")
    print("  8) Sync latest save")
    print("  9) RTC status / set")
    print(" 10) Advanced")
    print("  q) Quit")
    return input("\nSelect: ").strip().lower()


def run_tui(config_path: Path | None = None) -> int:
    while True:
        try:
            choice = _one_round(config_path)
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if choice in {"q", "quit", "exit"}:
            return 0

        try:
            config = load_config(config_path)
        except ConfigError as error:
            print(f"error: {error}")
            _pause()
            continue
        data_dir = config.data_dir

        if choice == "1":
            _run_command(config_path, "doctor")
            _pause()
        elif choice == "2":
            _run_command(config_path, "carts")
            _pause()
        elif choice == "3":
            label = input("New cartridge label: ").strip()
            if label:
                _run_command(config_path, "add", label)
            _pause()
        elif choice == "4":
            label = _choose_profile(data_dir)
            if label:
                _run_command(config_path, "refresh", "--cart", label)
            _pause()
        elif choice == "5":
            label = _choose_profile(data_dir)
            if label:
                mode = _choose_mode()
                if _start_run(data_dir, label, mode, config_path) != 0:
                    _pause()
        elif choice == "6":
            _run_command(config_path, "status")
            _pause()
        elif choice == "7":
            _run_command(config_path, "stop", "--no-wait")
        elif choice == "8":
            label = _choose_profile(data_dir)
            if label:
                _run_command(config_path, "sync", "--cart", label)
            _pause()
        elif choice == "9":
            label = _choose_profile(data_dir)
            if label:
                _run_command(config_path, "rtc", "--cart", label)
                answer = input("Set RTC from system time now? [y/N]: ").strip().lower()
                if answer == "y":
                    _run_command(config_path, "rtc", "--cart", label, "--confirm")
            _pause()
        elif choice == "10":
            _advanced_menu(data_dir, config_path)
