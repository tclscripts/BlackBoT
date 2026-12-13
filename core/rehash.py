"""
Loads changed files into the running bot, without leaving IRC.

Nothing is touched when a file has an error: the new code is compiled first, and if a module still
fails to load, every module gets its old contents back. Files that hold the connection or running
threads cannot be replaced like this; they are reported as needing a restart.
"""
import hashlib
import importlib
import sys
import types
from pathlib import Path

from core.environment_config import EnvironmentConfig, config
from core.log import get_logger

logger = get_logger("rehash")
ROOT = Path(__file__).resolve().parent.parent

RESTART_ONLY = {"core.environment_config", "core.log", "core.threading_utils", "core.dcc", "core.dcc_log_handler",
                "core.optimized_cache", "core.cache_manager", "core.sql_manager", "core.lag"}
# objects that live as long as the connection: they get the new class when it starts up the same way
LIVE_OBJECTS = ("sql", "plugin_manager", "ban_expiration_manager", "send_queue")


def _files():
    files = [ROOT / "BlackBoT.py", *(ROOT / "core").glob("*.py"), *(ROOT / "modules" / "stats").glob("*.py"),
             *(ROOT / "modules" / "custom").glob("*.py")]
    return {f.relative_to(ROOT).as_posix(): hashlib.sha256(f.read_bytes()).hexdigest() for f in files if f.exists()}


# The files as they were when loaded. A reload of this module keeps the list.
loaded = globals().get("loaded") or _files()


def _module(path):
    return path[:-3].replace("/", ".")


def _shape(code):
    """What a function does, without line numbers."""
    return (code.co_code, code.co_names, code.co_varnames,
            tuple(_shape(c) if isinstance(c, types.CodeType) else repr(c) for c in code.co_consts))


def _same_start(old, new):
    return _shape(old.__init__.__code__) == _shape(new.__init__.__code__)


def _restore(saved):
    for module, contents in saved.items():
        vars(module).update(contents)  # first, so that a running thread never finds a name missing
        for name in set(vars(module)) - set(contents):
            delattr(module, name)


def _reload(names):
    """Reload modules in an order that works: one that needs something new from another waits for it."""
    saved = {sys.modules[n]: dict(vars(sys.modules[n])) for n in names}
    before = set(sys.modules)
    waiting = list(names)
    while waiting:
        failed = {}
        for name in waiting:
            module = sys.modules[name]
            try:
                importlib.reload(module)
            except Exception as e:
                _restore({module: saved[module]})
                failed[name] = e
        if len(failed) == len(waiting):
            _restore(saved)
            for name in set(sys.modules) - before:
                if name.startswith("core."):
                    del sys.modules[name]
            name, error = next(iter(failed.items()))
            raise RuntimeError(f"{name}: {type(error).__name__}: {error}")
        waiting = list(failed)
    return saved


def _rebind(saved):
    """Modules that did "from x import y" hold the old y: give them the new one."""
    new = {}
    for module, old in saved.items():
        for key, value in old.items():
            own = getattr(value, "__module__", None) == module.__name__
            if key in vars(module) and not key.startswith("__") and (
                    own and isinstance(value, (type, types.FunctionType)) or isinstance(value, (list, dict, set))):
                new[id(value)] = vars(module)[key]
    for name, module in list(sys.modules.items()):
        if name in ("__main__", "BlackBoT") or name.startswith(("core.", "modules.")):
            for key, value in list(vars(module).items()):
                if id(value) in new and not key.startswith("__"):
                    setattr(module, key, new[id(value)])


def _update_live_objects(bot, names):
    """Returns the modules whose running object could not take the new class."""
    stuck = set()
    for attribute in LIVE_OBJECTS:
        live = getattr(bot, attribute, None)
        old = type(live)
        if live is None or old.__module__ not in names:
            continue
        new = getattr(sys.modules[old.__module__], old.__name__, None)
        if new is None or not _same_start(old, new):
            stuck.add(old.__module__)
            continue
        live.__class__ = new
        if attribute == "sql":
            live.sqlite3_createTables()
        if attribute == "ban_expiration_manager":
            live._bans_version = None  # its list holds objects of the old code
    return stuck


def rehash(bot):
    """Load what changed on disk. Returns the lines to show."""
    now = _files()
    changed = [path for path in now if now[path] != loaded.get(path)]
    for path in changed:
        try:
            compile((ROOT / path).read_bytes(), path, "exec")
        except (SyntaxError, ValueError) as e:
            return [f"❌ Nothing was reloaded. Error in {path}, line {getattr(e, 'lineno', '?')}: {getattr(e, 'msg', e)}"]

    try:  # the same object stays in use everywhere, with the new values
        config.config.update(EnvironmentConfig().config)
    except Exception as e:
        return [f"❌ Nothing was reloaded. The settings could not be read: {e}"]

    live, restart, plugins, unused = [], [], [], []
    for path in changed:
        name = _module(path)
        if path.startswith("modules/custom/"):
            plugins.append(path)
        elif path == "BlackBoT.py" or path.startswith("modules/stats/") or name in RESTART_ONLY:
            restart.append(path)
        elif name in sys.modules:
            live.append(path)
        else:
            unused.append(path)  # read from disk when something needs it

    names = [_module(path) for path in live]
    if names:
        try:
            saved = _reload(names)
        except RuntimeError as e:
            logger.error(f"Rehash failed, the old code stays: {e}")
            return [f"❌ Nothing was reloaded, the bot keeps running the old code. {e}"]
        _rebind(saved)
        stuck = _update_live_objects(bot, names)
        restart += [path for path in live if _module(path) in stuck]
        bot.load_commands()
    for path in live + unused:
        if path not in restart:
            loaded[path] = now[path]

    failed = []
    for path in plugins:
        plugin = Path(path).stem
        pm = bot.plugin_manager
        if pm.reload_plugin(plugin) if plugin in pm.plugins else pm.load_plugin(ROOT / path):
            loaded[path] = now[path]
        else:
            failed.append(plugin)

    done = [Path(path).stem for path in live + plugins if path not in restart and Path(path).stem not in failed]
    lines = [f"✅ Settings read again. Reloaded: {', '.join(done) or 'nothing, no file changed'}."]
    if failed:
        lines.append(f"❌ Plugins that could not be reloaded: {', '.join(failed)}.")
    if restart:
        lines.append(f"ℹ️ These changes need a restart: {', '.join(restart)}.")
    logger.info(" ".join(lines))
    return lines
