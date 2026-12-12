"""
Who is ignored, who is exempt from bans, and who may change whom.

The lists are read from the database once and again after each change.
"""
import time

from core.ban_expiration_manager import mask_to_regex, user_forms

RANKS = "BPVOAMmnN"  # from the lowest to the highest

_cache = {}  # (list, bot) -> (version, rows)


def _rows(bot, name, read):
    version = bot.sql.lists_version
    found = _cache.get((name, bot.botId))
    if not found or found[0] != version:
        found = _cache[(name, bot.botId)] = version, [(*row, mask_to_regex(row[1])) for row in read(bot.botId)]
    now = time.time()
    return [row for row in found[1] if not row[5] or row[5] > now]


def ignores(bot):
    """(id, mask, None, added by, added, expires, reason, regex)"""
    return _rows(bot, "ignores", bot.sql.sqlite_ignores)


def exempts(bot, channel=None):
    """The same, with the channel in the third place (None: all channels). With `channel`, those that count there."""
    return [row for row in _rows(bot, "exempts", bot.sql.sqlite_exempts)
            if not channel or not row[2] or row[2].lower() == channel.lower()]


def ignored(bot, nick, host):
    """host: ident@host"""
    ident, _, host = host.partition("@")
    return any(row[-1].match(form) for row in ignores(bot) for form in user_forms(nick, ident, host))


def exempt(bot, channel, nick, ident, host):
    return any(row[-1].match(form) for row in exempts(bot, channel) for form in user_forms(nick, ident, host))


def rank(bot, user_id, channel=None):
    """The level of a user on a channel, as a number; -1 without access. Without a channel only global access counts."""
    return max([RANKS.index(flag) for where, flag in bot.sql.sqlite_user_accesses(bot.botId, user_id)
                if flag in RANKS and (where is None or channel and where.lower() == channel.lower())], default=-1)


def above(bot, user_id, other_id):
    """A whole account may be changed only by who has a higher level everywhere the other has access."""
    return all(rank(bot, user_id, where) > RANKS.index(flag)
               for where, flag in bot.sql.sqlite_user_accesses(bot.botId, other_id) if flag in RANKS)
