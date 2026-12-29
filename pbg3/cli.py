"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
import urllib.error
import urllib.request
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from . import __version__
from .bot import (
    BotError,
    BotRun,
    launch_bot,
    launch_settings,
    prepare_bot_profile,
    stop_bot,
    wait_for_fps,
    wait_for_http,
)
from .backup import BackupError, backup_cart, validate_restore_source
from .cart import (
    CartError,
    add_cart,
    list_profiles,
    load_profile,
    refresh_profile_from_cart,
    remove_cart,
    set_competitive_filter,
    set_pause_on_hit,
    set_write_policy,
)
from .checkpoint import (
    CheckpointError,
    request_checkpoint,
    wait_for_checkpoint_snapshot,
)
from .config import ConfigError, detect_flashgbx, detect_pokebot, load_config, write_config
from .doctor import exit_code, render, run_checks
from .flashgbx import FlashGBX, FlashGBXError
from .rtc import RtcError, read_rtc_status, set_rtc
from .session import (
    CartLock,
    SessionError,
    SessionLock,
    SessionState,
    is_pid_alive,
    read_state,
    write_state,
)
from .stats import (
    LiveStats,
    fetch_json,
    format_hit_marker,
    format_shiny,
    format_stats,
    shiny_warning,
)
from .sync import (
    SyncError,
    clear_pending_sync,
    latest_snapshot,
    load_pending_sync,
    record_pending_sync,
    snapshot_names,
    sync_snapshot,
)
from .write_test import WriteTestError, write_test


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pbg3", description="Safe cartridge-backed pokebot sessions.")
    parser.add_argument("--config", type=Path, help="config file (default: XDG config path)")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("doctor", help="check tools, reader access, and the workstation")

    init = subparsers.add_parser("init", help="write the tool paths to config")
    init.add_argument("--flashgbx", type=Path, help="FlashGBX AppImage or binary")
    init.add_argument("--pokebot", type=Path, help="pokebot-gen3 directory")
    init.add_argument("--force", action="store_true", help="overwrite an existing config")

    add = subparsers.add_parser("add", help="read a cartridge and create a profile")
    add.add_argument("label", help="profile label, for example emerald")
    add.add_argument(
        "--allow-unknown-rom",
        action="store_true",
        help="allow a game code outside the supported list",
    )
    add.add_argument(
        "--allow-bad-rom-checksum",
        action="store_true",
        help="allow a dumped ROM whose checksum does not match FlashGBX's database",
    )

    subparsers.add_parser("carts", help="list cartridge profiles")

    remove = subparsers.add_parser(
        "remove",
        help="remove a local cartridge profile, backups, bot profile, and logs",
    )
    remove.add_argument("--cart", required=True, help="cartridge profile label")
    remove.add_argument(
        "--confirm",
        action="store_true",
        help="confirm local profile removal; the cartridge is not touched",
    )

    protect = subparsers.add_parser("protect", help="mark a cartridge profile read-only")
    protect.add_argument("--cart", required=True, help="cartridge profile label")

    catch_filter = subparsers.add_parser(
        "catch-filter",
        help="enable or disable the bundled competitive catch filter for a profile",
    )
    catch_filter.add_argument("--cart", required=True, help="cartridge profile label")
    catch_filter_mode = catch_filter.add_mutually_exclusive_group(required=True)
    catch_filter_mode.add_argument(
        "--on",
        action="store_true",
        help="enable competitive catch filter matches",
    )
    catch_filter_mode.add_argument(
        "--off",
        action="store_true",
        help="disable competitive catch filter matches (shiny-only)",
    )

    pause_on_hit = subparsers.add_parser(
        "pause-on-hit",
        help="pause the emulator and prompt when a shiny or filtered hit appears",
    )
    pause_on_hit.add_argument("--cart", required=True, help="cartridge profile label")
    pause_on_hit_mode = pause_on_hit.add_mutually_exclusive_group(required=True)
    pause_on_hit_mode.add_argument(
        "--on",
        action="store_true",
        help="pause on hit",
    )
    pause_on_hit_mode.add_argument(
        "--off",
        action="store_true",
        help="do not pause on hit",
    )

    allow_writes = subparsers.add_parser(
        "allow-writes",
        help="enable verified writes for a cartridge profile",
    )
    allow_writes.add_argument("--cart", required=True, help="cartridge profile label")
    allow_writes.add_argument(
        "--confirm",
        action="store_true",
        help="confirm you have a backup and accept verified writes to this cartridge",
    )

    refresh = subparsers.add_parser(
        "refresh",
        help="re-read the cartridge save and update the profile baseline",
    )
    refresh.add_argument("--cart", required=True, help="cartridge profile label")

    write_test_parser = subparsers.add_parser(
        "write-test",
        help="back up the cart save and optionally restore the identical core",
    )
    write_test_parser.add_argument("--cart", required=True, help="cartridge profile label")
    write_test_parser.add_argument(
        "--confirm",
        action="store_true",
        help="actually restore the identical core; without this only the backup is made",
    )

    backup_parser = subparsers.add_parser("backup", help="back up the cartridge save")
    backup_parser.add_argument("--cart", required=True, help="cartridge profile label")
    backup_parser.add_argument("--out", type=Path, help="output file")

    restore_parser = subparsers.add_parser(
        "restore",
        help="restore a save file to the cartridge with backup and readback",
    )
    restore_parser.add_argument("--cart", required=True, help="cartridge profile label")
    restore_parser.add_argument("source", type=Path, help="save file to restore")
    restore_parser.add_argument(
        "--confirm",
        action="store_true",
        help="confirm the verified restore and flash write",
    )

    logs_parser = subparsers.add_parser("logs", help="list or tail session logs")
    logs_parser.add_argument("--tail", type=int, help="print the last N lines of the newest log")

    rtc_parser = subparsers.add_parser("rtc", help="inspect or set the cartridge RTC")
    rtc_parser.add_argument("--cart", required=True, help="cartridge profile label")
    rtc_parser.add_argument(
        "--confirm",
        action="store_true",
        help="write the RTC from system time when it is out of tolerance",
    )

    run_parser = subparsers.add_parser("run", help="prepare and launch a pokebot session")
    run_parser.add_argument("--cart", required=True, help="cartridge profile label")
    run_parser.add_argument("--mode", default="Manual", help="initial bot mode")
    run_parser.add_argument(
        "--speed",
        type=int,
        default=None,
        choices=[0, 1, 2, 3, 4, 8, 16, 32],
        help="emulation speed; default 1 for Manual, 0 otherwise",
    )
    run_parser.add_argument(
        "--smoke",
        action="store_true",
        help="wait for HTTP health, print status, then stop",
    )

    sync_parser = subparsers.add_parser("sync", help="sync the latest in-game save to the cartridge")
    sync_parser.add_argument("--cart", required=True, help="cartridge profile label")

    status_parser = subparsers.add_parser("status", help="show the active session")
    status_parser.add_argument("--json", action="store_true", help="print JSON")

    subparsers.add_parser("stats", help="print current stats and recent shinies")

    stop_parser = subparsers.add_parser("stop", help="stop the active session gracefully")
    stop_parser.add_argument(
        "--no-wait",
        action="store_true",
        help="send the stop signal and return immediately",
    )
    stop_parser.add_argument(
        "--checkpoint",
        action="store_true",
        help="run SaveAndQuit and wait for the in-game save to sync before stopping",
    )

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


def cmd_add(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2
    if config.pokebot is None:
        print("error: pokebot not configured; run pbg3 init", file=sys.stderr)
        return 2
    backend = FlashGBX(config.flashgbx, config.data_dir)
    print(f"reading cartridge (read-only) into {config.data_dir}")
    try:
        with SessionLock(config.data_dir, args.label), CartLock(config.data_dir):
            profile = add_cart(
                config.data_dir,
                config.pokebot / "roms",
                args.label,
                backend,
                allow_unknown_rom=args.allow_unknown_rom,
                allow_bad_rom_checksum=args.allow_bad_rom_checksum,
                progress=_render_rom_progress,
                status=lambda message: print(f"  {message}...", flush=True),
            )
    finally:
        sys.stderr.write("\n")
        sys.stderr.flush()
    print(f"profile: {profile.label}")
    print(f"  game:    {profile.game_name or profile.game_title} ({profile.game_code})")
    print(f"  ROM:     {profile.rom_file} ({profile.rom_source})")
    print(f"  ROM sha1:{profile.rom_sha1}")
    print(f"  save:    {profile.save_sha256} ({profile.save_size} bytes)")
    print(f"  RTC:     {'captured' if profile.has_rtc else 'not present'}")
    print(f"  writes:  {'allowed' if profile.writable else 'read-only'}")
    if profile.fingerprint:
        print(f"  save id: {profile.fingerprint[:16]}")
    return 0


def _render_rom_progress(read: int, total: int | None) -> None:
    mib = read / (1024 * 1024)
    if total:
        total_mib = total / (1024 * 1024)
        percent = min(100, int(read * 100 / total))
        sys.stderr.write(f"\r  ROM {mib:6.2f}/{total_mib:6.2f} MiB {percent:3d}%")
        if read >= total:
            sys.stderr.write("\n")
    else:
        sys.stderr.write(f"\r  ROM {mib:6.2f} MiB")
    sys.stderr.flush()


def cmd_carts(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    profiles = list_profiles(config.data_dir)
    if not profiles:
        print("no cartridge profiles")
        return 0
    for profile in profiles:
        game = profile.game_name or profile.game_title
        policy = "writable" if profile.writable else "read-only"
        ident = f" id={profile.fingerprint[:10]}" if profile.fingerprint else ""
        filter_state = "comp-filter" if profile.competitive_filter else "shiny-only"
        pause_state = "pause-hit" if profile.pause_on_hit else "no-pause"
        status_parts = [policy, filter_state, pause_state]
        if load_pending_sync(config.data_dir, profile.label) is not None:
            status_parts.append("pending-sync")
        print(
            f"{profile.label:<16} {profile.game_code}  {game}  "
            f"rom={profile.rom_sha1[:12]} ({profile.rom_source})  "
            f"[{', '.join(status_parts)}]{ident}"
        )
    return 0


def cmd_remove(args: argparse.Namespace) -> int:
    if not args.confirm:
        print(
            "error: --confirm is required; this removes local profiles, backups, logs, and bot profile; "
            "the cartridge is not touched",
            file=sys.stderr,
        )
        return 2
    config = load_config(args.config)
    state = read_state(config.data_dir)
    if state is not None and state.label == args.cart and is_pid_alive(state.wrapper_pid):
        print(
            f"error: cannot remove {args.cart}: an active session is using it; run pbg3 stop first",
            file=sys.stderr,
        )
        return 1
    removed = remove_cart(config.data_dir, args.cart, config.pokebot)
    print(f"removed: {args.cart}")
    for path in removed:
        print(f"  {path}")
    print("cartridge untouched")
    return 0


def cmd_backup(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2
    backend = FlashGBX(config.flashgbx, config.data_dir)
    with CartLock(config.data_dir):
        result = backup_cart(
            config.data_dir,
            args.cart,
            backend,
            out_path=args.out,
            status=lambda message: print(f"  {message}...", flush=True),
        )
    print(f"backup: {result.path}")
    print(f"core sha256: {result.core_sha256}")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    if not args.confirm:
        print(
            "error: --confirm is required; this writes a save file to the cartridge",
            file=sys.stderr,
        )
        return 2
    config = load_config(args.config)
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2
    backend = FlashGBX(config.flashgbx, config.data_dir)
    with SessionLock(config.data_dir, args.cart), CartLock(config.data_dir):
        validate_restore_source(config.data_dir, args.cart, args.source)
        result = sync_snapshot(
            config.data_dir,
            args.cart,
            backend,
            args.source,
            stable_seconds=0,
            status=lambda message: print(f"  {message}...", flush=True),
        )
    clear_pending_sync(config.data_dir, args.cart)
    print(f"source: {args.source}")
    print(f"core sha256: {result.core_sha256}")
    if not result.wrote:
        print("cartridge already contains this save; no write performed")
        return 0
    print(f"pre-write backup: {result.pre_write_backup}")
    print(f"rolling backup:   {result.rolling_backup}")
    print("restore written and readback verified")
    return 0


def cmd_logs(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    logs_dir = config.data_dir / "logs"
    logs = sorted(logs_dir.glob("*.log")) if logs_dir.is_dir() else []
    if not logs:
        print("no logs")
        return 0
    if args.tail is None:
        for path in logs:
            print(path)
        return 0
    latest = max(logs, key=lambda path: path.stat().st_mtime)
    lines = latest.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines[-max(0, args.tail) :]:
        print(line)
    return 0


def cmd_protect(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    with SessionLock(config.data_dir, args.cart):
        profile = set_write_policy(config.data_dir, args.cart, False)
    print(f"{profile.label}: read-only")
    return 0


def cmd_catch_filter(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    with SessionLock(config.data_dir, args.cart):
        profile = set_competitive_filter(config.data_dir, args.cart, not args.off)
    state = "on (competitive targets)" if profile.competitive_filter else "off (shiny-only)"
    print(f"{profile.label}: competitive catch filter {state}")
    return 0


def cmd_pause_on_hit(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    with SessionLock(config.data_dir, args.cart):
        profile = set_pause_on_hit(config.data_dir, args.cart, not args.off)
    state = "on" if profile.pause_on_hit else "off"
    print(f"{profile.label}: pause on hit {state}")
    return 0


def cmd_allow_writes(args: argparse.Namespace) -> int:
    if not args.confirm:
        print(
            "error: --confirm is required; this enables verified writes to this cartridge",
            file=sys.stderr,
        )
        return 2
    config = load_config(args.config)
    with SessionLock(config.data_dir, args.cart):
        profile = set_write_policy(config.data_dir, args.cart, True)
    print(f"{profile.label}: verified writes enabled")
    print("Every write takes a pre-write backup and readback. This does not make the cartridge expendable.")
    return 0


def cmd_write_test(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2
    backend = FlashGBX(config.flashgbx, config.data_dir)
    with SessionLock(config.data_dir, args.cart), CartLock(config.data_dir):
        result = write_test(
            config.data_dir,
            args.cart,
            backend,
            confirm=args.confirm,
            status=lambda message: print(f"  {message}...", flush=True),
        )
    print(f"cart: {result.label}")
    print(f"pre-write backup: {result.backup_path}")
    print(f"core sha256: {result.core_sha256}")
    if result.wrote:
        print("restored identical core; readback matches")
    else:
        print("dry run only; no cartridge write performed")
        print("re-run with --confirm to perform the identical-core restore")
    return 0


def cmd_rtc(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2
    backend = FlashGBX(config.flashgbx, config.data_dir)
    with ExitStack() as stack:
        if args.confirm:
            stack.enter_context(SessionLock(config.data_dir, args.cart))
        stack.enter_context(CartLock(config.data_dir))
        status = read_rtc_status(config.data_dir, args.cart, backend)
        print(f"cart: {status.label} ({status.game_code})")
        if not status.has_rtc_game:
            print("RTC: this game has no RTC")
            return 0

        cart_time = status.cart_time.isoformat(sep=" ") if status.cart_time else "not available"
        print(f"cart RTC: {cart_time}")
        print(f"system:   {status.system_time.isoformat(sep=' ')}")
        if status.delta_seconds is not None:
            print(f"delta:    {status.delta_seconds:+d} seconds")
        if not status.needs_set:
            print("RTC: within tolerance")
            return 0

        print("RTC: needs set")
        if not args.confirm:
            print("re-run with --confirm to write the RTC from system time")
            return 0

        result = set_rtc(
            config.data_dir,
            args.cart,
            backend,
            confirm=True,
            status=lambda message: print(f"  {message}...", flush=True),
        )
        if not result.wrote:
            print("RTC already within tolerance; no write performed")
            return 0
        print(f"pre-write backup: {result.backup_path}")
        print(f"RTC set to: {result.target_time.isoformat(sep=' ')}")
        if result.readback_time is not None:
            print(f"readback:   {result.readback_time.isoformat(sep=' ')}")
        print("RTC write verified")
        return 0


def _handle_hit_pause(bot_run: BotRun) -> bool:
    marker = bot_run.hit_marker
    if marker is None:
        return True
    try:
        payload = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        payload = None
    if isinstance(payload, dict) and payload:
        print(format_hit_marker(payload), flush=True)
    else:
        print("[HIT] encounter paused", flush=True)
    print("Emulator paused on hit. Press Enter to continue, Ctrl+C to stop.", flush=True)

    def interrupt(signum, frame) -> None:
        raise KeyboardInterrupt

    previous_sigint = signal.getsignal(signal.SIGINT)
    previous_sigterm = signal.getsignal(signal.SIGTERM)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, interrupt)
    try:
        input()
        resume = True
    except (EOFError, KeyboardInterrupt, OSError):
        resume = False
    finally:
        signal.signal(signal.SIGINT, previous_sigint)
        signal.signal(signal.SIGTERM, previous_sigterm)
    marker.unlink(missing_ok=True)
    try:
        os.kill(bot_run.process.pid, signal.SIGCONT)
    except ProcessLookupError:
        pass
    return resume


def cmd_run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.pokebot is None:
        print("error: pokebot not configured; run pbg3 init", file=sys.stderr)
        return 2
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2

    backend = FlashGBX(config.flashgbx, config.data_dir)
    lock = SessionLock(config.data_dir, args.cart)
    lock.acquire()
    state = SessionState(
        label=args.cart,
        wrapper_pid=os.getpid(),
        bot_pid=None,
        mode=args.mode,
        http_port=None,
        bot_profile=None,
        log_path=None,
        started_at=datetime.now().isoformat(timespec="seconds"),
    )
    write_state(config.data_dir, state)

    bot_run = None
    live_stats: LiveStats | None = None
    stop_requested = False
    try:
        pending = None if args.smoke else load_pending_sync(config.data_dir, args.cart)
        if pending is not None:
            print(f"[pending sync] found unsynced snapshot: {pending}")
            try:
                with CartLock(config.data_dir):
                    result = sync_snapshot(
                        config.data_dir,
                        args.cart,
                        backend,
                        pending,
                        status=lambda message: print(
                            f"  [pending sync] {message}...", flush=True
                        ),
                    )
            except (SyncError, SessionError, FlashGBXError) as error:
                raise BotError(
                    f"could not sync pending snapshot {pending}: {error}. "
                    "Reconnect the cartridge and retry, or resolve the snapshot before starting a new session."
                ) from error
            clear_pending_sync(config.data_dir, args.cart)
            if result.wrote:
                print(
                    f"[pending sync] synced {pending.name} -> {result.core_sha256[:12]}"
                )
            else:
                print("[pending sync] snapshot already synced")
        with CartLock(config.data_dir):
            profile = refresh_profile_from_cart(
                config.data_dir,
                args.cart,
                backend,
                status=lambda message: print(f"  {message}...", flush=True),
            )
        bot_profile = prepare_bot_profile(config, profile)
        saves_dir = bot_profile.path / "saves"
        existing_snapshots = snapshot_names(saves_dir)
        speed, video = launch_settings(args.mode, args.speed)
        print(f"bot profile: {bot_profile.name} ({bot_profile.path})")
        print(f"write policy: {'writable' if profile.writable else 'read-only'}")
        print(
            "catch filter: "
            f"{'competitive targets' if profile.competitive_filter else 'shiny-only'}"
        )
        pause_on_hit = profile.pause_on_hit and sys.stdin.isatty()
        print(f"pause on hit: {'on' if pause_on_hit else 'off'}")
        if profile.pause_on_hit and not pause_on_hit:
            print("pause on hit disabled: stdin is not a TTY")
        print(f"HTTP: http://127.0.0.1:{bot_profile.http_port}/emulator")
        print(f"start: {args.mode} at {speed}x, video {'on' if video else 'off'}")
        bot_run = launch_bot(
            config,
            bot_profile,
            mode=args.mode,
            speed=speed,
            video=video,
            competitive_filter=profile.competitive_filter,
            pause_on_hit=pause_on_hit,
        )
        print(f"log: {bot_run.log_path}")

        state = replace(
            state,
            bot_pid=bot_run.process.pid,
            http_port=bot_profile.http_port,
            bot_profile=str(bot_profile.path),
            log_path=str(bot_run.log_path),
        )
        write_state(config.data_dir, state)

        def request_stop(signum, frame) -> None:
            nonlocal stop_requested
            stop_requested = True

        signal.signal(signal.SIGTERM, request_stop)
        signal.signal(signal.SIGINT, request_stop)

        data = wait_for_http(bot_run)
        data = wait_for_fps(bot_profile.http_port, data)
        game = data.get("game", {}) if isinstance(data.get("game"), dict) else {}
        print(f"mode: {data.get('bot_mode')}")
        print(f"fps: {data.get('current_fps')}")
        print(f"game: {game.get('name')}")
        if args.smoke:
            time.sleep(3)
            print("stopped (smoke); no cartridge write")
            return 0

        shiny_log_path = Path(config.data_dir) / "logs" / f"shiny-{args.cart}.log"
        print(f"shiny log: {shiny_log_path}")
        live_stats = LiveStats(
            bot_profile.http_port,
            output=lambda line: print(line, flush=True),
            shiny_log_path=shiny_log_path,
        )
        live_stats.start()

        if profile.writable:
            print("save snapshots stay local; synced on clean close, pbg3 sync, or stop --checkpoint")
        else:
            print("read-only profile: save sync disabled; snapshots stay local")
        print("cartridge only needed for save sync; safe to disconnect while hunting")
        print("running; Ctrl+C or 'pbg3 stop' to stop")
        shiny_log_on_stop = None
        while bot_run.process.poll() is None:
            if stop_requested:
                shiny_log_on_stop = fetch_json(bot_profile.http_port, "/shiny_log")
                break
            if (
                bot_run.hit_marker is not None
                and bot_run.hit_marker.is_file()
                and not _handle_hit_pause(bot_run)
            ):
                stop_requested = True
                continue
            time.sleep(0.2)
        if stop_requested and bot_run.process.poll() is None:
            stop_bot(bot_run)

        clean_exit = stop_requested or bot_run.process.returncode == 0
        if profile.writable and clean_exit:
            latest = latest_snapshot(saves_dir, exclude=existing_snapshots)
            if latest is not None:
                try:
                    with CartLock(config.data_dir):
                        result = sync_snapshot(
                            config.data_dir,
                            args.cart,
                            backend,
                            latest,
                            status=lambda message: print(f"  [final sync] {message}...", flush=True),
                        )
                    if result.wrote:
                        print(f"[final sync] synced {latest.name} -> {result.core_sha256[:12]}")
                    else:
                        print("[final sync] latest save already synced")
                except (SyncError, SessionError, FlashGBXError) as error:
                    try:
                        record_pending_sync(config.data_dir, args.cart, latest)
                        print(
                            f"[final sync] failed: {error}; "
                            f"unsynced snapshot remembered: {latest}"
                        )
                    except OSError as marker_error:
                        print(
                            f"[final sync] failed: {error}; "
                            f"could not record pending snapshot: {marker_error}"
                        )
                else:
                    clear_pending_sync(config.data_dir, args.cart)
            else:
                print("[final sync] no new in-game save this session; cartridge unchanged")

        if isinstance(shiny_log_on_stop, list):
            current_profile = load_profile(config.data_dir, args.cart)
            warning = shiny_warning(
                shiny_log_on_stop,
                bot_profile.path / "saves",
                current_profile.last_synced_sha256,
            )
            if warning:
                print(warning, flush=True)

        if stop_requested:
            print("stopped by request")
        elif clean_exit:
            print("bot exited with 0")
        else:
            print(f"bot exited with {bot_run.process.returncode}; automatic sync skipped")
        return 0
    finally:
        if live_stats is not None:
            live_stats.stop()
        if bot_run is not None:
            if bot_run.hit_marker is not None:
                bot_run.hit_marker.unlink(missing_ok=True)
            if bot_run.process.poll() is None:
                stop_bot(bot_run)
        lock.release()


def cmd_refresh(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2
    backend = FlashGBX(config.flashgbx, config.data_dir)
    with SessionLock(config.data_dir, args.cart), CartLock(config.data_dir):
        profile = refresh_profile_from_cart(
            config.data_dir,
            args.cart,
            backend,
            status=lambda message: print(f"  {message}...", flush=True),
        )
    print(f"cart: {profile.label}")
    print(f"  game:  {profile.game_name or profile.game_title} ({profile.game_code})")
    print(f"  save:  {profile.save_sha256} ({profile.save_size} bytes)")
    print(f"  RTC:   {'captured' if profile.has_rtc else 'not present'}")
    print(f"  writes:{' allowed' if profile.writable else ' read-only'}")
    if profile.fingerprint:
        print(f"  save id: {profile.fingerprint[:16]}")
    return 0


def cmd_sync(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    if config.flashgbx is None:
        print("error: FlashGBX not configured; run pbg3 init", file=sys.stderr)
        return 2
    if config.pokebot is None:
        print("error: pokebot not configured; run pbg3 init", file=sys.stderr)
        return 2
    profile = load_profile(config.data_dir, args.cart)
    if not profile.writable:
        print("error: profile is read-only; refusing save sync", file=sys.stderr)
        return 1
    saves_dir = config.pokebot / "profiles" / f"pbg3-{args.cart}" / "saves"
    snapshot = load_pending_sync(config.data_dir, args.cart) or latest_snapshot(saves_dir)
    if snapshot is None:
        print(f"error: no save snapshots found in {saves_dir}", file=sys.stderr)
        return 1
    backend = FlashGBX(config.flashgbx, config.data_dir)
    with SessionLock(config.data_dir, args.cart), CartLock(config.data_dir):
        result = sync_snapshot(
            config.data_dir,
            args.cart,
            backend,
            snapshot,
            status=lambda message: print(f"  {message}...", flush=True),
        )
    clear_pending_sync(config.data_dir, args.cart)
    print(f"snapshot: {result.snapshot}")
    print(f"core sha256: {result.core_sha256}")
    if not result.wrote:
        print("already synced; no cartridge write performed")
        return 0
    print(f"pre-write backup: {result.pre_write_backup}")
    print(f"rolling backup:   {result.rolling_backup}")
    print("save core written and readback verified")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    state = read_state(config.data_dir)
    if state is None:
        if args.json:
            print(json.dumps({"active": False}, indent=2))
        else:
            print("no active session")
        return 0

    alive = is_pid_alive(state.wrapper_pid)
    emulator = None
    error = None
    if state.http_port is not None:
        try:
            with urllib.request.urlopen(
                f"http://127.0.0.1:{state.http_port}/emulator", timeout=2
            ) as response:
                emulator = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            error = str(exc)

    payload = {
        "active": True,
        "alive": alive,
        "state": state.to_dict(),
        "emulator": emulator,
        "error": error,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
        return 0

    print(f"session: {state.label}")
    print(f"wrapper pid: {state.wrapper_pid} ({'alive' if alive else 'dead'})")
    if state.bot_pid is not None:
        print(f"bot pid: {state.bot_pid}")
    print(f"mode: {state.mode}")
    print(f"started: {state.started_at}")
    if state.http_port is not None:
        print(f"HTTP: http://127.0.0.1:{state.http_port}/emulator")
    if emulator:
        game = emulator.get("game", {}) if isinstance(emulator.get("game"), dict) else {}
        fps = emulator.get("current_fps")
        fps_text = str(fps) if fps else "warming up"
        print(
            f"bot: {emulator.get('bot_mode')} "
            f"fps={fps_text} game={game.get('name')}"
        )
        stats = fetch_json(state.http_port, "/stats") if state.http_port else None
        if isinstance(stats, dict):
            print(format_stats(stats, emulator))
    elif error:
        print(f"bot: not responding ({error})")
    if not alive:
        print("note: stale state; the wrapper process is gone")
    return 0


def cmd_stats(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    state = read_state(config.data_dir)
    if state is None or state.http_port is None:
        print("no active session")
        return 1
    emulator = fetch_json(state.http_port, "/emulator")
    stats = fetch_json(state.http_port, "/stats")
    if not isinstance(emulator, dict) or not isinstance(stats, dict):
        print("bot is not responding")
        return 1
    print(format_stats(stats, emulator))
    shiny_log = fetch_json(state.http_port, "/shiny_log")
    if isinstance(shiny_log, list):
        for entry in shiny_log[-10:]:
            print(format_shiny(entry))
    return 0


def cmd_stop(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    state = read_state(config.data_dir)
    if state is None:
        print("no active session")
        return 1
    if not is_pid_alive(state.wrapper_pid):
        print("session wrapper is not alive; stale state")
        return 1

    if args.checkpoint:
        if args.no_wait:
            print("error: --checkpoint cannot be combined with --no-wait", file=sys.stderr)
            return 2
        if config.pokebot is None or config.flashgbx is None:
            print("error: pokebot and FlashGBX must be configured; run pbg3 init", file=sys.stderr)
            return 2
        if state.http_port is None:
            print("error: session has no HTTP port", file=sys.stderr)
            return 2
        profile = load_profile(config.data_dir, state.label)
        if not profile.writable:
            print("profile is read-only; refusing checkpoint; stopping normally")
        else:
            backend = FlashGBX(config.flashgbx, config.data_dir)
            saves_dir = config.pokebot / "profiles" / f"pbg3-{state.label}" / "saves"
            before = (
                {path.name for path in saves_dir.glob("*.sav")}
                if saves_dir.is_dir()
                else set()
            )
            snapshot: Path | None = None
            try:
                request_checkpoint(state.http_port)
                snapshot = wait_for_checkpoint_snapshot(
                    saves_dir,
                    before,
                    status=lambda message: print(f"  {message}...", flush=True),
                )
                print(f"checkpoint save detected: {snapshot}")
                with CartLock(config.data_dir):
                    result = sync_snapshot(
                        config.data_dir,
                        state.label,
                        backend,
                        snapshot,
                        stable_seconds=0,
                        status=lambda message: print(f"  [sync] {message}...", flush=True),
                    )
                clear_pending_sync(config.data_dir, state.label)
                if result.wrote:
                    print(f"checkpoint synced: {snapshot}")
                    print(f"pre-write backup: {result.pre_write_backup}")
                else:
                    print("checkpoint save already synced")
            except (CheckpointError, SyncError, SessionError, FlashGBXError) as error:
                if snapshot is not None:
                    try:
                        record_pending_sync(config.data_dir, state.label, snapshot)
                    except OSError:
                        pass
                print(f"checkpoint failed: {error}")
                print("stopping without a checkpoint write")

    os.kill(state.wrapper_pid, signal.SIGTERM)
    print(f"stop requested for {state.label} (pid {state.wrapper_pid})")
    if args.no_wait:
        return 0
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        if not is_pid_alive(state.wrapper_pid):
            print("session stopped")
            return 0
        time.sleep(0.2)
    print("stop requested, but the session is still running; check pbg3 status")
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        if sys.stdin.isatty() and sys.stdout.isatty():
            from .tui import run_tui

            return run_tui(args.config)
        parser.print_help()
        return 2

    if args.command == "version":
        print(f"pbg3 {__version__}")
        return 0

    try:
        if args.command == "init":
            return cmd_init(args)
        if args.command == "doctor":
            return cmd_doctor(args)
        if args.command == "add":
            return cmd_add(args)
        if args.command == "carts":
            return cmd_carts(args)
        if args.command == "remove":
            return cmd_remove(args)
        if args.command == "protect":
            return cmd_protect(args)
        if args.command == "catch-filter":
            return cmd_catch_filter(args)
        if args.command == "pause-on-hit":
            return cmd_pause_on_hit(args)
        if args.command == "allow-writes":
            return cmd_allow_writes(args)
        if args.command == "refresh":
            return cmd_refresh(args)
        if args.command == "write-test":
            return cmd_write_test(args)
        if args.command == "backup":
            return cmd_backup(args)
        if args.command == "restore":
            return cmd_restore(args)
        if args.command == "logs":
            return cmd_logs(args)
        if args.command == "rtc":
            return cmd_rtc(args)
        if args.command == "run":
            return cmd_run(args)
        if args.command == "sync":
            return cmd_sync(args)
        if args.command == "status":
            return cmd_status(args)
        if args.command == "stats":
            return cmd_stats(args)
        if args.command == "stop":
            return cmd_stop(args)
    except ConfigError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except (CartError, FlashGBXError, WriteTestError, RtcError, BotError, SyncError, SessionError, CheckpointError, BackupError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nstopped; cartridge untouched", file=sys.stderr)
        return 130
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2

    print(f"unknown command: {args.command}", file=sys.stderr)
    return 2
