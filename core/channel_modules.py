"""
The channel modules of BlackTools that work by themselves: limit, topic, greet, leave, anunt, clonescan,
badchan, idle, gag, private, voiceme, voiceonmsg, antitake, and the notes and votes told to who joins.

core/protections.py passes the lines of the server here. What users order is in core/module_commands.py.
Every module is off until it is turned on for a channel.
"""
import re
import time
from collections import deque

from twisted.internet import reactor

from core import channel_actions as actions
from core import channel_settings as settings
from core import bot_commands, cycle, help_queue, lang, links, protections, undernet_tools
from core.ban_expiration_manager import mask_to_regex, user_forms
from core.channel_commands import _build_mask, _place_ban
from core.environment_config import config
from core.log import get_logger

logger = get_logger("modules")

TICK = 10  # seconds
WHOIS_EVERY = 5  # seconds between two questions to the server
_PUBLIC_PREFIXES = "@+%&~!"

# kept when this file is loaded again
_states = globals().get("_states") or {}


class State:
    def __init__(self):
        self.bot = None
        self.ticking = None
        self.last = {}  # (module, channel) -> when it last did something
        self.active = {}  # channel -> when something last happened there
        self.spoke = {}  # (channel, nick) -> when
        self.lines = {}  # (channel, host) -> (lines, when)
        self.voiced = set()  # (channel, nick) with voice from voiceonmsg
        self.limits = {}  # channel -> the limit that is set
        self.position = {}  # channel -> the next message of anunt
        self.whois = deque()  # nicks to ask the server about
        self.asked = {}  # nick -> when
        self.channels = {}  # nick -> the channels of the answer so far
        self.warned = {}  # (channel, nick) -> when, by badchan
        self.told = {}  # user id -> when they were told about their notes


def state_of(bot):
    state = _states.setdefault(bot.botId, State())
    if state.bot is not bot:  # a new connection
        state.bot = bot
        state.whois.clear()
        for table in (state.limits, state.asked, state.channels, state.warned):
            table.clear()
    if not (state.ticking and state.ticking.active()):
        state.ticking = reactor.callLater(TICK, _tick, bot.botId)
    return state


def _due(state, module, channel, seconds, at_start=False):
    """True once in so many seconds. The first time counts from when the module is first seen on."""
    now, key = time.monotonic(), (module, channel.lower())
    if key not in state.last:
        state.last[key] = now
        return at_start
    if now - state.last[key] < seconds:
        return False
    state.last[key] = now
    return True


def rows_of(bot, channel):
    return [r for r in list(bot.channel_details) if r[0].lower() == channel.lower()]


def modes_of(bot, channel):
    info = next((i for c, i in bot.channel_info.items() if c.lower() == channel.lower()), {})
    return "".join(info.get("modes") or "").split(" ")[0]


def fill(text, **values):
    """The lines of a message, with its %words% filled in."""
    for name, value in values.items():
        text = text.replace(f"%{name}%", str(value))
    return [line.strip() for line in text.split("~") if line.strip()][:5]


def _covers(words, nick, ident, host):
    """A mask of the list that covers the user."""
    forms = user_forms(nick, ident, host)
    return next((w for w in words if any(mask_to_regex(w).match(f) for f in forms)), None)


def listed(bot, channel, name):
    return [w for _, w in settings.words(bot, channel, name)]


def _trusted(bot, channel, module, nick, ident, host):
    """Users with access, exempt users, the bot and the services."""
    return protections._exempt(protections._Automatic(bot, channel, module), nick, ident, host)


def _ban(bot, channel, module, nick, ident, host, kind, seconds, reason):
    request = protections._Automatic(bot, channel, module)
    if not actions.can_act(bot, channel) or _trusted(bot, channel, module, nick, ident, host):
        return False
    logger.info(f"{module} on {channel}: ban {nick}")
    return _place_ban(request, module, _build_mask(kind, nick, ident, host), "mask", seconds, reason, False)


# ───────────────────────────── now and then ─────────────────────────────

def _tick(bot_id):
    state = _states[bot_id]
    bot = state.bot
    state.ticking = reactor.callLater(TICK, _tick, bot_id)
    if not getattr(bot, "connected", False) or not getattr(bot, "channels", None):
        return
    for channel in list(bot.channels):
        for work in (_limit, _gags, _anunt, _refresh_topic, _clones, _scan_badchan, _scan_idle, _devoice, _voiceme):
            try:
                work(state, bot, channel)
            except Exception as e:
                logger.error(f"{work.__name__} on {channel}: {e}", exc_info=True)
    for channel in list(bot.channels):
        try:
            undernet_tools.tick(bot, channel)
            cycle.tick(bot, channel)
            help_queue.quote(bot, channel)
        except Exception as e:
            logger.error(f"undernet or quoteofday on {channel}: {e}", exc_info=True)
    try:
        help_queue.tick(bot)
    except Exception as e:
        logger.error(f"autobroadcast: {e}", exc_info=True)
    try:
        bot_commands.tick(bot)
    except Exception as e:
        logger.error(f"notes: {e}", exc_info=True)
    now = time.monotonic()
    for table, age in ((state.asked, 120), (state.warned, 900), (state.told, 600)):
        for key in [k for k, when in table.items() if now - when > age]:
            del table[key]
    here = {(r[0].lower(), r[1].lower()) for r in list(bot.channel_details)}
    for key in [k for k in state.spoke if k not in here]:
        del state.spoke[key]
    state.voiced &= here
    for key in [k for k, v in state.lines.items() if now - v[1] > 300]:
        del state.lines[key]


def set_limit(state, bot, channel):
    wanted = len(rows_of(bot, channel)) + settings.get(bot, channel, "limit-default")
    if state.limits.get(channel.lower()) != wanted and bot._has_channel_op(channel):
        bot.sendLine(f"MODE {channel} +l {wanted}")


def _limit(state, bot, channel):
    if not settings.get(bot, channel, "limit") or not _due(state, "limit", channel, 60, at_start=True):
        return
    free = settings.get(bot, channel, "limit-default")
    now = state.limits.get(channel.lower())
    # small changes are left alone
    if now is None or abs(now - len(rows_of(bot, channel)) - free) >= max(2, free // 3):
        set_limit(state, bot, channel)


def _anunt(state, bot, channel):
    if not settings.get(bot, channel, "anunt"):
        return
    key = ("anunt", channel.lower())
    if state.last.get(key, 0) > state.active.get(channel.lower(), 0):
        return  # nothing happened since the last one
    if not _due(state, "anunt", channel, settings.seconds(bot, channel, "anunt-showtime")):
        return
    messages = listed(bot, channel, "anunt")
    if messages:
        position = state.position.get(channel.lower(), 0) % len(messages)
        state.position[channel.lower()] = position + 1
        for line in fill(messages[position], chan=channel, botnick=bot.nickname):
            bot.send_message(channel, line)


def stored_topic(bot, channel):
    text = settings.get(bot, channel, "topic-text")
    url = settings.get(bot, channel, "url")
    return f"{text} ({url})" if text and url and settings.get(bot, channel, "showurl") else text


def put_topic(bot, channel, always=False):
    wanted = stored_topic(bot, channel)
    info = next((i for c, i in bot.channel_info.items() if c.lower() == channel.lower()), {})
    differs = protections.plain(info.get("topic") or "").strip() != protections.plain(wanted).strip()
    if wanted and (always or differs) and actions.can_act(bot, channel):
        actions.topic(bot, channel, wanted)
        return True
    return False


def _refresh_topic(state, bot, channel):
    every = settings.seconds(bot, channel, "topicrefresh")
    if every and _due(state, "topicrefresh", channel, every):
        put_topic(bot, channel, always=True)


def clones(bot, channel):
    """host -> nicks, for the hosts with too many users."""
    allowed, hosts = listed(bot, channel, "clonescan"), {}
    for row in rows_of(bot, channel):
        host = (row[3] or "").lower()
        if host and "undernet.org" not in host and row[1].lower() != bot.nickname.lower() \
                and not _covers(allowed, row[1], row[2] or "*", host):
            hosts.setdefault(host, []).append(row)
    return {h: r for h, r in hosts.items() if len(r) >= settings.get(bot, channel, "clonescan-maxclone")}


def scan_clones(bot, channel):
    found = clones(bot, channel)
    for host, rows in found.items():
        nicks = ", ".join(r[1] for r in rows)
        # a user with access among them protects the host
        if not any(_trusted(bot, channel, "clonescan", r[1], r[2] or "*", r[3]) for r in rows) and _ban(
                bot, channel, "clonescan", rows[0][1], rows[0][2] or "*", rows[0][3], 1,
                settings.seconds(bot, channel, "clonescan-bantime"), settings.get(bot, channel, "clonescan-reason")):
            bot.send_notice("@" + channel, lang.tell(bot, channel, f"{len(rows)} clones from {host}: {nicks}"[:380]))
    return found


def _clones(state, bot, channel):
    if settings.get(bot, channel, "clonescan") and _due(
            state, "clonescan", channel, settings.seconds(bot, channel, "clonescan-scantime")):
        scan_clones(bot, channel)


# ───────────────────────────── asking the server about users ─────────────────────────────

def _ask(state, bot, nick, first=False):
    """Put a WHOIS in the queue. The answers come to _found_on and _idle_for."""
    if nick in state.whois or len(state.whois) > 1000:
        return
    state.whois.appendleft(nick) if first else state.whois.append(nick)
    if len(state.whois) == 1:
        reactor.callLater(0, _next_question, bot.botId)


def _next_question(bot_id):
    state = _states[bot_id]
    bot = state.bot
    if not state.whois or not getattr(bot, "connected", False):
        return
    key = "whois"
    wait = WHOIS_EVERY - (time.monotonic() - state.last.get(key, -WHOIS_EVERY))
    if wait > 0.01:
        timer = state.last.get("whois timer")
        if not timer or not timer.active():
            state.last["whois timer"] = reactor.callLater(wait, _next_question, bot_id)
        return
    nick = state.whois.popleft()
    if any(r[1].lower() == nick.lower() for r in list(bot.channel_details)):
        state.last[key] = time.monotonic()
        state.asked[nick.lower()] = time.monotonic()
        bot.sendLine(f"WHOIS {nick} {nick}")
    if state.whois:
        reactor.callLater(0, _next_question, bot_id)


def bad_channel(words, channels):
    """(channel, its reason) of the first bad channel, or None. Words: #chan, +#exception, regex:#x; then a reason."""
    def same(pattern, channel):
        return bool(re.fullmatch(re.escape(pattern.lower()).replace(r"\*", ".*").replace(r"\?", "."), channel.lower()))
    allowed = [w.split(" ")[0][1:] for w in words if w.startswith("+")]
    for channel in channels:
        if any(same(a, channel) for a in allowed):
            continue
        for word in words:
            bad, _, reason = word.partition(" ")
            if bad.startswith("+"):
                continue
            if protections.regex_matches(bad[6:], channel) if bad.startswith("regex:") else same(bad, channel):
                return channel, reason
    return None


def _scan_badchan(state, bot, channel):
    if not settings.get(bot, channel, "antibadchan") or not listed(bot, channel, "badchan") or not _due(
            state, "badchan", channel, settings.seconds(bot, channel, "badchan-scantime")):
        return
    for row in rows_of(bot, channel):
        if not _trusted(bot, channel, "badchan", row[1], row[2] or "*", row[3] or ""):
            _ask(state, bot, row[1])


def _found_on(state, bot, nick, text):
    state.asked.pop(nick.lower(), None)
    own = {c.lower() for c in bot.channels}
    channels = [c for c in (w.lstrip(_PUBLIC_PREFIXES) for w in text.split()) if c and c.lower() not in own]
    for row in [r for r in list(bot.channel_details) if r[1].lower() == nick.lower()]:
        channel, key = row[0], (row[0].lower(), nick.lower())
        if not settings.get(bot, channel, "antibadchan"):
            continue
        found = bad_channel(listed(bot, channel, "badchan"), channels)
        if not found or not actions.can_act(bot, channel) \
                or _trusted(bot, channel, "badchan", row[1], row[2] or "*", row[3] or ""):
            state.warned.pop(key, None)
            continue
        wait, warned = settings.get(bot, channel, "badchan-banwait"), state.warned.get(key)
        if settings.get(bot, channel, "badchan-bmethod") == 1 and warned is None:
            state.warned[key] = time.monotonic()
            bot.send_message(row[1], lang.tell(
                bot, channel, f"You are also on {found[0]}, which is not allowed for users of {channel}. "
                              f"You have {wait} seconds to leave it, otherwise you will be banned here."))
            reactor.callLater(wait, _again, bot.botId, row[1])
            continue
        if warned is not None and time.monotonic() - warned < wait - 1:
            continue
        state.warned.pop(key, None)
        if _ban(bot, channel, "badchan", row[1], row[2] or "*", row[3], int(settings.get(bot, channel, "badchan-banmask")),
                settings.seconds(bot, channel, "badchan-bantime"), found[1] or settings.get(bot, channel, "badchan-reason")) \
                and settings.get(bot, channel, "showbadchan"):
            bot.send_notice("@" + channel, lang.tell(bot, channel, f"{row[1]} was also on {found[0]}."))


def _again(bot_id, nick):
    state = _states[bot_id]
    if any(r[1].lower() == nick.lower() for r in list(state.bot.channel_details)):
        _ask(state, state.bot, nick, first=True)


_IDLE = (("@", "idleop", "idleopmax", "o"), ("%", "idlehalfop", "idlehalfopmax", "h"), ("+", "idlevoice", "idlevoicemax", "v"))


def _idle_rules(bot, channel, status):
    """[(longest time, mode to take, or None for a ban)] for a user with this status."""
    if any(sign in status for sign in "@%+&~"):
        return [(settings.seconds(bot, channel, most), mode) for sign, flag, most, mode in _IDLE
                if sign in status and settings.get(bot, channel, flag)]
    return [(settings.seconds(bot, channel, "idlebanmax"), None)] if settings.get(bot, channel, "idleban") else []


def _may_idle(bot, channel, row, mode):
    nick, ident, host = row[1], row[2] or "*", row[3] or ""
    if nick.lower() in (bot.nickname.lower(), "x", "w") or _covers(listed(bot, channel, "idle"), nick, ident, host):
        return True
    if mode is None:
        return _trusted(bot, channel, "idle", nick, ident, host)
    user = bot.sql.sqlite_handle(bot.botId, nick, f"{ident}@{host}")
    return bool(user) and bool(bot.sql.sqlite_automodes(bot.botId, user[0], channel))


def _scan_idle(state, bot, channel):
    if not any(settings.get(bot, channel, f) for f in ("idleop", "idlehalfop", "idlevoice", "idleban")) or not _due(
            state, "idle", channel, settings.seconds(bot, channel, "idle-scantime")):
        return
    now = time.monotonic()
    for row in rows_of(bot, channel):
        rules = [r for r in _idle_rules(bot, channel, row[4] or "") if not _may_idle(bot, channel, row, r[1])]
        spoke = state.spoke.get((channel.lower(), row[1].lower()))
        if rules and (spoke is None or now - spoke > min(r[0] for r in rules)):  # otherwise they are not idle
            _ask(state, bot, row[1])


def _idle_for(state, bot, nick, seconds):
    for row in [r for r in list(bot.channel_details) if r[1].lower() == nick.lower()]:
        channel = row[0]
        for longest, mode in _idle_rules(bot, channel, row[4] or ""):
            if seconds <= longest or _may_idle(bot, channel, row, mode):
                continue
            if mode is None:
                _ban(bot, channel, "idle", row[1], row[2] or "*", row[3], 1, settings.seconds(
                    bot, channel, "idleban-bantime"), settings.get(bot, channel, "idleban-reason"))
            elif bot._has_channel_op(channel):
                bot.sendLine(f"MODE {channel} -{mode} {row[1]}")


# ───────────────────────────── gag: a ban without a kick ─────────────────────────────

def gags(bot, channel):
    """[(id, until, mask, nick, reason)]; until 0 is for ever."""
    out = []
    for word_id, word in settings.words(bot, channel, "gag"):
        until, mask, nick, reason = (word.split(" ", 3) + [""] * 3)[:4]
        out.append((word_id, int(until), mask, nick, reason))
    return out


def gagged(bot, channel, nick, ident, host):
    return next((g for g in gags(bot, channel) if _covers([g[2]], nick, ident, host)), None)


def ungag(bot, channel, gag):
    settings.remove_word(bot, gag[0])
    if bot._has_channel_op(channel):
        bot.sendLine(f"MODE {channel} -b {gag[2]}")


def _gags(state, bot, channel):
    for gag in gags(bot, channel):
        if gag[1] and time.time() > gag[1] and bot._has_channel_op(channel):
            ungag(bot, channel, gag)
            if any(r[1].lower() == gag[3].lower() for r in rows_of(bot, channel)):
                bot.send_message(channel, lang.tell(bot, channel, f"{gag[3]} can write again on {channel}."))


def _gag_left(bot, channel, nick, ident, host):
    """Without the ban, so that they can come back; it is set again when they do."""
    gag = gagged(bot, channel, nick, ident, host)
    if gag and bot._has_channel_op(channel):
        bot.sendLine(f"MODE {channel} -b {gag[2]}")


# ───────────────────────────── voice ─────────────────────────────

def _voiceme(state, bot, channel):
    if not settings.get(bot, channel, "voiceme"):
        return
    key, moderated = ("voiceme", channel.lower()), "m" in modes_of(bot, channel)
    if not moderated:
        state.last.pop(key, None)
        return
    if key in state.last and state.last[key] > state.active.get(channel.lower(), 0):
        return
    if key in state.last and time.monotonic() - state.last[key] < settings.seconds(bot, channel, "voiceme-showtime"):
        return
    state.last[key] = time.monotonic()
    who = "" if settings.get(bot, channel, "nologged") else " You must be logged in to X, with a hidden host (mode +x)."
    bot.send_message(channel, lang.tell(
        bot, channel, f"{channel} is moderated. To be able to write: /msg {bot.nickname} voiceme {channel}{who}"))


def _devoice(state, bot, channel):
    if not settings.get(bot, channel, "voiceonmsg"):
        return
    now, longest = time.monotonic(), settings.seconds(bot, channel, "voiceonmsg-idletime")
    for row in rows_of(bot, channel):
        key = (channel.lower(), row[1].lower())
        if key in state.voiced and now - state.spoke.get(key, 0) > longest:
            state.voiced.discard(key)
            if "+" in (row[4] or "") and bot._has_channel_op(channel):
                bot.sendLine(f"MODE {channel} -v {row[1]}")


def _said(state, bot, channel, nick, ident, host):
    now, key = time.monotonic(), (channel.lower(), nick.lower())
    state.spoke[key] = now
    if not settings.get(bot, channel, "voiceonmsg"):
        return
    row = protections._row(bot, channel, nick)
    if not row or any(sign in (row[4] or "") for sign in "+@%") or gagged(bot, channel, nick, ident, host):
        return
    who = (channel.lower(), host.lower())
    lines, when = state.lines.get(who, (0, now))
    lines = lines + 1 if now - when < 300 else 1
    state.lines[who] = (lines, now)
    if lines >= settings.get(bot, channel, "voiceonmsg-linenum") and bot._has_channel_op(channel) \
            and not protections.just_punished(bot, channel, nick, host):
        del state.lines[who]
        state.voiced.add(key)
        bot.sendLine(f"MODE {channel} +v {nick}")


# ───────────────────────────── what happens on the channel ─────────────────────────────

def _send(bot, nick, way, lines):
    for line in lines:
        bot.send_notice(nick, line) if way == "NOTICE" else bot.send_message(nick, line)


def _calm(channel, bot, name):
    """False when many join or leave at once: then nobody gets a message."""
    crowd, last, key = protections._state(bot), state_of(bot).last, (name, channel.lower())
    now = time.monotonic()
    if protections._too_often(crowd, key, 6, 10):
        last[key] = now
    return channel.lower() not in crowd.locked and now - last.get(key, -60) >= 60


def joined(bot, channel, nick, ident, host):
    state = state_of(bot)
    links.joined(bot, channel, nick, ident, host)
    if settings.get(bot, channel, "private") and not _covers(listed(bot, channel, "private"), nick, ident, host):
        if _ban(bot, channel, "private", nick, ident, host, 1, settings.seconds(bot, channel, "private-bantime"),
                settings.get(bot, channel, "private-reason")):
            return
    help_queue.joined(bot, channel, nick, ident, host)
    gag = gagged(bot, channel, nick, ident, host)
    if gag and bot._has_channel_op(channel):
        bot.sendLine(f"MODE {channel} +b {gag[2]}")
    if settings.get(bot, channel, "antibadchan") and listed(bot, channel, "badchan") \
            and not _trusted(bot, channel, "badchan", nick, ident, host):
        reactor.callLater(5, _again, bot.botId, nick)  # they may still be joining their channels
    if settings.get(bot, channel, "autotopic") and _due(state, "autotopic", channel, 30, at_start=True):
        reactor.callLater(5, put_topic, bot, channel)
    text = settings.get(bot, channel, "greet-message")
    votes = settings.get(bot, channel, "vote") and settings.get(bot, channel, "votegreet") \
        and bot.sql.sqlite_votes(bot.botId, channel, only_open=True)
    if (settings.get(bot, channel, "greet") and text or votes) and _calm(channel, bot, "greets") \
            and not protections.just_punished(bot, channel, nick, host):
        if settings.get(bot, channel, "greet") and text:
            count = count_join(bot, channel) if "%count%" in text else 0
            _send(bot, nick, settings.get(bot, channel, "greet-method"), fill(
                text, nick=nick, chan=channel, count=count, countchan=len(rows_of(bot, channel)),
                time=time.strftime("%d.%m.%Y %H:%M"), botnick=bot.nickname))
        if votes:
            bot.send_notice(nick, lang.tell(
                bot, channel, f"Votes open on {channel}: {', '.join(f'{v[0]} ({v[1]})' for v in votes[:5])} ; "
                              f"see one: {config.char}vote <number>"))
    if bot.sql.sqlite_unread_notes(bot.botId):
        reactor.callLater(6, _tell_notes, bot, channel, nick, ident, host)  # the bot has recognized them by then


def count_join(bot, channel):
    count = int(settings._of_channel(bot, channel).get("joincount", 0)) + 1
    settings.put(bot, channel, "joincount", str(count))
    return count


def _tell_notes(bot, channel, nick, ident, host):
    if not getattr(bot, "connected", False):
        return
    lhost = bot.get_hostname(nick, f"{ident}@{host}", 0)
    user = bot.sql.sqlite_handle(bot.botId, nick, lhost)
    user_id = user[0] if user else bot.get_logged_in_user_by_host(lhost)
    unread = bot.sql.sqlite_unread_notes(bot.botId).get(user_id) if user_id else 0
    state = state_of(bot)
    if unread and bot.is_logged_in(user_id, lhost) and user_id not in state.told:
        state.told[user_id] = time.monotonic()
        bot.send_notice(nick, lang.tell(bot, channel, f"You have {unread} unread note(s): {config.char}note inbox", user_id))


def _parted(bot, channel, nick):
    text = settings.get(bot, channel, "leave-message")
    if settings.get(bot, channel, "leave") and text and _calm(channel, bot, "leaves"):
        _send(bot, nick, settings.get(bot, channel, "leave-method"), fill(text, nick=nick, chan=channel))


def _mode_changes(params):
    """(sign, letter, value) of a MODE line."""
    sign, values, out = "+", list(params[2:]), []
    for letter in params[1]:
        if letter in "+-":
            sign = letter
        elif letter in "ovhqabeIk" or letter == "l" and sign == "+":
            out.append((sign, letter, values.pop(0) if values else ""))
        else:
            out.append((sign, letter, ""))
    return out


def _modes(state, bot, channel, user, params):
    changes = _mode_changes(params)
    for sign, letter, value in changes:
        if letter == "l":
            state.limits[channel.lower()] = int(value) if sign == "+" and value.isdigit() else None
        elif sign == "+" and letter in "vo" and value:
            help_queue.mode_given(bot, channel, letter, value)
    if not user or user[0].lower() == bot.nickname.lower():
        return
    nick, ident, host = user
    me = bot.nickname.lower()
    taken = [v for s, letter, v in changes if s == "-" and letter == "o" and v.lower() not in (me, nick.lower())]
    given = [v for s, letter, v in changes if s == "+" and letter == "o" and v.lower() not in (me, nick.lower())]
    taken = taken if settings.get(bot, channel, "dontdeop") else []
    given = given if settings.get(bot, channel, "dontop") else []
    if not taken and not given or host.lower().endswith("undernet.org") and nick.lower() in "xw" \
            or not bot._has_channel_op(channel) or protections.trusted_op(bot, channel, nick, ident, host):
        return
    given = [g for g in given if not protections.trusted_op(bot, channel, g, *(protections._row(bot, channel, g) or [""] * 4)[2:4])]
    work = [("-", nick)] + [("+", v) for v in taken] + [("-", v) for v in given]
    if len(work) > 1:
        for sign, who in work:
            bot.set_mode(channel, sign == "+", "o", who)
        bot.send_notice(nick, lang.tell(bot, channel, f"On {channel} only users with access on the bot may "
                                                      f"{'take op from others' if taken else 'give op to others'}."))


def before(bot, command, user, params):
    """Each line of the server, before the bot handles it: who leaves is still known."""
    state = state_of(bot)
    undernet_tools.before(bot, command, user, params)
    if command in ("PRIVMSG", "JOIN", "PART", "KICK") and params and params[0].startswith("#"):
        state.active[params[0].lower()] = time.monotonic()
    if command == "PRIVMSG" and user and params[0].startswith("#"):
        _said(state, bot, params[0], *user)
    elif command == "PART" and user and user[0].lower() != bot.nickname.lower():
        _gag_left(bot, params[0], *user)
        _parted(bot, params[0], user[0])
    elif command == "QUIT" and user:
        for row in [r for r in list(bot.channel_details) if r[1].lower() == user[0].lower()]:
            _gag_left(bot, row[0], *user)
    elif command == "KICK" and len(params) > 1:
        row = protections._row(bot, params[0], params[1])
        if row:
            _gag_left(bot, row[0], row[1], row[2] or "*", row[3] or "")
    elif command == "MODE" and len(params) > 1 and params[0].startswith("#"):
        _modes(state, bot, params[0], user, params)
    elif command == "NICK" and user and params:
        _renamed(state, user[0].lower(), params[0].lower())
        help_queue.renamed(bot, user[0].lower(), params[0].lower())
    elif command in ("324", "RPL_CHANNELMODEIS") and len(params) > 2:
        _modes(state, bot, params[1], None, params[1:])
    elif command in ("317", "RPL_WHOISIDLE") and len(params) > 2 and params[1].lower() in state.asked:
        if params[2].isdigit():
            _idle_for(state, bot, params[1], int(params[2]))
    elif command in ("319", "RPL_WHOISCHANNELS") and len(params) > 2 and params[1].lower() in state.asked:
        state.channels.setdefault(params[1].lower(), []).append(params[2])
    elif command in ("318", "RPL_ENDOFWHOIS") and len(params) > 1 and params[1].lower() in state.asked:
        _found_on(state, bot, params[1], " ".join(state.channels.pop(params[1].lower(), [])))


def _renamed(state, old, new):
    for table in (state.spoke, state.warned):
        for key in [k for k in table if k[1] == old]:
            table[(key[0], new)] = table.pop(key)
    for key in [k for k in state.voiced if k[1] == old]:
        state.voiced.discard(key)
        state.voiced.add((key[0], new))
