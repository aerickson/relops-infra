#!/usr/bin/env python3
"""Run a Moonshot oneshot on one host at a time."""

import argparse
import fcntl
import json
import re
import shlex
import subprocess
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
from tempfile import mkdtemp
from typing import TextIO

from moonshot_lib import hostname_to_cart

SCRIPT_DIR = Path(__file__).resolve().parent
GENERIC = "oneshot_linux.sh"
HARDENED = {"oneshot_hardened_1804_talos.sh", "oneshot_hardened_2404_talos.sh"}
COMPLETED = {"succeeded", "previewed", "bootstrap_started"}
INCOMPLETE = {"failed", "interrupted", "running"}
VARIANTS = sorted(
    HARDENED
    | {
        GENERIC,
        "oneshot_1804_x11_talos.sh",
        "oneshot_2404_x11_talos.sh",
        "oneshot_2404_wayland_talos.sh",
        "oneshot_2404_netperf.sh",
    }
)
HOST_PATTERN = re.compile(
    r"(?:t-linux64-ms-)?([0-9]{1,3})(?:\.test\.releng\.(mdc[12])\.mozilla\.com)?",
    re.IGNORECASE,
)


def host_commands(args: argparse.Namespace) -> dict[str, list[str]]:
    if args.script not in VARIANTS:
        raise ValueError("select a Moonshot oneshot script or use --resume")
    if args.script == GENERIC:
        if not args.role or args.os_version not in {"1804", "2404"}:
            raise ValueError("oneshot_linux.sh requires --role and --os-version")
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]*", args.role):
            raise ValueError("invalid Puppet role")
    elif args.role or args.os_version:
        raise ValueError("--role and --os-version apply to oneshot_linux.sh")
    if args.ronin_settings:
        if args.script in HARDENED:
            raise ValueError("hardened wrappers take settings from the environment")
        if not args.ronin_settings.is_file():
            raise ValueError(f"settings file does not exist: {args.ronin_settings}")

    hosts = list(args.hosts)
    if args.hosts_file:
        for line in args.hosts_file.read_text(encoding="utf-8").splitlines():
            hosts.extend(line.partition("#")[0].split())
    if not hosts:
        raise ValueError("supply at least one host")

    commands = {}
    for value in hosts:
        match = HOST_PATTERN.fullmatch(value)
        if not match or int(match[1]) == 0:
            raise ValueError(f"invalid Moonshot host: {value!r}")
        number = f"{int(match[1]):03d}"
        host = f"t-linux64-ms-{number}"
        chassis_fqdn, cartridges = next(iter(hostname_to_cart([number]).items()))
        chassis_name, _, _, datacenter, _, _ = chassis_fqdn.split(".")
        if match[2] and match[2].lower() != datacenter:
            raise ValueError(f"{value!r} maps to {datacenter}, not {match[2].lower()}")
        if host in commands:
            continue

        command = [str(SCRIPT_DIR / args.script)]
        if args.script == GENERIC:
            chassis = chassis_name.removeprefix("moon-chassis-")
            command.extend([chassis, cartridges[0], number, args.role, args.os_version])
        else:
            target = host
            if args.script in HARDENED:
                target = f"{host}.test.releng.{datacenter}.mozilla.com"
            command.append(target)
            if args.confirm:
                command.append("--confirm")
        if args.ronin_settings:
            command.extend(["--ronin-settings", str(args.ronin_settings.resolve())])
        commands[host] = command
    return commands


def timestamp() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def record(status: TextIO, message: str) -> None:
    line = f"{timestamp()} {message}"
    print(line, flush=True)
    print(line, file=status, flush=True)


def save_state(directory: Path, state: dict) -> None:
    temporary = directory / ".status.json.tmp"
    temporary.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    temporary.replace(directory / "status.json")


def run_batch(commands, directory, args, state, lock_fd: int) -> int:
    hosts = state["hosts"]
    eligible = {"queued"}
    if args.retry_incomplete:
        eligible |= INCOMPLETE
    queue = [host for host in commands if hosts[host]["status"] in eligible]
    with (directory / "status.log").open("a", encoding="utf-8") as status:
        mode = "execute" if args.confirm else "dry run"
        record(status, f"{args.script} ({mode})")
        record(status, f"Queue ({len(queue)}): {' '.join(queue)}")

        for index, host in enumerate(queue, start=1):
            command = commands[host]
            entry = hosts[host]
            log_path = directory / f"{host}.log"
            with log_path.open("ab") as log:
                entry.update(
                    status="running",
                    attempts=entry["attempts"] + 1,
                    started_at=timestamp(),
                    finished_at=None,
                    exit_code=None,
                )
                save_state(directory, state)
                record(status, f"START {index}/{len(queue)} {host} ({log_path.name})")
                log.write(f"\n{entry['started_at']} $ {shlex.join(command)}\n".encode())
                log.flush()
                try:
                    result = 0
                    # The low-level script has no dry-run mode.
                    if args.confirm or args.script != GENERIC:
                        result = subprocess.run(
                            command,
                            input=b"y" if args.confirm else b"",
                            stdout=log,
                            stderr=subprocess.STDOUT,
                            check=False,
                            pass_fds=(lock_fd,),
                        ).returncode
                except KeyboardInterrupt:
                    entry.update(status="interrupted", finished_at=timestamp())
                    save_state(directory, state)
                    record(status, f"INTERRUPTED {host}")
                    return 130
                except OSError as error:
                    log.write(f"{error}\n".encode())
                    result = 1

            if result != 0:
                outcome = "failed"
            elif not args.confirm:
                outcome = "previewed"
            elif args.script == "oneshot_hardened_2404_talos.sh":
                outcome = "bootstrap_started"
            else:
                outcome = "succeeded"
            entry.update(status=outcome, finished_at=timestamp(), exit_code=result)
            save_state(directory, state)
            record(status, f"{outcome.upper()} {host} (exit {result})")
            if result and not args.keep_going:
                break

        counts = Counter(entry["status"] for entry in hosts.values())
        record(
            status, "Batch status: " + ", ".join(f"{n} {s}" for s, n in counts.items())
        )
    return int(not counts.keys() <= COMPLETED)


def run_locked(
    directory: Path, args: argparse.Namespace, commands: dict[str, list[str]]
) -> int:
    with (directory / ".batch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError(f"batch is already running: {directory}") from None
        if args.resume:
            state = json.loads((directory / "status.json").read_text(encoding="utf-8"))
            if state["confirm"] is not args.confirm:
                raise ValueError("resume must use the same mode as the original batch")
            args.script = state["script"]
            args.hosts = list(state["hosts"])
            args.role = state["role"]
            args.os_version = state["os_version"]
            settings = state["ronin_settings"]
            args.ronin_settings = Path(settings) if settings else None
            commands = host_commands(args)
            if commands.keys() != state["hosts"].keys():
                raise ValueError("invalid host keys in status.json")
        else:
            state = {
                "script": args.script,
                "confirm": args.confirm,
                "role": args.role,
                "os_version": args.os_version,
                "ronin_settings": str(args.ronin_settings.resolve())
                if args.ronin_settings
                else None,
                "created_at": timestamp(),
                "hosts": {
                    host: {
                        "status": "queued",
                        "attempts": 0,
                        "started_at": None,
                        "finished_at": None,
                        "exit_code": None,
                        "log": f"{host}.log",
                    }
                    for host in commands
                },
            }
            save_state(directory, state)
        print(f"Batch logs: {directory}", flush=True)
        return run_batch(commands, directory, args, state, lock.fileno())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "script",
        nargs="?",
        choices=VARIANTS,
        type=lambda value: value.removeprefix("./"),
    )
    parser.add_argument(
        "hosts", nargs="*", help="worker numbers, short names, or FQDNs"
    )
    parser.add_argument(
        "--hosts-file",
        type=Path,
        help="whitespace-separated hosts, with optional # comments",
    )
    parser.add_argument(
        "--confirm", action="store_true", help="execute instead of previewing"
    )
    parser.add_argument(
        "--keep-going", action="store_true", help="continue after a host fails"
    )
    parser.add_argument(
        "--log-dir", type=Path, help="batch log parent (default: logs/)"
    )
    parser.add_argument(
        "--ronin-settings", type=Path, help="optional settings file for Puppet"
    )
    parser.add_argument("--role", help="Puppet role for oneshot_linux.sh")
    parser.add_argument(
        "--os-version", choices=["1804", "2404"], help="for oneshot_linux.sh"
    )
    parser.add_argument(
        "--resume", type=Path, help="resume a batch from its log directory"
    )
    parser.add_argument(
        "--retry-incomplete",
        action="store_true",
        help="retry failed or interrupted hosts on resume",
    )
    args = parser.parse_intermixed_args()

    if args.resume and any(
        [
            args.script,
            args.hosts,
            args.hosts_file,
            args.role,
            args.os_version,
            args.ronin_settings,
            args.log_dir,
        ]
    ):
        parser.error("--resume uses the script, hosts, and settings saved in the batch")
    if args.retry_incomplete and not args.resume:
        parser.error("--retry-incomplete requires --resume")

    try:
        if args.resume:
            return run_locked(args.resume.resolve(), args, {})
        commands = host_commands(args)
        log_root = (args.log_dir or SCRIPT_DIR / "logs").resolve()
        log_root.mkdir(parents=True, exist_ok=True)
        started = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        directory = Path(mkdtemp(prefix=f"oneshot-batch-{started}-", dir=log_root))
        return run_locked(directory, args, commands)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
