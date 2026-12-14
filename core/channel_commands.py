"""
Channel commands with the names and syntax of BlackTools: settings, kicks, modes, topic, messages and
bans. Answers go only to the user who asked. core/commands.py finds these functions by their name.
"""
import copy
import re
import time
from fnmatch import fnmatchcase
from functools import wraps

from core import channel_actions as actions
from core import channel_settings as settings
from core import lang, links, user_lists
from core.ban_expiration_manager import make_ban, split_realname, user_forms
from core.channel_settings import BAN_COMMANDS, PROTECTIONS, SETTINGS, show_time
from core.environment_config import config
from core.help import reply, syntax_of, wrap

ALL_ACCESS = "NnmMAOVPB"
PAGE = 5


class Request:
    """One command of a user who may give it."""

    def __init__(self, bot, channel, feedback, nick, access, text):
        self.bot, self.channel, self.feedback, self.nick = bot, channel, feedback, nick
        self.handle, self.user_id = access["handle"], access["userId"]
        self.text, self.args = text, text.split()

    def say(self, *lines):
        reply(self.bot, self.feedback, self.nick, lines)

    def is_global(self):
        return bool(self.user_id) and self.bot.sql.sqlite_has_access_flags(self.bot.botId, self.user_id, "Nnm")

    def is_owner(self):
        return bool(self.user_id) and self.bot.sql.sqlite_has_access_flags(self.bot.botId, self.user_id, "Nn")

    def members(self):
        """(nick, ident, host, real name) of the users on the channel, without the bot."""
        return [(r[1], r[2] or "*", r[3] or "*", r[5] or "") for r in list(self.bot.channel_details)
                if r[0].lower() == self.channel.lower() and r[1].lower() != self.bot.nickname.lower()]

    def member(self, nick):
        return next((m for m in self.members() if m[0].lower() == nick.lower()), None)

    def access_of(self, nick, ident, host):
        """The flag of a user who has access here, or None. Such users are not kicked or banned."""
        lhost = self.bot.get_hostname(nick, f"{ident}@{host}", 0)
        info = self.bot.sql.sqlite_handle(self.bot.botId, nick, lhost)
        user_id = info[0] if info else self.bot.get_logged_in_user_by_host(lhost)
        if not user_id:
            return None
        for channel in (None, self.channel):
            for flag in ALL_ACCESS:
                if self.bot.sql.sqlite_has_access_flags(self.bot.botId, user_id, flag, channel):
                    return flag
        return None

    def can_act(self):
        if actions.can_act(self.bot, self.channel):
            return True
        self.say(f"I have no op on {self.channel}.")
        return False


def command(needs_channel=True, needs_args=False):
    """Check the access and the channel, then call the function with a Request."""
    def wrapper(function):
        name = function.__name__[4:]

        @wraps(function)
        def run(bot, channel, feedback, nick, host, msg):
            channel = links.target(bot, channel, name)
            if needs_channel and not channel.startswith("#"):  # in private
                lhost = bot.get_hostname(nick, host, 0)
                if bot.sql.sqlite_handle(bot.botId, nick, lhost) or bot.get_logged_in_user_by_host(lhost):
                    reply(bot, feedback, nick, [f"Say on which channel: {config.char}{name} #channel ..."])
                return
            flag_id = next(c["id"] for c in bot.commands if c["name"] == name)
            access = bot.check_command_access(channel, nick, host, flag_id, feedback)
            if not access:
                return
            joined = next((c for c in bot.channels or [] if c.lower() == channel.lower()), None)
            request = Request(bot, joined, feedback, nick, access, (msg or "").strip())
            request.host = host
            if needs_channel and not joined:
                request.say(f"I am not on {channel}.")
            elif needs_args and not request.args:
                request.say(f"Usage: {syntax_of(bot, name)} ; manual: {config.char}man {name}")
            else:
                function(request)
        return run
    return wrapper


# ───────────────────────────── settings ─────────────────────────────

def _setting(request, text):
    name = text.lstrip("+-").lower()
    if name in SETTINGS:
        return name
    near = [n for n in SETTINGS if name and name in n][:8]
    request.say(f"There is no setting \"{name[:40]}\"." + (f" Similar: {', '.join(near)}." if near else "")
                + f" All of them: {config.char}set")
    return None


def _shown(request, name):
    value = settings.get(request.bot, request.channel, name)
    if SETTINGS[name].kind == "flag":
        return "on" if value else "off"
    return str(value) if value != "" else "the normal value"


@command()
def cmd_set(request):
    if not request.args:
        flags = [n for n, s in SETTINGS.items() if s.kind == "flag"]
        of_modules = {n for names in settings.MODULES.values() for n in names}
        flags = [n for n in flags if n not in PROTECTIONS and n not in of_modules
                 and (n not in settings.OF_OWNERS or request.is_owner())]
        of_others = {*BAN_COMMANDS, *(p.prefix for p in PROTECTIONS.values())}
        own = [n for n in SETTINGS if SETTINGS[n].kind != "flag" and n.rsplit("-", 1)[0] not in of_others
               and n not in of_modules and SETTINGS[n].kind != "long"]
        request.say(f"Protections ({config.char}set +name or -name): {', '.join(PROTECTIONS)}",
                    f"On or off ({config.char}set +name or -name): {', '.join(flags)}",
                    f"Modules ({config.char}man <module> shows the settings): {', '.join(settings.MODULES)}",
                    f"With a value ({config.char}set name value): {', '.join(own)}",
                    f"For each of {', '.join(BAN_COMMANDS)}: <command>-reason, <command>-bantime, <command>-banmask",
                    f"Explained: {config.char}man <setting> ; what is set here: {config.char}show")
        return
    name = _setting(request, request.args[0])
    if not name:
        return
    flag = SETTINGS[name].kind == "flag"
    value = request.text.partition(" ")[2].strip()
    if flag:
        sign = request.args[0][0]
        if sign not in "+-":
            request.say(f"{name} is {_shown(request, name)}. Change it with {config.char}set +{name} or -{name}")
            return
        if not _may_change(request, name):
            return
        if name in ("xonly", "xtools") and sign == "+" and not (config.undernet_auth_enabled and request.bot.authenticated):
            request.say(f"I am not logged in to X, so {name} cannot work.")
            return
        if name == "chanlink":
            request.say(f"The bot's owners link channels: {config.char}link <#channel> <#channel>")
            return
        value = "1" if sign == "+" else "0"
        words = name in PROTECTIONS and PROTECTIONS[name].words
        if words and sign == "+" and not settings.words(request.bot, request.channel, words):
            settings.add_words(request.bot, request.channel, words, settings.START_WORDS[words], request.handle)
            request.say(f"It starts with the usual words: {config.char}{words} list")
    elif not value:
        request.say(f"{name} on {request.channel}: {_shown(request, name)}")
        return
    else:
        value, wrong = settings.parse_value(name, value)
        wrong = wrong or name == "backchan" and _wrong_backchan(request, value)
        if wrong:
            request.say(wrong)
            return
    settings.put(request.bot, request.channel, name, value, request.handle)
    _follow(request, name)
    request.say(f"✅ {name} on {request.channel}: {_shown(request, name)}")


def _follow(request, name):
    """What else changes with a setting."""
    if name == "invisible":
        from core.bot_commands import made_invisible  # it needs this file itself
        made_invisible(request.bot, request.channel, settings.get(request.bot, request.channel, name))
    elif name == lang.SETTING:  # answer in the new language
        request.feedback = lang.speak(request.bot, request.channel, request.feedback, request.nick, request.host)


def _may_change(request, name):
    if name not in settings.OF_OWNERS or request.is_owner():
        return True
    request.say(f"Only the bot's owners set {name}.")
    return False


def _wrong_backchan(request, value):
    bot = request.bot
    if value.lower() == request.channel.lower() or not any(c.lower() == value.lower() for c in bot.channels):
        return f"It must be another channel where I am, not {value[:60]}."
    if not bot.check_access(value, request.user_id, "NnmM"):
        return f"You must be manager on {value} too."
    other = links.main_of(bot, value)
    if other and other.lower() != request.channel.lower():
        return f"{value} is already the backchan of {other}."
    if links.main_of(bot, request.channel):
        return f"{request.channel} is a backchan itself."
    return None


@command(needs_args=True)
def cmd_unset(request):
    name = _setting(request, request.args[0])
    if name == "chanlink":
        request.say(f"The bot's owners do that: {config.char}link del {request.channel}")
    elif name and _may_change(request, name):
        settings.put(request.bot, request.channel, name, None)
        _follow(request, name)
        request.say(f"✅ {name} on {request.channel} is back to normal: {_shown(request, name)}")


@command()
def cmd_show(request):
    if request.args:
        name = _setting(request, request.args[0])
        if name:
            request.say(f"{name} on {request.channel}: {_shown(request, name)}")
        return
    changed = settings.changed(request.bot, request.channel)
    request.say(f"Set on {request.channel}: " + (" ; ".join(changed) or "nothing, everything is normal"))


def _word_command(words):
    """The command of a protection's word list."""
    flag = next(f for f, p in PROTECTIONS.items() if p.words == words)

    def run(request):
        bot, channel = request.bot, request.channel
        what, _, word = request.text.partition(" ")
        what, word = what.lower(), " ".join(word.split())
        have = settings.words(bot, channel, words)
        if what == "list":
            pages = max(1, -(-len(have) // 20))
            page = min(max(int(word) if word.isdigit() else 1, 1), pages)
            shown = [f"{n}: {w}" for n, (_, w) in enumerate(have, 1)][(page - 1) * 20:page * 20]
            state = "on" if settings.get(bot, channel, flag) else f"off ({config.char}set +{flag} turns it on)"
            request.say(f"{flag} on {channel} is {state} ; {len(have)} words ; page {page} of {pages}", *wrap(shown))
        elif what == "add" and word:
            if words != "badword" or not re.search(r".:[1-7]$", word):
                plain = word.lstrip("+")
            else:
                plain = word[:-2]
            if len(re.sub(r"[*?\s]", "", plain)) < 1 or len(word) > 100:
                request.say("The word is empty, covers everything or is longer than 100 characters.")
            elif any(w.lower() == word.lower() for _, w in have):
                request.say(f"{word} is already on the list.")
            elif len(have) >= 500:
                request.say("The list is full (500 words).")
            else:
                settings.add_words(bot, channel, words, [word], request.handle)
                request.say(f"✅ Added {'the exception ' if word[0] == '+' else ''}{word} ({len(have) + 1}) on {channel}.")
        elif what == "del" and word:
            found = next((x for x in have if x[1].lower() == word.lower()), None)
            if not found and word.isdigit() and 0 < int(word) <= len(have):
                found = have[int(word) - 1]
            if found:
                settings.remove_word(bot, found[0])
            request.say(f"✅ Removed {found[1]} from {channel}." if found else f"{word} is not on the list.")
        else:
            request.say(f"Usage: {syntax_of(bot, words)}")
    run.__name__ = f"cmd_{words}"
    run.__module__ = __name__
    return command(needs_args=True)(run)


for _name in settings.START_WORDS:
    globals()[f"cmd_{_name}"] = _word_command(_name)


# ───────────────────────────── users and channel ─────────────────────────────

def _find(request, target):
    """The users on the channel that a nick or mask means; says why when there is none to act on."""
    if re.search(r"[!@*?]", target):
        mask = _full_mask(target)
        if _too_wide(request, mask):
            return []
        found = _matching(request, make_ban(mask))
    else:
        one = request.member(target)
        if target.lower() == request.bot.nickname.lower():
            return []
        found = [one] if one else []
    if not found:
        request.say(f"{target} is not on {request.channel}.")
    for member in found:
        if request.access_of(*member[:3]):
            request.say(f"{member[0]} has access on {request.channel}, so I do not touch them.")
            return []
    return found


def _kick(request, setting):
    target, reason = request.args[0], request.text.partition(" ")[2].strip()
    if not request.can_act():
        return []
    found = _find(request, target)
    reason = reason or settings.get(request.bot, request.channel, setting)
    for member in found:
        actions.kick(request.bot, request.channel, member[0],
                     actions.reason(request.bot, request.channel, reason, request.handle))
    return found


@command(needs_args=True)
def cmd_k(request):
    _kick(request, "k-reason")


@command(needs_args=True)
def cmd_warn(request):
    for member in _kick(request, "warn-reason"):
        request.bot.send_notice(member[0], settings.get(request.bot, request.channel, "warn-message"))


def _toggle(request, mode, symbol):
    for nick in request.args or [request.nick]:
        row = next((r for r in list(request.bot.channel_details)
                    if r[0].lower() == request.channel.lower() and r[1].lower() == nick.lower()), None)
        if not row:
            request.say(f"{nick} is not on {request.channel}.")
        elif not request.bot._has_channel_op(request.channel):
            request.say(f"I have no op on {request.channel}.")
            return
        else:
            request.bot.set_mode(request.channel, symbol not in (row[4] or ""), mode, row[1])


@command()
def cmd_o(request):
    _toggle(request, "o", "@")


@command()
def cmd_v(request):
    _toggle(request, "v", "+")


@command()
def cmd_ho(request):
    _toggle(request, "h", "%")


@command(needs_args=True)
def cmd_mode(request):
    if not re.fullmatch(r"[+-][A-Za-z+-]*", request.args[0]):
        request.say(f"Modes start with + or -, such as {config.char}mode +mi")
    elif not request.bot._has_channel_op(request.channel):
        request.say(f"I have no op on {request.channel}.")
    else:
        request.bot.sendLine(f"MODE {request.channel} {' '.join(request.args)}")


@command(needs_args=True)
def cmd_t(request):
    if request.can_act():
        handle = settings.get(request.bot, request.channel, "showhandle")
        actions.topic(request.bot, request.channel, (f"({request.handle}) " if handle else "") + request.text)


@command(needs_args=True)
def cmd_i(request):
    nick = request.args[0]
    if request.member(nick):
        request.say(f"{nick} is already on {request.channel}.")
    elif not request.bot._has_channel_op(request.channel):
        request.say(f"I have no op on {request.channel}.")
    else:
        actions.invite(request.bot, request.channel, nick)
        request.say(f"Inviting {nick} to {request.channel}.")


# ───────────────────────────── messages ─────────────────────────────

@command(needs_args=True)
def cmd_act(request):
    request.bot.send_message(request.channel, f"\x01ACTION {request.text[:380]}\x01")


@command(needs_channel=False, needs_args=True)
def cmd_msg(request):
    nick, _, text = request.text.partition(" ")
    if not text.strip() or nick.startswith(("#", "&", "@", "$")):
        request.say(f"Usage: {syntax_of(request.bot, 'msg')}")
        return
    request.bot.send_message(nick, text.strip())
    request.say(f"Message sent to {nick}.")


@command(needs_channel=False, needs_args=True)
def cmd_omsg(request):
    everywhere = request.args[0].lower() == "all"
    text = request.text.partition(" ")[2].strip() if everywhere else request.text
    bot = request.bot
    channels = list(bot.channels) if everywhere else [request.channel] if request.channel else []
    channels = [c for c in channels if bot._has_channel_op(c)
                and (c == request.channel or bot.check_access(c, request.user_id, "NnmMAO"))]
    if not channels or not text:
        request.say(f"Usage: {syntax_of(bot, 'omsg')} (only where I have op)")
        return
    for channel in channels:
        bot.send_notice("@" + channel, f"({request.handle}) {text[:350]}")
    request.say(f"Sent to the ops of {', '.join(channels)}.")


@command(needs_channel=False, needs_args=True)
def cmd_broadcast(request):
    for channel in list(request.bot.channels):
        request.bot.send_message(channel, request.text)


# ───────────────────────────── bans ─────────────────────────────

def _full_mask(text):
    """nick!ident@host from what the user wrote: a mask, ident@host or a host."""
    mask, real = split_realname(text) if "@" in text else (text, None)
    if "!" not in mask:
        mask = "*!" + (mask if "@" in mask else f"*@{mask}")
    elif "@" not in mask:
        mask += "@*"
    return mask if real is None else f"{mask}:{real}"


def _build_mask(kind, nick, ident, host):
    ident = "*" + ident[1:] if ident.startswith("~") else ident  # ~ only says that ident did not answer
    return {1: f"*!*@{host}", 2: f"*!{ident}@{host}", 3: f"{nick}!{ident}@{host}",
            4: f"{nick}!*@*", 5: f"*!{ident}@*"}[kind]


def _matching(request, ban):
    out = []
    for member in request.members():
        forms = user_forms(*member[:3])
        if ban.matches(" ".join(forms).lower(), forms, member[3]):
            out.append(member)
    return out


def _too_wide(request, mask):
    mask, real = split_realname(mask)
    if len(re.sub(r"[^a-z0-9]", "", mask.lower())) >= 2 or real and len(re.sub(r"\W", "", real)) >= 2:
        return False
    request.say(f"The mask {mask} covers everybody.")
    return True


def _place_ban(request, name, mask, kind, seconds, reason, everywhere):
    """Ban here and on the linked channels, and tell the backchan. False when the ban was refused."""
    channel, bot = request.channel, request.bot
    if not _place_one(request, name, mask, kind, seconds, reason, everywhere):
        return False
    if everywhere:
        return True
    links.report(bot, channel, f"Ban: {mask} ; {show_time(seconds) if seconds else 'permanent'} ; {reason} ; by {request.handle}")
    also = []
    for other in links.linked(bot, channel) if name not in links.NOT_LINKED else ():
        there = copy.copy(request)
        there.channel, there.say = other, lambda *lines: None
        if _place_one(there, name, mask, kind, seconds, reason, False):
            also.append(other)
    if also:
        request.say(f"Also on the linked channels: {', '.join(also)}"[:380])
    return True


def _place_one(request, name, mask, kind, seconds, reason, everywhere):
    """Store the ban, set it on the channel (or on all of them) and kick the users it covers.

    Returns False when the ban was refused."""
    bot = request.bot
    try:
        ban = make_ban(mask, kind)
    except re.error as e:
        request.say(f"Wrong regex: {e}")
        return False
    if kind == "mask" and _too_wide(request, mask):
        return False
    for user, host in bot.sql.sqlite_access_hosts(bot.botId, None if everywhere else request.channel) or ():
        found = ban.host.search if kind == "regex" else ban.host.match
        if ban.real is None and found(host or ""):
            request.say(f"{mask} covers {user}, who has access.")
            return False

    where, covered = request.channel, {}
    for channel in list(bot.channels) if everywhere else [where]:
        request.channel = channel
        members = _matching(request, ban)
        guarded = next((m[0] for m in members if request.access_of(*m[:3])), None)
        if guarded:
            request.say(f"{mask} covers {guarded}, who has access on {channel}.")
            return False
        guarded = next((m[0] for m in members if user_lists.exempt(bot, channel, *m[:3])), None)
        if guarded:
            request.say(f"{mask} covers {guarded}, who is exempt from bans ({config.char}exempt list).")
            return False
        if len(members) > 2 and len(members) * 2 > len(request.members()):
            request.say(f"{mask} covers {len(members)} of the {len(request.members())} users on {channel}. "
                        "Use a narrower mask.")
            return False
        covered[channel] = members
    request.channel = where

    ban_id = bot.sql.sqlite_add_ban(
        botId=bot.botId, channel=None if everywhere else where, setter_userId=request.user_id,
        setter_nick=request.handle, ban_mask=mask, ban_type=kind, sticky=name == "stick", reason=reason,
        duration_seconds=seconds or None)
    if seconds:
        bot.ban_expiration_manager.on_ban_added(ban_id, int(time.time()) + seconds)

    for channel, members in covered.items():
        if not actions.can_act(bot, channel):
            continue  # set when the bot gets op and sees the user
        if kind == "mask":
            masks = {split_realname(mask)[0]}
        else:  # the server knows no regex
            masks = {_build_mask(2, *m[:3]) for m in members}
        for one in sorted(masks):
            actions.ban(bot, channel, one, reason, seconds)
        for member in members:
            actions.kick(bot, channel, member[0],
                         actions.reason(bot, channel, reason, request.handle, ban_id, seconds))
    kicked = sum(map(len, covered.values()))
    request.say(f"✅ Ban {ban_id} {'on all channels' if everywhere else 'on ' + where}: {mask} ; "
                f"{show_time(seconds) if seconds else 'permanent'} ; {reason}" + (f" ; {kicked} kicked" if kicked else ""))
    return True


def _ban_command(name):
    preset = BAN_COMMANDS[name]

    def run(request):
        bot, args = request.bot, request.args
        kind = "mask"
        if args[0].lower() == "-regex":
            kind, args = "regex", args[1:]
        if not args:
            request.say(f"Usage: {syntax_of(bot, name)}")
            return
        target, rest = args[0], args[1:]
        seconds = settings.parse_time(rest[0]) if rest else None
        rest = rest[1:] if seconds is not None else rest
        everywhere = bool(rest) and rest[0].lower() in ("global", "-g")
        rest = rest[1:] if everywhere else rest
        if everywhere and not request.is_global():
            request.say("Only the bot's owners and masters set global bans.")
            return
        channel = request.channel
        if not everywhere and not channel:
            request.say(f"Say on which channel: {config.char}{name} #channel ...")
            return
        if not everywhere and not request.can_act():
            return

        def own(setting):
            value = settings.get(bot, channel, f"{name}-{setting}") if channel else ""
            return value or (settings.get(bot, channel, f"general-{setting}") if channel else "")
        if seconds is None:
            seconds = settings.parse_time(own("bantime") or preset.time)
        mask_kind = int(own("banmask") or preset.mask)
        reason = " ".join(rest) or (settings.get(bot, channel, f"{name}-reason") if channel else preset.reason)

        def place(mask):
            _place_ban(request, name, mask, kind, seconds, reason, everywhere)

        if target.lower() == bot.nickname.lower():
            return
        member = request.member(target) if channel else None
        if kind == "regex":
            place(target[:300])
        elif member:
            if request.access_of(*member[:3]):
                request.say(f"{member[0]} has access, so I do not ban them.")
                return
            place(_build_mask(mask_kind, *member[:3]))
        elif re.search(r"[!@]", target) or name not in ("n", "id") and re.search(r"[*?.:]", target):
            place(_full_mask(target))
        elif name == "n":
            place(f"{target}!*@*")
        elif name == "id":
            place(f"*!{target}@*")
        else:
            def found(info):
                if info:
                    place(_build_mask(mask_kind, info["nick"], info["ident"] or "*", info["host"] or "*"))
                else:
                    request.say(f"{target} is not online.")
            bot.get_user_info_async(target, timeout=5.0).addCallback(found)

    run.__name__ = f"cmd_{name}"
    run.__module__ = __name__
    return command(needs_channel=False, needs_args=True)(run)


for _name in BAN_COMMANDS:
    globals()[f"cmd_{_name}"] = _ban_command(_name)


def _ban_rows(request):
    """The stored bans that are active here: (scope, id, mask, type, sticky, reason, set by, set at, expires)."""
    return [(r[0], r[1], r[6] or "", r[7], r[8], r[9] or "", r[5] or "?", r[10], r[12])
            for r in request.bot.sql.sqlite_get_active_bans_for_channel(request.bot.botId, request.channel)]


def _ban_line(row):
    scope, ban_id, mask, kind, sticky, reason, who, created, expires = row
    now = time.time()
    notes = [n for n, yes in (("global", scope == "GLOBAL"), ("regex", kind == "regex"), ("sticky", sticky)) if yes]
    return (f"{ban_id}{' (' + ', '.join(notes) + ')' if notes else ''} ; {mask} ; by {who} "
            f"{show_time(max(now - (created or now), 0))} ago ; "
            f"{'expires in ' + show_time(max(expires - now, 0)) if expires else 'permanent'} ; {reason[:120]}")


@command(needs_channel=False)
def cmd_banlist(request):
    args = [a.lower() for a in request.args]
    page = next((int(a) for a in args if a.isdigit()), 1)
    what = next((a for a in args if not a.isdigit()), "all")
    rows = _ban_rows(request)
    if what == "global" or not request.channel:
        rows = [r for r in rows if r[0] == "GLOBAL"]
    elif what == "regex":
        rows = [r for r in rows if r[3] == "regex"]
    elif what != "all":
        rows = [r for r in rows if r[6].lower() == what]
    rows.sort(key=lambda r: r[7] or 0, reverse=True)
    pages = max(1, -(-len(rows) // PAGE))
    page = min(max(page, 1), pages)
    request.say(f"Bans on {request.channel or 'all channels'}: {len(rows)} ; page {page} of {pages}",
                *map(_ban_line, rows[(page - 1) * PAGE:page * PAGE]))
    if page < pages:
        request.say(f"Next: {config.char}banlist {what} {page + 1}")


def _search(request, target, only_global, then):
    """Find the stored bans that an ID, a mask or a nick means, and pass them on."""
    rows = [r for r in _ban_rows(request) if r[0] == "GLOBAL" or not only_global]
    target_id = target[3:] if target.lower().startswith("id:") else target
    if target_id.isdigit():
        found = [r for r in rows if r[1] == int(target_id)]
        then([r for r in found if r[0] == "LOCAL"] or found)
        return
    if re.search(r"[!@*?.:]", target):
        wanted = target.lower()
        then([r for r in rows if wanted in (r[2].lower(), split_realname(r[2])[0].lower())
              or fnmatchcase(r[2].lower(), wanted.replace("[", "[[]"))])
        return

    def covering(member):
        if not member:
            then([r for r in rows if r[2].lower().startswith(target.lower() + "!")])
            return
        forms = user_forms(*member[:3])
        text = " ".join(forms).lower()
        then([r for r in rows if make_ban(r[2], r[3]).matches(text, forms, member[3])])
    member = request.member(target) if request.channel else None
    if member:
        covering(member)
    else:
        request.bot.get_user_info_async(target, timeout=5.0).addCallback(
            lambda i: covering(i and (i["nick"], i["ident"] or "*", i["host"] or "*", i["realname"] or "")))


def _scope(request):
    """The target without "global" / "-g", and whether only global bans are meant."""
    words = [w for w in request.args if w.lower() not in ("global", "-g", "--global")]
    return " ".join(words), len(words) < len(request.args)


@command(needs_channel=False, needs_args=True)
def cmd_sb(request):
    target, only_global = _scope(request)

    def show(rows):
        request.say(f"Bans for {target}: {len(rows)}" + (f", the first {PAGE}" if len(rows) > PAGE else ""),
                    *map(_ban_line, rows[:PAGE]))
    if target:
        _search(request, target, only_global, show)


def _remove_linked(request, rows):
    """The same bans on the linked channels."""
    bot, done = request.bot, 0
    same = {(r[2].lower(), r[3]) for r in rows}
    for other in links.linked(bot, request.channel) if same else ():
        there = copy.copy(request)
        there.channel = other
        for row in _ban_rows(there):
            if row[0] == "LOCAL" and (row[2].lower(), row[3]) in same:
                bot.sql.sqlite_remove_ban_by_id(row[1], local=True)
                if row[3] != "regex" and actions.can_act(bot, other):
                    actions.unban(bot, other, split_realname(row[2])[0])
                done += 1
    return done


@command(needs_channel=False, needs_args=True)
def cmd_ub(request):
    bot = request.bot
    target, only_global = _scope(request)
    if not target:
        return
    if not re.sub(r"[*?!@.]", "", target) and not bot.check_access(request.channel or "", request.user_id, "NnmM"):
        request.say("Only a manager removes all bans at once.")
        return

    def remove(rows):
        local = [r for r in rows if r[0] == "LOCAL"]
        everywhere = [r for r in rows if r[0] == "GLOBAL"]
        refused = everywhere and not request.is_global()
        if refused:
            everywhere = []
        for row in local + everywhere:
            bot.sql.sqlite_remove_ban_by_id(row[1], local=row[0] == "LOCAL")
            for channel in [request.channel] if row[0] == "LOCAL" else list(bot.channels):
                if row[3] != "regex" and actions.can_act(bot, channel):
                    actions.unban(bot, channel, split_realname(row[2])[0])
        done = len(local) + len(everywhere)
        done += _remove_linked(request, local)
        if request.channel and not only_global and actions.can_act(bot, request.channel):
            removed = {split_realname(r[2])[0].lower() for r in rows}
            info = next((i for c, i in bot.channel_info.items() if c.lower() == request.channel.lower()), {})
            for ban in list(info.get("bans") or []):  # set on the channel by somebody else
                mask = ban.get("mask") or ""
                if mask.lower() not in removed and fnmatchcase(mask.lower(), target.lower().replace("[", "[[]")):
                    actions.unban(bot, request.channel, mask)
                    done += 1
        request.say(f"✅ Removed {done} ban(s) for {target}." if done else f"No ban found for {target}.")
        if refused:
            request.say("A global ban matches too; only the bot's owners and masters remove those.")
    _search(request, target, only_global, remove)


cmd_unban = cmd_ub
