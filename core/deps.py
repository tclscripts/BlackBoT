# core/deps.py
"""
Installs what requirements.txt asks for.

Bots that auto-update call ensure_packages(requirements_file=...) from their OLD BlackBoT.py with
this NEW file, so its signature and return value have to stay compatible.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import Iterable, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PIP_TIMEOUT = 900


def project_python() -> str:
    """The environment's Python. A bot may itself run on the system one, where pip must not install."""
    if sys.prefix != sys.base_prefix:
        return sys.executable
    for name in ("environment", ".venv", "venv", "env"):
        python = PROJECT_ROOT / name / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if python.exists():
            return str(python)
    return sys.executable


def read_requirements(path: str | Path) -> List[str]:
    """Requirement lines without comments and blank lines, versions kept."""
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []
    specs = [re.split(r"\s#|^#", line)[0].strip() for line in lines]
    return [s for s in specs if s and not s.startswith("-")]


def _name(spec: str) -> str:
    return re.match(r"[A-Za-z0-9._-]*", spec).group(0)


def _run(cmd: List[str], env=None, cwd=None) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd, timeout=PIP_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, "", str(e))


def _missing(python: str, specs: List[str], env, cwd) -> List[str]:
    code = ("import importlib.metadata as m, json, sys\n"
            "out = []\n"
            "for name in sys.argv[1:]:\n"
            "    try: m.version(name)\n"
            "    except m.PackageNotFoundError: out.append(name)\n"
            "print(json.dumps(out))")
    result = _run([python, "-c", code, *map(_name, specs)], env, cwd)
    if result.returncode != 0:
        return list(specs)
    names = set(json.loads(result.stdout))
    return [s for s in specs if _name(s) in names]


@contextmanager
def _one_at_a_time():
    """Several bots can share one folder and update together; two pips at once can break it."""
    if os.name == "nt":
        yield
        return
    import fcntl
    with open(PROJECT_ROOT / ".pip.lock", "w") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def ensure_packages(
        packages: Optional[Iterable[str]] = None,
        *,
        requirements_file: Optional[str | Path] = None,
        python_exec: str | None = None,
        env: dict | None = None,
        cwd: str | None = None,
        upgrade: bool = os.name != "nt",
) -> tuple[bool, dict]:
    """
    Install missing packages, and with upgrade also those older than requirements.txt allows.

    Upgrading is off by default on Windows, where files used by a running bot cannot be replaced.

    Returns (success, details) with details: total, already_installed, newly_installed, failed,
    error_message, source.
    """
    python = python_exec or project_python()
    specs: List[str] = []
    if requirements_file:
        specs += read_requirements(Path(cwd or ".") / requirements_file)
    specs += [p.strip() for p in packages or () if p and p.strip()]
    specs = list(dict.fromkeys(specs))

    details = {"total": len(specs), "already_installed": [], "newly_installed": [], "failed": [],
               "error_message": None, "source": "requirements.txt" if requirements_file else "packages"}
    if not specs:
        return True, details

    with _one_at_a_time():
        missing = _missing(python, specs, env, cwd)
        wanted = specs if upgrade else missing
        if wanted:
            pip = [python, "-m", "pip", "install", "--disable-pip-version-check"]
            result = _run([*pip, *wanted], env, cwd)
            if result.returncode != 0:  # an old pip may not know the newer package files
                _run([*pip, "--upgrade", "pip"], env, cwd)
                result = _run([*pip, *wanted], env, cwd)
            done = re.findall(r"^Successfully installed (.+)$", result.stdout, flags=re.M)
            details["newly_installed"] = done[-1].split() if done else []

            if result.returncode != 0:
                # pip changed nothing. Try only the missing ones, one by one, so one bad package does
                # not hold back the others; the installed ones keep working at their old version.
                details["error_message"] = (result.stderr.strip() or "pip failed")[-500:]
                for spec in missing:
                    _run([*pip, spec], env, cwd)
                still = _missing(python, specs, env, cwd)
                details["newly_installed"] = [_name(s) for s in missing if s not in still]
                details["failed"] = [_name(s) for s in still] or ["upgrade"]
                missing = missing or still

    changed = {_name(s) for s in missing} | set(details["failed"])
    details["already_installed"] = [_name(s) for s in specs if _name(s) not in changed]
    return not details["failed"], details
