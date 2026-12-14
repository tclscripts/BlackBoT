"""
What joins channels together: linked channels that share their bans (link), and the channel of the team
that hears about the bans of another one (backchan). Also the commands turned off on a channel (disable).
"""
import time

from core import channel_settings as settings
from core import lang, user_lists
from core.ban_expiration_manager import make_ban, user_forms
from core.channel_settings import BAN_COMMANDS
from core.environment_config import config
from core.help import reply

# given on the backchan, these work on the main channel
_TO_MAIN = {*BAN_COMMANDS, "ub", "sb", "banlist", "k", "warn", "gag", "ungag"}
# bans that belong only to the channel where they were set
NOT_LINKED = {"idle", "private", "next"}
# nobody can lock themselves out with disable
ALWAYS = {"enable", "disable", "help", "man", "auth", "deauth", "pass", "newpass", "hello", "myset", "rehash", "restart",
          "die", "update", "check"}

# (bot id, channel) -> times of the last reports; kept when this file is loaded again
_reports = globals().get("_reports") or {}


# ───────────────────────────── linked channels ─────────────────────────────

def linked(bot, channel):
    """The other channels that share their bans with this one."""
    if not settings.get(bot, channel, "chanlink"):
        return []
    return [c for c in list(bot.channels or []) if c.lower() != channel.lower() and settings.get(bot, c, "chanlink")]


# ───────────────────────────── the channel of the team ─────────────────────────────

def main_of(bot, channel):
    """The channel whose backchan this is, or None."""
    return next((c for c in list(bot.channels or []) if c.lower() != channel.lower()
                 and settings.get(bot, c, "backchan").lower() == channel.lower()), None)


def target(bot, channel, name):
    """The channel a command works on."""
    if name in _TO_MAIN and (channel or "").startswith("#"):
        return main_of(bot, channel) or channel
    return channel


def report(bot, channel, text):
    """Tell the backchan, at most 5 times in 20 seconds."""
    back = settings.get(bot, channel, "backchan").lower()
    back = back and next((c for c in list(bot.channels or []) if c.lower() == back), None)
    if not back:
        return
    now, key = time.monotonic(), (bot.botId, channel.lower())
    times = [t for t in _reports.get(key, ()) if now - t < 20]
    if len(times) < 5:
        _reports[key] = times + [now]
        bot.send_message(back, f"[{channel}] {text}"[:380])


def joined(bot, channel, nick, ident, host):
    """Who is banned on the main channel and joins its backchan is shown to the ops there."""
    main = main_of(bot, channel)
    if not main or not bot._has_channel_op(channel):
        return
    forms = user_forms(nick, ident, host)
    text = " ".join(forms).lower()
    for row in bot.sql.sqlite_get_active_bans_for_channel(bot.botId, main):
        ban = make_ban(row[6], row[7])
        if ban.real is None and ban.matches(text, forms, ""):
            bot.send_notice("@" + channel, lang.tell(bot, channel, f"{nick} is banned on {main}: ban {row[1]}, {row[6]}"[:380]))
            return


# ───────────────────────────── commands turned off ─────────────────────────────

def disabled(bot, channel):
    """[(id, command or all, user id or *, level of who turned it off)]"""
    return [(word_id, *word.split(" ")) for word_id, word in settings.words(bot, channel, "disabled")]


def is_off(bot, channel, name, user_id):
    """Is the command turned off on the channel for this user? A higher level is not affected."""
    if name in ALWAYS or not (channel or "").startswith("#"):
        return False
    rules = [r for r in disabled(bot, channel) if r[1] in (name, "all")]
    level = user_lists.rank(bot, user_id, channel) if rules and user_id else -1
    return any(level <= user_lists.RANKS.index(by) and who in ("*", str(user_id)) for _, _, who, by in rules)


def refused(bot, channel, feedback, nick, host, name):
    """The same for who gives the command; users with access are told."""
    channel = target(bot, channel, name) or ""
    if name in ALWAYS or not channel.startswith("#") or not disabled(bot, channel):
        return False
    lhost = bot.get_hostname(nick, host, 0)
    user = bot.sql.sqlite_handle(bot.botId, nick, lhost)
    user_id = user[0] if user else bot.get_logged_in_user_by_host(lhost)
    if not is_off(bot, channel, name, user_id):
        return False
    if user_id:
        reply(bot, feedback, nick, [f"{config.char}{name} is turned off on {channel}."])
    return True
