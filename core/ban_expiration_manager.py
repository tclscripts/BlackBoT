# core/ban_expiration_manager.py

import time
import threading
import re
from twisted.internet import reactor
from core import channel_actions as actions
from core.log import get_logger

logger = get_logger("ban_manager")


def _normalize_banmask_for_mode(ban_mask: str, ident: str | None, host: str | None, ban_type: str):
    """
    Transformă ban_mask-ul din DB într-o mască validă pentru MODE +b.
    - taie :realname dacă există;
    - dacă e regex, cade pe *!ident@host.
    """
    ban_type = (ban_type or "mask").lower()
    mask = ban_mask or ""

    # dacă e de forma *!*@host:realname -> păstrăm doar *!*@host
    if "!" in mask or "@" in mask:
        mask = split_realname(mask)[0]

    # dacă e regex sau ban_type == "regex", nu putem da direct MODE +b cu regex:
    looks_regex = (ban_type == "regex") or mask.startswith("^") or mask.endswith("$")
    if looks_regex:
        ident = ident or "*"
        host = host or "*"
        mask = f"*!{ident}@{host}"

    return mask


class _Ban:
    """One stored ban, ready to be matched."""

    __slots__ = ("id", "table", "mask", "type", "reason", "expires", "literal", "host", "real", "sticky")

    def __init__(self, row):
        scope, self.id, self.mask = row[0], row[1], row[6] or ""
        self.table = "BANS_GLOBAL" if scope == "GLOBAL" else "BANS_LOCAL"
        self.type = (row[7] or "mask").lower()
        self.reason = row[9] or "no reason"
        self.expires = row[12]
        self.sticky = bool(row[8])
        self.literal = ""
        self.real = None
        if self.type == "regex":
            self.host = re.compile(self.mask)
            return
        mask, real = split_realname(self.mask)
        # the longest part without wildcards: a user without it cannot match, and looking for it is cheap
        self.literal = max(re.split(r"[*?]", mask.lower()), key=len)
        self.host = mask_to_regex(mask)
        if real is not None:
            # up to 1.0.46 the hop count of the WHO reply was stored in front of the real name
            self.real = [mask_to_regex(r) for r in {real, strip_hops(real)}]

    def matches(self, text, forms, realname):
        if self.literal not in text:
            return False
        if self.type == "regex":
            if any(self.host.search(u) for u in forms):
                return True
            return bool(realname) and (any(self.host.search(f"{u}:{realname}") for u in forms)
                                       or bool(self.host.search(realname)))
        if not any(self.host.match(u) for u in forms):
            return False
        return self.real is None or bool(realname) and any(r.match(realname) for r in self.real)


_IPV6_HOST = re.compile(r"((?:[0-9a-f*?]{0,4}:){2,7}[0-9a-f*?.]*)(?::(.*))?", re.IGNORECASE)


def split_realname(mask):
    """Split "*!*@host:real name" in mask and real name (None without one). An IPv6 host has colons too."""
    start, at, host = mask.partition("@")
    if not at or ":" in start:  # no host, so an @ can only be in the real name
        start, at, host = "", "", mask
    ipv6 = _IPV6_HOST.fullmatch(host) if at else None
    if ipv6:
        return start + at + ipv6.group(1), ipv6.group(2)
    host, colon, real = host.partition(":")
    return start + at + host, real if colon else None


def make_ban(mask, ban_type="mask"):
    """A ban that is not stored, for asking whom it matches. Raises re.error for a wrong regex."""
    return _Ban(("LOCAL", None, None, None, None, None, mask, ban_type, 0, None, None, None, None))


def user_forms(nick, ident, host):
    """The ways a mask may write a user: the ident with and without ~."""
    core = (ident or "*").lstrip("~") or "*"
    return {f"{nick}!{i}@{host or '*'}" for i in (ident or "*", core, "~" + core)}


def strip_hops(text):
    """The real name of a WHO reply without the number of servers in front of it."""
    hops, _, realname = text.partition(" ")
    return realname if hops.isdigit() and realname else text


def mask_to_regex(mask):
    """IRC wildcard mask to regex. Case does not matter, as on the IRC server."""
    esc = re.escape(mask).replace(r'\*', '.*').replace(r'\?', '.')
    return re.compile(esc + r'\Z', re.IGNORECASE)


class BanExpirationManager:
    """
    Matches users against the stored bans and removes the bans that expired.
    Everything except _bans_for runs on the reactor thread.
    """

    FIRST_RUN = 60  # seconds after signing on
    RETRY = 60

    def __init__(self, bot_instance):
        """
        Initialize the ban expiration manager.

        Args:
            bot_instance: Reference to the BlackBoT instance
        """
        self.bot = bot_instance
        self.sql = bot_instance.sql
        self.botId = bot_instance.botId

        self._timer = None
        self._running = False

        # Stored bans, read again only after a change
        self._bans_lock = threading.Lock()
        self._bans_version = None
        self._bans = {}  # channel in lower case, "" for global -> [_Ban]
        self._recent = {}  # what was just done on a channel -> time, so it is not sent twice

    def _bans_for(self, channel):
        with self._bans_lock:
            version = self.sql.bans_version
            if version != self._bans_version:
                bans = {}
                for row in self.sql.sqlite_get_active_bans(self.botId):
                    try:
                        ban = _Ban(row)
                    except re.error as e:
                        logger.error(f"Invalid regex in ban ID {row[1]}: {e}")
                        continue
                    bans.setdefault((row[3] or "").lower(), []).append(ban)
                self._bans, self._bans_version = bans, version
            return self._bans.get("", ()), self._bans.get((channel or "").lower(), ())

    def needs_realname(self, channel):
        """True when a ban for this channel can only be decided with the user's real name."""
        return any(b.real is not None or b.type == "regex" for bans in self._bans_for(channel) for b in bans)

    def _once(self, key, seconds):
        """False when the same thing was done less than `seconds` ago."""
        now = time.monotonic()
        if len(self._recent) > 2000:
            self._recent = {k: t for k, t in self._recent.items() if now - t < 30}
        if now - self._recent.get(key, -seconds) < seconds:
            return False
        self._recent[key] = now
        return True

    def user_joined(self, channel, nick):
        self._recent.pop(("kick", channel.lower(), nick.lower()), None)

    def mask_removed(self, channel, mask):
        """Somebody removed a ban on the channel: a sticky one that is still stored is set again."""
        self._recent.pop(("ban", channel.lower(), mask.lower()), None)
        for bans in self._bans_for(channel):
            if any(b.sticky and b.type != "regex" and split_realname(b.mask)[0].lower() == mask.lower()
                   and not (b.expires and b.expires <= time.time()) for b in bans):
                if self.bot._has_channel_op(channel) and self._once(("stick", channel.lower(), mask.lower()), 3):
                    self.bot.sendLine(f"MODE {channel} +b {mask}")
                return

    def ban_and_kick(self, channel, nick, mode_mask, reason):
        """Set the ban once for all users it covers, and kick this one."""
        if self._once(("ban", channel.lower(), mode_mask.lower()), 15):
            self.bot.sendLine(f"MODE {channel} +b {mode_mask}")
        if self._once(("kick", channel.lower(), nick.lower()), 15):
            self.bot.sendLine(f"KICK {channel} {nick} :Banned ({reason})")
            return True
        return False

    def start(self):
        """Start removing expired bans. Called after signing on, on the reactor thread."""
        if self._running:
            return
        self._running = True
        self._schedule(self.FIRST_RUN)  # by then the channels are joined and the bot has its op

    def stop(self):
        self._running = False
        if self._timer and self._timer.active():
            self._timer.cancel()
        self._timer = None

    def on_ban_added(self, ban_id, expires_at):
        """A ban with a duration was stored."""
        if self._running:
            self._schedule(max(0, expires_at - time.time()))

    def _schedule(self, delay):
        """Run the next removal after `delay` seconds, unless one comes sooner."""
        delay = min(max(delay, 1), 86400)
        if self._timer and self._timer.active():
            if self._timer.getTime() - reactor.seconds() <= delay:
                return
            self._timer.cancel()
        self._timer = reactor.callLater(delay, self._remove_expired)

    def _remove_expired(self):
        self._timer = None
        if not self._running:
            return
        try:
            now = int(time.time())
            for table, ban_id, channel, mask, ban_type, expires in self.sql.sqlite_get_expired_bans(self.botId, now):
                self._expire_ban(table, ban_id, channel, mask, ban_type, now - expires)
            upcoming = self.sql.sqlite_next_ban_expiration(self.botId, now)
            waiting = self.sql.sqlite_get_expired_bans(self.botId, now)
            delays = ([upcoming - now] if upcoming else []) + ([self.RETRY] if waiting else [])
            if delays:
                self._schedule(min(delays))
        except Exception as e:
            logger.error(f"Error removing expired bans: {e}", exc_info=True)
            self._schedule(self.RETRY)

    def _expire_ban(self, table, ban_id, channel, mask, ban_type, age):
        """Remove one expired ban from the channels and from the database."""
        channels = [channel] if channel else list(self.bot.channels)
        if channel and channel in self.bot.channels and not actions.can_act(self.bot, channel) and age < 86400:
            return  # tried again later: without op the ban would stay on the channel
        if (ban_type or "mask").lower() != "regex":  # a regex was set as separate host masks
            mode_mask = _normalize_banmask_for_mode(mask, None, None, ban_type)
            for chan in channels:
                if chan in self.bot.channels and actions.can_act(self.bot, chan):
                    actions.unban(self.bot, chan, mode_mask)
        self.sql.sqlite_remove_ban_by_id(ban_id, local=(table == "BANS_LOCAL"))
        logger.info(f"🔓 Expired ban ID={ban_id} ({channel or 'global'}): {mask}")

    def check_user_against_bans(self, channel, nick, ident, host, realname=None):
        """
        Check if a user matches any active bans and kick/ban them if so.

        Reguli:
          - ident poate fi "user" sau "~user"
          - masca *!user@host prinde:
                nick!user@host
                nick!~user@host
          - masca *!~user@host prinde DOAR:
                nick!~user@host
          - masca *!*@host:realname → se aplică doar dacă se potrivește și hostmask, și realname
        """
        try:
            if not nick or nick.lower() == (self.bot.nickname or "").lower():
                return False
            global_bans, local_bans = self._bans_for(channel)
            if not global_bans and not local_bans:
                return False

            ident = ident or "*"
            host = host or "*"
            forms = user_forms(nick, ident, host)
            text = " ".join(forms).lower()
            now = time.time()
            from core import user_lists
            if user_lists.exempt(self.bot, channel, nick, ident, host):
                return False

            for bans in (global_bans, local_bans):
                for ban in bans:
                    if not ban.matches(text, forms, realname) or (ban.expires and ban.expires <= now):
                        continue
                    mode_mask = _normalize_banmask_for_mode(ban.mask, ident, host, ban.type)
                    if self.ban_and_kick(channel, nick, mode_mask, ban.reason):
                        logger.info(f"🚫 Banned user {nick} in {channel} "
                                    f"({ban.table}, ban ID={ban.id}, mask={ban.mask})")
                        self.sql.sqlite_mark_ban_applied(ban.table, ban.id)
                    return True
            return False

        except Exception as e:
            logger.error(f"Error checking user against bans: {e}", exc_info=True)
            return False

    def check_channel_users_on_join(self, channel):
        """
        Check all users in a channel when the bot joins.
        Kicks any users that match active bans.

        Args:
            channel: Channel name
        """
        try:
            logger.info(f"🔍 Checking users in {channel} for active bans")

            # Get all channel members
            members = []
            for row in self.bot.channel_details:
                if not isinstance(row, (list, tuple)) or not row:
                    continue
                if row[0] != channel:
                    continue

                member = {
                    'nick': row[1] if len(row) > 1 else None,
                    'ident': row[2] if len(row) > 2 else None,
                    'host': row[3] if len(row) > 3 else None,
                    'realname': row[5] if len(row) > 5 else None,
                }

                if member['nick']:
                    members.append(member)

            logger.info(f"ℹ️ Found {len(members)} users in {channel}")

            # Check each member against bans
            banned_count = 0
            for member in members:
                if self.check_user_against_bans(
                        channel,
                        member['nick'],
                        member['ident'] or '*',
                        member['host'] or '*',
                        member['realname']
                ):
                    banned_count += 1

            if banned_count > 0:
                logger.info(f"✅ Banned {banned_count} users in {channel}")

        except Exception as e:
            logger.error(f"Error checking channel users: {e}", exc_info=True)