"""
Kicks, bans and topics: by the bot itself when it has op, or through X with +xonly.
"""
from core import channel_settings as settings
from core.environment_config import config

X = "X@channels.undernet.org"  # only the real service gets messages sent like this


def through_x(bot, channel):
    if not settings.get(bot, channel, "xonly") or not config.undernet_auth_enabled or not bot.authenticated:
        return False
    return any(row[0].lower() == channel.lower() and row[1].lower() == "x" for row in list(bot.channel_details))


def can_act(bot, channel):
    return through_x(bot, channel) or bot._has_channel_op(channel)


def kick(bot, channel, nick, reason):
    if through_x(bot, channel):
        bot.sendLine(f"PRIVMSG {X} :kick {channel} {nick} {reason}")
    else:
        bot.sendLine(f"KICK {channel} {nick} :{reason}")


def ban(bot, channel, mask, reason, seconds):
    """Set a ban on the channel. X needs a time: a permanent ban gets the longest one."""
    if through_x(bot, channel):
        hours = settings.get(bot, channel, "xbantime") or min(336, -(-(seconds or 10 ** 9) // 3600))
        level = settings.get(bot, channel, "xbanlevel")
        bot.sendLine(f"PRIVMSG {X} :ban {channel} {mask} {hours} {level} {reason}")
    else:
        bot.sendLine(f"MODE {channel} +b {mask}")


def unban(bot, channel, mask):
    if through_x(bot, channel):
        bot.sendLine(f"PRIVMSG {X} :unban {channel} {mask}")
    else:
        bot.sendLine(f"MODE {channel} -b {mask}")


def topic(bot, channel, text):
    bot.sendLine(f"PRIVMSG {X} :topic {channel} {text}" if through_x(bot, channel) else f"TOPIC {channel} :{text}")


def invite(bot, channel, nick):
    bot.sendLine(f"INVITE {nick} {channel}")


def reason(bot, channel, text, handle="", ban_id=None, seconds=None):
    """The kick reason with what the channel's show... settings add to it."""
    def on(name):
        return settings.get(bot, channel, name)
    count = settings.count_kick(bot, channel)
    if handle and on("showhandle"):
        text = f"({handle}) {text}"
    if ban_id is not None:
        if on("showid"):
            text += f" [id: {ban_id}]"
        if on("showtime"):
            text += f" [bantime: {settings.show_time(seconds) if seconds else 'permanent'}]"
        if on("showurl") and on("url"):
            text += f" - {on('url')}"
    if on("showcount"):
        text += f" - {count} -"
    return text
