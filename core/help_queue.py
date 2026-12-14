"""
Modules of BlackTools for busy channels.

next: the queue of a help channel. Who joins waits in line, a helper calls the first one with next.
autobroadcast: the messages of bt, shown on all channels now and then.
quoteofday: a stored quote, shown on the channel now and then.

core/channel_modules.py calls this file when something happens and as time passes. The commands are at the end;
core/commands.py finds them by their name.
"""
import json
import time

from twisted.internet import reactor

from core import channel_actions as actions
from core import channel_modules as modules
from core import channel_settings as settings
from core import lang
from core.channel_commands import Request, _build_mask, _place_ban, command
from core.channel_settings import parse_time, show_time
from core.environment_config import config
from core.help import syntax_of, wrap

MAX_MESSAGES = 50
BETWEEN_CHANNELS = 5  # seconds
QUIET_AFTER = 1800  # no quote on a channel where nothing happened for so long

# kept when this file is loaded again
_states = globals().get("_states") or {}


class State:
    def __init__(self):
        self.waiting = {}  # channel -> {nick: since when}, in the order of the line
        self.served = {}  # channel -> nicks that are being helped
        self.position = 0  # the next message of bt


def state_of(bot):
    return _states.setdefault(bot.botId, State())


# ───────────────────────────── next ─────────────────────────────

def waiting(bot, channel):
    """[(nick, since when)] of the line, only those who are still on the channel without op or voice."""
    have = state_of(bot).waiting.get(channel.lower(), {})
    here = {r[1].lower(): r[1] for r in modules.rows_of(bot, channel) if not set(r[4] or "") & set("+@%")}
    for nick in [n for n in have if n not in here]:
        del have[nick]
    return [(here[n], since) for n, since in have.items()]


def _helped_now(bot, channel):
    served = state_of(bot).served.setdefault(channel.lower(), set())
    served &= {r[1].lower() for r in modules.rows_of(bot, channel)}
    return served


def _voice(bot, channel, nick, give=True):
    if actions.through_x(bot, channel):
        bot.sendLine(f"PRIVMSG {actions.X} :{'voice' if give else 'devoice'} {channel} {nick}")
    else:
        bot.set_mode(channel, give, "v", nick)


def joined(bot, channel, nick, ident, host):
    if not settings.get(bot, channel, "next"):
        return
    if Request(bot, channel, channel, nick, {"handle": "next", "userId": None}, "").access_of(nick, ident, host):
        if actions.can_act(bot, channel):
            _voice(bot, channel, nick)
        return
    if modules._trusted(bot, channel, "next", nick, ident, host):
        return
    state, key = state_of(bot), channel.lower()
    _helped_now(bot, channel).discard(nick.lower())
    line = state.waiting.setdefault(key, {})
    line.pop(nick.lower(), None)
    waiting(bot, channel)  # leaves out who is gone
    line[nick.lower()] = time.time()
    if modules._calm(channel, bot, "next"):
        bot.send_notice(nick, lang.tell(bot, channel, f"Welcome {nick}, please wait. You get voice as soon as a helper is free. Please do not write "
                              f"to the helpers in private. You are number {len(line)} in line."))
        if bot._has_channel_op(channel):
            bot.send_notice("@" + channel, lang.tell(
                bot, channel, f"{nick} needs help on {channel}, number {len(line)} in line: {config.char}next"))


def mode_given(bot, channel, letter, nick):
    """Voice by hand counts as next; who gets op needs no help."""
    state, key, nick = state_of(bot), channel.lower(), nick.lower()
    was_waiting = state.waiting.get(key, {}).pop(nick, None)
    if letter == "v" and was_waiting:
        state.served.setdefault(key, set()).add(nick)
    elif letter == "o":
        state.served.get(key, set()).discard(nick)


def renamed(bot, old, new):
    state = state_of(bot)
    for key, line in state.waiting.items():
        if old in line and old != new:
            state.waiting[key] = {new if n == old else n: since for n, since in line.items() if n != new}
    for served in state.served.values():
        if old in served:
            served.discard(old)
            served.add(new)


# ───────────────────────────── bt and quoteofday ─────────────────────────────

def messages(bot):
    return json.loads(bot.sql.sqlite_bot_value(bot.botId, "bt-messages") or "[]")


def period(bot):
    return int(bot.sql.sqlite_bot_value(bot.botId, "bt-showtime") or 3300)


def _quiet_for(bot, channel):
    return time.monotonic() - modules.state_of(bot).active.get(channel.lower(), float("-inf"))


def _show(bot, channel, lines):
    if getattr(bot, "connected", False) and channel in list(bot.channels or []):
        for line in lines:
            bot.send_message(channel, f"[AUTO] {line}")


def tick(bot):
    """The next message of bt, on the channels where somebody was active since about the last one."""
    if bot.sql.sqlite_bot_value(bot.botId, "bt") != "1":
        modules.state_of(bot).last.pop(("bt", ""), None)
        return
    every = period(bot)
    if not modules._due(modules.state_of(bot), "bt", "", every):
        return
    have, state = messages(bot), state_of(bot)
    if not have:
        return
    text = have[state.position % len(have)]
    state.position = state.position % len(have) + 1
    channels = [c for c in list(bot.channels) if not settings.get(bot, c, "silent") and _quiet_for(bot, c) < 2 * every]
    for number, channel in enumerate(channels):
        reactor.callLater(number * BETWEEN_CHANNELS, _show, bot, channel,
                          modules.fill(text, chan=channel, botnick=bot.nickname))


def quote(bot, channel):
    """When the time has passed, also over a restart, show a quote that was added on this channel."""
    if not settings.get(bot, channel, "quoteofday") or _quiet_for(bot, channel) > QUIET_AFTER \
            or not modules._due(modules.state_of(bot), "quoteofday", channel, 60, at_start=True):
        return
    name, now = f"quoteofday {channel.lower()}", int(time.time())
    last, shown = json.loads(bot.sql.sqlite_bot_value(bot.botId, name) or "[0, 0]")
    if now - last < settings.seconds(bot, channel, "quoteofday-showtime"):
        return
    found = bot.sql.sqlite_channel_quote(channel, shown)
    if found:
        bot.sql.sqlite_set_bot_value(bot.botId, name, json.dumps([now, found[0]]))
        text = " ".join(found[1].split())
        bot.send_message(channel, lang.tell(bot, channel, "Quote of the day:") + f" {text}" + (f" ({found[2]})" if found[2] else ""))


# ───────────────────────────── the commands ─────────────────────────────

def _queue_on(request):
    if settings.get(request.bot, request.channel, "next"):
        return True
    request.say(f"The help queue is off on {request.channel}: {config.char}set +next turns it on.")
    return False


def _nick(request, name):
    """The user of the command, when they are on the channel."""
    if len(request.args) != 1:
        request.say(f"Usage: {syntax_of(request.bot, name)} ; manual: {config.char}man {name}")
        return None
    member = request.member(request.args[0])
    if not member:
        request.say(f"{request.args[0][:40]} is not on {request.channel}.")
    return member


def _waits(request, nick):
    return any(n.lower() == nick.lower() for n, _ in waiting(request.bot, request.channel))


@command()
def cmd_next(request):
    bot, channel = request.bot, request.channel
    if not _queue_on(request):
        return None
    line = waiting(bot, channel)
    if request.args and request.args[0].lower() != "list":
        return request.say(f"Usage: {syntax_of(bot, 'next')} ; manual: {config.char}man next")
    if not line:
        return request.say(f"Nobody waits for help on {channel}.")
    if request.args:
        return request.say(*wrap([f"{n}. {nick} ({show_time(time.time() - since)})" for n, (nick, since) in enumerate(line, 1)],
                                 f"Waiting on {channel}: "))
    if not request.can_act():
        return None
    nick, since = line[0]
    mode_given(bot, channel, "v", nick)
    _voice(bot, channel, nick)
    bot.send_notice(nick, lang.tell(bot, channel, f"{request.nick} helps you now. Please ask your question on {channel}, "
                                                  "in one line, and wait for the answer."))
    return request.say(f"{nick} waited for {show_time(time.time() - since)}, please help them now. "
                       f"Still waiting: {len(line) - 1} ; when you are done: {config.char}helped {nick}")


@command()
def cmd_helped(request):
    bot, channel = request.bot, request.channel
    member = _queue_on(request) and _nick(request, "helped")
    if not member:
        return None
    nick = member[0]
    if _waits(request, nick):
        return request.say(f"{nick} still waits for help.")
    served = _helped_now(bot, channel)
    if nick.lower() not in served:
        return request.say(f"{nick} was not called with {config.char}next.")
    if not request.can_act():
        return None
    served.discard(nick.lower())
    _voice(bot, channel, nick, False)
    bot.send_notice(nick, lang.tell(bot, channel, f"You have been helped, please leave {channel} now: /part {channel}. "
                                                  "If you have more questions, join again. Thank you!"))
    return request.say(f"✅ {nick} was helped. Still waiting: {len(waiting(bot, channel))}")


@command()
def cmd_skip(request):
    member = _queue_on(request) and _nick(request, "skip")
    if not member:
        return None
    nick = member[0]
    if not _waits(request, nick):
        return request.say(f"{nick} is not in line.")
    line = state_of(request.bot).waiting[request.channel.lower()]
    line[nick.lower()] = line.pop(nick.lower())
    return request.say(f"✅ {nick} is now the last one in line ({len(line)}).")


@command()
def cmd_noidle(request):
    bot, channel = request.bot, request.channel
    member = _queue_on(request) and _nick(request, "noidle")
    if not member:
        return None
    nick = member[0]
    if _waits(request, nick):
        return request.say(f"{nick} still waits for help.")
    if nick.lower() in _helped_now(bot, channel):
        return request.say(f"{nick} is being helped. First: {config.char}helped {nick}")
    if request.can_act():
        _place_ban(request, "next", _build_mask(int(settings.get(bot, channel, "next-banmask")), *member[:3]), "mask",
                   settings.seconds(bot, channel, "next-bantime"), settings.get(bot, channel, "next-reason"), False)
    return None


@command(needs_channel=False, needs_args=True)
def cmd_bt(request):
    bot, what = request.bot, request.args[0].lower()
    have, rest = messages(bot), (request.text.split(None, 1) + [""])[1].strip()

    def put(name, value):
        bot.sql.sqlite_set_bot_value(bot.botId, name, value)

    on = bot.sql.sqlite_bot_value(bot.botId, "bt") == "1"
    if what in ("on", "off") and not rest:
        put("bt", "1" if what == "on" else "0")
        return request.say(f"✅ autobroadcast: {what}" + (f" ; one of {len(have)} messages every {show_time(period(bot))}"
                                                         if what == "on" else ""))
    if what == "list":
        return request.say(f"autobroadcast is {'on' if on else 'off'} ; every {show_time(period(bot))} ; {len(have)} messages",
                           *wrap([f"{n}: {text}" for n, text in enumerate(have, 1)]))
    if what == "time" and rest:
        seconds = parse_time(rest)
        if not seconds or seconds < 600:
            return request.say("The time looks like 55m or 3h, at least 10m.")
        put("bt-showtime", str(seconds))
        return request.say(f"✅ autobroadcast: one message every {show_time(seconds)}")
    if what == "add" and rest:
        if len(rest.encode()) > 350:
            return request.say("The message is too long (at most 350 bytes).")
        if len(have) >= MAX_MESSAGES:
            return request.say(f"The list is full ({MAX_MESSAGES}).")
        put("bt-messages", json.dumps(have + [rest]))
        return request.say(f"✅ Message {len(have) + 1} added." + ("" if on else f" autobroadcast is off: {config.char}bt on"))
    if what == "del" and rest.isdigit():
        if not 0 < int(rest) <= len(have):
            return request.say(f"There is no message {rest[:10]}.")
        text = have.pop(int(rest) - 1)
        put("bt-messages", json.dumps(have))
        return request.say(f"✅ Removed: {text[:200]}")
    return request.say(f"Usage: {syntax_of(bot, 'bt')} ; manual: {config.char}man bt")
