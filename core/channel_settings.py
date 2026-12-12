"""
Settings of each channel (set, unset, show), kept in the SETTINGS table.

A setting is a flag (set +name / set -name) or has a value (set name value). Without a value the
default below is used.
"""
import re
from collections import namedtuple

Setting = namedtuple("Setting", "kind default help")
BanCommand = namedtuple("BanCommand", "reason time mask help")

MASKS = {1: "*!*@host", 2: "*!user@host", 3: "nick!user@host", 4: "nick!*@*", 5: "*!user@*"}

# name -> default reason, time ("0" is permanent), mask type and what "help" says
BAN_COMMANDS = {
    "b": BanCommand("You are banned!", "2d", 1, "Ban a user, by nick, mask or regex."),
    "stick": BanCommand("Sticky ban", "2d", 1, "Ban that the bot sets again when somebody removes it."),
    "black": BanCommand("You are no longer welcome here", "0", 1, "Permanent ban (blacklist)."),
    "n": BanCommand("Your NICKNAME is inappropriate for this channel. Please change it.", "2h", 4, "Ban a nickname."),
    "id": BanCommand("Your IDENT is inappropriate for this channel. Please change it.", "2h", 5, "Ban an ident."),
    "mb": BanCommand("This IRC client is used for abuse. Consider getting a different one.", "2d", 5,
                     "Ban a user by ident, with a reason about the IRC client."),
    "dr": BanCommand("Drone/possible malware infection", "15d", 1, "Ban a drone."),
    "vr": BanCommand("Infected with a worm/virus, please clean your computer", "3d", 1, "Ban a user with a virus."),
    "bw": BanCommand("Unwanted user due to abusive behavior", "1d", 1, "Ban a user for abusive behavior."),
    "spam": BanCommand("MSG Advertising/Invite/Possible Spam", "7d", 1, "Ban a user for spam."),
    "bot": BanCommand("Possible BOT", "7d", 1, "Ban a bot."),
    "troll": BanCommand("Constantly trolling, never learned to behave", "0", 1, "Permanent ban of a troll."),
}

SETTINGS = {
    "xonly": Setting("flag", False, "Kick, ban and set the topic through X, also when the bot has no op. "
                                    "The bot must be logged in to X and have access there."),
    "xbanlevel": Setting("number", 100, "Level of the bans set through X (1-500, not above the bot's access at X)."),
    "xbantime": Setting("number", 0, "Hours of the bans set through X (1-336). 0: as long as the ban itself."),
    "showhandle": Setting("flag", False, "Show in kicks and topics who gave the command."),
    "showid": Setting("flag", False, "Show the ban's ID in the kick reason."),
    "showtime": Setting("flag", False, "Show in the kick reason how long the ban lasts."),
    "showcount": Setting("flag", False, "Show in the kick reason how many kicks the bot gave on the channel."),
    "showurl": Setting("flag", False, "Show the address from the url setting in the ban reason."),
    "url": Setting("text", "", "Address shown in the ban reason with +showurl, such as the channel's page."),
    "general-bantime": Setting("time", "", "Time of the bans whose command has no time of its own set."),
    "general-banmask": Setting("mask", "", "Mask type of the bans whose command has no type of its own set."),
    "k-reason": Setting("text", "Requested", "Reason of k when none is given."),
    "warn-reason": Setting("text", "Your behaviour is inappropriate, please change your way of chatting.",
                           "Reason of warn when none is given."),
    "warn-message": Setting("text", "This was the last warning. Next time you'll be banned!",
                            "What warn tells the user in private."),
}
for _name, _ban in BAN_COMMANDS.items():
    SETTINGS[f"{_name}-reason"] = Setting("text", _ban.reason, f"Reason of {_name} when none is given.")
    SETTINGS[f"{_name}-bantime"] = Setting("time", "", f"Time of {_name} when none is given (normally {_ban.time}).")
    SETTINGS[f"{_name}-banmask"] = Setting("mask", "", f"Mask type of {_name} (normally {_ban.mask}).")

SYNTAX = {
    "flag": "!set +{0} | !set -{0}",
    "text": "!set {0} <text>",
    "time": "!set {0} <time, such as 30m, 12h, 7d; 0 is permanent>",
    "number": "!set {0} <number>",
    "mask": "!set {0} <1-5>",
}
_NUMBERS = {"xbanlevel": (1, 500), "xbantime": (0, 336)}
_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}

# bot id -> channel in lower case -> name -> value. Read from the database once.
_values = globals().get("_values") or {}


def parse_time(text):
    """Seconds of "30m", "1h30m", "7d"; 0 for "0" (permanent); None when it is not a time."""
    text = (text or "").lower().replace(" ", "")
    if text == "0":
        return 0
    if not re.fullmatch(r"(\d{1,6}[smhdw])+", text):
        return None
    return sum(int(n) * _UNITS[unit] for n, unit in re.findall(r"(\d+)([smhdw])", text)) or None


def show_time(seconds):
    """The two largest parts: "2d 3h"."""
    parts, seconds = [], int(seconds)
    for unit in "dhms":
        count, seconds = divmod(seconds, _UNITS[unit])
        if count:
            parts.append(f"{count}{unit}")
    return " ".join(parts[:2]) or "0s"


def parse_value(name, text):
    """Check a value for "set". Returns (value, what is wrong with it)."""
    kind = SETTINGS[name].kind
    if kind == "time" and parse_time(text) is None:
        return None, "The time looks like 30m, 12h or 7d; 0 is permanent."
    if kind == "mask" and text not in map(str, MASKS):
        return None, "Mask types: " + " ; ".join(f"{n} = {m}" for n, m in MASKS.items())
    if kind == "number":
        low, high = _NUMBERS[name]
        if not text.isdigit() or not low <= int(text) <= high:
            return None, f"It must be a number from {low} to {high}."
    if kind == "text" and len(text.encode()) > 200:
        return None, "The text is too long (at most 200 bytes)."
    return text, None


def _of_channel(bot, channel):
    if bot.botId not in _values:
        channels = {}
        for chan, name, value in bot.sql.sqlite_channel_settings(bot.botId):
            channels.setdefault(chan.lower(), {})[name] = value
        _values[bot.botId] = channels
    return _values[bot.botId].setdefault(channel.lower(), {})


def get(bot, channel, name):
    setting, value = SETTINGS[name], _of_channel(bot, channel).get(name)
    if value is None:
        return setting.default
    if setting.kind == "flag":
        return value == "1"
    return int(value) if setting.kind == "number" else value


def is_set(bot, channel, name):
    return name in _of_channel(bot, channel)


def changed(bot, channel):
    """The settings that differ from the defaults, as shown to the user."""
    return [("+" if get(bot, channel, n) else "-") + n if SETTINGS[n].kind == "flag" else f"{n} = {v}"
            for n, v in sorted(_of_channel(bot, channel).items()) if n in SETTINGS]


def put(bot, channel, name, value, who=""):
    """Store a value; None brings back the default."""
    bot.sql.sqlite_set_channel_setting(bot.botId, channel, name, value, who)
    if value is None:
        _of_channel(bot, channel).pop(name, None)
    else:
        _of_channel(bot, channel)[name] = value


def count_kick(bot, channel):
    count = int(_of_channel(bot, channel).get("kickcount", 0)) + 1
    put(bot, channel, "kickcount", str(count))
    return count


def forget(bot, channel):
    """The channel was deleted; the database removes its settings by itself."""
    _values.get(bot.botId, {}).pop(channel.lower(), None)
