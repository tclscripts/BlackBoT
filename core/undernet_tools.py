"""
Help from Undernet and its service X.

xtools: without op, or when it cannot join, the bot asks X for op, an unban or an invite.
securemode: on a channel with the modes +D and +m, who joins is hidden and cannot write. The bot asks each of
them for a code in private and gives voice to who answers, so that a flood of bots is never seen.

core/protections.py passes the lines of the server here, core/channel_modules.py the time.
"""
import random
import time

from twisted.internet import reactor

from core import channel_actions as actions
from core import channel_modules as modules
from core import channel_settings as settings
from core import lang, user_lists
from core.channel_commands import Request
from core.environment_config import config
from core.log import get_logger

logger = get_logger("undernet")

WAITS = (0, 60, 300, 900, 3600)  # seconds before X is asked again for the same thing
SCAN_EVERY = 30
NEW_CODES = 8  # for each scan: the server limits how many users get a message
ALLOWED_FOR = 86400  # who has given the code need not do it again for so long, without strictsecured
LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"

_REFUSED = {"474": "unban", "ERR_BANNEDFROMCHAN": "unban", "471": "invite", "ERR_CHANNELISFULL": "invite",
            "473": "invite", "ERR_INVITEONLYCHAN": "invite", "475": "invite", "ERR_BADCHANNELKEY": "invite"}

# kept when this file is loaded again
_states = globals().get("_states") or {}


class State:
    def __init__(self):
        self.bot = None
        self.asked = {}  # (channel, what) -> (when, how often)
        self.scanned = {}  # channel -> when
        self.hidden = {}  # channel -> nicks of the answer so far
        self.unknown = {}  # nick -> channels that want to know the host
        self.sent = {}  # channel -> codes sent since the last scan
        self.codes = {}  # (channel, nick) -> [code, ident@host, wrong answers]
        self.allowed = {}  # (channel, ident@host) -> when


def state_of(bot):
    state = _states.setdefault(bot.botId, State())
    if state.bot is not bot:  # a new connection
        state.bot = bot
        for table in (state.scanned, state.hidden, state.unknown, state.codes):
            table.clear()
    return state


# ───────────────────────────── xtools ─────────────────────────────

def logged_in(bot):
    return bool(config.undernet_auth_enabled and bot.authenticated)


def _own_mask(bot):
    me = bot.nickname.lower()
    row = next((r for r in list(bot.channel_details) if r[1].lower() == me and r[2] and r[3]), None)
    return f"{row[1]}!{row[2]}@{row[3]}" if row else bot.nickname


def _ask_x(state, bot, channel, what, text):
    """Ask X, less and less often while it does not help."""
    key, now = (channel.lower(), what), time.monotonic()
    when, tries = state.asked.get(key, (0, 0))
    if tries and now - when < WAITS[min(tries, len(WAITS) - 1)]:
        return False
    state.asked[key] = (now, tries + 1)
    logger.info(f"xtools on {channel}: {text}")
    bot.sendLine(f"PRIVMSG {actions.X} :{text}")
    return True


def _need_op(state, bot, channel):
    # X gives op also when it is not on the channel
    if not any(r[1].lower() == bot.nickname.lower() for r in modules.rows_of(bot, channel)):
        return
    if bot._has_channel_op(channel):
        state.asked.pop((channel.lower(), "op"), None)
    else:
        _ask_x(state, bot, channel, "op", f"op {channel} {bot.nickname}")


def _join(bot, channel):
    if not getattr(bot, "connected", False) or any(
            r[1].lower() == bot.nickname.lower() for r in modules.rows_of(bot, channel)):
        return
    for name in [c for c in bot.banned_channels if c.lower() == channel.lower()]:
        bot.banned_channels.discard(name)
    bot.join(channel)


def _forced(state):
    """channel -> (when, where to answer): !join asks X even without xtools. Made here: a State kept from before has none."""
    return state.__dict__.setdefault("forced", {})


def forced(bot, channel, feedback):
    """!join was given: if the server refuses, ask X at once, with or without xtools, and say so."""
    state = state_of(bot)
    _forced(state)[channel.lower()] = (time.monotonic(), feedback)
    for what in ("unban", "invite"):
        state.asked.pop((channel.lower(), what), None)


def _cannot_join(state, bot, channel, what):
    when, feedback = _forced(state).get(channel.lower(), (float("-inf"), None))
    forced = time.monotonic() - when < 120
    if feedback is not None and forced:
        _forced(state)[channel.lower()] = (when, None)  # told once
        why = "I am banned there" if what == "unban" else "it is closed to me (invite only, key or full)"
        bot.send_message(feedback, f"I cannot join {channel}: {why}. " + (
            f"Asking X for {'an unban' if what == 'unban' else 'an invite'}." if logged_in(bot)
            else "I am not logged in to X, so it cannot help."))
    if not (settings.get(bot, channel, "xtools") or forced) or not logged_in(bot):
        return
    if what == "unban":
        if _ask_x(state, bot, channel, what, f"unban {channel} {_own_mask(bot)}"):
            reactor.callLater(5, _join, bot, channel)
    else:
        _ask_x(state, bot, channel, what, f"invite {channel}")  # _invited joins


def _invited(bot, user, channel):
    nick, _, host = user
    forced = time.monotonic() - _forced(state_of(bot)).get(channel.lower(), (float("-inf"), None))[0] < 120
    if nick.lower() == "x" and host.lower().endswith("undernet.org") and (settings.get(bot, channel, "xtools") or forced):
        reactor.callLater(0, _join, bot, channel)


# ───────────────────────────── securemode ─────────────────────────────

def defended(bot, channel):
    return {"D", "m"} <= set(modules.modes_of(bot, channel))


def _scan(state, bot, channel):
    key, now = channel.lower(), time.monotonic()
    if not defended(bot, channel):
        for table in (state.codes, state.allowed):
            for one in [k for k in table if k[0] == key and (table is state.codes or now - table[k] > ALLOWED_FOR)]:
                del table[one]
        return
    if now - state.scanned.get(key, -SCAN_EVERY) >= SCAN_EVERY and actions.can_act(bot, channel):
        state.scanned[key] = now
        state.hidden[key] = []
        state.sent[key] = 0
        bot.sendLine(f"NAMES -d {channel}")


def _hidden_users(state, bot, channel):
    nicks = state.hidden.pop(channel.lower())
    here = {n.lower() for n in nicks}
    for key in [k for k in state.codes if k[0] == channel.lower() and k[1] not in here]:
        del state.codes[key]
    new = [n for n in nicks if (channel.lower(), n.lower()) not in state.codes][:40]
    for nick in new:
        state.unknown.setdefault(nick.lower(), set()).add(channel)
    for start in range(0, len(new), 5):
        bot.sendLine(f"USERHOST {' '.join(new[start:start + 5])}")


def _voice(bot, channel, nick):
    if actions.through_x(bot, channel):
        bot.sendLine(f"PRIVMSG {actions.X} :voice {channel} {nick}")
    else:
        bot.set_mode(channel, True, "v", nick)


def _found(state, bot, channel, nick, ident, host):
    """A hidden user: voice for who is known, a code for the others."""
    if not settings.get(bot, channel, "securemode") or not defended(bot, channel):
        return
    key, address = channel.lower(), f"{ident}@{host}".lower()
    known = not ident.startswith("~") or bool(modules._covers(modules.listed(bot, channel, "securemode"), nick, ident, host)) \
        or not settings.get(bot, channel, "strictsecured") \
        and time.monotonic() - state.allowed.get((key, address), -ALLOWED_FOR) < ALLOWED_FOR \
        or bool(user_lists.exempt(bot, channel, nick, ident, host)) \
        or bool(Request(bot, channel, channel, nick, {"handle": "securemode", "userId": None}, "").access_of(nick, ident, host))
    if modules.gagged(bot, channel, nick, ident, host):
        return
    if known:
        _voice(bot, channel, nick)
        return
    if state.sent.get(key, 0) >= NEW_CODES:
        return  # at the next scan
    state.sent[key] = state.sent.get(key, 0) + 1
    code = "".join(random.choices(LETTERS, k=5))
    state.codes[(key, nick.lower())] = [code, address, 0]
    bot.send_message(nick, lang.tell(
        bot, channel, f"Welcome to {channel}. It is protected against bots now, so you cannot write there yet. "
                      f"Please type: /msg {bot.nickname} check {channel} {code}"))


def check(bot, channel, nick, host, code):
    """The answer of a hidden user. None when nothing was asked."""
    state = state_of(bot)
    key = (channel.lower(), nick.lower())
    waiting = state.codes.get(key)
    if not waiting or waiting[1] != host.lower():
        return None
    if code.upper() != waiting[0]:
        waiting[2] += 1
        if waiting[2] >= 3:
            waiting[0] = ""  # no more guesses until they join again
        return False
    del state.codes[key]
    state.allowed[(key[0], waiting[1])] = time.monotonic()
    _voice(bot, channel, nick)
    return True


# ───────────────────────────── called by the other modules ─────────────────────────────

def tick(bot, channel):
    state = state_of(bot)
    if settings.get(bot, channel, "xtools") and logged_in(bot):
        _need_op(state, bot, channel)
    if settings.get(bot, channel, "securemode"):
        _scan(state, bot, channel)


def before(bot, command, user, params):
    state = state_of(bot)
    if command in _REFUSED and len(params) > 1:
        _cannot_join(state, bot, params[1], _REFUSED[command])
    elif command == "INVITE" and user and len(params) > 1:
        _invited(bot, user, params[1])
    elif command == "JOIN" and user and params and user[0].lower() == bot.nickname.lower():
        _forced(state).pop(params[0].lower(), None)
        for what in ("unban", "invite"):
            state.asked.pop((params[0].lower(), what), None)
    elif command == "355":
        channel = next((p for p in params if p.startswith("#")), "").lower()
        if channel in state.hidden:
            state.hidden[channel] += [n.lstrip("<@+%") for n in params[-1].split()]
    elif command in ("366", "RPL_ENDOFNAMES") and len(params) > 1 and params[1].lower() in state.hidden:
        _hidden_users(state, bot, params[1])
    elif command in ("302", "RPL_USERHOST") and state.unknown:
        for entry in params[-1].split():
            nick, _, address = entry.partition("=")
            nick, (ident, _, host) = nick.rstrip("*"), address[1:].partition("@")
            for channel in state.unknown.pop(nick.lower(), ()) if host else ():
                _found(state, bot, channel, nick, ident, host)
    elif command == "MODE" and len(params) > 1 and params[0].startswith("#") and "D" in params[1] \
            and settings.get(bot, params[0], "securemode"):
        signs = [s for s, letter, _ in modules._mode_changes(params) if letter == "D"]
        if signs:
            bot.send_message(params[0], lang.tell(bot, params[0], f"Defensive mode: {'on' if signs[-1] == '+' else 'off'}"))

