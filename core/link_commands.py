"""
Commands that concern several channels or the commands themselves: cp, link, enable, disable, and those of
securemode. core/commands.py finds these functions by their name.
"""
import time

from core import channel_settings as settings
from core import links, undernet_tools, user_lists
from core.channel_commands import command
from core.channel_settings import START_WORDS
from core.environment_config import config
from core.help import wrap
from core.module_commands import _exceptions, _known_command, _switch, _usage

# settings that belong to one channel and are never copied
_OWN = {"backchan", "chanlink", "kickcount", "joincount", *settings.OF_OWNERS}


def _joined(bot, name):
    return next((c for c in list(bot.channels or []) if c.lower() == name.lower()), None)


# ───────────────────────────── cp ─────────────────────────────

def _copy_settings(request, source, target):
    bot, done, kept = request.bot, 0, 0
    for name, value in list(settings._of_channel(bot, source).items()):
        if name in _OWN or name not in settings.SETTINGS:
            continue
        if settings.is_set(bot, target, name):
            kept += settings._of_channel(bot, target)[name] != value
        else:
            settings.put(bot, target, name, value, request.handle)
            done += 1
    return f"{done} settings" + (f" ({kept} with another value there were kept)" if kept else "")


def _copy_words(request, source, target, lists):
    bot, done = request.bot, 0
    for name in lists:
        have = {w.lower() for _, w in settings.words(bot, target, name)}
        new = [w for _, w in settings.words(bot, source, name) if w.lower() not in have]
        settings.add_words(bot, target, name, new, request.handle)
        done += len(new)
    return f"{done} entries"


def _copy_bans(request, source, target):
    bot, done, now = request.bot, 0, int(time.time())

    def local(channel):
        return [r for r in bot.sql.sqlite_get_active_bans_for_channel(bot.botId, channel) if r[0] == "LOCAL"]
    have = {(r[6].lower(), r[7]) for r in local(target)}
    for row in local(source):
        if (row[6].lower(), row[7]) in have:
            continue
        left = int(row[12]) - now if row[12] else None
        if left is not None and left <= 0:
            continue
        ban_id = bot.sql.sqlite_add_ban(
            botId=bot.botId, channel=target, setter_userId=row[4], setter_nick=row[5], ban_mask=row[6],
            ban_type=row[7], sticky=bool(row[8]), reason=row[9], duration_seconds=left)
        if left:
            bot.ban_expiration_manager.on_ban_added(ban_id, now + left)
        done += 1
    return f"{done} bans (they count from the next join)" if done else "0 bans"


@command(needs_channel=False, needs_args=True)
def cmd_cp(request):
    bot, args = request.bot, request.args
    if len(args) != 3 or args[0].lower() not in ("userlist", "banlist", "badchans", "words", "settings"):
        return _usage(request, "cp")
    what, source = args[0].lower(), _joined(bot, args[1])
    targets = list(bot.channels) if args[2].lower() == "all" else [_joined(bot, args[2])]
    if not source or None in targets:
        return request.say(f"I am not on {args[1] if not source else args[2]}.")
    targets = [t for t in targets if t != source]
    if not targets:
        return request.say("The two channels are the same.")
    for target in targets:
        if what == "settings":
            done = _copy_settings(request, source, target)
        elif what == "badchans":
            done = _copy_words(request, source, target, ["badchan"])
        elif what == "words":
            done = _copy_words(request, source, target, START_WORDS)
        elif what == "banlist":
            done = _copy_bans(request, source, target)
        else:
            done = f"{bot.sql.sqlite_copy_access(bot.botId, source, target, request.handle)} users"
        request.say(f"✅ Copied from {source} to {target}: {done}.")
    return None


# ───────────────────────────── link ─────────────────────────────

@command(needs_channel=False, needs_args=True)
def cmd_link(request):
    bot, what = request.bot, request.args[0].lower()

    def have():
        return [c for c in bot.channels if settings.get(bot, c, "chanlink")]

    if what == "list":
        return request.say("Linked channels, which share their bans: " + (", ".join(have()) or "none"))
    if what == "reset":
        for channel in have():
            settings.put(bot, channel, "chanlink", None)
        return request.say("✅ No channel is linked any more.")
    names = request.args[1:] if what == "del" else list(bot.channels) if what == "all" else request.args
    if what.startswith("#") and request.channel:  # of "link #a #b" the bot took #a for the channel of the command
        names = [request.channel] + names
    if not names or any(n[0] not in "#&" for n in names):
        return _usage(request, "link")
    missing = [n for n in names if not _joined(bot, n)]
    if missing:
        return request.say(f"I am not on {', '.join(missing)[:200]}.")
    for name in names:
        settings.put(bot, _joined(bot, name), "chanlink", None if what == "del" else "1", request.handle)
    return request.say("✅ Linked channels: " + (", ".join(have()) or "none")
                       + (" ; one channel alone shares nothing" if len(have()) == 1 else ""))


# ───────────────────────────── enable and disable ─────────────────────────────

def _level(request):
    return user_lists.rank(request.bot, request.user_id, request.channel)


def _rule(request):
    """(command or all, user or None, global) of enable and disable, or None when it was wrong."""
    bot, args = request.bot, [a for a in request.args if a.lower() != "global"]
    everywhere = len(args) < len(request.args)
    if not args or len(args) > 2:
        return _usage(request, "disable")
    name = args[0].lower().removeprefix(config.char)
    plugins = getattr(bot, "plugin_manager", None)
    if name != "all" and not _known_command(bot, name):
        return request.say(f"There is no command {name[:30]}.")
    if name != "all" and not bot.valid_command(name) and plugins:
        name = plugins.resolve_command_name(name)
    if name in links.ALWAYS:
        return request.say(f"{config.char}{name} always works.")
    user = None
    if len(args) == 2:
        user = bot.sql.sqlite_user_named(bot.botId, args[1])
        if not user:
            return request.say(f"I know no user {args[1][:40]}.")
        if everywhere:
            return request.say("global is for a command, not for one user.")
        if user_lists.rank(bot, user[0], request.channel) >= _level(request):
            return request.say(f"{user[1]} has the same level as you or a higher one.")
    if everywhere and not request.is_global():
        return request.say("Only the bot's owners and masters do this on all channels.")
    return name, user, everywhere


def _rules_shown(request):
    bot = request.bot
    rules = [f"{name}" + (f" for {bot.sql.sqlite_username(bot.botId, int(who)) or '?'}" if who != "*" else "")
             for _, name, who, _ in links.disabled(bot, request.channel)]
    request.say(*(wrap(rules, f"Turned off on {request.channel}: ") or [f"No command is turned off on {request.channel}."]))


@command(needs_args=True)
def cmd_disable(request):
    if request.args[0].lower() == "list":
        return _rules_shown(request)
    rule = _rule(request)
    if not rule:
        return None
    bot, (name, user, everywhere) = request.bot, rule
    who = str(user[0]) if user else "*"
    level = user_lists.RANKS[_level(request)]
    for channel in list(bot.channels) if everywhere else [request.channel]:
        if not any(r[1:3] == (name, who) for r in links.disabled(bot, channel)):
            settings.add_words(bot, channel, "disabled", [f"{name} {who} {level}"], request.handle)
    return request.say(f"✅ {config.char if name != 'all' else ''}{name} is turned off "
                       f"{'on all channels' if everywhere else 'on ' + request.channel}"
                       + (f" for {user[1]}" if user else "") + ". Users with a higher level than yours may still use it.")


@command(needs_args=True)
def cmd_enable(request):
    rule = _rule(request)
    if not rule:
        return None
    bot, (name, user, everywhere) = request.bot, rule
    who, done, above = str(user[0]) if user else "*", 0, 0
    for channel in list(bot.channels) if everywhere else [request.channel]:
        level = user_lists.rank(bot, request.user_id, channel)
        for word_id, what, whom, by in links.disabled(bot, channel):
            if (name == "all" or what == name) and (whom == who or name == "all" and not user):
                if user_lists.RANKS.index(by) > level:
                    above += 1
                else:
                    settings.remove_word(bot, word_id)
                    done += 1
    if above:
        return request.say("It was turned off by somebody with a higher level than yours.")
    if not done:
        return request.say(f"{name} was not turned off like that. See {config.char}disable list")
    return request.say(f"✅ {config.char if name != 'all' else ''}{name} works again "
                       f"{'on all channels' if everywhere else 'on ' + request.channel}" + (f" for {user[1]}." if user else "."))


# ───────────────────────────── securemode ─────────────────────────────

@command(needs_args=True)
def cmd_securemode(request):
    if _switch(request, "securemode", "securemode"):
        if request.args[0].lower() == "on" and not undernet_tools.defended(request.bot, request.channel):
            request.say(f"It works while the channel has the modes +D and +m: {config.char}mode +Dm")
    elif not _exceptions(request, "securemode", "securemode", "securemode"):
        _usage(request, "securemode")


@command()
def cmd_check(request):
    if len(request.args) != 1:
        return
    right = undernet_tools.check(request.bot, request.channel, request.nick, request.host, request.args[0])
    if right is not None:
        request.say(f"Thank you. You can write on {request.channel} now." if right else "This is not the code.")
