"""
User commands with the names and syntax of BlackTools: hosts, names, suspended access, automatic op
and voice, ignored users and users exempt from bans. core/commands.py finds these functions by name.
"""
import re
import time

from core import channel_settings as settings
from core import user_lists as lists
from core.ban_expiration_manager import mask_to_regex, user_forms
from core.channel_commands import _build_mask, _full_mask, command
from core.channel_settings import show_time
from core.environment_config import config
from core.help import syntax_of, wrap

DEFAULT_TIMES = {"suspend": "2d", "ignore": "6h", "exempt": "0"}
PAGE = 5


def _usage(request, name):
    request.say(f"Usage: {syntax_of(request.bot, name)} ; manual: {config.char}man {name}")


def _until(expires):
    return f"for {show_time(max(expires - time.time(), 1))} more" if expires else "until it is removed"


def _user(request, name):
    """(id, name) of a user: by the user's name, or by the nick of somebody on the channel."""
    bot = request.bot
    found = bot.sql.sqlite_user_named(bot.botId, name)
    if not found:
        member = request.member(name)
        if member:
            found = bot.sql.sqlite_handle(bot.botId, member[0], f"{member[1]}@{member[2]}")
    if not found:
        request.say(f"I know no user {name[:40]}. The users: {config.char}userlist")
    return found


def _account(request, name, own=False):
    """As _user, when the caller may change the whole account."""
    found = _user(request, name)
    if not found or own and found[0] == request.user_id or lists.above(request.bot, request.user_id, found[0]):
        return found
    request.say(f"You cannot change {found[1]}: they have the same level as you or a higher one, here or on another channel.")
    return None


def _time_and_reason(words, name):
    """[time] [global] [reason] -> (seconds, global, reason)"""
    seconds = settings.parse_time(words[0]) if words else None
    words = words[1:] if seconds is not None else words
    everywhere = bool(words) and words[0].lower() in ("global", "-g")
    words = words[1:] if everywhere else words
    return settings.parse_time(DEFAULT_TIMES[name]) if seconds is None else seconds, everywhere, " ".join(words)[:200]


# ───────────────────────────── hosts and names ─────────────────────────────

def _host_problem(request, mask, user_id):
    """Who matches a host is logged in without a password, so it must mean one person."""
    bot = request.bot
    nick, _, rest = mask.partition("!")
    ident, _, host = rest.partition("@")
    if re.search(r"[*?]", host):
        fixed = host.lstrip("*?.")
        if len(re.sub(r"[*?~]", "", ident)) < 2 or "." not in fixed.strip(".") or len(re.sub(r"[*?.:]", "", fixed)) < 4:
            return "Too many people could match it. Give the full host, or the ident with a part of the host: *!ident@*.isp.net"
        if host.lower().endswith("undernet.org"):
            return "Anybody can have a host like that on Undernet. Give the full host."
    elif len(host) < 4:
        return "That host is not complete."
    pattern = mask_to_regex(mask)
    for other_id, name, theirs in bot.sql.sqlite_all_user_hosts(bot.botId):
        if other_id != user_id and (pattern.match(theirs) or mask_to_regex(theirs).match(mask)):
            return f"It overlaps with {theirs} of {name}."
    return None


def _forget_logins(bot, user_id, mask=None):
    """Users the bot remembers by host are looked up again; those at a removed host are logged out."""
    bot.user_cache.clear()
    login = bot.logged_in_users.get(user_id)
    if mask and login:
        host = mask_to_regex(mask.rpartition("@")[2])
        login["hosts"] = [h for h in login["hosts"] if not host.match(h.rpartition("@")[2])]


@command(needs_args=True)
def cmd_addhost(request):
    bot = request.bot
    if len(request.args) != 2:
        return _usage(request, "addhost")
    user = _account(request, request.args[0], own=True)
    if not user:
        return None
    mask = _full_mask(request.args[1])
    member = request.member(request.args[1])
    if member:
        mask = _build_mask(1 if member[2].lower().endswith(".users.undernet.org") else 2, *member[:3])
    elif not re.search(r"[.:@]", request.args[1]):
        return request.say(f"{request.args[1][:40]} is not a host and is not on {request.channel}.")
    problem = _host_problem(request, mask, user[0])
    if problem:
        return request.say(f"{mask} was not added. {problem}")
    if bot.sql.sqlite_check_user_host_exists(bot.botId, user[0], mask):
        return request.say(f"{user[1]} already has {mask}.")
    bot.sql.sqlite_add_user_host(bot.botId, user[0], mask)
    _forget_logins(bot, user[0])
    return request.say(f"✅ Added the host {mask} to {user[1]}.")


@command(needs_args=True)
def cmd_delhost(request):
    bot = request.bot
    user = _account(request, request.args[0], own=True)
    if not user:
        return None
    hosts = bot.sql.sqlite_get_user_hosts(bot.botId, user[0])
    if len(request.args) == 1:
        return request.say(*wrap([f"{n}: {h}" for n, h in enumerate(hosts, 1)] or ["none"], f"Hosts of {user[1]}: "))
    text = request.args[1]
    mask = next((h for h in hosts if h.lower() in (text.lower(), _full_mask(text).lower())), None)
    if not mask and text.isdigit() and 0 < int(text) <= len(hosts):
        mask = hosts[int(text) - 1]
    if not mask:
        return request.say(f"{user[1]} does not have {text[:80]}. The list: {config.char}delhost {user[1]}")
    bot.sql.sqlite_remove_user_host(bot.botId, user[0], mask)
    _forget_logins(bot, user[0], mask)
    return request.say(f"✅ Removed the host {mask} from {user[1]}."
                       + ("" if len(hosts) > 1 else " It was the last one; they log in with auth <user> <password>."))


@command(needs_args=True)
def cmd_chuser(request):
    bot = request.bot
    if len(request.args) != 2:
        return _usage(request, "chuser")
    user, name = _account(request, request.args[0], own=True), request.args[1]
    if not user:
        return None
    if not re.fullmatch(r"[A-Za-z\[\]\\`_^{|}][\w\[\]\\`^{|}-]{0,29}", name, re.ASCII):
        return request.say("A name has at most 30 characters, those allowed in a nick.")
    other = bot.sql.sqlite_user_named(bot.botId, name)
    if other and other[0] != user[0]:
        return request.say(f"There is already a user {other[1]}.")
    bot.sql.sqlite_rename_user(bot.botId, user[0], name)
    return request.say(f"✅ {user[1]} is now {name}. They log in with auth {name} <password>.")


# ───────────────────────────── suspended access ─────────────────────────────

def _suspend_scope(request, user):
    """The channel of the suspension (None: everywhere), or False when the caller may not."""
    bot = request.bot
    channel = None if lists.rank(bot, user[0]) >= 0 else request.channel
    if lists.rank(bot, request.user_id, channel) <= lists.rank(bot, user[0], channel):
        request.say(f"You cannot do this to {user[1]}: they have the same level as you or a higher one.")
        return False
    return channel


@command(needs_args=True)
def cmd_suspend(request):
    bot = request.bot
    if request.args[0].lower() == "list":
        rows = bot.sql.sqlite_suspended(bot.botId, None, request.channel)
        return request.say(f"Suspended on {request.channel}: {len(rows)}", *[
            f"{r[0]}{'' if r[1] else ' (everywhere)'} ; by {r[2]} ; {_until(r[3])}" + (f" ; {r[4]}" if r[4] else "")
            for r in rows[:15]])
    user = _user(request, request.args[0])
    if not user:
        return None
    if lists.rank(bot, user[0], request.channel) < 0:
        return request.say(f"{user[1]} has no access on {request.channel}.")
    channel = _suspend_scope(request, user)
    if channel is False:
        return None
    if bot.sql.sqlite_suspended(bot.botId, user[0], request.channel):
        return request.say(f"{user[1]} is already suspended. {config.char}unsuspend {user[1]} gives the access back.")
    seconds, _, reason = _time_and_reason(request.args[1:], "suspend")
    expires = int(time.time()) + seconds if seconds else 0
    bot.sql.sqlite_suspend(bot.botId, user[0], channel, request.handle,
                           lists.rank(bot, request.user_id, channel), expires, reason)
    return request.say(f"✅ The access of {user[1]} {'on ' + channel if channel else 'on all channels'} is suspended "
                       + (f"for {show_time(seconds)}" if seconds else "until you give it back")
                       + f" ; {config.char}unsuspend {user[1]} gives it back")


@command(needs_args=True)
def cmd_unsuspend(request):
    bot = request.bot
    user = _user(request, request.args[0])
    if not user:
        return None
    rows = bot.sql.sqlite_suspended(bot.botId, user[0], request.channel)
    if not rows:
        return request.say(f"{user[1]} is not suspended on {request.channel}.")
    channel = _suspend_scope(request, user)
    if channel is False:
        return None
    if any(r[5] > lists.rank(bot, request.user_id, channel) for r in rows):
        return request.say(f"{user[1]} was suspended by somebody with a higher level than yours.")
    bot.sql.sqlite_unsuspend(bot.botId, user[0], request.channel)
    return request.say(f"✅ {user[1]} has their access back.")


@command(needs_args=True)
def cmd_us(request):
    cmd_unsuspend.__wrapped__(request)


# ───────────────────────────── automatic op and voice ─────────────────────────────

@command(needs_args=True)
def cmd_auto(request):
    bot, args = request.bot, request.args
    if args[0].lower() == "list":
        rows = bot.sql.sqlite_automodes_of(bot.botId, request.channel)
        everybody = [n for n in ("autoop", "autovoice") if settings.get(bot, request.channel, n)]
        return request.say(*wrap([f"{name} +{mode}{'' if channel else ' (all channels)'}" for name, mode, channel in rows]
                                 + [f"everybody: {n}" for n in everybody] or ["nobody"], f"Automatic on {request.channel}: "))
    match = re.fullmatch(r"([+-])([ov])", args[0].lower())
    if not match or len(args) > 3 or len(args) == 3 and args[2].lower() not in ("global", "-g"):
        return _usage(request, "auto")
    sign, mode = match.groups()
    user = _user(request, args[1]) if len(args) > 1 else (request.user_id, request.handle)
    if not user:
        return None
    channel = None if len(args) == 3 else request.channel
    mine, theirs = lists.rank(bot, request.user_id, channel), lists.rank(bot, user[0], channel)
    myself = user[0] == request.user_id
    if theirs < 0:
        return request.say(f"{user[1]} has no access {'on ' + channel if channel else 'on all channels'}.")
    if not myself and (mine <= theirs or mine < lists.RANKS.index("A")):
        return request.say(f"You cannot change this for {user[1]}.")
    if sign == "+" and mode == "o" and myself and mine < lists.RANKS.index("O"):
        return request.say("You need the level op for that.")
    had = bot.sql.sqlite_set_automode(bot.botId, user[0], channel, mode, sign == "+", request.handle)
    what = f"{'op' if mode == 'o' else 'voice'} for {user[1]} {'on ' + channel if channel else 'on all channels'}"
    if sign == "-" and not had:
        return request.say(f"There was no automatic {what}.")
    return request.say(f"✅ Automatic {what}: {'on' if sign == '+' else 'off'}."
                       + (" They get it on joining, once the bot recognizes their host." if sign == "+" else ""))


# ───────────────────────────── ignores and exempts ─────────────────────────────

def _mask_of(request, text):
    member = request.member(text)
    if member:
        return _build_mask(1, *member[:3])
    if re.search(r"[!@.:*]", text):
        return _full_mask(text)
    request.say(f"{text[:40]} is not on {request.channel}. Give a mask, such as *!*@host")
    return None


def _show_list(request, title, rows, page):
    pages = max(1, -(-len(rows) // PAGE))
    page = min(max(int(page) if page.isdigit() else 1, 1), pages)
    request.say(f"{title}: {len(rows)} ; page {page} of {pages}", *[
        f"{row[0]} ; {row[1]}{' ; ' + (row[2] or 'all channels') if title.startswith('Exempt') else ''} ; "
        f"by {row[3] or 'the bot'} ; {_until(row[5])}" + (f" ; {row[6]}" if row[6] else "")
        for row in rows[(page - 1) * PAGE:page * PAGE]])


def _pick(rows, text):
    wanted = (text.lower(), _full_mask(text).lower())
    return next((r for r in rows if str(r[0]) == text or r[1].lower() in wanted), None)


@command(needs_args=True)
def cmd_ignore(request):
    bot, args = request.bot, request.args
    what, rows = args[0].lower(), lists.ignores(bot)
    if what == "list":
        return _show_list(request, "Ignored", rows, args[1] if len(args) > 1 else "")
    if what not in ("add", "del") or len(args) < 2:
        return _usage(request, "ignore")
    if what == "del":
        found = _pick(rows, args[1])
        if not found:
            return request.say(f"{args[1][:80]} is not on the list.")
        bot.sql.sqlite_remove_ignore(bot.botId, found[0])
        return request.say(f"✅ I listen to {found[1]} again.")
    mask = _mask_of(request, args[1])
    if not mask:
        return None
    pattern = mask_to_regex(mask)
    for _, name, host in bot.sql.sqlite_all_user_hosts(bot.botId, only_access=True):
        if pattern.match(host) or mask_to_regex(host).match(mask):
            return request.say(f"{mask} covers {name}, who has access.")
    for nick, ident, host, _ in request.members():
        if any(pattern.match(f) for f in user_forms(nick, ident, host)) and request.access_of(nick, ident, host):
            return request.say(f"{mask} covers {nick}, who has access.")
    if any(r[1].lower() == mask.lower() for r in rows):
        return request.say(f"{mask} is already ignored.")
    seconds, _, reason = _time_and_reason(args[2:], "ignore")
    bot.sql.sqlite_put_ignore(bot.botId, mask, seconds, reason, request.handle)
    return request.say(f"✅ I ignore the commands of {mask} "
                       + (f"for {show_time(seconds)}." if seconds else "until you remove it."))


@command(needs_args=True)
def cmd_exempt(request):
    bot, args = request.bot, request.args
    what, rows = args[0].lower(), lists.exempts(bot, request.channel)
    if what == "list":
        return _show_list(request, f"Exempt from bans on {request.channel}", rows, args[-1] if len(args) > 1 else "")
    if what not in ("add", "del") or len(args) < 2:
        return _usage(request, "exempt")
    if what == "del":
        found = _pick(rows, args[1])
        if not found:
            return request.say(f"{args[1][:80]} is not on the list.")
        if not found[2] and not request.is_global():
            return request.say("Only the bot's owners and masters change what counts on all channels.")
        bot.sql.sqlite_remove_exempt(bot.botId, found[0])
        return request.say(f"✅ {found[1]} is no longer exempt.")
    mask = _mask_of(request, args[1])
    if not mask:
        return None
    seconds, everywhere, reason = _time_and_reason(args[2:], "exempt")
    if everywhere and not request.is_global():
        return request.say("Only the bot's owners and masters change what counts on all channels.")
    channel = None if everywhere else request.channel
    if any(r[1].lower() == mask.lower() and r[2] == channel for r in rows):
        return request.say(f"{mask} is already exempt.")
    bot.sql.sqlite_put_exempt(bot.botId, channel, mask, seconds, reason, request.handle)
    return request.say(f"✅ {mask} is exempt from bans and protections {'on ' + channel if channel else 'on all channels'}"
                       + (f" for {show_time(seconds)}." if seconds else "."))
