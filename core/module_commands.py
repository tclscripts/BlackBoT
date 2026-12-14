"""
The commands of the channel modules, with the names and syntax of BlackTools. What the modules do by
themselves is in core/channel_modules.py. core/commands.py finds these functions by their name.
"""
import json
import re
import time

from core import channel_actions as actions
from core import channel_modules as modules
from core import channel_settings as settings
from core import lang, user_lists
from core.channel_commands import _build_mask, _full_mask, _too_wide, command
from core.channel_settings import show_time
from core.environment_config import config
from core.help import syntax_of, wrap

PAGE = 10
MAX_ENTRIES = 200


def _usage(request, name):
    request.say(f"Usage: {syntax_of(request.bot, name)} ; manual: {config.char}man {name}")


def _switch(request, flag, title):
    """on / off. True when that was the command."""
    word = request.args[0].lower()
    if word not in ("on", "off"):
        return False
    settings.put(request.bot, request.channel, flag, "1" if word == "on" else "0", request.handle)
    request.say(f"✅ {title} on {request.channel}: {word}")
    return True


def _state_word(request, flag, title):
    on = settings.get(request.bot, request.channel, flag)
    return f"{title} on {request.channel} is {'on' if on else f'off ({config.char}set +{flag} turns it on)'}"


def _rest(request, words=1):
    return (request.text.split(None, words) + [""])[words] if len(request.args) > words else ""


def _entries(request, name, head, page=""):
    """Show a stored list, with the numbers that del takes."""
    have = settings.words(request.bot, request.channel, name)
    pages = max(1, -(-len(have) // PAGE))
    page = min(max(int(page) if page.isdigit() else 1, 1), pages)
    shown = [f"{n}: {w}" for n, (_, w) in enumerate(have, 1)][(page - 1) * PAGE:page * PAGE]
    request.say(f"{head} ; {len(have)} on the list ; page {page} of {pages}", *wrap(shown))


def _remove(request, name, text):
    have = settings.words(request.bot, request.channel, name)
    found = next((w for w in have if text.lower() in (w[1].lower(), w[1].split(" ")[0].lower())), None)
    if not found and text.isdigit() and 0 < int(text) <= len(have):
        found = have[int(text) - 1]
    if found:
        settings.remove_word(request.bot, found[0])
    request.say(f"✅ Removed {found[1][:200]} from {request.channel}." if found else f"{text[:80]} is not on the list.")


def _add(request, name, entry, key=None):
    """Store an entry; `key` is what may be on the list only once."""
    have = settings.words(request.bot, request.channel, name)
    key = (key or entry).lower()
    if any(key in (w.lower(), w.split(" ")[0].lower()) for _, w in have):
        request.say(f"{key[:100]} is already on the list.")
    elif len(have) >= MAX_ENTRIES:
        request.say(f"The list is full ({MAX_ENTRIES}).")
    else:
        settings.add_words(request.bot, request.channel, name, [entry], request.handle)
        request.say(f"✅ Added {entry[:300]} ({len(have) + 1}) on {request.channel}.")


def _mask(request, text):
    """The mask of a nick on the channel, or the mask that was written."""
    member = request.member(text)
    if member:
        return _build_mask(1, *member[:3])
    if not re.search(r"[!@.:*]", text):
        request.say(f"{text[:40]} is not on {request.channel}. Give a mask, such as *!*@host")
        return None
    mask = _full_mask(text)
    return None if _too_wide(request, mask) else mask


def _exceptions(request, name, title, flag):
    """add / del / list of the users a module leaves alone. True when that was the command."""
    what, target = request.args[0].lower(), _rest(request)
    if what == "list":
        _entries(request, name, f"{_state_word(request, flag, title)} ; exceptions", target)
    elif what == "del" and target:
        _remove(request, name, target)
    elif what == "add" and target:
        mask = _mask(request, target.split()[0])
        if mask:
            _add(request, name, mask)
    else:
        return False
    return True


# ───────────────────────────── limit, topic, greet, leave, anunt ─────────────────────────────

@command(needs_args=True)
def cmd_limit(request):
    bot, channel, args = request.bot, request.channel, request.args
    state = modules.state_of(bot)
    if _switch(request, "limit", "limit"):
        if args[0].lower() == "on":
            modules.set_limit(state, bot, channel)
        elif bot._has_channel_op(channel):
            bot.sendLine(f"MODE {channel} -l")
        return None
    number = args[1] if args[0].lower() == "set" and len(args) == 2 else args[0] if len(args) == 1 else ""
    value, wrong = settings.parse_value("limit-default", number)
    if wrong:
        return request.say(wrong) if number.isdigit() else _usage(request, "limit")
    settings.put(bot, channel, "limit-default", value, request.handle)
    request.say(f"✅ {value} free places on {channel}" + (
        "." if settings.get(bot, channel, "limit") else f". The limit is off: {config.char}limit on"))
    if settings.get(bot, channel, "limit"):
        modules.set_limit(state, bot, channel)
    return None


@command()
def cmd_topic(request):
    bot, channel = request.bot, request.channel
    what = request.args[0].lower() if request.args else ""
    if what in ("unset", "reset"):
        settings.put(bot, channel, "topic-text", None)
        return request.say(f"✅ The stored topic of {channel} was removed. The channel keeps the topic it has.")
    if what != "set":
        if what:
            return _usage(request, "topic")
        return request.say(f"{_state_word(request, 'autotopic', 'autotopic')} ; stored topic: "
                           f"{modules.stored_topic(bot, channel) or 'none'}")
    info = next((i for c, i in bot.channel_info.items() if c.lower() == channel.lower()), {})
    given = _rest(request)
    text = given or info.get("topic") or ""
    if not text:
        return request.say("The channel has no topic. Write one: " + syntax_of(bot, "topic"))
    value, wrong = settings.parse_value("topic-text", text)
    if wrong:
        return request.say(wrong)
    settings.put(bot, channel, "topic-text", value, request.handle)
    if given and not actions.can_act(bot, channel):
        return request.say(f"✅ Stored topic of {channel}: {value} ; I cannot set it now, because I have no op. "
                           f"When I have op: {config.char}r")
    if given:
        modules.put_topic(bot, channel)
    return request.say(f"✅ Stored topic of {channel}: {value}" + (
        "" if settings.get(bot, channel, "autotopic") else f" ; {config.char}set +autotopic brings it back when it is changed"))


@command()
def cmd_r(request):
    if not modules.stored_topic(request.bot, request.channel):
        request.say(f"There is no stored topic. Store one: {config.char}topic set <text>")
    elif request.can_act():
        modules.put_topic(request.bot, request.channel, always=True)


def _message_command(name):
    """greet and leave."""
    def run(request):
        bot, channel = request.bot, request.channel
        what = request.args[0].lower() if request.args else ""
        text = settings.get(bot, channel, f"{name}-message")
        if not what:
            return request.say(f"{_state_word(request, name, name)} ; message: {text or 'none'}")
        if what == "on" and not text:
            return request.say(f"Write the message first: {config.char}{name} set <message>")
        if _switch(request, name, name):
            return None
        if what in ("unset", "reset"):
            settings.put(bot, channel, f"{name}-message", None)
            return request.say(f"✅ The message of {name} on {channel} was removed.")
        if what not in ("set", "add") or not _rest(request):
            return _usage(request, name)
        value, wrong = settings.parse_value(f"{name}-message", _rest(request))
        if wrong:
            return request.say(wrong)
        settings.put(bot, channel, f"{name}-message", value, request.handle)
        return request.say(f"✅ Message of {name} on {channel}: {value}" + (
            "" if settings.get(bot, channel, name) else f" ; it is off: {config.char}{name} on"))
    run.__name__ = f"cmd_{name}"
    run.__module__ = __name__
    return command()(run)


cmd_greet, cmd_leave = _message_command("greet"), _message_command("leave")


@command(needs_args=True)
def cmd_anunt(request):
    what, text = request.args[0].lower(), _rest(request)
    if _switch(request, "anunt", "anunt"):
        return None
    if what == "list":
        return _entries(request, "anunt", _state_word(request, "anunt", "anunt"), text)
    if what == "del" and text:
        return _remove(request, "anunt", text)
    if what != "add" or not text:
        return _usage(request, "anunt")
    if len(text.encode()) > 400:
        return request.say("The message is too long (at most 400 bytes).")
    have = settings.words(request.bot, request.channel, "anunt")
    if len(have) >= MAX_ENTRIES:
        return request.say(f"The list is full ({MAX_ENTRIES}).")
    settings.add_words(request.bot, request.channel, "anunt", [text], request.handle)
    return request.say(f"✅ Message {len(have) + 1} added on {request.channel}." + (
        "" if settings.get(request.bot, request.channel, "anunt") else f" They are off: {config.char}anunt on"))


# ───────────────────────────── clonescan, badchan, idle, private, gag ─────────────────────────────

@command()
def cmd_clonescan(request):
    if request.args:
        if not _switch(request, "clonescan", "clonescan") and not _exceptions(request, "clonescan", "clonescan", "clonescan"):
            _usage(request, "clonescan")
        return
    if not request.can_act():
        return
    found = modules.scan_clones(request.bot, request.channel)
    request.say(*[f"{len(rows)} clones from {host}: {', '.join(r[1] for r in rows)}"[:380] for host, rows in found.items()]
                or [f"No clones on {request.channel}."])


@command(needs_args=True)
def cmd_badchan(request):
    bot, what = request.bot, request.args[0].lower()
    words = request.text.split()[1:]
    everywhere = "global" in [w.lower() for w in words]
    words = [w for w in words if w.lower() != "global"]
    if _switch(request, "antibadchan", "badchan"):
        return None
    if what == "list":
        return _entries(request, "badchan", _state_word(request, "antibadchan", "badchan"), words[0] if words else "")
    if what not in ("add", "del", "regex") or not words:
        return _usage(request, "badchan")
    if everywhere and not request.is_global():
        return request.say("Only the bot's owners and masters change the lists of all channels.")
    entry, reason = words[0], " ".join(words[1:])[:200]
    where = request.channel
    if what == "del":
        if everywhere and entry.isdigit():
            return request.say("Write the channel instead of its number: the lists differ.")
    elif what == "regex":
        try:
            re.compile(entry)
        except re.error as e:
            return request.say(f"Wrong regex: {e}")
        if len(entry) > 100 or modules.protections.regex_matches(entry, "#"):
            return request.say("This regex is too long or covers every channel.")
        entry = f"regex:{entry}"
    elif not re.fullmatch(r"\+?[#&][^\s,]{1,60}", entry) or not re.sub(r"[+#&*?]", "", entry):
        return request.say("It must be a channel, such as #channel, #bad* or +#exception.")
    elif entry[0] != "+" and modules.bad_channel([entry], list(bot.channels)):
        return request.say("I am on such a channel myself.")
    for channel in list(bot.channels) if everywhere else [where]:
        request.channel = channel
        if what == "del":
            _remove(request, "badchan", entry)
        else:
            _add(request, "badchan", f"{entry} {reason}".strip(), entry)
    request.channel = where
    return None


_IDLE = {"o": ("idleop", "idleopmax", "op"), "v": ("idlevoice", "idlevoicemax", "voice"),
         "ho": ("idlehalfop", "idlehalfopmax", "halfop"), "b": ("idleban", "idlebanmax", "ban")}


@command()
def cmd_idle(request):
    bot, channel = request.bot, request.channel
    if not request.args:
        return request.say(f"idle on {channel}: " + " ; ".join(
            f"{name} {'after ' + show_time(settings.seconds(bot, channel, most)) if settings.get(bot, channel, flag) else 'off'}"
            for flag, most, name in _IDLE.values()))
    found = re.fullmatch(r"([+-])(o|v|ho|b)", request.args[0].lower())
    if found:
        flag, most, name = _IDLE[found.group(2)]
        on = found.group(1) == "+"
        settings.put(bot, channel, flag, "1" if on else "0", request.handle)
        return request.say(f"✅ {flag} on {channel}: " + (
            f"on, {name} after {show_time(settings.seconds(bot, channel, most))} ({config.char}set {most} changes it)" if on else "off"))
    if not _exceptions(request, "idle", "idle", "idleop"):
        _usage(request, "idle")
    return None


@command(needs_args=True)
def cmd_private(request):
    if not _switch(request, "private", "private") and not _exceptions(request, "private", "private", "private"):
        _usage(request, "private")


@command(needs_args=True)
def cmd_gag(request):
    bot, channel = request.bot, request.channel
    if request.args[0].lower() == "list":
        have = modules.gags(bot, channel)
        return request.say(f"Gagged on {channel}: {len(have)}", *wrap(
            [f"{nick} {mask} {'for ' + show_time(max(until - time.time(), 1)) + ' more' if until else 'for ever'}"
             for _, until, mask, nick, _ in have]))
    if not bot._has_channel_op(channel):
        return request.say(f"I have no op on {channel}.")
    member = request.member(request.args[0])
    if not member:
        return request.say(f"{request.args[0][:40]} is not on {channel}.")
    if request.access_of(*member[:3]) or user_lists.exempt(bot, channel, *member[:3]):
        return request.say(f"{member[0]} has access or is exempt, so I do not gag them.")
    row = next(r for r in modules.rows_of(bot, channel) if r[1].lower() == member[0].lower())
    if "@" in (row[4] or ""):
        return request.say(f"{member[0]} has op: a ban does not silence them.")
    if modules.gagged(bot, channel, *member[:3]):
        return request.say(f"{member[0]} is already gagged.")
    words = request.args[1:]
    seconds = settings.parse_time(words[0]) if words else None
    words = words[1:] if seconds is not None else words
    seconds = settings.seconds(bot, channel, "gag-bantime") if seconds is None else seconds
    reason = " ".join(words)[:200] or settings.get(bot, channel, "gag-reason")
    mask = _build_mask(int(settings.get(bot, channel, "gag-banmask")), *member[:3])
    if any(request.access_of(*m[:3]) for m in request.members() if modules._covers([mask], *m[:3])):
        return request.say(f"{mask} covers a user who has access.")
    until = int(time.time()) + seconds if seconds else 0
    settings.add_words(bot, channel, "gag", [f"{until} {mask} {member[0]} {reason}"], request.handle)
    bot.sendLine(f"MODE {channel} +b {mask}")
    for sign, letter in (("+", "v"), ("%", "h")):
        if sign in (row[4] or ""):
            bot.set_mode(channel, False, letter, member[0])
    how_long = f"for {show_time(seconds)}" if seconds else "until somebody allows it again"
    bot.send_notice(member[0], lang.tell(bot, channel, f"You cannot write on {channel} {how_long}: {reason}."))
    return request.say(f"✅ {member[0]} cannot write on {channel} {how_long}.")


@command(needs_args=True)
def cmd_ungag(request):
    bot, channel, text = request.bot, request.channel, request.args[0].lower()
    member = request.member(text)
    found = next((g for g in modules.gags(bot, channel) if text in (g[2].lower(), g[3].lower())), None) \
        or member and modules.gagged(bot, channel, *member[:3])
    if not found:
        return request.say(f"{request.args[0][:60]} is not gagged on {channel}.")
    modules.ungag(bot, channel, found)
    return request.say(f"✅ {found[3]} can write again on {channel}.")


@command()
def cmd_voiceme(request):
    bot, channel = request.bot, request.channel
    member = request.member(request.nick)
    if not settings.get(bot, channel, "voiceme") or not member or not bot._has_channel_op(channel):
        return
    row = next(r for r in modules.rows_of(bot, channel) if r[1].lower() == member[0].lower())
    if any(sign in (row[4] or "") for sign in "+@%"):
        request.say(f"You can already write on {channel}.")
    elif modules.gagged(bot, channel, *member[:3]):
        request.say(f"You cannot have voice on {channel} now.")
    elif settings.get(bot, channel, "onlyonmode") and "m" not in modules.modes_of(bot, channel):
        request.say(f"{channel} is not moderated: everybody can write.")
    elif not settings.get(bot, channel, "nologged") and not member[2].lower().endswith(".users.undernet.org"):
        request.say("Log in to X first and hide your host: /mode <your nick> +x")
    else:
        bot.set_mode(channel, True, "v", member[0])


# ───────────────────────────── votes ─────────────────────────────

def _caller(request, flags=None):
    """The logged in user who gave the command, when they have one of the flags here."""
    bot = request.bot
    lhost = bot.get_hostname(request.nick, request.host, 0)
    user = bot.sql.sqlite_handle(bot.botId, request.nick, lhost)
    user_id = user[0] if user else bot.get_logged_in_user_by_host(lhost)
    if not user_id or not bot.is_logged_in(user_id, lhost):
        return None
    if flags and not bot.check_access(request.channel, user_id, flags):
        return None
    return user_id


def _vote_end(text):
    """Seconds since 1970 of "25/12/26 20:00", or of a time from now such as 2d."""
    seconds = settings.parse_time(text)
    if seconds:
        return int(time.time()) + seconds
    for form in ("%d/%m/%y %H:%M", "%d/%m/%Y %H:%M"):
        try:
            return int(time.mktime(time.strptime(text, form)))
        except (ValueError, OverflowError):
            continue
    return None


def _vote_line(vote):
    number, name, options, only_access, who, ends, closed = vote
    over = closed or ends and ends < time.time()
    return (f"{number}: {name} ; by {who} ; {'ended' if over else 'open'}"
            + (f" for {show_time(ends - time.time())} more" if ends and not over else "")
            + (" ; only users with access" if only_access else ""))


@command(needs_args=True)
def cmd_vote(request):
    bot, channel, args = request.bot, request.channel, request.args
    what = args[0].lower()
    manager = _caller(request, "NnmMA")
    if not settings.get(bot, channel, "vote") and not (manager and what in ("on", "off")):
        return request.say(f"Votes are off on {channel}." + (f" {config.char}vote on" if manager else ""))
    if what in ("on", "off", "add", "del", "end", "time"):
        if not manager:
            return request.say("Only admins do that.")
        if _switch(request, "vote", "vote"):
            return None
    if what == "add":
        return _vote_add(request)
    votes = {v[0]: v for v in bot.sql.sqlite_votes(bot.botId, channel)}
    if what == "list" and len(args) == 1:
        shown = sorted(votes.values(), key=lambda v: -v[0])[:PAGE]
        return request.say(f"Votes on {channel}: {len(votes)}", *map(_vote_line, shown))
    number = args[1] if what in ("list", "del", "end", "time") and len(args) > 1 else args[0]
    vote = votes.get(int(number)) if number.isdigit() else None
    if not vote:
        return request.say(f"There is no vote {number[:20]} on {channel}. See {config.char}vote list") \
            if number.isdigit() else _usage(request, "vote")
    options = json.loads(vote[2])
    cast = bot.sql.sqlite_vote_choices(vote[0])  # (who, letter, when)
    if what == "del":
        bot.sql.sqlite_remove_vote(vote[0])
        return request.say(f"✅ Vote {vote[0]} was removed.")
    if what == "end":
        bot.sql.sqlite_change_vote(vote[0], vote[5], True)
        return request.say(f"✅ Vote {vote[0]} has ended.", _vote_result(options, cast))
    if what == "time":
        ends = _vote_end(_rest(request, 2))
        if not ends or ends < time.time():
            return request.say("The end looks like 25/12/26 20:00, or 2d from now.")
        bot.sql.sqlite_change_vote(vote[0], ends, False)
        return request.say(f"✅ Vote {vote[0]} ends in {show_time(ends - time.time())}.")
    if what == "list":
        if not manager:
            return request.say("Only admins see who voted.")
        return request.say(f"Vote {vote[0]}, {len(cast)} votes:", *wrap([f"{who} {letter}" for who, letter, _ in cast[:100]]))
    if len(args) == 1:
        return request.say(_vote_line(vote), *wrap([f"{chr(65 + n)} = {o}" for n, o in enumerate(options)]),
                           _vote_result(options, cast), f"To vote: {config.char}vote {vote[0]} <letter>")
    letter = args[1].upper()
    if vote[6] or vote[5] and vote[5] < time.time():
        return request.say(f"Vote {vote[0]} has ended.")
    if len(letter) != 1 or not 0 <= ord(letter) - 65 < len(options):
        return request.say("The options are: " + ", ".join(f"{chr(65 + n)} = {o}" for n, o in enumerate(options))[:350])
    if not _caller(request) and not request.member(request.nick):
        return request.say(f"Only users on {channel} vote.")
    user_id = _caller(request)
    if vote[3] and not _caller(request, "NnmMAOV"):
        return request.say("Only users with access vote here.")
    host = request.host.rpartition("@")[2].lower()
    if not bot.sql.sqlite_cast_vote(vote[0], request.nick, f"user {user_id}" if user_id else host, host, letter):
        return request.say("You have already voted.")
    return request.say(f"✅ Your vote for {vote[1]}: {letter} = {options[ord(letter) - 65]}")


def _vote_result(options, cast):
    counts = [sum(letter == chr(65 + n) for _, letter, _ in cast) for n in range(len(options))]
    return ("Votes: " + ", ".join(f"{o} {c}" for o, c in zip(options, counts)) + f" ; {len(cast)} in all")[:380]


def _vote_add(request):
    bot, channel = request.bot, request.channel
    parts = re.split(r"\s+-(option|time|type)\s+", " " + _rest(request))
    name, options, ends, only_access = parts[0].strip(), [], 0, False
    for key, value in zip(parts[1::2], parts[2::2]):
        value = value.strip()
        if key == "option" and value:
            options.append(value)
        elif key == "type":
            only_access = value == "1"
        elif key == "time":
            ends = _vote_end(value)
            if not ends or ends < time.time():
                return request.say("The end looks like 25/12/26 20:00, or 2d from now.")
    if not name or not 2 <= len(options) <= 10:
        return request.say(f"Usage: {config.char}vote add <question> -option <one> -option <two> ... [-time 2d] [-type 1] "
                           "(2 to 10 options; type 1: only users with access)")
    if len(name.encode()) > 150 or sum(len(o.encode()) for o in options) > 250:
        return request.say("The question or the options are too long.")
    number = bot.sql.sqlite_add_vote(bot.botId, channel, name, json.dumps(options), only_access, request.nick, ends)
    request.say(f"✅ Vote {number} on {channel}: {name} ; "
                + ", ".join(f"{chr(65 + n)} = {o}" for n, o in enumerate(options)),
                f"To vote: {config.char}vote {number} <letter>")
    return None


# ───────────────────────────── notes ─────────────────────────────

@command(needs_channel=False, needs_args=True)
def cmd_note(request):
    bot, args, what = request.bot, request.args, request.args[0].lower()
    me = _caller(request)
    if not me:
        return request.say("Notes are for users who are logged in to the bot.")
    sql = bot.sql
    notes = sql.sqlite_notes(bot.botId, me)  # (id, from, text, added, read), the oldest first
    if what == "send" and len(args) > 2:
        sender = sql.sqlite_username(bot.botId, me) or request.nick
        text, known, unknown = _rest(request, 2)[:400], [], []
        for name in args[1].split(",")[:10]:
            user = sql.sqlite_user_named(bot.botId, name)
            (known if user else unknown).append(user or name)
        for user_id, _ in known:
            if len(sql.sqlite_notes(bot.botId, user_id)) >= 50:
                request.say("Their inbox is full.")
                continue
            sql.sqlite_add_note(bot.botId, user_id, sender, text)
            nick = (bot.logged_in_users.get(user_id) or {}).get("nick") if user_id in bot.logged_in_users else None
            if nick and user_id != me and any(r[1].lower() == nick.lower() for r in list(bot.channel_details)):
                bot.send_notice(nick, lang.tell(bot, request.channel, f"New note from {sender}: {config.char}note inbox", user_id))
        return request.say((f"✅ Note sent to {', '.join(u[1] for u in known)}." if known else "The note was not sent.")
                           + (f" I know no user {', '.join(unknown)[:80]}." if unknown else ""))
    if what in ("inbox", "list"):
        if not notes:
            return request.say("You have no notes.")
        shown = list(enumerate(notes, 1))[::-1][:PAGE]
        return request.say(
            f"{len(notes)} note(s), {sum(not n[4] for n in notes)} unread. Read one: {config.char}note read <number>",
            *[f"{number}: from {n[1]}, {show_time(max(time.time() - n[3], 0))} ago{'' if n[4] else ' (unread)'}: {n[2][:60]}"
              for number, n in shown])
    number = args[1] if len(args) == 2 else ""
    if what == "del" and number.lower() == "all":
        sql.sqlite_remove_notes(bot.botId, me, [n[0] for n in notes])
        return request.say("✅ All your notes were removed.")
    if what not in ("read", "del") or not number.isdigit():
        return _usage(request, "note")
    if not 0 < int(number) <= len(notes):
        return request.say(f"You have no note {number[:10]}.")
    note = notes[int(number) - 1]
    if what == "del":
        sql.sqlite_remove_notes(bot.botId, me, [note[0]])
        return request.say(f"✅ Note {number} was removed. The ones after it have new numbers.")
    sql.sqlite_read_note(bot.botId, note[0])
    return request.say(f"From {note[1]}, {show_time(max(time.time() - note[3], 0))} ago:", *modules.fill(note[2]))


# ───────────────────────────── aliases ─────────────────────────────

def _known_command(bot, name):
    plugins = getattr(bot, "plugin_manager", None)
    return bot.valid_command(name) or bool(plugins and plugins.get_command(plugins.resolve_command_name(name)))


@command(needs_channel=False, needs_args=True)
def cmd_alias(request):
    bot, args, what = request.bot, request.args, request.args[0].lower()
    me = _caller(request)
    if not me:
        return request.say("Aliases are for users who are logged in to the bot.")
    mine = bot.sql.sqlite_aliases(bot.botId).get(me, {})
    if what == "list":
        return request.say(*wrap([f"{n} = {c}" for n, c in sorted(mine.items())], "Your aliases: ") or ["You have no aliases."])
    name = args[1].lower().lstrip(config.char) if len(args) > 1 else ""
    if what == "del" and name:
        if name not in mine:
            return request.say(f"You have no alias {name[:30]}.")
        bot.sql.sqlite_set_alias(bot.botId, me, name, None)
        return request.say(f"✅ The alias {name} was removed.")
    if what != "add" or len(args) < 3:
        return _usage(request, "alias")
    commands = [c.strip().lstrip(config.char).strip() for c in _rest(request, 2).split("|")]
    if not re.fullmatch(r"[a-z0-9_-]{1,20}", name):
        return request.say("The name has letters and digits, at most 20.")
    if _known_command(bot, name):
        return request.say(f"{config.char}{name} is already a command.")
    wrong = next((c for c in commands if not c or not _known_command(bot, c.split()[0].lower())), None)
    if wrong is not None:
        return request.say(f"\"{wrong[:40]}\" does not start with a command of the bot.")
    if len(commands) > 5 or len(_rest(request, 2)) > 400 or len(mine) >= 50 and name not in mine:
        return request.say("At most 5 commands in an alias, 400 characters and 50 aliases.")
    bot.sql.sqlite_set_alias(bot.botId, me, name, " | ".join(commands))
    return request.say(f"✅ {config.char}{name} = {' | '.join(commands)}")


def run_alias(bot, prefix, user, params):
    """A message that starts with the user's own command: its commands are given in their name, with their access."""
    words, target = params[-1].split(), params[0]
    if not words:
        return
    if words[0].startswith(config.char):
        words[0] = words[0][len(config.char):]
    elif words[0].lower() == bot.nickname.lower() and len(words) > 1:
        words = words[1:]
    elif target.startswith("#"):
        return
    name = words[0].lower()
    aliases = bot.sql.sqlite_aliases(bot.botId)
    if not any(name in mine for mine in aliases.values()) or _known_command(bot, name):
        return
    nick, ident, host = user
    lhost = bot.get_hostname(nick, f"{ident}@{host}", 0)
    found = bot.sql.sqlite_handle(bot.botId, nick, lhost)
    user_id = found[0] if found else bot.get_logged_in_user_by_host(lhost)
    commands = aliases.get(user_id, {}).get(name)
    if not commands or not bot.is_logged_in(user_id, lhost):
        return
    given = words[1:]
    for one in commands.split(" | "):
        line = re.sub(r"%(\d)%", lambda m: given[int(m[1]) - 1] if 0 < int(m[1]) <= len(given) else "", one)
        line = line.replace("%*%", " ".join(given))
        if line == one and given and not re.search(r"%[\d*]%", commands):
            line = f"{one} {' '.join(given)}"
        type(bot).privmsg(bot, prefix, target, config.char + " ".join(line.split()))
