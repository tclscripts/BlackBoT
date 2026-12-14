"""
The help command. The answer goes only to the user who asked: as notices when asked on a channel,
or as the user chose with "myset output", otherwise in the private or DCC chat. Commands are grouped by command_groups in commands_map.py.
"""
import re

from core import Variables as v
from core import channel_settings as settings
from core.commands_map import command_groups
from core.environment_config import config
from core.output import Output

MAX_BYTES = 380  # a longer line could be cut by the server
SEPARATOR = " ; "
_HEADER = re.compile(r"^([A-Z][A-Za-z ]{2,20}):\s*(.*)$")


def bold(text):
    return f"\x02{text}\x02"


def reply(bot, feedback, nick, lines):
    for line in lines:
        if getattr(feedback, "way", ""):  # not isinstance: a rehash that loads output.py again makes a new class
            feedback.send(bot, line)
        elif feedback.startswith("#"):
            bot.send_notice(nick, feedback.said(line) if isinstance(feedback, Output) else line)
        else:
            bot.send_message(feedback, line)


def wrap(items, prefix=""):
    """Join items on as few lines as possible; only an item that is too long by itself is cut."""
    lines, line = [], prefix
    for item in items:
        while len((prefix + item).encode()) > MAX_BYTES:
            cut = item.rfind(" ", 1, MAX_BYTES // 2)
            cut = cut if cut > 0 else MAX_BYTES // 4
            if line != prefix:
                lines.append(line)
            lines.append(prefix + item[:cut])
            line, item = prefix, item[cut:].lstrip()
        joined = line + (SEPARATOR if line != prefix else "") + item
        if len(joined.encode()) > MAX_BYTES:
            lines.append(line)
            joined = prefix + item
        line = joined
    return lines + [line] if line != prefix else lines


def with_char(text, names):
    """The descriptions are written with ! or . in front of the commands; show the bot's own character."""
    names = "|".join(sorted(map(re.escape, names), key=len, reverse=True))
    return re.sub(rf"(?<![\w./!])[.!](?=(?:{names})\b)", lambda _: config.char, text) if names else text


def usage(name, description):
    """The syntax of a command, from the first line after "Usage:"."""
    found = re.search(r"Usage:\s*(\S.*)", description or "")
    text = " ".join(found.group(1).split()) if found else ""
    text = re.sub(rf"^\W?(?={re.escape(name)}\b)", lambda _: config.char, text)
    return text if text.startswith(config.char + name) else config.char + name


def describe(title, description):
    """A description on a few lines: one for each section (Usage, Examples, Notes ...)."""
    sections = [("", [])]
    for line in (description or "No description.").splitlines():
        line = " ".join(line.split())
        header = _HEADER.match(line)  # not in a line of a list
        line = line.lstrip("-• ")
        if header:
            sections.append((header.group(1), []))
            line = header.group(2)
        if line:
            sections[-1][1].append(line)
    out = wrap(sections[0][1], f"{bold(title)} - ")
    for name, items in sections[1:]:
        out += wrap(items, f"{bold(name)}: ")
    return out


def syntax_of(bot, name):
    """The syntax of a core command, with the bot's own command character."""
    names = [c["name"] for c in bot.commands]
    return with_char(usage(name, next(c["description"] for c in bot.commands if c["name"] == name)), names)


# commands that do something only while the setting is on -> who sees them also before, to turn it on
_NEEDS = {"next": ("next", "NnmM"), "helped": ("next", "NnmM"), "skip": ("next", "NnmM"), "noidle": ("next", "NnmM"),
          "vote": ("vote", "NnmMA"), "voiceme": ("voiceme", "NnmMA"), "check": ("securemode", "NnmM")}
# with the word "global" only for these levels; the other commands that know it are for owners
_GLOBAL = {"exempt": "Nnm", "disable": "Nnm", "enable": "Nnm", "badchan": "Nnm"}
_LEVELS = {"voice": "V", "op": "O", "admin": "A", "manager": "M", "master": "m", "owner": "n"}


class _Asker:
    """Who asks for help, and what they may use."""

    def __init__(self, bot, channel, nick, host):
        self.bot = bot
        self.channel = channel if channel.startswith("#") else self._common_channel(nick)
        host_mask = bot.get_hostname(nick, host, 0)
        info = bot.sql.sqlite_handle(bot.botId, nick, host_mask)
        self.user_id = info[0] if info else bot.get_logged_in_user_by_host(host_mask)
        self.logged_in = bool(self.user_id) and bool(bot.is_logged_in(self.user_id, host_mask))
        self.globally = self._flags(None)
        self.locally = self._flags(self.channel) if self.channel else set()

    def _common_channel(self, nick):
        """In private, the channel is known only when the user shares exactly one with the bot."""
        theirs = {row[0] for row in self.bot.channel_details if (row[1] or "").lower() == nick.lower()}
        common = theirs & set(self.bot.channels or [])
        return common.pop() if len(common) == 1 else None

    def _flags(self, channel):
        if not self.user_id:
            return set()
        return {a["flag"] for a in v.access_list
                if self.bot.sql.sqlite_has_access_flags(self.bot.botId, self.user_id, a["flag"], channel)}

    @property
    def level(self):
        for access in v.access_list:
            if access["flag"] in self.globally:
                return access["name"]
            if access["flag"] in self.locally:
                return f"{access['name']} on {self.channel}"
        return ""

    def may_use(self, flags):
        flags = (flags or "").strip()
        return flags in ("", "-") or self.logged_in and self.has(flags)

    def has(self, flags):
        return bool(set(flags) & (self.globally | self.locally))

    def is_off(self, name):
        from core import links  # it needs this file itself
        return links.is_off(self.bot, self.channel, name, self.user_id)

    def can_use_now(self, command):
        """For the menu: without what is turned off on the channel."""
        name = command["name"]
        setting, flags = _NEEDS.get(name, ("", ""))
        if setting and self.channel and not settings.get(self.bot, self.channel, setting) and not self.may_use(flags):
            return False
        return self.sees(command) and not self.is_off(name)

    def fit(self, name, text):
        """The syntax without the options that are for higher levels."""
        if not self.has(_GLOBAL.get(name, "Nn")):
            text = re.sub(r" ?\[global\]", "", text)
        if name == "add":
            ranks = "VOAMmnN"
            own = max((ranks.index(f) for f in self.globally | self.locally if f in ranks), default=0)
            text = re.sub(r"<voice\|[^>]*>", f"<{'|'.join(n for n, f in _LEVELS.items() if ranks.index(f) < own)}>", text)
        return text

    def sees(self, command):
        name = command["name"]
        if name == "hello":  # only until the bot has an owner
            return not (getattr(self.bot, "unbind_hello", False) or self.bot.sql.sqlite_isBossOwner(self.bot.botId))
        if name in ("myset", "newpass", "note", "alias"):
            return self.logged_in
        if name == "pass":
            return self.logged_in and not self.bot.sql.sqlite_get_user_password(self.user_id)
        if name == "uptime":
            return self.logged_in and bool(self.globally & set("Nnm"))
        return self.may_use(command["flags"])


def _plugin_commands(pm, asker, plugin=None):
    """Commands of the plugins, each with its other names: "!horoscope (!horo, !hs)"."""
    names = {}
    for name, command in (pm.commands or {}).items():
        if asker.may_use(command.flags) and plugin in (None, command.plugin_name) and not asker.is_off(name):
            names.setdefault((command.plugin_name, getattr(command.function, "__name__", name)), []).append(name)
    out = []
    for same in names.values():
        others = same[1:] + [a for a, target in (pm.command_aliases or {}).items() if target in same and a not in same]
        others = [config.char + x for x in others]
        out.append(bold(config.char + same[0]) + (f" ({', '.join(others)})" if others else ""))
    return sorted(out, key=str.lower)


def help_lines(bot, channel, nick, host, question):
    asker = _Asker(bot, channel, nick, host)
    char, pm = config.char, getattr(bot, "plugin_manager", None)
    allowed = {c["name"]: c for c in bot.commands or [] if asker.sees(c)}
    commands = {name: c for name, c in allowed.items() if asker.can_use_now(c)}
    plugin_names = {c.plugin_name for c in pm.commands.values()} if pm else set()
    question = question.strip().lower()
    word = question.removeprefix(char)
    if word in settings.SETTINGS and (word in settings.PROTECTIONS or word not in allowed):
        return man_lines(bot, channel, nick, host, word)

    groups = {name: [c for c in members if c in commands] for name, members in command_groups.items()}
    grouped = {c for members in command_groups.values() for c in members}
    groups["system"] = groups.get("system", []) + [c for c in commands if c not in grouped and c != "help"]
    groups = {name: members for name, members in groups.items() if members}

    if not question:
        topics = list(groups) + (["modules"] if pm and _plugin_commands(pm, asker) else [])
        who = f"your access: {bold(asker.level or 'none')}"
        if asker.level and not asker.logged_in:
            who += f", but you are not logged in (/msg {bot.nickname} auth <username> <password>)"
        return ([f"{bold(bot.nickname)} - {who}"]
                + wrap([bold(f"{char}help {t}") for t in topics] + [f"one command: {char}help <command>", f"its manual: {char}man <command>"]))

    if word in groups:
        alike = {}  # commands with the same syntax are shown together
        for name in groups[word]:
            text = asker.fit(name, with_char(usage(name, commands[name]["description"]), commands))
            alike.setdefault(text.removeprefix(char + name).strip(), []).append(bold(char + name))
        shown = [f"{', '.join(names)} {syntax}".strip() for syntax, names in alike.items()]
        lines = wrap(shown, "Account (in private, not on a channel): " if word == "account" else f"{word.capitalize()}: ")
        if word == "protections":
            lines.append(f"These are word lists. All protections: {bold(char + 'man protections')}")
        return lines

    if word in ("public", "pub", "local", "global", "glob"):
        def fits(flags):
            if word.startswith("pub"):
                return flags in ("", "-")
            own = asker.locally if word == "local" else asker.globally
            return bool(set(flags) & own)
        names = sorted(char + n for n, c in commands.items() if fits((c["flags"] or "").strip()))
        return wrap(names, f"{word.capitalize()}: ") or [f"You have no {word} commands."]

    if word in ("modules", "plugins", "mods") and pm:
        return wrap(_plugin_commands(pm, asker), "Modules: ") or ["There are no module commands for you."]

    plugin = word.removeprefix("module ").strip()
    command = None if word.startswith("module ") else pm and pm.get_command(pm.resolve_command_name(word))
    if command:
        if not asker.may_use(command.flags):
            return [f"You have no access to {char}{word}."]
        return pm.command_help_lines(command, asker.may_use)
    if word in allowed:
        short = allowed[word]["description"].split("\n")[0]
        if asker.is_off(word):
            return [f"{bold(char + word)} is turned off on {asker.channel}."]
        return [f"{bold(char + word)} - {short}",
                f"{bold('Usage')}: {asker.fit(word, with_char(usage(word, allowed[word]['description']), allowed))} ; "
                f"the manual: {bold(char + 'man ' + word)}"]
    if any(c["name"] == word for c in bot.commands or []):
        return [f"You have no access to {char}{word}."]
    if plugin in plugin_names:
        return (wrap(_plugin_commands(pm, asker, plugin), f"{plugin}: ")
                or [f"You have no access to the commands of {plugin}."])
    return [f"There is no command or topic \"{question[:50]}\". Try {char}help"]


def man_lines(bot, channel, nick, host, question):
    """The manual page of a command or of a channel setting."""
    asker = _Asker(bot, channel, nick, host)
    char = config.char
    word = question.strip().lower().lstrip("+-").removeprefix(char)
    every = {c["name"]: c for c in bot.commands or []}
    on_channel = asker.channel if asker.channel and (asker.globally or asker.locally) else None

    def usual(name):
        found = re.search(r"\(normally (.+)\)", settings.SETTINGS[name].help)
        return f"normal ({found.group(1)})" if found else "normal"

    def now(name):
        value = settings.get(bot, on_channel, name)
        return ("on" if value else "off") if isinstance(value, bool) else str(value) or usual(name)

    if not word:
        return [f"Usage: {char}man <command|setting> ; commands: {char}help ; settings: {char}set"]
    if word in ("protections", "protection"):
        active = [n for n in settings.PROTECTIONS if on_channel and settings.get(bot, on_channel, n)]
        lines = wrap([f"{bold(n)} {p.help.split('.')[0]}" for n, p in settings.PROTECTIONS.items()])
        lines += wrap([f"{char}set +antipub turns one on", f"{char}man antipub explains it",
                       "users with access are never punished"], f"{bold('Usage')}: ")
        return lines + (wrap([", ".join(active) or "none"], f"{bold('On now on ' + on_channel)}: ") if on_channel else [])
    if word in settings.PROTECTIONS:
        protection = settings.PROTECTIONS[word]
        lines = wrap([settings.SETTINGS[word].help], f"{bold(word)} - ")
        lines += wrap([f"{char}set +{word} | {char}set -{word}"]
                      + ([f"its words: {char}{protection.words} list, add <word>, del <number>"] if protection.words else []),
                      f"{bold('Usage')}: ")
        own = [n for n, s in settings.SETTINGS.items()
               if n not in settings.PROTECTIONS and (n.startswith(protection.prefix + "-") or s.help.startswith(word + ":"))]
        lines += wrap([f"{n} = {now(n)}" if on_channel else n for n in own], f"{bold('Settings')}: ")
        lines += wrap([f"explained by {char}man <setting>", "users with access are never punished",
                       "ops, voices and halfops are, unless +oprotect, +vprotect, +hoprotect"], f"{bold('Notes')}: ")
        return lines + ([f"{bold('Now on ' + on_channel)}: {now(word)}"] if on_channel else [])
    if word in settings.MODULES and word not in every:  # works by itself, without a command
        names = settings.MODULES[word]
        return (wrap([f"{n}: {settings.SETTINGS[n].help}" for n in names], f"{bold(word)} - ")
                + wrap([f"{n} = {now(n)}" if on_channel else n for n in names], f"{bold('Settings')}: ")
                + [f"{bold('Usage')}: {char}set +{names[0]} ; {char}set <setting> <value>"])
    if word in settings.SETTINGS and word not in every:
        setting = settings.SETTINGS[word]
        lines = wrap([setting.help], f"{bold(word)} - ")
        lines += wrap([with_char(settings.SYNTAX[setting.kind].format(word), ["set"]),
                       f"{char}unset {word} brings back the normal value"], f"{bold('Usage')}: ")
        if setting.kind == "method":
            lines += wrap([f"{n} = {m}" for n, m in settings.METHODS.items()], f"{bold('Methods')}: ")
        if setting.kind == "mask":
            lines += wrap([f"{n} = {m}" for n, m in settings.MASKS.items()], f"{bold('Types')}: ")
        if on_channel:
            lines.append(f"{bold('Now on ' + on_channel)}: {now(word)}")
        return lines
    if word not in every:
        return help_lines(bot, channel, nick, host, question)  # topics, plugins or "there is no ..."
    command = every[word]
    if not asker.sees(command):
        return [f"You have no access to {char}{word}."]
    lines = [with_char(line, every) for line in describe(char + word, command["description"])]
    own = settings.MODULES.get(word) or [n for n in settings.SETTINGS if n.rsplit("-", 1)[0] == word]
    if own:
        lines += wrap([f"{n} = {now(n)}" if on_channel else n for n in own], f"{bold('Settings')}: ")
    flags = (command["flags"] or "").strip()
    who = [a["name"] for a in v.access_list if a["flag"] in flags] if flags not in ("", "-") else ["everybody"]
    return lines + [f"{bold('For')}: {', '.join(who)}"]
