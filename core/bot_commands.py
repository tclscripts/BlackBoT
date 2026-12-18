"""
The bot itself and what it does for single users, as in BlackTools.

nick, away and purge; the channel flags forward and invisible; and the users' own settings of myset:
greet (a line shown when they join, with +greetline), autoinvite and noteexpire.

core/protections.py passes the lines of the server here, core/channel_modules.py the time. core/commands.py
finds the commands by their name.
"""
import re
import time
from difflib import SequenceMatcher

from core import channel_actions as actions
from core import channel_modules as modules
from core import channel_settings as settings
from core import lang, user_lists
from core.channel_commands import command
from core.channel_settings import parse_time, show_time
from core.environment_config import config
from core.log import get_logger

logger = get_logger("bot_commands")

NICK = re.compile(r"[A-Za-z\[\]\\`_^{|}][A-Za-z0-9\-\[\]\\`_^{|}]{0,29}")
_NICK_REFUSED = {"433": "is in use", "ERR_NICKNAMEINUSE": "is in use",
                 "432": "is not allowed on this server", "ERR_ERRONEUSNICKNAME": "is not allowed on this server",
                 "437": "cannot be taken now: I am banned on a channel, or somebody just left it",
                 "ERR_UNAVAILRESOURCE": "cannot be taken now: I am banned on a channel, or somebody just left it",
                 "438": "must wait, the server says that I change my nick too fast"}
# what starts with something like these, or has one of _ALSO a little later, may hold a password: it is never forwarded
_SECRETS = ("auth", "pass", "newpass", "password", "login", "identify", "register")
_ALSO = {"auth", "identify", "newpass"}

_SERVICES = ("undernet.org", "channels.undernet.org", "cservice.undernet.org")  # X and the like

# kept when this file is loaded again
_states = globals().get("_states") or {}


class State:
    def __init__(self):
        self.nick = None  # (wanted nick, request, when)
        self.held = None  # what the bot thought about its nick before the server refused the new one
        self.joined = {}  # (channel, nick) -> when; not recognized yet
        self.greeted = {}  # (channel, user id) -> when
        self.forwarded = []  # times
        self.purge = {}  # (channel, user id) -> when they asked for it


def state_of(bot):
    return _states.setdefault(bot.botId, State())


# ───────────────────────────── the server's lines ─────────────────────────────

def _waits_for_nick(state):
    return state.nick if state.nick and time.monotonic() - state.nick[2] < 30 else None


def before(bot, command, user, params):
    state = state_of(bot)
    waits = _waits_for_nick(state)
    if waits and command in ("433", "ERR_NICKNAMEINUSE") and waits[0].lower() in [p.lower() for p in params]:
        # otherwise the bot would believe that it has its second nick now
        state.held = bot.nick_already_in_use, bot.recover_nick_timer_start
        bot.nick_already_in_use, bot.recover_nick_timer_start = 0, True
    elif command == "PRIVMSG" and user and len(params) > 1 and params[0].lower() == bot.nickname.lower():
        _forward(state, bot, *user, params[1])
    elif command == "KICK" and user and len(params) > 1 and user[0].lower() != bot.nickname.lower():
        _invite_back(bot, params[0], params[1])


def after(bot, command, user, params):
    state = state_of(bot)
    if state.held:
        bot.nick_already_in_use, bot.recover_nick_timer_start = state.held
        state.held = None
    waits = _waits_for_nick(state)
    if waits and command in _NICK_REFUSED and waits[0].lower() in [p.lower() for p in params]:
        state.nick = None
        waits[1].say(f"The nick {waits[0]} {_NICK_REFUSED[command]}.")
    elif waits and command == "NICK" and params and params[0].lower() == waits[0].lower() == bot.nickname.lower():
        state.nick = None
        waits[1].say(f"✅ My nick is {params[0]} until I am restarted.")
    elif command in ("001", "RPL_WELCOME"):
        text = bot.sql.sqlite_bot_value(bot.botId, "away")
        if text is not None:
            _set_away(bot, text)
    elif command == "JOIN" and user and params and user[0].lower() != bot.nickname.lower():
        if settings.get(bot, params[0], "greetline"):
            state.joined[(params[0].lower(), user[0].lower())] = time.monotonic()
            _greet_line(state, bot, params[0], *user)
    elif command in ("352", "RPL_WHOREPLY") and len(params) >= 8:
        for channel, nick in [k for k in state.joined if k[1] == params[5].lower()]:
            _greet_line(state, bot, channel, params[5], params[2], params[3])


def tick(bot):
    state, now = state_of(bot), time.monotonic()
    for table, age in ((state.joined, 60), (state.greeted, 600), (state.purge, 60)):
        for key in [k for k, when in table.items() if now - when > age]:
            del table[key]
    if modules._due(modules.state_of(bot), "noteexpire", "", 3600, at_start=True):
        gone = bot.sql.sqlite_expire_notes(bot.botId)
        if gone:
            logger.info(f"{gone} old notes removed")


# ───────────────────────────── what it does by itself ─────────────────────────────

def _user(bot, nick, ident, host):
    """(id, name) of a user who is logged in, or None."""
    lhost = bot.get_hostname(nick, f"{ident}@{host}", 0)
    info = bot.sql.sqlite_handle(bot.botId, nick, lhost)
    user_id = info[0] if info else bot.get_logged_in_user_by_host(lhost)
    if not user_id or not bot.is_logged_in(user_id, lhost):
        return None
    return user_id, bot.sql.sqlite_username(bot.botId, user_id) or nick


def _greet_line(state, bot, channel, nick, ident, host):
    user = _user(bot, nick, ident, host)
    if not user:
        return
    state.joined.pop((channel.lower(), nick.lower()), None)
    if (channel.lower(), user[0]) in state.greeted or not bot.check_access(channel, user[0], "NnmMAOV"):
        return
    text = bot.sql.sqlite_get_user_setting(bot.botId, user[0], "greet")
    if text and modules._calm(channel, bot, "greetline"):
        state.greeted[(channel.lower(), user[0])] = time.monotonic()
        bot.send_message(channel, f"[{user[1]}] {_clean(text)}")


def _clean(text):
    return " ".join(re.sub(r"[\x00-\x01\x07\r\n]", " ", text).split())[:300]


def _invite_back(bot, channel, nick):
    """Users who asked for it are invited when somebody else kicks them."""
    row = next((r for r in modules.rows_of(bot, channel) if r[1].lower() == nick.lower()), None)
    user = row and row[3] and nick.lower() != bot.nickname.lower() and _user(bot, row[1], row[2] or "*", row[3])
    if user and bot.sql.sqlite_get_user_setting(bot.botId, user[0], "autoinvite") == "1" \
            and bot.check_access(channel, user[0], "NnmMAOV") and bot._has_channel_op(channel) \
            and modules._calm(channel, bot, "autoinvite"):
        actions.invite(bot, row[0], row[1])


def _may_hold_password(words):
    if len(words) < 2:
        return False
    return words[0] == "check" and words[1].startswith("#") or bool(_ALSO & {w.lstrip("/!.") for w in words[1:4]}) \
        or any(SequenceMatcher(None, words[0].lstrip("/!."), secret).ratio() >= 0.7 for secret in _SECRETS)


def _forward(state, bot, nick, ident, host, text):
    """A private message of somebody the bot does not know, for the channels with +forward."""
    channels = [c for c in list(bot.channels or []) if settings.get(bot, c, "forward")]
    words = text.split()
    if not channels or not words or text.startswith("\x01") or host.lower() in _SERVICES \
            or user_lists.ignored(bot, nick, f"{ident}@{host}"):
        return
    if words[0].startswith(config.char) or _may_hold_password([w.lower() for w in words]):
        return
    lhost = bot.get_hostname(nick, f"{ident}@{host}", 0)
    if bot.sql.sqlite_handle(bot.botId, nick, lhost) or bot.get_logged_in_user_by_host(lhost):
        return
    now = time.monotonic()
    state.forwarded = [t for t in state.forwarded if now - t < 20]
    if len(state.forwarded) < 5:
        state.forwarded.append(now)
        for channel in channels:
            bot.send_message(channel, f"[private] <{nick}> {_clean(text)}")


# ───────────────────────────── the commands ─────────────────────────────

@command(needs_channel=False, needs_args=True)
def cmd_nick(request):
    bot, new = request.bot, request.args[0]
    if len(request.args) != 1 or not NICK.fullmatch(new):
        return request.say(f"This is not a nick: {request.text[:60]}")
    longest = bot.supported.getFeature("NICKLEN") or 30
    if len(new) > longest:
        return request.say(f"A nick has at most {longest} characters on this server.")
    if new == bot.nickname:
        return request.say("This is my nick already.")
    state_of(bot).nick = new, request, time.monotonic()
    return bot.sendLine(f"NICK {new}")


def _set_away(bot, text):
    bot.sendLine(f"AWAY :{text}" if text else "AWAY")


@command(needs_channel=False)
def cmd_away(request):
    bot, text = request.bot, _clean(request.text)
    if not text:
        have = bot.sql.sqlite_bot_value(bot.botId, "away")
        return request.say(f"Away message: {config.away if have is None else have or 'none'}")
    if len(text.encode()) > 150:
        return request.say("The message is too long (at most 150 bytes).")
    text = "" if text.lower() == "off" else text
    bot.sql.sqlite_set_bot_value(bot.botId, "away", text)
    _set_away(bot, text)
    return request.say(f"✅ I am away: {text}" if text else "✅ I am not away any more.")


def _login_choices(words):
    """1-4 and password|host among the words of hello or botset: (kind or None, login or None, the rest)."""
    from core import user_login
    number = login = None
    rest = []
    for word in words:
        low = word.lower().lstrip("-")
        if low.isdigit() and int(low) in user_login.KINDS:
            number = int(low)
        elif low in ("password", "pass", "auth"):
            login = "password"
        elif low in ("host", "noauth", "nopass"):
            login = "host"
        else:
            rest.append(word)
    return number, login, rest


@command(needs_channel=False)
def cmd_botset(request):
    from core import user_login
    bot, args = request.bot, [a.lower() for a in request.args]
    kinds = " ; ".join(f"{n} {m}" for n, m in user_login.KINDS.items())
    if not args:
        return request.say(user_login.describe(bot), f"Host types: {kinds}",
                           f"Change: {config.char}botset hostmask <1-4> ; {config.char}botset login <password|host>")
    if args[0] in ("hostmask", "host", "mask") and len(args) > 1 and args[1].isdigit() \
            and int(args[1]) in user_login.KINDS:
        user_login.choose(bot, "hostmask", int(args[1]))
        extra = " Users saved so get access only while they are logged in to the network's service " \
                "(NickServ, X or Q) with an account of the same name." if args[1] == "4" else ""
        logger.info(f"hostmask set to {args[1]} by {request.handle}")
        return request.say(f"✅ New users are saved as {user_login.KINDS[int(args[1])]}.{extra} "
                           "Users added before keep their hosts.")
    if args[0] == "login" and len(args) > 1 and args[1] in user_login.MODES:
        user_login.choose(bot, "login", args[1])
        logger.info(f"login set to {args[1]} by {request.handle}")
        if args[1] == "host":
            return request.say("✅ Users are listened to as soon as their host fits, without a password. "
                               "Who has the same host has the same access: use it with hosts of type 2 or 3.")
        return request.say("✅ Users log in with their password (auth), or by themselves when I see them on a channel "
                           "from a saved host after they set a password.")
    return request.say(f"Usage: {config.char}botset [hostmask <1-4>|login <password|host>] ; host types: {kinds}")


@command(needs_args=True)
def cmd_purge(request):
    from core.commands import remove_channel
    bot, channel = request.bot, request.channel
    asked, key = state_of(bot).purge, (channel.lower(), request.user_id)
    if time.monotonic() - asked.pop(key, float("-inf")) > 60:
        asked[key] = time.monotonic()
        return request.say(f"I will leave {channel} and forget its users, settings and word lists. This cannot be undone. "
                           f"To confirm, give the same command again in the next minute: {config.char}purge {channel} <reason>")
    logger.info(f"{channel} purged by {request.handle}")
    feedback = request.feedback
    if str(feedback).lower() == channel.lower() and getattr(feedback, "way", "") in ("", "chan"):
        # the bot is not on that channel any more
        feedback = lang.speak(bot, channel, request.nick, request.nick, request.host)
    remove_channel(bot, channel, feedback, f"Purged by {request.handle}: {request.text[:150]}")
    return None


def change_setting(bot, user_id, name, value):
    """greet, autoinvite and noteexpire of myset. Returns the answer."""
    off = value.lower() in ("off", "reset")
    if name == "greet":
        text = _clean(value)
        if not off and len(text.encode()) > 200:
            return "The line is too long (at most 200 bytes)."
        bot.sql.sqlite_update_user_setting(bot.botId, user_id, name, None if off else text)
        return "✅ You have no greet line any more." if off else \
            f"✅ Your greet line: {text} ; it is shown when you join a channel with +greetline."
    if name == "autoinvite":
        if not off and value.lower() != "on":
            return "autoinvite is on or off."
        bot.sql.sqlite_update_user_setting(bot.botId, user_id, name, None if off else "1")
        return "✅ I do not invite you any more." if off else \
            "✅ When somebody kicks you from a channel where you have access, I invite you back."
    seconds = 0 if off else parse_time(value)
    if not off and (not seconds or seconds < 86400):
        return "noteexpire is a time such as 30d, at least 1d, or off."
    bot.sql.sqlite_update_user_setting(bot.botId, user_id, name, None if off else str(seconds))
    return "✅ Your notes are kept until you remove them." if off else \
        f"✅ Notes that you have read are removed when they are older than {show_time(seconds)}."


def made_invisible(bot, channel, on):
    """An invisible channel is also left out of the web statistics; afterwards they are as before."""
    name = f"invisible {channel.lower()}"
    before = bot.sql.sqlite_bot_value(bot.botId, name)
    if on and before is None:
        bot.sql.sqlite_set_bot_value(bot.botId, name, str(bot.sql.sqlite_public_stats(bot.botId, channel)))
        bot.sql.sqlite_set_public_stats(bot.botId, channel, 0)
    elif not on and before is not None:
        bot.sql.sqlite_set_public_stats(bot.botId, channel, int(before))
        bot.sql.sqlite_set_bot_value(bot.botId, name, None)
