"""
The channel protections of BlackTools: advertising, bad words, floods, bad nicks and so on.

The bot passes every line of the server here. Each protection is off until it is turned on for a
channel (!set +antipub). Users with access are never punished.
"""
import fnmatch
import re
import time
from collections import deque
from functools import lru_cache

from twisted.internet import reactor, threads

from core import channel_actions as actions
from core import automodes, bot_commands, channel_modules, lang, module_commands, user_lists
from core import channel_settings as settings
from core.channel_commands import Request, _build_mask, _place_ban
from core.channel_settings import PROTECTIONS
from core.log import get_logger

logger = get_logger("protections")

FORGET_AFTER = 3600  # a warning counts for this long
LOCK_SECONDS = 45
STEPS = {1: ("warn",), 2: ("kick",), 3: ("ban",), 4: ("warn", "kick"), 5: ("warn", "kick", "ban"),
         6: ("kick", "ban"), 7: ("warn", "ban")}

_CODES = re.compile(r"\x03(?:\d{1,2}(?:,\d{1,2})?)?|[\x02\x06\x07\x0f\x11\x16\x1d\x1e\x1f]")
_AROUND = ".,;:!?()\"'"
_SPLIT = re.compile(r"\S+\.\S+ \S+\.\S+")  # the quit message of a netsplit: the names of two servers

# kept when this file is loaded again
_states = globals().get("_states") or {}
_proxies = globals().get("_proxies") or {}


class State:
    """What a bot remembers about the users, across reconnects."""

    def __init__(self):
        self.bot = None
        self.times = {}  # key -> times of the last events
        self.repeats = {}  # key -> (text, count, time)
        self.steps = {}  # key -> (steps taken, time)
        self.done = {}  # key -> when a user was last punished
        self.joined = {}  # (channel, nick) -> when; waits for the real name
        self.split = {}  # nick -> when it was lost in a netsplit
        self.locked = {}  # channel -> modes


def _state(bot):
    state = _states.setdefault(bot.botId, State())
    state.bot = bot
    return state


def _tidy(table, seconds, when=lambda value: value):
    if len(table) > 2000:
        now = time.monotonic()
        for key in [k for k, v in table.items() if now - when(v) > seconds]:
            del table[key]


def _too_often(state, key, count, seconds):
    """Count an event; True when it happened `count` times in `seconds`."""
    now = time.monotonic()
    _tidy(state.times, 1000, lambda v: v[-1])
    times = state.times.setdefault(key, deque(maxlen=100))
    times.append(now)
    while now - times[0] > seconds:
        times.popleft()
    if len(times) < count:
        return False
    del state.times[key]
    return True


def plain(text):
    """The text without colors and other codes."""
    return _CODES.sub("", text)


@lru_cache(maxsize=4000)
def _pattern(word):
    """* and ? are wildcards. A word without them must stand alone in the text."""
    if "*" in word or "?" in word:
        return re.compile(fnmatch.translate(word.lower().replace("[", "[[]")), re.DOTALL)
    return re.compile(rf"(?:.*[^\w#])?{re.escape(word.lower())}(?!\w).*", re.DOTALL)


def find_word(words, text, channels=()):
    """The entry of a word list that covers the text, or None. Entries with + are exceptions."""
    text = plain(text).lower()
    allowed = [_pattern(w[1:]) for w in words if w[0] == "+" and len(w) > 1]
    own = {c.lower() for c in channels}
    parts = [p for p in text.split()
             if p.strip(_AROUND) not in own and not any(a.fullmatch(p) or a.fullmatch(p.strip(_AROUND)) for a in allowed)]
    text = " ".join(parts)
    for word in words:
        if word[0] != "+":
            pattern = _pattern(word)
            if pattern.fullmatch(text) or any(pattern.fullmatch(p) or pattern.fullmatch(p.strip(_AROUND)) for p in parts):
                return word
    return None


def _listed(bot, channel, flag, text):
    name = PROTECTIONS[flag].words
    words = [w for _, w in settings.words(bot, channel, name)]
    return bool(text) and find_word(words, text, (channel,))


def _on(bot, channel, flag):
    return settings.get(bot, channel, flag)


def regex_matches(pattern, text):
    try:
        return bool(re.fullmatch(pattern, text, re.IGNORECASE))
    except re.error:
        return False


# ───────────────────────────── punishing ─────────────────────────────

class _Automatic(Request):
    """A ban asked by a protection; the answers go to the log."""

    def __init__(self, bot, channel, flag):
        super().__init__(bot, channel, channel, flag, {"handle": flag, "userId": None}, "")

    def say(self, *lines):
        for line in lines:
            logger.info(f"{self.handle} on {self.channel}: {line}")


def _row(bot, channel, nick):
    return next((r for r in list(bot.channel_details)
                 if r[0].lower() == channel.lower() and r[1].lower() == nick.lower()), None)


def _exempt(request, nick, ident, host):
    bot, channel = request.bot, request.channel
    if nick.lower() == bot.nickname.lower() or not host or host.lower().endswith("undernet.org") and nick.lower() in "xw":
        return True
    row = _row(bot, channel, nick)
    status = (row[4] or "") if row else ""
    if any(sign in status and _on(bot, channel, flag)
           for sign, flag in (("@", "oprotect"), ("+", "vprotect"), ("%", "hoprotect"))):
        return True
    return bool(request.access_of(nick, ident, host)) or user_lists.exempt(bot, channel, nick, ident, host)


def trusted_op(bot, channel, nick, ident, host):
    """Access or exempt; +oprotect does not matter here."""
    return bool(host) and (bool(_Automatic(bot, channel, "antitake").access_of(nick, ident, host))
                           or bool(user_lists.exempt(bot, channel, nick, ident, host)))


def just_punished(bot, channel, nick, host):
    return time.monotonic() - _state(bot).done.get((channel.lower(), nick.lower(), host.lower()), -10) < 4


def punish(bot, channel, flag, nick, ident, host, found="", method=None):
    """Warn, kick or ban, as set for the protection. False when the user is left alone."""
    protection, state = PROTECTIONS[flag], _state(bot)
    prefix = protection.prefix
    request = _Automatic(bot, channel, flag)
    if not actions.can_act(bot, channel) or _exempt(request, nick, ident, host):
        return False
    now = time.monotonic()
    who = (channel.lower(), nick.lower(), host.lower())
    _tidy(state.done, 10)
    if now - state.done.get(who, -10) < 4:  # the other lines of the same paste
        return True
    state.done[who] = now

    def own(setting):
        return settings.get(bot, channel, f"{prefix}-{setting}")

    step = "ban"
    if protection.method:
        method = int(method or own("banmethod") or settings.get(bot, channel, "banmethod") or protection.method)
        _tidy(state.steps, FORGET_AFTER, lambda v: v[1])
        key = (prefix, channel.lower(), host.lower())
        taken, when = state.steps.get(key, (0, now))
        taken = 0 if now - when > FORGET_AFTER else taken
        steps = STEPS[method]
        step = steps[min(taken, len(steps) - 1)]
        if taken + 1 >= len(steps):
            state.steps.pop(key, None)
        else:
            state.steps[key] = (taken + 1, now)
    logger.info(f"{flag} on {channel}: {step} {nick}" + (f" (found {found})" if found else ""))

    if step == "warn":
        bot.send_message(channel, f"[WARN] {nick} - {own('warn')}")
        return True
    reason = own("reason")
    if step == "ban":
        kind = int(own("banmask") or settings.get(bot, channel, "general-banmask") or protection.mask)
        seconds = settings.parse_time(own("bantime") or settings.get(bot, channel, "general-bantime") or protection.time)
        if _place_ban(request, flag, _build_mask(kind, nick, ident, host), "mask", seconds, reason, False):
            if own("chanmode"):
                lock(bot, channel, own("chanmode"))
            return True
    if _row(bot, channel, nick):  # a kick, or a ban that would cover others
        text = own("warn") if step == "kick" and protection.method else reason
        actions.kick(bot, channel, nick, actions.reason(bot, channel, text))
    return True


def lock(bot, channel, modes):
    """Set modes for a short time."""
    state = _state(bot)
    info = next((i for c, i in bot.channel_info.items() if c.lower() == channel.lower()), {})
    have = "".join(info.get("modes") or "").split(" ")[0]
    modes = "".join(m for m in dict.fromkeys(modes) if m not in have)
    if not modes or channel.lower() in state.locked or not bot._has_channel_op(channel):
        return False
    state.locked[channel.lower()] = modes
    bot.sendLine(f"MODE {channel} +{modes}")
    reactor.callLater(LOCK_SECONDS, _unlock, bot.botId, channel)
    return True


def _unlock(bot_id, channel):
    state = _states.get(bot_id)
    if not state or channel.lower() not in state.locked:
        return
    if getattr(state.bot, "connected", False) and state.bot._has_channel_op(channel):
        state.bot.sendLine(f"MODE {channel} -{state.locked.pop(channel.lower())}")
    else:  # not connected now, or without op: try again
        reactor.callLater(20, _unlock, bot_id, channel)


# ───────────────────────────── what is checked ─────────────────────────────

def _capitals(bot, channel, text):
    nicks = {r[1].lower() for r in list(bot.channel_details) if r[0].lower() == channel.lower()}
    letters = [c for w in text.split() if w.strip(".,:;!?").lower() not in nicks for c in w if c.isalpha()]
    big = sum(c.isupper() for c in letters)
    return len(letters) >= 20 and big * 100 > len(letters) * settings.get(bot, channel, "anticaps-percent")


def _repeated(state, bot, channel, host, text):
    count, seconds = settings.rate(bot, channel, "antirepeat-setting")
    now, key = time.monotonic(), (channel.lower(), host.lower())
    _tidy(state.repeats, 1000, lambda v: v[2])
    before, said, when = state.repeats.get(key, ("", 0, now))
    said = said + 1 if before == text and now - when <= seconds else 1
    state.repeats[key] = (text, said, now)
    if said < count:
        return False
    del state.repeats[key]
    return True


def _channel_text(bot, channel, nick, ident, host, text):
    """A line said on a channel: the first protection that objects punishes it."""
    state = _state(bot)
    clean = plain(text)

    def flood():
        return _too_often(state, ("lines", channel.lower(), host.lower()), *settings.rate(bot, channel, "chanflood"))

    checks = (
        ("antichanflood", flood),
        ("antirepeat", lambda: _repeated(state, bot, channel, host, clean.lower().strip())),
        ("antipub", lambda: _listed(bot, channel, "antipub", text)),
        ("antibadword", lambda: _bad_word(bot, channel, text)),
        ("antilongtext", lambda: len(clean) >= settings.get(bot, channel, "antilongtextmax")),
        ("repetitivechars", lambda: re.search(
            r"(\S)\1{%d}" % settings.get(bot, channel, "repetitivechars-char"), clean)),
        ("anticaps", lambda: _capitals(bot, channel, clean)),
        ("anticolor", lambda: "\x03" in text),
        ("antibold", lambda: "\x02" in text),
        ("antiunderline", lambda: "\x1f" in text),
    )
    for flag, check in checks:
        found = _on(bot, channel, flag) and check()
        if found:
            found = found if isinstance(found, str) else ""
            word, _, method = found.rpartition(":")
            own_method = flag == "antibadword" and word and method in set("1234567")
            punish(bot, channel, flag, nick, ident, host, word if own_method else found,
                   method if own_method else None)
            return


def _bad_word(bot, channel, text):
    """As _listed, but an entry may end with its own method (word:3)."""
    entries = {re.sub(r"(?<=.):[1-7]$", "", w): w for _, w in settings.words(bot, channel, "badword")}
    found = find_word(list(entries), text)
    return found and entries[found]


def _common_channels(bot, nick, flag):
    """The channels where the user is and the protection is on."""
    return [r[0] for r in list(bot.channel_details) if r[1].lower() == nick.lower() and _on(bot, r[0], flag)]


def _private_text(bot, nick, ident, host, text):
    first = text.split(" ")[0].lower().lstrip("!.")
    plugins = getattr(bot, "plugin_manager", None)
    if bot.valid_command(first) or plugins and plugins.get_command(plugins.resolve_command_name(first)):
        return
    for channel in _common_channels(bot, nick, "antispam"):
        found = _listed(bot, channel, "antispam", text)
        if found:
            punish(bot, channel, "antispam", nick, ident, host, found)


def _joined(bot, channel, nick, ident, host):
    state, now = _state(bot), time.monotonic()
    state.done.pop((channel.lower(), nick.lower(), host.lower()), None)  # kicked before, and here again
    if now - state.split.pop(nick.lower(), -FORGET_AFTER) < FORGET_AFTER:
        return  # back from a netsplit
    if _on(bot, channel, "antijoinflood"):
        if _too_often(state, ("joins", channel.lower(), host.lower()),
                      *settings.rate(bot, channel, "antijoinflood-userset")):
            if punish(bot, channel, "antijoinflood", nick, ident, host):
                return
        if _too_often(state, ("joins", channel.lower()), *settings.rate(bot, channel, "joinflood")):
            if lock(bot, channel, settings.get(bot, channel, "joinflood-modes")):
                logger.info(f"antijoinflood on {channel}: closed for {LOCK_SECONDS} seconds")
                bot.send_notice("@" + channel, lang.tell(
                    bot, channel, f"Join flood on {channel}: closed for {LOCK_SECONDS} seconds."))
    for flag, text in (("badident", ident.lstrip("~")), ("badhost", host)):
        found = _on(bot, channel, flag) and _listed(bot, channel, flag, text)
        if found and punish(bot, channel, flag, nick, ident, host, found):
            return
    _check_nick(bot, channel, nick, ident, host)
    if _on(bot, channel, "badrealname"):
        _tidy(state.joined, 60)
        state.joined[(channel.lower(), nick.lower())] = now
        row = _row(bot, channel, nick)
        if row and row[5]:
            _real_name(bot, nick, ident, host, row[5])
    if _on(bot, channel, "noproxy"):
        _check_proxy(bot, channel, nick, ident, host)
    if _on(bot, channel, "antispam") and _on(bot, channel, "spamjoinmessage") and channel.lower() not in state.locked:
        if not _Automatic(bot, channel, "antispam").access_of(nick, ident, host):
            bot.send_message(nick, settings.get(bot, channel, "antispam-message"))


def _check_nick(bot, channel, nick, ident, host):
    found = _on(bot, channel, "badnick") and _listed(bot, channel, "badnick", nick)
    if not found:
        return
    wait = settings.get(bot, channel, "badnick-banwait")
    if not wait:
        punish(bot, channel, "badnick", nick, ident, host, found)
    elif actions.can_act(bot, channel) and not _exempt(_Automatic(bot, channel, "badnick"), nick, ident, host):
        bot.send_message(nick, lang.tell(
            bot, channel, f"Your nick is not allowed on {channel}. You have {wait} seconds to change it."))
        reactor.callLater(wait, _nick_again, bot.botId, channel, nick, ident, host, found)


def _nick_again(bot_id, channel, nick, ident, host, found):
    bot = _states[bot_id].bot
    row = _row(bot, channel, nick)
    if row and row[3] == host and _on(bot, channel, "badnick"):
        punish(bot, channel, "badnick", nick, ident, host, found)


def _real_name(bot, nick, ident, host, realname):
    state = _state(bot)
    for key in [k for k in state.joined if k[1] == nick.lower()]:
        recent = time.monotonic() - state.joined.pop(key) < 60
        row = _row(bot, key[0], nick)
        found = recent and row and _listed(bot, row[0], "badrealname", realname)
        if found:
            punish(bot, row[0], "badrealname", nick, ident, host, found)


def _renamed(bot, old, new, ident, host):
    state = _state(bot)
    for channel in [r[0] for r in list(bot.channel_details) if r[1].lower() == new.lower()]:
        if _on(bot, channel, "nickflood") and old.lower() != new.lower() and _too_often(
                state, ("nicks", channel.lower(), host.lower()), *settings.rate(bot, channel, "nickflood-repeat")):
            if punish(bot, channel, "nickflood", new, ident, host):
                continue
        _check_nick(bot, channel, new, ident, host)


def _left(bot, channel, nick, ident, host, message):
    """A part or quit message. The user is gone, so there is only the ban."""
    if not message:
        return
    if _on(bot, channel, "badquitpart"):
        found = _listed(bot, channel, "badquitpart", message)
        if found:
            punish(bot, channel, "badquitpart", nick, ident, host, found)
            return
    if _on(bot, channel, "quitpartcolor") and re.search(r"[\x02\x03\x1f]", message):
        punish(bot, channel, "quitpartcolor", nick, ident, host)
    elif _on(bot, channel, "quitpartmsgflood") and len(plain(message)) >= settings.get(
            bot, channel, "quitpartmsgflood-char"):
        punish(bot, channel, "quitpartmsgflood", nick, ident, host)


def _ask_about_proxy(host):
    import requests
    answer = requests.get(f"http://ip-api.com/json/{host}", params={"fields": "status,proxy"}, timeout=6).json()
    return answer.get("status") == "success" and bool(answer.get("proxy"))


def _check_proxy(bot, channel, nick, ident, host):
    if host.lower().endswith("undernet.org") or not re.fullmatch(r"[\w.:-]+", host) \
            or _Automatic(bot, channel, "noproxy").access_of(nick, ident, host):
        return
    now = time.monotonic()
    if host in _proxies and now - _proxies[host][1] < 86400:
        if _proxies[host][0]:
            punish(bot, channel, "noproxy", nick, ident, host)
        return
    if _too_often(_state(bot), ("proxy",), 40, 60):  # the site allows 45 questions a minute
        return

    def answered(proxy):
        _tidy(_proxies, 3600, lambda v: v[1])
        _proxies[host] = (proxy, now)
        row = _row(bot, channel, nick)
        if proxy and row and row[3] == host:
            punish(bot, channel, "noproxy", nick, ident, host)
    threads.deferToThread(_ask_about_proxy, host).addCallbacks(
        answered, lambda e: logger.info(f"noproxy: no answer about a host ({e.type.__name__})"))


# ───────────────────────────── lines of the server ─────────────────────────────

def _user(prefix):
    nick, _, rest = (prefix or "").partition("!")
    ident, at, host = rest.partition("@")
    return (nick, ident, host) if at else None


def _before(bot, command, user, params):
    nick, ident, host = user
    target, text = params[0] if params else "", params[-1] if len(params) > 1 else ""
    if command in ("PRIVMSG", "NOTICE"):
        ctcp = text.startswith("\x01")
        if target.startswith("#"):
            if ctcp and not text[1:].upper().startswith("ACTION"):
                if _on(bot, target, "antictcp"):
                    punish(bot, target, "antictcp", nick, ident, host)
            elif command == "NOTICE" and _on(bot, target, "antinotice"):
                punish(bot, target, "antinotice", nick, ident, host)
            else:
                _channel_text(bot, target, nick, ident, host, text[8:].rstrip("\x01") if ctcp else text)
        elif target.lower() == bot.nickname.lower() and not ctcp:
            _private_text(bot, nick, ident, host, text)
    elif command == "PART":
        _left(bot, target, nick, ident, host, text)
    elif command == "QUIT":
        if _SPLIT.fullmatch(target):
            state = _state(bot)
            _tidy(state.split, FORGET_AFTER)
            state.split[nick.lower()] = time.monotonic()
            return
        message = re.sub(r"^Quit: ?", "", target)
        for channel in [r[0] for r in list(bot.channel_details) if r[1].lower() == nick.lower()]:
            _left(bot, channel, nick, ident, host, message)
    elif command == "INVITE" and text.lower() not in {c.lower() for c in bot.channels or []}:
        for channel in _common_channels(bot, nick, "inviteban"):
            punish(bot, channel, "inviteban", nick, ident, host, text)


def before(bot, command, prefix, params):
    """Called with each line before the bot handles it."""
    user = _user(prefix)
    if user and command in ("PRIVMSG", "NOTICE", "PART", "QUIT", "INVITE") and user[0].lower() != bot.nickname.lower():
        try:
            _before(bot, command, user, params)
        except Exception as e:
            logger.error(f"{command}: {e}", exc_info=True)
    try:
        bot_commands.before(bot, command, user, params)
    except Exception as e:
        logger.error(f"{command}: {e}", exc_info=True)
    try:
        channel_modules.before(bot, command, user, params)
        if command == "PRIVMSG" and user:
            module_commands.run_alias(bot, prefix, user, params)
    except Exception as e:
        logger.error(f"{command}: {e}", exc_info=True)


def after(bot, command, prefix, params):
    """Called when the bot knows the user: after a join, a new nick or a WHO reply."""
    try:
        bot_commands.after(bot, command, _user(prefix), params)
    except Exception as e:
        logger.error(f"{command}: {e}", exc_info=True)
    try:
        if command == "RPL_WHOREPLY" and len(params) >= 8:
            if any(nick == params[5].lower() for _, nick in _state(bot).joined):
                _real_name(bot, params[5], params[2], params[3], params[7].partition(" ")[2])
            automodes.recognized(bot, params[5], params[2], params[3])
        elif command in ("JOIN", "NICK"):
            user = _user(prefix)
            if user and bot.nickname.lower() not in (user[0].lower(), params[0].lower()):
                if command == "JOIN":
                    _joined(bot, params[0], *user)
                    automodes.joined(bot, params[0], *user)
                    channel_modules.joined(bot, params[0], *user)
                else:
                    _renamed(bot, user[0], params[0], *user[1:])
    except Exception as e:
        logger.error(f"{command}: {e}", exc_info=True)
