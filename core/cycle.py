"""
cycle: the bot leaves a channel and joins it again, at once or after some seconds.

On its own, with +cycle (on unless turned off), when it is alone on a channel without op: when it joins again the
channel is new, and the server gives op to who creates a channel. Tried at most once in AUTO_EVERY, in case
op does not come that way (X can take it, on a registered channel).

While the bot stays out, !channels says so, and !join brings it back before the time.
"""
import random
import time

from twisted.internet import reactor

from core import channel_settings as settings
from core.log import get_logger

logger = get_logger("cycle")

QUICK = 3  # seconds out, for a cycle without a time
LONGEST = 3600  # the most that !cycle <seconds> can keep the bot out
AUTO_EVERY = 300  # seconds between two cycles of its own on the same channel
REASONS = ("Doing exercise..", "Be right back..", "Taking a breath..")

# kept when this file is loaded again
_states = globals().get("_states") or {}


class State:
    def __init__(self):
        self.out = {}  # channel (lower) -> {"name", "until", "call"}
        self.auto = {}  # channel (lower) -> when the bot cycled it on its own
        self.checks = {}  # channel (lower) -> a check that will run soon


def state_of(bot):
    return _states.setdefault(bot.botId, State())


def _on(bot, channel):
    me, key = bot.nickname.lower(), channel.lower()
    return any(r[0].lower() == key and r[1].lower() == me for r in list(bot.channel_details))


def start(bot, channel, seconds=QUICK, reason=None):
    """Leave the channel and come back after `seconds` (at most LONGEST). Returns the seconds."""
    seconds = max(1, min(int(seconds), LONGEST))
    state = state_of(bot)
    cancel(bot, channel)
    call = reactor.callLater(seconds, back, bot, channel)
    state.out[channel.lower()] = {"name": channel, "until": time.time() + seconds, "call": call}
    if reason is None:
        reason = random.choice(REASONS) if seconds <= QUICK else f"I'll be back in {seconds} seconds.."
    logger.info(f"cycle {channel} for {seconds}s")
    bot.part(channel, reason)
    return seconds


def back(bot, channel):
    entry = state_of(bot).out.pop(channel.lower(), None)
    if entry and getattr(bot, "connected", False):
        bot.join_channel(entry["name"])


def cancel(bot, channel):
    """Forget a cycle that is going on. True when there was one."""
    entry = state_of(bot).out.pop(channel.lower(), None)
    if entry and entry["call"].active():
        entry["call"].cancel()
    return bool(entry)


def remaining(bot, channel):
    """Seconds until the bot joins again, or None when it does not stay out."""
    entry = state_of(bot).out.get(channel.lower())
    return max(0, int(entry["until"] - time.time())) if entry else None


def joined(bot, channel):
    cancel(bot, channel)


# ───────────────────────────── alone without op ─────────────────────────────

def soon(bot, channel, delay=3):
    """Something changed on the channel: look again after the lines that follow it."""
    state, key = state_of(bot), channel.lower()
    pending = state.checks.get(key)
    if pending and pending.active():
        pending.reset(delay)
    else:
        state.checks[key] = reactor.callLater(delay, check, bot, channel)


def check(bot, channel):
    state, key = state_of(bot), channel.lower()
    state.checks.pop(key, None)
    if not getattr(bot, "connected", False) or key in state.out or not settings.get(bot, channel, "cycle"):
        return
    rows = [r for r in list(bot.channel_details) if r[0].lower() == key]
    me = bot.nickname.lower()
    if len(rows) != 1 or rows[0][1].lower() != me or bot._has_channel_op(channel):
        return
    if time.monotonic() - state.auto.get(key, float("-inf")) < AUTO_EVERY:
        return
    state.auto[key] = time.monotonic()
    logger.info(f"Alone on {channel} without op: cycling to get it")
    start(bot, rows[0][0])


def after_line(bot, command, params):
    """Someone left, was kicked or quit, a mode changed, or WHO ended: the bot may be alone without op now."""
    if command in ("PART", "KICK", "MODE") and params and params[0][:1] == "#":
        soon(bot, params[0])
    elif command in ("RPL_ENDOFWHO", "315") and len(params) > 1 and params[1][:1] == "#":
        soon(bot, params[1])
    elif command == "QUIT":
        for channel in list(bot.channels):
            soon(bot, channel)


def tick(bot, channel):
    """Called now and then for every channel: what no event has caught."""
    if _on(bot, channel):
        check(bot, channel)
