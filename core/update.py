# update.py

# ───────────────────────────────────────────────
# Core Bot AutoUpdate module
# ───────────────────────────────────────────────

import os
import shutil
import zipfile
import tempfile
import re
from pathlib import Path
from core.log import get_logger

logger = get_logger("update")

GITHUB_REPO = "https://github.com/tclscripts/BlackBoT"
BRANCH = "main"
VERSION_FILE = "VERSION"
CONFIG_FILE = "settings.py"

def read_local_version():
    path = Path(__file__).resolve().parent.parent / VERSION_FILE
    if path.exists():
        with open(path, "r") as f:
            v = f.read().strip()
            logger.debug(f"Local version found: {v}")
            return v
    logger.debug("No local VERSION file, defaulting to 0.0.0")
    return "0.0.0"

def is_newer(candidate, current):
    """Compare versions as numbers, so 1.0.100 is newer than 1.0.99."""
    def numbers(version):
        return [int(n) for n in re.findall(r"\d+", version or "")]
    return numbers(candidate) > numbers(current)

def fetch_remote_version():
    import requests
    url = f"{GITHUB_REPO}/raw/{BRANCH}/{VERSION_FILE}"
    logger.debug(f"Fetching remote VERSION from {url}")
    r = requests.get(url, timeout=15)
    if r.status_code == 200:
        v = r.text.strip()
        logger.debug(f"Remote VERSION = {v}")
        return v
    logger.warning(f"Failed to fetch remote VERSION (status={r.status_code})")
    return None

def parse_settings(file_path):

    if not os.path.exists(file_path):
        return {}

    settings = {}
    with open(file_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    i = 0
    while i < len(lines):
        line = lines[i]
        # ignoră linii goale / comentarii pure
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue

        m = re.match(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*(.*)$", line)
        if not m:
            i += 1
            continue

        var, rhs = m.groups()
        collected = [rhs.rstrip("\n")]

        open_brackets = sum(rhs.count(ch) for ch in "([{")
        close_brackets = sum(rhs.count(ch) for ch in ")]}")
        while (open_brackets > close_brackets) and (i + 1 < len(lines)):
            i += 1
            nxt = lines[i].rstrip("\n")
            collected.append(nxt)
            open_brackets += sum(nxt.count(ch) for ch in "([{")
            close_brackets += sum(nxt.count(ch) for ch in ")]}")

        value_text = "\n".join(collected).rstrip()
        settings[var] = value_text
        i += 1

    return settings


def _first_hash_outside_quotes(s: str):
    in_single = False
    in_double = False
    i = 0
    while i < len(s):
        c = s[i]
        if c == "'" and not in_double:
            # toggle single quotes (ignorăm escape-uri simple)
            in_single = not in_single
        elif c == '"' and not in_single:
            in_double = not in_double
        elif c == '#' and not in_single and not in_double:
            return i
        i += 1
    return -1

def _extract_inline_comment(text: str) -> str:
    idx = _first_hash_outside_quotes(text)
    if idx == -1:
        return ""
    return "  " + text[idx:].rstrip()

def _strip_inline_comment(text: str) -> str:
    idx = _first_hash_outside_quotes(text)
    if idx == -1:
        return text.rstrip()
    return text[:idx].rstrip()

def merge_settings(old_settings, new_settings_content):
    out_lines = []
    lines = new_settings_content.splitlines()

    i = 0
    while i < len(lines):
        line = lines[i]

        m = re.match(r"^(\s*)([a-zA-Z_][a-zA-Z0-9_]*)(\s*=\s*)(.*)$", line)
        if not m:
            out_lines.append(line)
            i += 1
            continue

        indent, var, eq, rhs = m.groups()

        if var not in old_settings:
            out_lines.append(line)
            open_b = sum(rhs.count(ch) for ch in "([{")
            close_b = sum(rhs.count(ch) for ch in ")]}")
            while (open_b > close_b) and (i + 1 < len(lines)):
                i += 1
                nxt = lines[i]
                out_lines.append(nxt)
                open_b += sum(nxt.count(ch) for ch in "([{")
                close_b += sum(nxt.count(ch) for ch in ")]}")
            i += 1
            continue

        new_comment = _extract_inline_comment(rhs)

        old_value_text = old_settings[var].rstrip()
        old_value_lines = old_value_text.splitlines() or [old_value_text]

        if old_value_lines:
            first = _strip_inline_comment(old_value_lines[0].rstrip())
            out_lines.append(f"{indent}{var}{eq}{first}{new_comment}")
            for cont in old_value_lines[1:]:
                out_lines.append(cont.rstrip())

        open_b = sum(rhs.count(ch) for ch in "([{")
        close_b = sum(rhs.count(ch) for ch in ")]}")
        while (open_b > close_b) and (i + 1 < len(lines)):
            i += 1
            nxt = lines[i]
            open_b += sum(nxt.count(ch) for ch in "([{")
            close_b += sum(nxt.count(ch) for ch in ")]}")
        i += 1

    present_vars = set(re.findall(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=", new_settings_content, flags=re.M))
    for var, value_text in old_settings.items():
        if var not in present_vars:
            out_lines.append(f"{var} = {value_text}")

    return "\n".join(out_lines) + "\n"


def _choose_extracted_root(tmpdir: Path) -> Path:
    for entry in tmpdir.iterdir():
        if entry.is_dir():
            return entry
    raise RuntimeError("Zip extracted but no directory found.")

def _replace_dir(src_dir: Path, dst_dir: Path):
    # Copy first and swap at the end: a full disk must not leave the bot without core/
    logger.debug(f"Copying new directory {src_dir} -> {dst_dir}")
    new_dir, old_dir = dst_dir.with_name(dst_dir.name + ".new"), dst_dir.with_name(dst_dir.name + ".old")
    for leftover in (new_dir, old_dir):
        shutil.rmtree(leftover, ignore_errors=True)
    shutil.copytree(src_dir, new_dir)
    if dst_dir.exists():
        os.rename(dst_dir, old_dir)
    os.rename(new_dir, dst_dir)
    shutil.rmtree(old_dir, ignore_errors=True)

def _check_archive(extracted_dir: Path, expected_version: str):
    """Refuse a broken or outdated download before any file is replaced."""
    found = (extracted_dir / VERSION_FILE).read_text(encoding="utf-8").strip()
    if found != expected_version:
        raise RuntimeError(f"archive has version {found}, expected {expected_version}; will retry later")
    for path in extracted_dir.rglob("*.py"):
        compile(path.read_bytes(), str(path), "exec")

def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent

def _copy_file_atomic(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".updtmp")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)
    logger.debug(f"Copied {src} -> {dst}")

def update_from_github(self, feedback):
    """Replace the bot's files. True means done: the caller restarts with from_autoupdate=True."""
    import requests

    local_version = read_local_version()
    remote_version = fetch_remote_version()

    if not remote_version:
        logger.warning("Remote VERSION not available, aborting update.")
        return False
    if not is_newer(remote_version, local_version):
        logger.debug(f"Already up to date: {local_version}")
        return False

    logger.debug(f"Update available: {remote_version} (current {local_version})")
    zip_url = f"{GITHUB_REPO}/archive/refs/heads/{BRANCH}.zip"

    try:
        with tempfile.TemporaryDirectory() as tmpdir_str:
            tmpdir = Path(tmpdir_str)
            zip_path = tmpdir / "update.zip"

            logger.debug(f"Downloading archive {zip_url}")
            r = requests.get(zip_url, timeout=60)
            r.raise_for_status()
            with open(zip_path, "wb") as f:
                f.write(r.content)

            logger.debug(f"Extracting {zip_path}")
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(tmpdir)

            extracted_dir = _choose_extracted_root(tmpdir)
            _check_archive(extracted_dir, remote_version)
            project_root = _project_root()
            logger.debug(f"Extracted to {extracted_dir}, project root is {project_root}")

            # replace complet core/
            src_core = extracted_dir / "core"
            dst_core = project_root / "core"
            if src_core.exists():
                py_files = list(src_core.rglob("*.py"))
                logger.debug(f"core/ in archive has {len(py_files)} files")
                for f in py_files[:10]:
                    logger.debug(f"   {f.relative_to(extracted_dir)}")
                _replace_dir(src_core, dst_core)

            local_settings = project_root / CONFIG_FILE
            old_settings = parse_settings(local_settings) if local_settings.exists() else {}

            for root, _, files in os.walk(extracted_dir):
                root = Path(root)
                rel_path = root.relative_to(extracted_dir)

                if rel_path.parts and rel_path.parts[0] == "core":
                    continue

                dest_dir = project_root / rel_path
                for file in files:
                    src = root / file
                    dst = dest_dir / file

                    if file == CONFIG_FILE:
                        logger.debug("Merging settings.py")
                        with open(src, "r", encoding="utf-8") as f:
                            new_content = f.read()
                        merged = merge_settings(old_settings, new_content)
                        with open(local_settings, "w", encoding="utf-8") as f:
                            f.write(merged)
                    elif file == "update.zip" or src == extracted_dir / VERSION_FILE:
                        # VERSION goes last: written early, a failed update would look finished
                        continue
                    else:
                        logger.debug(f"Copying {src.relative_to(extracted_dir)}")
                        _copy_file_atomic(src, dst)

            with open(project_root / VERSION_FILE, "w", encoding="utf-8") as f:
                f.write(remote_version)
            logger.debug("Synchronizing instance configurations...")
            try:
                import config_updater
                config_updater.update_all_instance_configs()
            except Exception as e_cfg:
                logger.warning(f"Config sync failed (non-critical): {e_cfg}")
            logger.debug("Update complete")
            return True
    except Exception as e:
        import traceback
        logger.error(f"Update failed: {e}\n{traceback.format_exc()}")
        return False
