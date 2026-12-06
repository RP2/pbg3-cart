"""Interactive terminal menu used when pbg3.py is run without a subcommand."""

from __future__ import annotations

import subprocess
import sys
from datetime import datetime
from pathlib import Path

from .cart import list_profiles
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


def _run(*args: str) -> int:
    result = subprocess.run([sys.executable, str(ENTRYPOINT), *args], cwd=ENTRYPOINT.parent)
    return result.returncode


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


def _start_run(data_dir: Path, label: str, mode: str) -> None:
    state = read_state(data_dir)
    if state is not None and is_pid_alive(state.wrapper_pid):
        print(f"Session already active: {state.label} (pid {state.wrapper_pid})")
        return
    logs = Path(data_dir) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_path = logs / f"tui-run-{datetime.now().strftime('%Y%m%dT%H%M%S')}.log"
    log = log_path.open("a", encoding="utf-8", errors="replace")
    process = subprocess.Popen(
        [
            sys.executable,
            str(ENTRYPOINT),
            "run",
            "--cart",
            label,
            "--mode",
            mode,
        ],
        cwd=ENTRYPOINT.parent,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    print(f"Started session pid {process.pid}")
    print(f"Log: {log_path}")
    print("The pokebot GUI will open. Use Status / Stop from this menu.")


def _menu_text(config_path: Path | None) -> tuple[Path, str]:
    try:
        config = load_config(config_path)
        data_dir = config.data_dir
        status = _status_line(data_dir)
    except ConfigError as error:
        data_dir = Path.home() / ".local" / "share" / "pbg3-cart"
        status = f"{RED}config error: {error}{RESET}"
    return data_dir, status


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
    print(" 10) Write test (advanced)")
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
            _run("doctor")
            _pause()
        elif choice == "2":
            _run("carts")
            _pause()
        elif choice == "3":
            label = input("New cartridge label: ").strip()
            if label:
                _run("add", label)
            _pause()
        elif choice == "4":
            label = _choose_profile(data_dir)
            if label:
                _run("refresh", "--cart", label)
            _pause()
        elif choice == "5":
            label = _choose_profile(data_dir)
            if label:
                mode = _choose_mode()
                _start_run(data_dir, label, mode)
        elif choice == "6":
            _run("status")
            _pause()
        elif choice == "7":
            _run("stop", "--no-wait")
        elif choice == "8":
            label = _choose_profile(data_dir)
            if label:
                _run("sync", "--cart", label)
            _pause()
        elif choice == "9":
            label = _choose_profile(data_dir)
            if label:
                _run("rtc", "--cart", label)
                answer = input("Set RTC from system time now? [y/N]: ").strip().lower()
                if answer == "y":
                    _run("rtc", "--cart", label, "--confirm")
            _pause()
        elif choice == "10":
            label = _choose_profile(data_dir)
            if label:
                print("This restores the identical save core; it consumes a flash write cycle.")
                if input("Type WRITE to continue: ").strip() == "WRITE":
                    _run("write-test", "--cart", label, "--confirm")
            _pause()
