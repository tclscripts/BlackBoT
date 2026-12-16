"""
Settings of each channel (set, unset, show), kept in the SETTINGS table.

A setting is a flag (set +name / set -name) or has a value (set name value). Without a value the
default below is used.
"""
import re
from collections import namedtuple

from core import lang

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

METHODS = {1: "warn", 2: "kick", 3: "ban", 4: "warn, kick", 5: "warn, kick, ban", 6: "kick, ban", 7: "warn, ban"}
BAN_ONLY = 0

# flag: what starts it; prefix: start of the names of its own settings; words: the command of its word list
Protection = namedtuple("Protection", "prefix method time mask reason warn help words", defaults=(None,))
_LINKS = ("*#*", "*www.*", "*http://*", "*https://*")
_SWEARS = ("*pula*", "*pizda*", "*muie*", "*fuck*", "*blowjob*", "+populatie", "+muiere")

PROTECTIONS = {
    "antipub": Protection("antipub", 6, "2d", 1, "Advertisements are not allowed on this channel",
                          "Advertisements are not allowed and will result in a ban next time",
                          "Punish advertising: channel names and links.", "antipub"),
    "antibadword": Protection("antibadword", 6, "6h", 1, "Bad language is not fun, you should never have said that",
                              "Stop using bad words", "Punish bad words.", "badword"),
    "antispam": Protection("antispam", BAN_ONLY, "6d", 1, "Message spam (spambot) detected", "",
                           "Ban who sends advertising to the bot in private, which is what spambots do.", "antispam"),
    "antirepeat": Protection("antirepeat", 7, "10m", 1, "Repeating text abuse", "Stop repeating yourself",
                             "Punish the same line said again and again."),
    "antichanflood": Protection("antichanflood", 6, "10m", 1, "Text flood detected",
                                "You are writing too many lines, slow down", "Punish too many lines in a short time."),
    "antilongtext": Protection("antilongtext", 6, "30m", 1, "Your message is too long. Please use shorter lines",
                               "Your messages are too long, you need to make them shorter", "Punish long lines."),
    "anticaps": Protection("anticaps", 7, "10m", 1, "Stop using CAPSLOCK",
                           "Please do not use so many capital letters", "Punish lines in capital letters."),
    "anticolor": Protection("anticolor", 7, "10m", 1, "Stop using colors", "Please do not use colors", "Punish colors."),
    "antibold": Protection("antibold", 7, "10m", 1, "Stop using bold", "Please do not use bold", "Punish bold text."),
    "antiunderline": Protection("antiunderline", 7, "10m", 1, "Stop using underline", "Please do not use underline",
                                "Punish underlined text."),
    "repetitivechars": Protection("repetitivechars", 7, "10m", 2, "Repetitive chars abuse",
                                  "Please do not repeat a character so many times",
                                  "Punish a character repeated many times, such as aaaaaaaaaaaaaa."),
    "antinotice": Protection("antinotice", 3, "2d", 1, "Channel notices are not allowed",
                             "Please do not use notices here", "Punish notices sent to the channel."),
    "antictcp": Protection("antictcp", 3, "3d", 1, "Channel CTCPs are not allowed", "Stop using CTCPs here",
                           "Punish CTCP requests sent to the channel (/me is allowed)."),
    "nickflood": Protection("nickflood", 7, "10m", 2, "Nick flood", "Choose a nickname and keep it, please",
                            "Punish changing the nick too often."),
    "antijoinflood": Protection("antijoinflood", BAN_ONLY, "1h", 1, "Join flooding not tolerated", "",
                                "When many users join at once, close the channel for 45 seconds; "
                                "ban a user who joins again and again."),
    "badnick": Protection("badnick", BAN_ONLY, "1h", 4, "Your NICKNAME is not appropriate for this channel", "",
                          "Ask users with a bad nick to change it, then ban them.", "badnick"),
    "badident": Protection("badident", BAN_ONLY, "1h", 5, "Your IDENT is not appropriate for this channel", "",
                           "Ban users with a bad ident when they join.", "badident"),
    "badhost": Protection("badhost", BAN_ONLY, "3h", 1, "Your host is considered to be improper", "",
                          "Ban users with a bad host when they join.", "badhost"),
    "badrealname": Protection("badrealname", BAN_ONLY, "2h", 1,
                              "Inappropriate real name, please change it before returning", "",
                              "Ban users with a bad real name when they join.", "badrealname"),
    "badquitpart": Protection("antibadquitpart", BAN_ONLY, "1h", 2, "Unacceptable part/quit message", "",
                              "Ban who leaves with advertising in the part or quit message.", "badquitpart"),
    "quitpartcolor": Protection("antibadquitpart", BAN_ONLY, "1h", 2, "Unacceptable part/quit message", "",
                                "Ban who leaves with colors, bold or underline in the message."),
    "quitpartmsgflood": Protection("antibadquitpart", BAN_ONLY, "1h", 2, "Unacceptable part/quit message", "",
                                   "Ban who leaves with a very long message."),
    "inviteban": Protection("inviteban", BAN_ONLY, "3h", 2, "Inviting the bot to other channels is not allowed", "",
                            "Ban who invites the bot to other channels."),
    "noproxy": Protection("noproxy", BAN_ONLY, "1h", 1, "Proxies are not allowed here", "",
                          "Ban users who join through a proxy or VPN. It asks the site ip-api.com about the host of each "
                          "user who joins, so these hosts are sent there."),
}
# the words a list starts with when its protection is first turned on; + is an exception
START_WORDS = {
    "antipub": (*_LINKS, "*.ro", "*.com", "*/server*", "+*youtube.com*", "+*youtu.be*"),
    "badword": _SWEARS, "badhost": _SWEARS, "badident": _SWEARS, "badnick": _SWEARS,
    "antispam": _LINKS, "badrealname": _LINKS, "badquitpart": _LINKS,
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
SETTINGS.update({
    "autoop": Setting("flag", False, "Give op to everybody who joins. For one user: auto +o <user>."),
    "autovoice": Setting("flag", False, "Give voice to everybody who joins. For one user: auto +v <user>."),
    "banmethod": Setting("method", "", "How the protections punish, when they have no method of their own set."),
    "oprotect": Setting("flag", False, "The protections leave the channel's ops alone."),
    "vprotect": Setting("flag", False, "The protections leave users with voice alone."),
    "hoprotect": Setting("flag", False, "The protections leave halfops alone."),
    "antirepeat-setting": Setting("rate", "3:5", "antirepeat: the same line so many times, each within so many seconds "
                                                 "of the one before."),
    "chanflood": Setting("rate", "4:5", "antichanflood: so many lines in so many seconds."),
    "nickflood-repeat": Setting("rate", "3:120", "nickflood: so many nick changes in so many seconds."),
    "joinflood": Setting("rate", "4:8", "antijoinflood: so many users joining in so many seconds close the channel."),
    "joinflood-modes": Setting("modes", "mr", "antijoinflood: the modes that close the channel for 45 seconds."),
    "antijoinflood-userset": Setting("rate", "3:15", "antijoinflood: so many joins of one user in so many seconds."),
    "antilongtextmax": Setting("number", 215, "antilongtext: from how many characters a line is too long."),
    "anticaps-percent": Setting("number", 50, "anticaps: how many percent of a line of 20 characters or more."),
    "repetitivechars-char": Setting("number", 10, "repetitivechars: how many repeats of a character are still allowed."),
    "quitpartmsgflood-char": Setting("number", 120, "quitpartmsgflood: from how many characters a message is too long."),
    "badnick-banwait": Setting("number", 30, "badnick: seconds to change the nick; 0 bans at once."),
    "spamjoinmessage": Setting("flag", False, "antispam: send a private message to everybody who joins. A spambot answers "
                                              "it with its advertising. Servers limit such messages when many users join."),
    "antispam-message": Setting("text", "Welcome! Please do not reply to this message, it is a test for spambots.",
                                "antispam: the message of spamjoinmessage."),
})
# command or module -> its settings; the first ones turn it on
MODULES = {
    "limit": ("limit", "limit-default"),
    "topic": ("autotopic", "topicrefresh"),
    "greet": ("greet", "greet-message", "greet-method"),
    "leave": ("leave", "leave-message", "leave-method"),
    "anunt": ("anunt", "anunt-showtime"),
    "clonescan": ("clonescan", "clonescan-maxclone", "clonescan-scantime", "clonescan-bantime", "clonescan-reason"),
    "badchan": ("antibadchan", "badchan-bmethod", "badchan-banwait", "badchan-scantime", "badchan-bantime",
                "badchan-banmask", "badchan-reason", "showbadchan"),
    "idle": ("idleop", "idlevoice", "idlehalfop", "idleban", "idleopmax", "idlevoicemax", "idlehalfopmax", "idlebanmax",
             "idle-scantime", "idleban-bantime", "idleban-reason"),
    "gag": ("gag-bantime", "gag-banmask", "gag-reason"),
    "private": ("private", "private-bantime", "private-reason"),
    "voiceme": ("voiceme", "nologged", "onlyonmode", "voiceme-showtime"),
    "voiceonmsg": ("voiceonmsg", "voiceonmsg-linenum", "voiceonmsg-idletime"),
    "antitake": ("dontdeop", "dontop"),
    "vote": ("vote", "votegreet"),
    "xtools": ("xtools",),
    "securemode": ("securemode", "strictsecured"),
    "link": ("chanlink",),
    "backchan": ("backchan",),
    "next": ("next", "next-bantime", "next-banmask", "next-reason"),
    "bt": ("silent",),
    "quoteofday": ("quoteofday", "quoteofday-showtime"),
}
SETTINGS.update({
    "limit": Setting("flag", False, "Keep the channel's limit a little above the number of users, so that a flood of "
                                    "clones cannot come in at once."),
    "limit-default": Setting("number", 10, "limit: how many places stay free."),
    "autotopic": Setting("flag", False, "Bring back the topic stored with topic set when somebody changed it. It is checked "
                                        "when a user joins."),
    "topic-text": Setting("long", "", "The topic that autotopic brings back (topic set <text>)."),
    "topicrefresh": Setting("time", "", "Set the stored topic again each time this period passes, such as 12h."),
    "greet": Setting("flag", False, "Send the message of greet set to everybody who joins."),
    "greet-message": Setting("long", "", "greet: the message. It may contain %nick%, %chan%, %count% (joins counted), "
                                         "%countchan% (users now) and %time%; ~ starts a new line."),
    "greet-method": Setting("way", "NOTICE", "greet: how the message is sent."),
    "leave": Setting("flag", False, "Send the message of leave set to everybody who parts."),
    "leave-message": Setting("long", "", "leave: the message. It may contain %nick% and %chan%; ~ starts a new line."),
    "leave-method": Setting("way", "NOTICE", "leave: how the message is sent."),
    "anunt": Setting("flag", False, "Show the messages of anunt add on the channel, one at a time, when there is activity."),
    "anunt-showtime": Setting("time", "52m", "anunt: the time between two messages."),
    "clonescan": Setting("flag", False, "Look for clones now and then, and ban them. Hidden hosts of Undernet are left alone."),
    "clonescan-maxclone": Setting("number", 3, "clonescan: from how many users with the same host they are clones."),
    "clonescan-scantime": Setting("time", "45m", "clonescan: the time between two scans."),
    "clonescan-bantime": Setting("time", "3h", "clonescan: the time of the bans."),
    "clonescan-reason": Setting("text", "Excessive connections from your host. Clones are prohibited!",
                                "clonescan: the reason of the bans."),
    "antibadchan": Setting("flag", False, "Ban users who are also on one of the channels of badchan add. The bot asks the "
                                          "server (WHOIS) where each user is, when they join and now and then."),
    "badchan-bmethod": Setting("number", 1, "badchan: 1 asks the user to leave that channel and bans later, 2 bans at once."),
    "badchan-banwait": Setting("number", 30, "badchan: seconds to leave the channel before the ban."),
    "badchan-scantime": Setting("time", "45m", "badchan: the time between two checks of everybody."),
    "badchan-bantime": Setting("time", "6h", "badchan: the time of the bans."),
    "badchan-banmask": Setting("mask", "1", "badchan: mask type of the bans."),
    "badchan-reason": Setting("text", "You have been found co-channeling in one or more blacklisted channels",
                              "badchan: the reason when the channel has none of its own."),
    "showbadchan": Setting("flag", False, "badchan: tell the channel's ops on which channel the user was found."),
    "idleop": Setting("flag", False, "Take op from who is idle for longer than idleopmax."),
    "idlevoice": Setting("flag", False, "Take voice from who is idle for longer than idlevoicemax."),
    "idlehalfop": Setting("flag", False, "Take halfop from who is idle for longer than idlehalfopmax."),
    "idleban": Setting("flag", False, "Ban who has neither op nor voice and is idle for longer than idlebanmax."),
    "idleopmax": Setting("time", "60m", "idle: how long ops may be idle."),
    "idlevoicemax": Setting("time", "30m", "idle: how long users with voice may be idle."),
    "idlehalfopmax": Setting("time", "30m", "idle: how long halfops may be idle."),
    "idlebanmax": Setting("time", "30m", "idle: how long the others may be idle, with +idleban."),
    "idle-scantime": Setting("time", "45m", "idle: the time between two checks."),
    "idleban-bantime": Setting("time", "10m", "idle: the time of the bans."),
    "idleban-reason": Setting("text", "You are not permitted to idle in here.", "idle: the reason of the bans."),
    "gag-bantime": Setting("time", "10m", "gag: the time when none is given."),
    "gag-banmask": Setting("mask", "2", "gag: mask type."),
    "gag-reason": Setting("text", "breaking the channel rules", "gag: the reason when none is given."),
    "private": Setting("flag", False, "Ban everybody who joins without access on the bot, except those of private add."),
    "private-bantime": Setting("time", "60m", "private: the time of the bans."),
    "private-reason": Setting("text", "Restricted Channel", "private: the reason of the bans."),
    "voiceme": Setting("flag", False, "Users logged in to X with a hidden host get voice with /msg <bot> voiceme <#channel>. "
                                      "While the channel is moderated (+m) the bot tells them so."),
    "nologged": Setting("flag", False, "voiceme: also for users who are not logged in to X."),
    "onlyonmode": Setting("flag", False, "voiceme: only while the channel is moderated (+m)."),
    "voiceme-showtime": Setting("time", "25m", "voiceme: the time between two messages about it, while there is activity."),
    "voiceonmsg": Setting("flag", False, "Give voice to active users, after some lines, and take it when they are idle."),
    "voiceonmsg-linenum": Setting("number", 7, "voiceonmsg: how many lines, with at most 5 minutes between them."),
    "voiceonmsg-idletime": Setting("time", "35m", "voiceonmsg: after how long without a line the voice is taken."),
    "dontdeop": Setting("flag", False, "Ops without access on the bot may not take op from others: they lose theirs."),
    "dontop": Setting("flag", False, "Ops without access on the bot may not give op to others: both lose it."),
    "vote": Setting("flag", False, "Let users vote on the channel (vote)."),
    "votegreet": Setting("flag", False, "Tell users who join which votes are open."),
    "cycle": Setting("flag", True, "Leave and join again at once when the bot is alone on the channel without op: the server "
                                   "gives op to who creates a channel. On unless turned off, at most once in 5 minutes."),
    "xtools": Setting("flag", False, "Ask X for op when the bot has none, for an unban when it is banned and for an invite when "
                                     "it cannot join. The bot must be logged in to X and have access there."),
    "securemode": Setting("flag", False, "Against floods of bots, on Undernet: while the channel has the modes +D and +m, the bot "
                                         "asks everybody who joins for a code in private and then gives them voice."),
    "strictsecured": Setting("flag", False, "securemode: ask for a code at each join, also who has given one before."),
    "chanlink": Setting("flag", False, "Linked channels share their bans. The bot's owners set it with link."),
    "backchan": Setting("channel", "", "The channel of the team, where the bot tells about the bans of this one. Ban commands "
                                       "given there work on this channel."),
    "next": Setting("flag", False, "The queue of a help channel: who joins waits in line until a helper calls them with next. "
                                   "The channel should be moderated (+m)."),
    "next-bantime": Setting("time", "1m", "next: the time of the bans of noidle."),
    "next-banmask": Setting("mask", "2", "next: mask type of the bans of noidle."),
    "next-reason": Setting("text", "You are not permitted to idle in here. Please join again when you need help",
                           "next: the reason of the bans of noidle."),
    "silent": Setting("flag", False, "The messages of bt (autobroadcast) are not shown on this channel."),
    "quoteofday": Setting("flag", False, "Show now and then a quote that was added on this channel with quote add."),
    "quoteofday-showtime": Setting("time", "1d", "quoteofday: the time between two quotes."),
    "lang": Setting("lang", "en", "The language of the bot on this channel: en or ro. It is also the one of the normal kick and "
                                  "ban reasons. Users choose their own with myset lang."),
    "greetline": Setting("flag", False, "When a user with access joins, show the line that they chose with myset greet."),
    "forward": Setting("flag", False, "Show on this channel the private messages that the bot gets from users without access. "
                                      "Only the bot's owners set it."),
    "invisible": Setting("flag", False, "Leave this channel out of the list of channels and out of the web statistics. "
                                        "Only the bot's owners set it."),
})
OF_OWNERS = ("forward", "invisible")  # flags that only the bot's owners change
for _name, _prot in PROTECTIONS.items():
    _extra = ""
    if _prot.method:
        _extra = f" Normally: {METHODS[_prot.method]}."
    SETTINGS[_name] = Setting("flag", False, _prot.help + _extra)
    _p = _prot.prefix
    SETTINGS[f"{_p}-reason"] = Setting("text", _prot.reason, f"Reason of the kicks and bans of {_name}.")
    SETTINGS[f"{_p}-bantime"] = Setting("time", "", f"Time of the bans of {_name} (normally {_prot.time}).")
    SETTINGS[f"{_p}-banmask"] = Setting("mask", "", f"Mask type of the bans of {_name} (normally {_prot.mask}).")
    SETTINGS[f"{_p}-chanmode"] = Setting("modes", "", f"Modes set on the channel for 45 seconds when {_name} bans.")
    if _prot.method:
        SETTINGS[f"{_p}-warn"] = Setting("text", _prot.warn, f"What {_name} says as a warning.")
        SETTINGS[f"{_p}-banmethod"] = Setting("method", "", f"How {_name} punishes (normally {_prot.method}).")
for _name, _ban in BAN_COMMANDS.items():
    SETTINGS[f"{_name}-reason"] = Setting("text", _ban.reason, f"Reason of {_name} when none is given.")
    SETTINGS[f"{_name}-bantime"] = Setting("time", "", f"Time of {_name} when none is given (normally {_ban.time}).")
    SETTINGS[f"{_name}-banmask"] = Setting("mask", "", f"Mask type of {_name} (normally {_ban.mask}).")

SYNTAX = {
    "flag": "!set +{0} | !set -{0}",
    "text": "!set {0} <text>",
    "long": "!set {0} <text>",
    "way": "!set {0} <NOTICE|PRIVMSG>",
    "time": "!set {0} <time, such as 30m, 12h, 7d; 0 is permanent>",
    "number": "!set {0} <number>",
    "mask": "!set {0} <1-5>",
    "method": "!set {0} <1-7>",
    "rate": "!set {0} <how many>:<seconds>",
    "modes": "!set {0} <modes, such as m or mr>",
    "channel": "!set {0} <#channel>",
    "lang": "!set {0} <en|ro>",
}
_NUMBERS = {"xbanlevel": (1, 500), "xbantime": (0, 336), "antilongtextmax": (30, 450), "anticaps-percent": (10, 100),
            "repetitivechars-char": (3, 200), "quitpartmsgflood-char": (20, 400), "badnick-banwait": (0, 600),
            "limit-default": (2, 500), "clonescan-maxclone": (2, 50), "badchan-bmethod": (1, 2), "badchan-banwait": (10, 600),
            "voiceonmsg-linenum": (1, 100)}
# these are periods of the bot's own work: at least this many seconds
_PERIODS = {"anunt-showtime": 300, "clonescan-scantime": 300, "badchan-scantime": 900, "idle-scantime": 600, "topicrefresh": 1800,
            "voiceme-showtime": 300, "idleopmax": 300, "idlevoicemax": 300, "idlehalfopmax": 300, "idlebanmax": 300,
            "voiceonmsg-idletime": 300, "quoteofday-showtime": 1800, "next-bantime": 30}
_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}

# bot id -> channel in lower case -> name -> value. Read from the database once.
_values = globals().get("_values") or {}
# bot id -> (channel in lower case, list) -> [(id, word)]
_words = globals().get("_words") or {}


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
    if name in _PERIODS and parse_time(text) < _PERIODS[name]:
        return None, f"It must be at least {show_time(_PERIODS[name])}."
    if kind == "lang":
        found = lang.code(text)
        return found, None if found else f"Languages: {', '.join(f'{c} ({n})' for c, n in lang.NAMES.items())}."
    if kind == "way":
        text = text.upper()
        if text not in ("NOTICE", "PRIVMSG"):
            return None, "It is NOTICE or PRIVMSG."
    if kind == "mask" and text not in map(str, MASKS):
        return None, "Mask types: " + " ; ".join(f"{n} = {m}" for n, m in MASKS.items())
    if kind == "method" and text not in map(str, METHODS):
        return None, "Methods: " + " ; ".join(f"{n} = {m}" for n, m in METHODS.items())
    if kind == "rate":
        found = re.fullmatch(r"(\d{1,2}):(\d{1,3})", text)
        if not found or int(found.group(1)) < 2 or int(found.group(2)) < 1:
            return None, "It looks like 4:5, which is 4 times in 5 seconds (at least 2 times)."
    if kind == "modes" and not re.fullmatch(r"[A-Za-z]{1,6}", text) or kind == "modes" and set(text) & set("beIklovhqa"):
        return None, "Modes without a value, such as m or mr."
    if kind == "number":
        low, high = _NUMBERS[name]
        if not text.isdigit() or not low <= int(text) <= high:
            return None, f"It must be a number from {low} to {high}."
    if kind == "channel" and not re.fullmatch(r"[#&][^\s,]{1,60}", text):
        return None, "It must be a channel, such as #channel."
    longest = {"text": 200, "long": 400}.get(kind)
    if longest and len(text.encode()) > longest:
        return None, f"The text is too long (at most {longest} bytes)."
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
        return lang.tell(bot, channel, setting.default) if setting.kind == "text" else setting.default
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
    _words.pop(bot.botId, None)


def seconds(bot, channel, name):
    return parse_time(get(bot, channel, name)) or 0


def rate(bot, channel, name):
    count, seconds = get(bot, channel, name).split(":")
    return int(count), int(seconds)


def words(bot, channel, name):
    """The word list of a protection on a channel: [(id, word)], the oldest first."""
    if bot.botId not in _words:
        lists = {}
        for chan, which, word_id, word in bot.sql.sqlite_channel_words(bot.botId):
            lists.setdefault((chan.lower(), which), []).append((word_id, word))
        _words[bot.botId] = lists
    return _words[bot.botId].get((channel.lower(), name), [])


def add_words(bot, channel, name, new, who=""):
    for word in new:
        bot.sql.sqlite_add_channel_word(bot.botId, channel, name, word, who)
    _words.pop(bot.botId, None)


def remove_word(bot, word_id):
    bot.sql.sqlite_remove_channel_word(bot.botId, word_id)
    _words.pop(bot.botId, None)
