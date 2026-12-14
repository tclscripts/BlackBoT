"""
The language of the bot's answers: !myset lang ro for one user, !set lang ro for a channel.

The commands write English. On its way out an answer is compared with the texts of core/lang_<code>.py and
replaced when one fits; what has no translation stays English. A text is translated in parts: each line, and in
a line what stands between " ; ".

In the English texts {} is any value, {c} a channel, {w} one word and {n} a number. In the translation {} is the
next value as it was, {t} the next value translated too; {2} and {2t} name one by its place.
"""
import re
from functools import lru_cache

from core import help_ro, lang_ro
from core.log import get_logger
from core.output import Output

logger = get_logger("lang")
SETTING = "lang"
NAMES = {"en": "English", "ro": "romana"}
_TEXTS = {"ro": lang_ro, "ro.help": help_ro}  # modules, so that a rehash of one of them counts
_used = {}  # language -> the texts that the caches below were made of

_VALUES = {"": "(.*?)", "c": r"([#&][^\s,:]*)", "w": r"(\S+)", "n": r"(\d+)"}
_VALUE = re.compile(r"\{([cwn]?)\}")
_PLACE = re.compile(r"\{(\d?)(t?)\}")
_START = re.compile("^(?:[\\s -⿿️\U0001f000-\U0001faff]+)?")  # spaces, symbols and emoji
_KEY = 4  # so many letters find the texts that can fit


def code(text):
    """The code of a language by its code or name, or None."""
    text = (text or "").strip().lower()
    return next((c for c, name in NAMES.items() if text in (c, name.lower())), {"romanian": "ro", "engleza": "en"}.get(text))


@lru_cache(maxsize=None)
def _catalog(lang):
    """(whole texts, {first letters: [(pattern, translation)]}), the most exact patterns first."""
    whole, patterns = {}, {}
    for english, translated in _TEXTS[lang].TEXTS.items():
        if not _VALUE.search(english):
            whole[english] = translated
            continue
        pieces = _VALUE.split(english)  # text, kind, text, kind, text
        pattern = "".join(re.escape(p) if i % 2 == 0 else _VALUES[p] for i, p in enumerate(pieces))
        key = pieces[0][:_KEY] if len(pieces[0]) >= _KEY else ""
        patterns.setdefault(key, []).append((sum(map(len, pieces[::2])), re.compile(pattern, re.S), translated))
    return whole, {key: [p[1:] for p in sorted(found, key=lambda p: -p[0])] for key, found in patterns.items()}


def _part(lang, text):
    start = _START.match(text).group()
    body = text[len(start):]
    end = body[len(body.rstrip()):]
    body = body.rstrip()
    whole, patterns = _catalog(lang)
    if body in whole:
        return start + whole[body] + end
    for pattern, translated in patterns.get(body[:_KEY], []) + patterns.get("", []):
        found = pattern.fullmatch(body)
        if found:
            places = iter(range(1, len(found.groups()) + 1))

            def value(place):
                text = found.group(int(place.group(1) or next(places)))
                return _lines(lang, text) if place.group(2) else text
            return start + _PLACE.sub(value, translated) + end
    if body.endswith(".") and not body.endswith(".."):  # the same sentence, kept without its full stop
        found = _part(lang, body[:-1])
        if found != body[:-1]:
            return start + found + "." + end
    return text


@lru_cache(maxsize=2000)
def _lines(lang, text):
    return "\n".join(" ; ".join(_part(lang, p) for p in line.split(" ; ")) for line in text.split("\n"))


def translate(lang, text):
    if lang not in _TEXTS or not text:
        return text
    if _used.get(lang) is not _TEXTS[lang].TEXTS:
        _catalog.cache_clear()
        _lines.cache_clear()
        _used[lang] = _TEXTS[lang].TEXTS
    try:
        return _lines(lang, text)
    except Exception as e:
        logger.error(f"translation to {lang}: {e}", exc_info=True)
        return text


# ───────────────────────────── who gets which language ─────────────────────────────

def of_channel(bot, channel):
    from core import channel_settings as settings  # it needs this file itself
    if not channel or not str(channel).startswith(("#", "&")):
        return "en"
    return settings._of_channel(bot, str(channel)).get(SETTING) or "en"


def of_user(bot, user_id):
    """The language that the user chose, or None."""
    return bot.sql.sqlite_get_user_setting(bot.botId, user_id, SETTING) if user_id else None


def tell(bot, channel, text, user_id=None):
    """What the bot says by itself: in the language of the user, when they are known, or of the channel."""
    return translate(of_user(bot, user_id) or of_channel(bot, channel), text)


def speak(bot, channel, feedback, nick, host):
    """Where the answer goes, with the language of who gave the command."""
    try:
        lhost = bot.get_hostname(nick, host, 0)
        info = bot.sql.sqlite_handle(bot.botId, nick, lhost)
        lang = of_user(bot, info[0] if info else bot.get_logged_in_user_by_host(lhost)) or of_channel(bot, channel)
    except Exception as e:
        logger.error(f"language of {nick}: {e}", exc_info=True)
        return feedback
    if lang == "en" and not getattr(feedback, "lang", None):
        return feedback
    spoken = Output(str(feedback), getattr(feedback, "nick", nick), getattr(feedback, "way", ""))
    spoken.lang = lang
    return spoken
