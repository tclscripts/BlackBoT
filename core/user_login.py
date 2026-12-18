"""
How the bot knows its users: the kind of host it saves for them, and whether they need a password.

Kinds of host, for the users that are added:
  1  *!*@host           without the ident
  2  *!ident@host       with the ident (the usual one)
  3  nick!ident@host    with the nick too
  4  nick!*@*           by the nick, from anywhere, only while the user is logged in to the network's
                        service with an account of that name (NickServ, X on Undernet, Q on QuakeNet)

Login:
  password   a user is listened to after auth with a password, or by itself when the bot sees them on a channel
             from a saved host and they have a password (as before)
  host       a user is listened to as soon as the host fits, without a password

The owner chooses both with botset; until then the .env of the bot decides (BLACKBOT_DEFAULT_HOSTNAME,
BLACKBOT_LOGIN_MODE). A host of kind 4 always waits for the service: the bot asks the server with WHOIS and
gives the command again when the answer comes.
"""
import time

from core.environment_config import config
from core.log import get_logger

logger = get_logger("user_login")

KINDS = {1: "*!*@host", 2: "*!ident@host", 3: "nick!ident@host", 4: "nick!*@* (logged in to the service)"}
MODES = ("password", "host")
KNOWN_FOR = 600  # seconds an answer of WHOIS is trusted, unless the user changes nick or quits
ASK_EVERY = 60  # seconds between two WHOIS for the same nick
WAIT_FOR = 30  # seconds a command waits for the answer

# kept when this file is loaded again
_states = globals().get("_states") or {}


class State:
    def __init__(self):
        self.accounts = {}  # nick (lower) -> (account (lower) or "", when)
        self.asked = {}  # nick (lower) -> when WHOIS was sent
        self.found = {}  # nick (lower) -> account seen in the WHOIS that is going on
        self.waiting = {}  # nick (lower) -> (when, the line to give again)


def state_of(bot):
    return _states.setdefault(bot.botId, State())


# ───────────────────────────── choices ─────────────────────────────

def kind(bot):
    """The kind of host for new users: the owner's choice, else the .env."""
    value = _value(bot, "hostmask")
    try:
        number = int(value) if value is not None else int(getattr(config, "default_hostname", 2) or 2)
    except (TypeError, ValueError):
        number = 2
    return number if number in KINDS else 2


def mode(bot):
    value = _value(bot, "login") or str(getattr(config, "login_mode", "password") or "password").lower()
    return value if value in MODES else "password"


def _value(bot, name):
    try:
        return bot.sql.sqlite_bot_value(bot.botId, name)
    except Exception:
        return None


def choose(bot, name, value):
    bot.sql.sqlite_set_bot_value(bot.botId, name, str(value))


def key_kind(bot):
    """The kind used to remember who is logged in. Kind 4 has no host, so the host is taken with the ident."""
    number = kind(bot)
    return 2 if number == 4 else number


def mask_for(bot, nick, ident, host, number=None):
    """The host saved for a new user."""
    number = number or kind(bot)
    if number == 4:
        return f"{nick}!*@*"
    return bot.get_hostname(nick, f"{ident}@{host}", number)


def is_account_mask(mask):
    """nick!*@*: a nick without wildcards, from anywhere."""
    nick, _, rest = (mask or "").partition("!")
    return rest == "*@*" and bool(nick) and not any(c in nick for c in "*?")


# ───────────────────────────── accounts ─────────────────────────────

def account_of(bot, nick):
    """The account the nick is logged in with (lower case), "" when none, None when not known yet."""
    found = state_of(bot).accounts.get(nick.lower())
    if found and time.monotonic() - found[1] < KNOWN_FOR:
        return found[0]
    return None


def ask(bot, nick, line=None):
    """Ask the server who the nick is logged in as; the line is given again when the answer comes."""
    state, key, now = state_of(bot), nick.lower(), time.monotonic()
    if line is not None:
        state.waiting[key] = (now, line)
    if now - state.asked.get(key, float("-inf")) >= ASK_EVERY:
        state.asked[key] = now
        state.found.pop(key, None)
        bot.sendLine(f"WHOIS {nick}")


def forget(bot, nick):
    state = state_of(bot)
    for table in (state.accounts, state.asked, state.found):
        table.pop(nick.lower(), None)


def after_line(bot, command, prefix, params):
    """Answers of WHOIS, and who changed nick or quit."""
    if command in ("330", "RPL_WHOISACCOUNT") and len(params) > 2:
        state_of(bot).found[params[1].lower()] = params[2].lower()  # "is logged in as" (NickServ, X, Q)
    elif command in ("307", "RPL_WHOISREGNICK") and len(params) > 1:
        state_of(bot).found.setdefault(params[1].lower(), params[1].lower())  # "has identified for this nick"
    elif command in ("318", "RPL_ENDOFWHOIS") and len(params) > 1:
        _answered(bot, params[1])
    elif command in ("NICK", "QUIT") and prefix:
        forget(bot, prefix.split("!")[0])
        if command == "NICK" and params:
            forget(bot, params[0])


def _answered(bot, nick):
    state, key = state_of(bot), nick.lower()
    if key not in state.asked:
        return  # not asked by this module
    account = state.found.pop(key, "")
    state.accounts[key] = (account, time.monotonic())
    waiting = state.waiting.pop(key, None)
    if waiting and account and time.monotonic() - waiting[0] < WAIT_FOR:
        user, channel, message = waiting[1]
        logger.info(f"{nick} is logged in as {account}: giving the command again")
        bot.privmsg(user, channel, message)
    elif waiting:
        logger.info(f"{nick} is not logged in to the service: no access by nick")


# ───────────────────────────── who is it ─────────────────────────────

def find(bot, nick, host, line=None):
    """
    The user that a nick and its ident@host belong to: (userId, handle, how), with how "host" or "account".
    None when nobody; "wait" when only a nick!*@* fits and the service must say first (the line waits).
    """
    lhost = bot.get_hostname(nick, host, 0)
    info = bot.sql.sqlite_handle(bot.botId, nick, lhost)
    if info:
        return info[0], info[1], "host"
    by_nick = bot.sql.sqlite_account_users(bot.botId, nick)
    if not by_nick:
        return None
    account = account_of(bot, nick)
    if account is None:
        ask(bot, nick, line)
        return "wait"
    for user_id, handle in by_nick:
        if account and account in (nick.lower(), handle.lower()):
            return user_id, handle, "account"
    return None


def trusted_without_password(bot, how):
    """Who is listened to at once: the nick of a service account, or any user when login is by host."""
    return how == "account" or (how == "host" and mode(bot) == "host")


def log_in(bot, user_id, nick, lhost):
    users = bot.logged_in_users
    if user_id not in users:
        users[user_id] = {"hosts": [], "nick": nick, "nicks": set()}
    if lhost not in users[user_id]["hosts"]:
        users[user_id]["hosts"].append(lhost)
        logger.info(f"{nick} is logged in from {lhost} without a password")
    users[user_id]["nick"] = nick
    try:
        bot._start_worker("logged_users", target=bot._check_logged_users_loop, global_singleton=True)
    except Exception as e:
        logger.debug(f"logged_users worker: {e}")


def describe(bot):
    number, how = kind(bot), mode(bot)
    login = "with a password (auth)" if how == "password" else "by host, without a password"
    return f"New users are saved as {KINDS[number]} (type {number}); users log in {login}."
