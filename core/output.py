"""
How a user wants the bot's answers to commands given on a channel: !myset output notice|chan|msg.
"""

SETTING = "output"
WAYS = {"notice": "notice", "chan": "channel", "msg": "private message"}
_OTHER_NAMES = {"channel": "chan", "private": "msg", "privmsg": "msg", "prv": "msg", "pm": "msg"}


class Output(str):
    """Where a command was given, with the way ("" is the normal one) and the language its user wants the answer."""
    lang = None

    def __new__(cls, channel, nick, way):
        self = super().__new__(cls, channel)
        self.nick, self.way = nick, way
        return self

    def said(self, message):
        from core import lang  # it needs this file itself
        return lang.translate(self.lang, message) if self.lang else message

    def send(self, bot, message):
        message = self.said(message)
        if self.way == "notice":
            bot.send_notice(self.nick, "\n".join(bot.split_irc_message_strings(message)))
        else:
            bot.send_message(self.nick if self.way == "msg" else str(self), message)


def way(text):
    """The way that the user wrote, or None."""
    text = text.lower()
    return text if text in WAYS else _OTHER_NAMES.get(text)


def choose(bot, channel, nick, lhost):
    """Where to answer a command given on a channel. Without a choice the channel stays as it is."""
    info = bot.sql.sqlite_handle(bot.botId, nick, lhost)
    user_id = info[0] if info else bot.get_logged_in_user_by_host(lhost)
    chosen = bot.sql.sqlite_get_user_setting(bot.botId, user_id, SETTING) if user_id else None
    return Output(channel, nick, chosen) if chosen in WAYS else channel
