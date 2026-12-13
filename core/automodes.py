"""
Op and voice when a user joins: for everybody (!set +autoop, +autovoice) or for one user (!auto).

A user's own mode is given only after the bot knows that the user is logged in.
"""
import time

from core import channel_settings as settings
from core.log import get_logger
from twisted.internet import reactor

logger = get_logger("automodes")
SYMBOLS = {"o": "@", "v": "+"}

# kept when this file is loaded again
_planned = globals().get("_planned") or {}  # channel -> {nick: mode}
_unknown = globals().get("_unknown") or {}  # (channel, nick) -> when they joined; waits for the login


def _own_mode(bot, channel, nick, ident, host):
    """(mode or None, whether the user is logged in)"""
    info = bot.sql.sqlite_handle(bot.botId, nick, f"{ident}@{host}")
    if not info:
        return None, False
    modes = bot.sql.sqlite_automodes(bot.botId, info[0], channel)
    if not modes or not any(bot.sql.sqlite_has_access_flags(bot.botId, info[0], "NnmMAOV", c) for c in (None, channel)):
        return None, False
    return "o" if "o" in modes else "v", bot.is_logged_in(info[0], bot.get_hostname(nick, f"{ident}@{host}", 0))


def joined(bot, channel, nick, ident, host):
    if settings.get(bot, channel, "autoop"):
        _plan(bot, channel, nick, "o")
        return
    if settings.get(bot, channel, "autovoice"):
        _plan(bot, channel, nick, "v")
    mode, known = _own_mode(bot, channel, nick, ident, host)
    if known:
        _plan(bot, channel, nick, mode)
    elif mode:  # the WHO reply logs them in
        if len(_unknown) > 500:
            _unknown.clear()
        _unknown[(channel.lower(), nick.lower())] = time.monotonic()


def recognized(bot, nick, ident, host):
    """After a WHO reply."""
    for key in [k for k in _unknown if k[1] == nick.lower()]:
        recent = time.monotonic() - _unknown.pop(key) < 60
        mode, known = _own_mode(bot, key[0], nick, ident, host)
        if recent and known:
            _plan(bot, key[0], nick, mode)


def _plan(bot, channel, nick, mode):
    """Wait a second, so that users who join together get their modes in one line."""
    key = channel.lower()
    if key not in _planned:
        _planned[key] = {}
        reactor.callLater(1.0, _give, bot, key)
    if _planned[key].get(nick) != "o":
        _planned[key][nick] = mode


def _give(bot, key):
    from core.channel_modules import gagged
    from core.protections import just_punished
    plan = _planned.pop(key, {})
    rows = {r[1]: r for r in list(bot.channel_details) if r[0].lower() == key}
    channel = next((r[0] for r in rows.values()), key)
    if not getattr(bot, "connected", False) or not bot._has_channel_op(channel):
        return
    give = [(mode, nick) for nick, mode in plan.items()
            if nick in rows and SYMBOLS[mode] not in (rows[nick][4] or "")
            and not just_punished(bot, channel, nick, rows[nick][3] or "")
            and not (mode == "v" and gagged(bot, channel, nick, rows[nick][2] or "*", rows[nick][3] or ""))]
    at_once = bot.supported.getFeature("MODES", 3) or 3
    for start in range(0, len(give), at_once):
        part = give[start:start + at_once]
        bot.sendLine(f"MODE {channel} +{''.join(m for m, _ in part)} {' '.join(n for _, n in part)}")
