# core/instance_control.py
"""
What Launcher, Manager and the bot itself need to agree on about one instance:
is it running, was it stopped on purpose, and does cron bring it back.

Only standard library imports at module level: Launcher uses this before the packages are installed.
"""
from __future__ import annotations

import os
import re
import shlex
import subprocess
from contextlib import contextmanager
from pathlib import Path

CRON_TAG = "# blackbot-autostart"
CHECK_EVERY_MIN = 5


class AutostartError(Exception):
    """Autostart cannot be changed; the message is meant for the user."""


def valid_name(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", name or ""))


def instance_dir(base_dir, name: str) -> Path:
    return Path(base_dir) / "instances" / name


# ───────────────────────────── stopped on purpose ─────────────────────────────
# The marker keeps autostart from reviving a bot that was stopped with !die or "stop".

def _marker(base_dir, name: str) -> Path:
    return instance_dir(base_dir, name) / ".stopped"


def mark_stopped(base_dir, name: str) -> None:
    if instance_dir(base_dir, name).is_dir():
        _marker(base_dir, name).touch()


def clear_stopped(base_dir, name: str) -> None:
    try:
        _marker(base_dir, name).unlink()
    except FileNotFoundError:
        pass


def is_marked_stopped(base_dir, name: str) -> bool:
    return _marker(base_dir, name).exists()


# ───────────────────────────── running processes ─────────────────────────────

def find_processes(base_dir, name: str) -> list:
    """
    Live psutil processes of this instance.

    The PID file alone is not enough: after a reboot its number can belong to another program,
    and during !restart it still holds the old process.
    """
    import psutil

    base = Path(base_dir).resolve()
    found = []
    for proc in psutil.process_iter():
        try:
            if not any(Path(arg).name == "BlackBoT.py" for arg in proc.cmdline()[1:]):
                continue
            if Path(proc.cwd()).resolve() != base:
                continue
            if proc.environ().get("BLACKBOT_INSTANCE_NAME", "main") == name:
                if proc.status() != psutil.STATUS_ZOMBIE:
                    found.append(proc)
        except (psutil.Error, OSError):
            continue
    return found


@contextmanager
def start_lock(base_dir, name: str):
    """One start at a time, so cron and a person cannot both launch the same bot."""
    if os.name == "nt":
        yield
        return
    import fcntl

    with open(instance_dir(base_dir, name) / ".start.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


# ───────────────────────────── autostart (cron) ─────────────────────────────

def _read_crontab() -> list:
    try:
        result = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    except FileNotFoundError:
        raise AutostartError("The 'crontab' command is missing. Install cron first (Debian/Ubuntu: apt install cron).")
    if result.returncode == 0:
        return result.stdout.splitlines()
    if "no crontab" in result.stderr.lower():
        return []
    # Anything else: do not guess, or the user's other cron jobs could be overwritten.
    raise AutostartError(f"Could not read your crontab: {result.stderr.strip() or 'unknown error'}")


def _write_crontab(lines: list) -> None:
    text = "\n".join(lines) + "\n" if lines else ""
    result = subprocess.run(["crontab", "-"], input=text, capture_output=True, text=True)
    if result.returncode != 0:
        raise AutostartError(f"Could not save your crontab: {result.stderr.strip() or 'unknown error'}")


def _tag(base_dir, name: str) -> str:
    return f"{CRON_TAG} {Path(base_dir).resolve()} {name}"


def autostart_supported() -> bool:
    return os.name != "nt"


def autostart_enabled(base_dir, name: str) -> bool:
    if not autostart_supported():
        return False
    try:
        tag = _tag(base_dir, name)
        return any(line.endswith(tag) and not line.lstrip().startswith("#") for line in _read_crontab())
    except AutostartError:
        return False


def set_autostart(base_dir, name: str, enabled: bool, python_exec=None) -> None:
    """Add or remove this instance's line in the crontab of the current user."""
    if not autostart_supported():
        raise AutostartError("Autostart uses cron, which Windows does not have. Use Task Scheduler to run: "
                             f"Launcher.py start {name}")
    if not valid_name(name):
        raise AutostartError(f"'{name}' cannot be used for autostart: use only letters, digits, '_', '-' and '.'")

    base = Path(base_dir).resolve()
    if enabled and os.geteuid() == 0 and base.stat().st_uid != 0:
        raise AutostartError("You are root, but the bot belongs to another user. "
                             "Run this command as that user, so the bot does not run as root.")

    tag = _tag(base, name)
    before = _read_crontab()
    lines = [line for line in before if not line.endswith(tag)]
    if enabled:
        (instance_dir(base, name) / "logs").mkdir(parents=True, exist_ok=True)
        command = (f"cd {shlex.quote(str(base))} && {shlex.quote(str(python_exec))} Launcher.py check {name} "
                   f">> instances/{name}/logs/autostart.log 2>&1")
        # cron turns an unescaped % into a new line
        lines.append(f"*/{CHECK_EVERY_MIN} * * * * " + command.replace("%", r"\%") + f" {tag}")
    if lines != before:
        _write_crontab(lines)
