#!/usr/bin/env python3
"""BlackBoT Launcher: set up the environment, then start, stop and watch your bots."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from core import instance_control as ctl  # noqa: E402

MIN_PYTHON = (3, 10)
STOP_TIMEOUT = 25  # a clean shutdown takes about 10 seconds
REQUIRED_MODULES = {  # import name -> package name
    "twisted": "twisted", "OpenSSL": "pyopenssl", "service_identity": "service_identity",
    "psutil": "psutil", "bcrypt": "bcrypt", "bs4": "beautifulsoup4", "yt_dlp": "yt-dlp",
    "requests": "requests", "yaml": "pyyaml", "fastapi": "fastapi", "uvicorn": "uvicorn",
    "pydantic": "pydantic",
}

HELP = """BlackBoT Launcher

Usage: python3 Launcher.py [command] [bot]

  (no command)             Open the menu
  status                   Show every bot: running or stopped, uptime, autostart
  start [bot]              Start a bot
  stop [bot]               Stop a bot (autostart leaves it stopped)
  restart [bot]            Stop and start a bot
  logs [bot]               Show the last lines of a bot's log
  autostart [bot]          Show whether a bot comes back after a reboot or crash
  autostart on|off [bot]   Turn that on or off
  manager [args]           Create, edit and delete bots
  setup                    Create the environment and install the packages
  repair                   Reinstall every package
  validate                 Check the installation

[bot] can be left out when you have only one.
"""


# ───────────────────────────── output ─────────────────────────────

if os.name == "nt":
    os.system("")  # turns on colour codes in the Windows console

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except AttributeError:
        pass

USE_COLOR = sys.stdout.isatty() and "NO_COLOR" not in os.environ
UNICODE = (sys.stdout.encoding or "").lower().replace("-", "") == "utf8"


def paint(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def green(text): return paint(text, "32")
def yellow(text): return paint(text, "33")
def red(text): return paint(text, "31")
def dim(text): return paint(text, "2")
def bold(text): return paint(text, "1")


OK, WARN, FAIL, DOT_ON, DOT_OFF, LINE = "✓!✗●○─" if UNICODE else "+!x*o-"


def say_ok(text): print(f"  {green(OK)} {text}")
def say_warn(text): print(f"  {yellow(WARN)} {text}")
def say_fail(text): print(f"  {red(FAIL)} {text}")
def say(text=""): print(f"    {text}" if text else "")


def title(text):
    print(f"\n  {bold(text)}\n  {dim(LINE * max(20, min(60, shutil.get_terminal_size().columns - 4)))}")


def ask(question: str, default: str = "") -> str:
    """Empty answer means default. Ctrl+D and Ctrl+C go up to the caller."""
    return input(f"  {question} ").strip() or default


def ask_yes(question: str, default: bool) -> bool:
    try:
        answer = ask(f"{question} [{'Y/n' if default else 'y/N'}]").lower()
    except EOFError:  # nobody there to answer
        print()
        return False
    return default if not answer else answer in ("y", "yes")


def duration(seconds: float) -> str:
    minutes = int(seconds // 60)
    days, hours, minutes = minutes // 1440, minutes % 1440 // 60, minutes % 60
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


# ───────────────────────────── environment ─────────────────────────────

class Launcher:
    def __init__(self):
        names = ("environment", ".venv", "venv")
        self.venv_dir = next((BASE_DIR / n for n in names if (BASE_DIR / n).is_dir()), BASE_DIR / ".venv")
        bin_dir = self.venv_dir / ("Scripts" if os.name == "nt" else "bin")
        self.python = bin_dir / ("python.exe" if os.name == "nt" else "python")
        self.requirements = BASE_DIR / "requirements.txt"

    @property
    def ready(self) -> bool:
        return self.python.exists()

    def version(self) -> str:
        try:
            return (BASE_DIR / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            return "unknown"

    def _venv_env(self) -> dict:
        env = os.environ.copy()
        env["PATH"] = f"{self.python.parent}{os.pathsep}{env.get('PATH', '')}"
        env["VIRTUAL_ENV"] = str(self.venv_dir)
        return env

    def setup(self) -> bool:
        title("Setup")
        if not self.ready and not self._create_venv():
            return False
        say_ok(f"Environment: {self.venv_dir.name}")

        say("Installing packages. The first time this can take a few minutes.")
        from core.deps import ensure_packages
        done, details = ensure_packages(requirements_file=str(self.requirements),
                                        python_exec=str(self.python), cwd=str(BASE_DIR), upgrade=True)
        if details["newly_installed"]:
            say_ok(f"Installed {len(details['newly_installed'])}: {', '.join(details['newly_installed'])}")
        if not done:
            say_fail(f"Not installed: {', '.join(details['failed'])}")
            if details["error_message"]:
                say(details["error_message"].splitlines()[-1][:200])
            return False
        return self._check_modules()

    def _create_venv(self) -> bool:
        existed = self.venv_dir.exists()
        say(f"Creating the environment in {self.venv_dir.name} ...")
        result = subprocess.run([sys.executable, "-m", "venv", str(self.venv_dir)], capture_output=True, text=True)
        if result.returncode == 0 and self.ready:
            return True
        say_fail("The environment could not be created.")
        output = (result.stderr + result.stdout).strip()
        if "ensurepip" in output or "No module named venv" in output:
            say("Python's venv module is missing. On Debian or Ubuntu run this, then setup again:")
            say("  sudo apt install python3-venv")
        elif output:
            say(output.splitlines()[-1][:200])
        if not existed:
            shutil.rmtree(self.venv_dir, ignore_errors=True)  # half-made, it would look ready next time
        return False

    def repair(self) -> bool:
        title("Repair")
        if not self.ready:
            return self.setup()
        say("Reinstalling every package. This can take a few minutes.")
        result = subprocess.run([str(self.python), "-m", "pip", "install", "--force-reinstall",
                                 "-r", str(self.requirements)], capture_output=True, text=True, cwd=BASE_DIR)
        if result.returncode != 0:
            say_fail("Reinstall failed; the installed packages were kept.")
            say((result.stderr.strip().splitlines() or ["unknown error"])[-1][:200])
            return False
        say_ok("Packages reinstalled. Restart your bots to use them.")
        return self._check_modules()

    def _check_modules(self) -> bool:
        code = ("import importlib.util as u, sys\n"
                "print(' '.join(m for m in sys.argv[1:] if u.find_spec(m) is None))")
        result = subprocess.run([str(self.python), "-c", code, *REQUIRED_MODULES], capture_output=True, text=True)
        if result.returncode != 0:
            say_fail("The environment's Python does not run. Use repair, or delete "
                     f"{self.venv_dir.name} and run setup.")
            return False
        missing = [REQUIRED_MODULES[m] for m in result.stdout.split()]
        if missing:
            say_fail(f"Missing packages: {', '.join(missing)}")
            return False
        say_ok("All required packages are installed")
        return True

    def validate(self) -> bool:
        title("Installation check")
        good = True
        for name in ("BlackBoT.py", "Manager.py", "requirements.txt"):
            if not (BASE_DIR / name).exists():
                say_fail(f"{name} is missing")
                good = False
        if not self.ready:
            say_fail("The environment is not set up yet. Run: python3 Launcher.py setup")
            return False
        say_ok(f"Environment: {self.venv_dir.name}")
        good = self._check_modules() and good
        bots = self.bots()
        if bots:
            say_ok(f"Bots: {', '.join(bots)}")
        else:
            say_warn("No bots yet. Create one with: python3 Launcher.py manager create")
        return good

    def manager(self, args=()) -> bool:
        if not self.ready:
            say_fail("Run setup first: python3 Launcher.py setup")
            return False
        return subprocess.run([str(self.python), "Manager.py", *args], env=self._venv_env(), cwd=BASE_DIR).returncode == 0

    # ───────────────────────── bots ─────────────────────────

    def _registry(self) -> dict:
        try:
            with open(BASE_DIR / "instances.json", encoding="utf-8") as f:
                return json.load(f).get("instances", {})
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            say_warn(f"instances.json could not be read: {e}")
            return {}

    def bots(self) -> list:
        """Registered bots, plus folders that have a configuration but are not in the registry."""
        names = list(self._registry())
        folder = BASE_DIR / "instances"
        if folder.is_dir():
            names += sorted(p.name for p in folder.iterdir() if (p / ".env").is_file() and p.name not in names)
        return names

    def _path(self, name: str, key: str, default: str) -> Path:
        return BASE_DIR / (self._registry().get(name, {}).get(key) or default)

    def log_path(self, name: str) -> Path:
        return self._path(name, "log_file", f"instances/{name}/logs/{name}.log")

    def pick(self, name, action: str):
        """The bot to act on, or None after explaining what is wrong."""
        bots = self.bots()
        if name:
            match = [b for b in bots if b.lower() == name.lower()]
            if match:
                return match[0]
            say_fail(f"There is no bot called '{name}'.")
        elif len(bots) == 1:
            return bots[0]
        elif bots:
            say_fail(f"Which bot? Use: python3 Launcher.py {action} <bot>")
        if bots:
            say(f"Your bots: {', '.join(bots)}")
        else:
            say_warn("No bots yet. Create one with: python3 Launcher.py manager create")
        return None

    def start(self, name: str) -> bool:
        ctl.instance_dir(BASE_DIR, name).mkdir(parents=True, exist_ok=True)
        with ctl.start_lock(BASE_DIR, name):
            running = ctl.find_processes(BASE_DIR, name)
            if running:
                say_ok(f"{name} is already running (PID {running[0].pid})")
                return True
            ctl.clear_stopped(BASE_DIR, name)
            return self._launch(name)

    def _launch(self, name: str) -> bool:
        env = self._venv_env()
        env_file = self._path(name, "config_file", f"instances/{name}/.env")
        try:
            for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    env[key.strip()] = value.strip().strip("\"'")
        except OSError as e:
            say_fail(f"{name} has no readable configuration: {e}")
            return False
        env["BLACKBOT_INSTANCE_NAME"] = name

        log = self.log_path(name)
        log.parent.mkdir(parents=True, exist_ok=True)
        options = {"start_new_session": True}
        python = self.python
        if os.name == "nt":
            options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
                       | subprocess.CREATE_NO_WINDOW}
            if python.with_name("pythonw.exe").exists():
                python = python.with_name("pythonw.exe")

        with open(log, "a", encoding="utf-8") as out, open(log, encoding="utf-8", errors="replace") as reader:
            reader.seek(0, os.SEEK_END)
            process = subprocess.Popen([str(python), "BlackBoT.py"], cwd=BASE_DIR, env=env, stdout=out,
                                       stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, close_fds=True, **options)
            pid_file = self._path(name, "pid_file", f"instances/{name}/{name}.pid")
            pid_file.write_text(str(process.pid), encoding="utf-8")
            say(f"Starting {name} ...")
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                say_ok(f"{name} is running (PID {process.pid})")
                say(dim(f"Log: {log.relative_to(BASE_DIR) if log.is_relative_to(BASE_DIR) else log}"))
                return True
            say_fail(f"{name} stopped right after starting. Its last messages:")
            for line in reader.read().strip().splitlines()[-12:]:
                say(dim(line[:200]))
            return False

    def stop(self, name: str) -> bool:
        import psutil

        ctl.mark_stopped(BASE_DIR, name)
        running = ctl.find_processes(BASE_DIR, name)
        if not running:
            say_ok(f"{name} is not running")
            return True
        say(f"Stopping {name}. This takes about 10 seconds ...")
        for process in running:
            try:
                process.terminate()
            except psutil.NoSuchProcess:
                pass
        _, alive = psutil.wait_procs(running, timeout=STOP_TIMEOUT)
        for process in alive:
            say_warn(f"PID {process.pid} did not answer and was closed by force")
            process.kill()
        if psutil.wait_procs(alive, timeout=5)[1]:
            say_fail(f"{name} could not be stopped")
            return False
        say_ok(f"{name} is stopped")
        return True

    def restart(self, name: str) -> bool:
        return self.stop(name) and self.start(name)

    def check(self, name: str) -> bool:
        """Run by cron. Silent unless the bot has to be started."""
        if name not in self.bots() or ctl.is_marked_stopped(BASE_DIR, name) or ctl.find_processes(BASE_DIR, name):
            return True
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {name} was not running")
        return self.start(name)

    def logs(self, name: str) -> bool:
        path = self.log_path(name)
        try:
            with open(path, "rb") as f:
                f.seek(max(0, path.stat().st_size - 32768))
                lines = f.read().decode("utf-8", "replace").splitlines()[-25:]
        except OSError:
            say_warn(f"{name} has no log yet")
            return False
        title(f"{name}: last {len(lines)} log lines")
        print("\n".join(lines))
        if os.name != "nt":
            print(dim(f"\n  Follow it live: tail -F {path}"))
        return True

    def autostart(self, name: str, enabled=None) -> bool:
        if enabled is not None:
            try:
                ctl.set_autostart(BASE_DIR, name, enabled, self.python)
            except ctl.AutostartError as e:
                say_fail(str(e))
                return False
        if ctl.autostart_enabled(BASE_DIR, name):
            say_ok(f"Autostart is on for {name}: it comes back within {ctl.CHECK_EVERY_MIN} minutes "
                   "after a reboot or crash.")
            say("A bot you stop with 'stop' or !die stays stopped until you start it.")
        else:
            say_warn(f"Autostart is off for {name}: after a reboot or crash it stays stopped.")
        return True

    def status(self) -> bool:
        bots = self.bots()
        title(f"BlackBoT {self.version()}")
        if not bots:
            say("No bots yet.")
        width = max((len(b) for b in bots), default=0)
        for number, name in enumerate(bots, 1):
            running = ctl.find_processes(BASE_DIR, name)
            if running:
                first = min(running, key=lambda p: p.create_time())
                state = green(f"{DOT_ON} running {duration(time.time() - first.create_time()):<9}")
                if len(running) > 1:
                    state += red(f" {len(running)} copies!")
            else:
                state = dim(f"{DOT_OFF} stopped{' ' * 10}")
            auto = "autostart on" if ctl.autostart_enabled(BASE_DIR, name) else dim("autostart off")
            print(f"  {number}  {name:<{width}}  {state}  {auto}")
        return True

    # ───────────────────────── menu ─────────────────────────

    def menu(self) -> bool:
        while True:
            choices = self._show_menu()
            try:
                choice = ask(bold("Choose:"))
                if choice in ("0", "q", "exit"):
                    return True
                if choice == "":
                    continue  # refresh
                if choice not in choices:
                    say_warn(f"'{choice}' is not in the list.")
                    continue
                print()
                choices[choice][1]()
                ask(dim("\n  Press Enter to go back"))
            except (EOFError, KeyboardInterrupt):
                print()
                return True

    def _show_menu(self) -> dict:
        bots = self.bots() if self.ready else []
        if not self.ready:
            title(f"BlackBoT {self.version()}")
            say("Welcome! First set up the environment, then create your bot.")
            choices = {"1": ("Set up the environment", self.setup)}
        elif not bots:
            self.status()
            choices = {"1": ("Create your first bot", lambda: self.manager(["create"])),
                       "2": ("Check the installation", self.validate),
                       "3": ("Reinstall packages", self._menu_repair)}
        else:
            self.status()
            choices = {
                "1": ("Start", lambda: self._on_bot(self.start)),
                "2": ("Stop", lambda: self._on_bot(self.stop)),
                "3": ("Restart", lambda: self._on_bot(self.restart)),
                "4": ("View log", lambda: self._on_bot(self.logs)),
                "5": ("Autostart on/off", lambda: self._on_bot(self._menu_autostart)),
                "6": ("Create, edit or delete bots", self.manager),
                "7": ("Check the installation", self.validate),
                "8": ("Reinstall packages", self._menu_repair),
            }
        print()
        for key, (label, _) in choices.items():
            print(f"  {bold(key)}  {label}")
        print(f"  {bold('0')}  Exit\n")
        return choices

    def _on_bot(self, action):
        bots = self.bots()
        if len(bots) == 1:
            return action(bots[0])
        answer = ask(f"Which bot? [1-{len(bots)}]")
        if answer.isdigit() and 1 <= int(answer) <= len(bots):
            return action(bots[int(answer) - 1])
        if answer in bots:
            return action(answer)
        say_warn("Nothing changed.")

    def _menu_autostart(self, name: str):
        enabled = ctl.autostart_enabled(BASE_DIR, name)
        self.autostart(name)
        if ask_yes(f"Turn autostart {'off' if enabled else 'on'}?", True):
            self.autostart(name, not enabled)

    def _menu_repair(self):
        if ask_yes("Reinstall every package?", False):
            self.repair()


# ───────────────────────────── command line ─────────────────────────────

def run(args: list) -> bool:
    launcher = Launcher()
    command = args[0].lower() if args else ""
    rest = args[1:]

    if command in ("help", "-h", "--help"):
        print(HELP)
        return True
    if sys.version_info < MIN_PYTHON:
        say_fail(f"BlackBoT needs Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer; "
                 f"this is {sys.version_info[0]}.{sys.version_info[1]}.")
        return False

    simple = {"setup": launcher.setup, "repair": launcher.repair, "validate": launcher.validate}
    if command in simple:
        return simple[command]()
    if command == "manager":
        return launcher.manager(rest)

    per_bot = {"start": launcher.start, "stop": launcher.stop, "restart": launcher.restart,
               "logs": launcher.logs, "check": launcher.check, "autostart": launcher.autostart}
    if command not in per_bot and command not in ("", "menu", "status"):
        say_fail(f"Unknown command '{args[0]}'. See: python3 Launcher.py help")
        return False

    if not launcher.ready:
        if command in ("", "menu"):
            return launcher.menu()
        say_fail("The environment is not set up yet. Run: python3 Launcher.py setup")
        return False
    if Path(sys.prefix).resolve() != launcher.venv_dir.resolve():
        # The rest needs packages from the environment, so continue with its Python.
        if os.environ.get("BLACKBOT_LAUNCHER_REEXEC"):
            say_fail("The environment is broken. Run: python3 Launcher.py repair")
            return False
        env = dict(os.environ, BLACKBOT_LAUNCHER_REEXEC="1")
        return subprocess.run([str(launcher.python), str(Path(__file__).resolve()), *args], env=env).returncode == 0
    os.environ.pop("BLACKBOT_LAUNCHER_REEXEC", None)

    if command == "status":
        return launcher.status()
    if command in ("", "menu"):
        return launcher.menu()

    if command == "check":  # from cron: exact name, no questions
        return launcher.check(rest[0]) if rest else False
    if command == "autostart":
        switch = {"on": True, "off": False}.get(rest[0].lower()) if rest else None
        if switch is not None:
            rest = rest[1:]
        name = launcher.pick(rest[0] if rest else None, f"autostart{'' if switch is None else ' on' if switch else ' off'}")
        return launcher.autostart(name, switch) if name else False
    name = launcher.pick(rest[0] if rest else None, command)
    return per_bot[command](name) if name else False


def main() -> int:
    try:
        return 0 if run(sys.argv[1:]) else 1
    except KeyboardInterrupt:
        print()
        return 130
    except ImportError as e:
        say_fail(f"A package is missing: {e.name}. Run: python3 Launcher.py setup")
        return 1


if __name__ == "__main__":
    sys.exit(main())
