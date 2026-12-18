import time
import sqlite3
import Variables as v
import datetime
import threading
from queue import Queue, Empty
from core.log import get_logger

logger = get_logger("sql")


class SQL:
    _aliases = None  # bot id -> user id -> name -> commands; read once
    _unread = None  # bot id -> user id -> unread notes
    lists_version = 0  # grows with every change of the ignored and exempt masks

    def __init__(self, sqlite3_database, pool_size=5):
        self.database = sqlite3_database
        self._lock = threading.RLock()
        self._pool_size = pool_size
        self._connection_pool = Queue(maxsize=pool_size)
        self._pool_lock = threading.Lock()
        self.bans_version = 0  # grows with every change of the stored bans

        # Initialize connection pool
        try:
            for _ in range(pool_size):
                conn = self._create_connection()
                self._connection_pool.put(conn)
            logger.info(f"SQL connection pool initialized with {pool_size} connections")
        except Exception as e:
            logger.error(f"Failed to initialize connection pool: {e}", exc_info=True)
            raise

    def _create_connection(self):
        """Create a single SQLite connection with optimal settings"""
        try:
            conn = sqlite3.connect(
                self.database,
                check_same_thread=False,
                isolation_level=None,  # Autocommit mode
                timeout=30.0,  # Increased from 5.0 to 30.0 seconds
                detect_types=0
            )
            # Optimize SQLite settings
            conn.execute("PRAGMA foreign_keys=ON;")
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            conn.execute("PRAGMA temp_store=MEMORY;")
            conn.execute("PRAGMA cache_size=-2000;")
            conn.execute("PRAGMA busy_timeout=30000;")  # 10 seconds busy timeout
            return conn
        except Exception as e:
            logger.error("SQLite connection failed for '%s': %s", self.database, e, exc_info=True)
            raise

    def _get_connection(self, timeout=10.0):
        """Get a connection from the pool with timeout"""
        try:
            conn = self._connection_pool.get(timeout=timeout)
            # Verify connection is still valid
            try:
                conn.execute("SELECT 1")
                return conn
            except Exception as e:
                logger.warning(f"Invalid connection in pool, creating new one: {e}")
                # Connection is broken, create a new one
                try:
                    new_conn = self._create_connection()
                    return new_conn
                except:
                    # If we can't create a new connection, put the old one back and raise
                    self._connection_pool.put(conn)
                    raise
        except Empty:
            logger.error("Connection pool timeout - no connections available")
            raise RuntimeError("Database connection pool exhausted")

    def _return_connection(self, conn):
        """Return a connection to the pool"""
        try:
            self._connection_pool.put(conn, timeout=1.0)
        except Exception as e:
            logger.error(f"Failed to return connection to pool: {e}")
            # Close the connection if we can't return it
            try:
                conn.close()
            except:
                pass

    def create_connection(self):
        """Legacy method for backward compatibility - gets connection from pool"""
        return self._get_connection()

    def close_connection(self):
        """Close all connections in the pool"""
        with self._pool_lock:
            while not self._connection_pool.empty():
                try:
                    conn = self._connection_pool.get_nowait()
                    conn.close()
                except Empty:
                    break
                except Exception as e:
                    logger.error(f"Error closing connection: {e}")

    def reset_pool(self):
        """Replace the idle connections one by one, so the pool never shrinks."""
        with self._pool_lock:
            for _ in range(self._connection_pool.qsize()):
                try:
                    old = self._connection_pool.get_nowait()
                except Empty:
                    break
                try:
                    new = self._create_connection()
                except Exception:
                    self._return_connection(old)
                    raise
                self._return_connection(new)
                try:
                    old.close()
                except Exception as e:
                    logger.debug(f"Error closing old connection: {e}")

    def _execute_with_retry(self, operation, max_retries=3):
        """Execute a database operation with retry logic for deadlocks"""
        last_error = None
        for attempt in range(max_retries):
            conn = None
            try:
                conn = self._get_connection()
                result = operation(conn)
                self._return_connection(conn)
                return result
            except sqlite3.OperationalError as e:
                if conn:
                    self._return_connection(conn)

                error_msg = str(e).lower()
                if "locked" in error_msg or "busy" in error_msg:
                    last_error = e
                    if attempt < max_retries - 1:
                        # Exponential backoff
                        wait_time = 0.1 * (2 ** attempt)
                        logger.warning(
                            f"Database locked, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                        time.sleep(wait_time)
                        continue
                else:
                    # Not a lock error, don't retry
                    raise
            except Exception as e:
                if conn:
                    self._return_connection(conn)
                raise

        # All retries exhausted
        logger.error(f"Database operation failed after {max_retries} retries: {last_error}")
        raise last_error

    ##
    # execute method
    def sqlite3_execute(self, sql):
        def operation(conn):
            with self._lock:
                cur = conn.cursor()
                try:
                    out = cur.execute(sql)
                    conn.commit()
                    return out
                except Exception as e:
                    logger.error("EXEC failed: %s | error=%s", sql, e, exc_info=True)
                    raise
                finally:
                    cur.close()

        return self._execute_with_retry(operation)

    def sqlite3_update(self, sql, params):
        def operation(conn):
            with self._lock:
                cur = conn.cursor()
                try:
                    out = cur.execute(sql, params)
                    conn.commit()
                    return out
                except Exception as e:
                    logger.error("UPDATE failed: %s | params=%s | error=%s", sql, params, e, exc_info=True)
                    raise
                finally:
                    cur.close()

        return self._execute_with_retry(operation)

    def sqlite3_insert(self, sql, params):
        def operation(conn):
            with self._lock:
                cur = conn.cursor()
                try:
                    cur.execute(sql, params)
                    last_row_id = cur.lastrowid
                    conn.commit()
                    return last_row_id
                except Exception as e:
                    logger.error("INSERT failed: %s | params=%s | error=%s", sql, params, e, exc_info=True)
                    raise
                finally:
                    cur.close()

        return self._execute_with_retry(operation)

    def sqlite_select(self, query, params=None):
        def operation(conn):
            with self._lock:
                cur = conn.cursor()
                try:
                    if params is not None:
                        cur.execute(query, params)
                    else:
                        cur.execute(query)
                    return cur.fetchall()
                except Exception as e:
                    logger.error("SELECT failed: %s | params=%s | error=%s", query, params, e, exc_info=True)
                    raise
                finally:
                    cur.close()

        return self._execute_with_retry(operation)

    def sqlite_add_ban(self, *,
                       botId,
                       channel,  # str pentru local (ex. "#BT") sau None pentru global
                       setter_userId,
                       setter_nick,
                       ban_mask,
                       ban_type='mask',  # 'mask' or 'regex'
                       sticky=False,
                       reason=None,
                       duration_seconds=None):
        created = int(time.time())
        expires = None
        if duration_seconds:
            try:
                expires = created + int(duration_seconds)
            except Exception:
                expires = None

        # 1) Vedem dacă există deja un ban cu aceeași mască în același scope
        if channel:
            select_sql = (
                "SELECT id FROM BANS_LOCAL "
                "WHERE botId = ? AND channel = ? COLLATE NOCASE AND ban_mask = ? AND ban_type = ? "
                "LIMIT 1"
            )
            select_params = (botId, channel, ban_mask, ban_type)
        else:
            select_sql = (
                "SELECT id FROM BANS_GLOBAL "
                "WHERE botId = ? AND ban_mask = ? AND ban_type = ? "
                "LIMIT 1"
            )
            select_params = (botId, ban_mask, ban_type)

        existing = self.sqlite_select(select_sql, select_params)

        # 2) Dacă există → UPDATE (înlocuim banul)
        if existing:
            ban_id = existing[0][0]

            if channel:
                update_sql = (
                    "UPDATE BANS_LOCAL "
                    "SET setter_userId = ?, setter_nick = ?, sticky = ?, reason = ?, "
                    "    created_at = ?, duration_seconds = ?, expires_at = ?, "
                    "    last_action_at = NULL, times_applied = 0 "
                    "WHERE id = ?"
                )
                update_params = (
                    setter_userId,
                    setter_nick,
                    1 if sticky else 0,
                    reason,
                    created,
                    duration_seconds,
                    expires,
                    ban_id,
                )
            else:
                update_sql = (
                    "UPDATE BANS_GLOBAL "
                    "SET setter_userId = ?, setter_nick = ?, sticky = ?, reason = ?, "
                    "    created_at = ?, duration_seconds = ?, expires_at = ?, "
                    "    last_action_at = NULL, times_applied = 0 "
                    "WHERE id = ?"
                )
                update_params = (
                    setter_userId,
                    setter_nick,
                    1 if sticky else 0,
                    reason,
                    created,
                    duration_seconds,
                    expires,
                    ban_id,
                )

            self.sqlite3_update(update_sql, update_params)
            self.bans_version += 1
            return ban_id  # întoarcem ID-ul existent (actualizat)

        # 3) Dacă NU există → INSERT normal
        if channel:
            insert_sql = (
                "INSERT INTO BANS_LOCAL "
                "(botId, channel, setter_userId, setter_nick, ban_mask, ban_type, sticky, "
                " reason, created_at, duration_seconds, expires_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            )
            insert_params = (
                botId,
                channel,
                setter_userId,
                setter_nick,
                ban_mask,
                ban_type,
                1 if sticky else 0,
                reason,
                created,
                duration_seconds,
                expires,
            )
        else:
            insert_sql = (
                "INSERT INTO BANS_GLOBAL "
                "(botId, setter_userId, setter_nick, ban_mask, ban_type, sticky, "
                " reason, created_at, duration_seconds, expires_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            )
            insert_params = (
                botId,
                setter_userId,
                setter_nick,
                ban_mask,
                ban_type,
                1 if sticky else 0,
                reason,
                created,
                duration_seconds,
                expires,
            )

        ban_id = self.sqlite3_insert(insert_sql, insert_params)
        self.bans_version += 1
        return ban_id

    def sqlite_remove_ban_by_id(self, ban_id, local=True):
        if local:
            sql = "DELETE FROM BANS_LOCAL WHERE id = ?"
        else:
            sql = "DELETE FROM BANS_GLOBAL WHERE id = ?"
        result = self.sqlite3_update(sql, (ban_id,))
        self.bans_version += 1
        return result

    def sqlite_find_bans(self, botId, channel=None, include_expired=False):
        params = [botId]
        now = int(time.time())
        if channel:
            # local bans pentru un canal
            sql = "SELECT * FROM BANS_LOCAL WHERE botId = ? AND channel = ? COLLATE NOCASE"
            params.append(channel)
            if not include_expired:
                sql += " AND (expires_at IS NULL OR expires_at > ?)"
                params.append(now)
        else:
            # global bans
            sql = "SELECT * FROM BANS_GLOBAL WHERE botId = ?"
            if not include_expired:
                sql += " AND (expires_at IS NULL OR expires_at > ?)"
                params.append(now)

        return self.sqlite_select(sql, tuple(params))

    def sqlite_get_active_bans(self, botId):
        """Global bans and the bans of every channel, in this order."""
        now = int(time.time())
        columns = ("setter_userId, setter_nick, ban_mask, ban_type, sticky, reason, created_at, "
                   "duration_seconds, expires_at, last_action_at, times_applied")
        sql = (f"SELECT 'GLOBAL', id, botId, NULL, {columns} FROM BANS_GLOBAL "
               "WHERE botId = ? AND (expires_at IS NULL OR expires_at > ?) UNION ALL "
               f"SELECT 'LOCAL', id, botId, channel, {columns} FROM BANS_LOCAL "
               "WHERE botId = ? AND (expires_at IS NULL OR expires_at > ?)")
        return self.sqlite_select(sql, (botId, now, botId, now))

    def sqlite_get_active_bans_for_channel(self, botId, channel):
        return [row for row in self.sqlite_get_active_bans(botId)
                if row[3] is None or row[3].lower() == (channel or "").lower()]

    def sqlite_get_expired_bans(self, botId, now):
        sql = ("SELECT 'BANS_LOCAL', id, channel, ban_mask, ban_type, expires_at FROM BANS_LOCAL "
               "WHERE botId = ? AND expires_at <= ? UNION ALL "
               "SELECT 'BANS_GLOBAL', id, NULL, ban_mask, ban_type, expires_at FROM BANS_GLOBAL "
               "WHERE botId = ? AND expires_at <= ?")
        return self.sqlite_select(sql, (botId, now, botId, now))

    def sqlite_next_ban_expiration(self, botId, now):
        sql = ("SELECT MIN(e) FROM (SELECT MIN(expires_at) AS e FROM BANS_LOCAL WHERE botId = ? AND expires_at > ? "
               "UNION ALL SELECT MIN(expires_at) FROM BANS_GLOBAL WHERE botId = ? AND expires_at > ?)")
        return self.sqlite_select(sql, (botId, now, botId, now))[0][0]

    def sqlite_mark_ban_applied(self, table, ban_id):
        """
        table: 'BANS_LOCAL' sau 'BANS_GLOBAL'
        """
        now = int(time.time())
        sql = f"UPDATE {table} SET last_action_at = ?, times_applied = COALESCE(times_applied,0)+1 WHERE id = ?"
        return self.sqlite3_update(sql, (now, ban_id))

    def sqlite_expire_bans(self, botId):
        now = int(time.time())
        sql1 = "DELETE FROM BANS_LOCAL  WHERE botId = ? AND expires_at IS NOT NULL AND expires_at <= ?"
        sql2 = "DELETE FROM BANS_GLOBAL WHERE botId = ? AND expires_at IS NOT NULL AND expires_at <= ?"
        self.sqlite3_update(sql1, (botId, now))
        self.sqlite3_update(sql2, (botId, now))
        self.bans_version += 1

    def sqlite_has_active_ignores(self, botId):
        now = int(time.time())
        query = """
            SELECT 1 FROM IGNORES
            WHERE botId = ? AND expires > ?
            LIMIT 1
        """
        result = self.sqlite_select(query, (botId, now))
        return bool(result)

    def sqlite_add_ignore(self, selfbot, botId, host, duration_seconds, reason):
        now = int(time.time())
        expires = now + duration_seconds
        query = """
            INSERT INTO IGNORES (botId, host, added, expires, reason)
            VALUES (?, ?, ?, ?, ?)
        """
        self.sqlite3_insert(query, [botId, host, now, expires, reason])
        self.lists_version += 1
        selfbot.start_ignore_cleanup_if_needed()

    def sqlite_is_ignored(self, botId, host):
        now = int(time.time())
        query = """
            SELECT id FROM IGNORES
            WHERE botId = ? AND host = ? AND expires > ?
            LIMIT 1
        """
        result = self.sqlite_select(query, [botId, host, now])
        if result:
            return True
        else:
            return False

    def sqlite_cleanup_ignores(self):
        now = int(time.time())
        query = "DELETE FROM IGNORES WHERE expires <= ? AND expires > 0"
        self.sqlite3_insert(query, [now])

    def sqlite_log_login_attempt(self, botId, nick, host, userId, success):
        query = """
        INSERT INTO USERLOGINS (botId, nick, host, userId, success, timestamp)
        VALUES (?, ?, ?, ?, ?, datetime('now'))
        """
        self.sqlite3_insert(query, (botId, nick, host, userId, int(success)))

    def sqlite_get_user_setting(self, botId, userId, setting_name):
        query = """
            SELECT settingValue
            FROM USERSSETTINGS
            WHERE botId = ? AND userId = ? AND setting = ?
        """
        result = self.sqlite_select(query, (botId, userId, setting_name))
        if result:
            return result[0][0]
        return None

    def sqlite_update_user_setting(self, botId, userId, setting, value):
        """
        Adaugă, actualizează sau șterge o setare din USERSSETTINGS:
          - Dacă value este None → șterge setarea complet.
          - Dacă există deja → UPDATE.
          - Dacă nu există → INSERT.
        """
        # Dacă value este None => ștergere
        if value is None:
            delete_query = """
                           DELETE \
                           FROM USERSSETTINGS
                           WHERE botId = ? \
                             AND userId = ? \
                             AND setting = ? \
                           """
            self.sqlite3_insert(delete_query, [botId, userId, setting])
            return True

        # Verificăm dacă există deja o înregistrare
        select_query = """
                       SELECT 1 \
                       FROM USERSSETTINGS
                       WHERE botId = ? \
                         AND userId = ? \
                         AND setting = ? \
                       """
        exists = self.sqlite_select(select_query, [botId, userId, setting])

        if exists:
            update_query = """
                           UPDATE USERSSETTINGS
                           SET settingValue = ?
                           WHERE botId = ? \
                             AND userId = ? \
                             AND setting = ? \
                           """
            self.sqlite3_insert(update_query, [value, botId, userId, setting])
        else:
            insert_query = """
                           INSERT INTO USERSSETTINGS (botId, userId, setting, settingValue)
                           VALUES (?, ?, ?, ?) \
                           """
            self.sqlite3_insert(insert_query, [botId, userId, setting, value])
        return True

    # get userId by name
    def sqlite_get_user_id_by_name(self, botId, username):
        query = "SELECT id FROM users WHERE botId = ? AND username = ? COLLATE NOCASE"
        result = self.sqlite_select(query, (botId, username))
        return result[0][0] if result else None

    # set password
    def sqlite_set_password(self, userId, hashed_password):
        query = "UPDATE users SET password = ? WHERE id = ?"
        self.sqlite3_insert(query, (hashed_password, userId))

    # get password
    def sqlite_get_user_password(self, userId):
        query = "SELECT password FROM users WHERE id = ?"
        result = self.sqlite_select(query, (userId,))
        if result and result[0][0]:
            return result[0][0]
        return None

    def sqlite3_bot_birth(self, username, nickname, realname, away):  # add new bot to database
        query = "SELECT botId from BOTSETTINGS where botUsername = '{}'".format(username)
        check = self.sqlite_select(query)
        if check:
            return [1, check[0][0]]
        else:  # add the bot to the database
            timestamp = time.time()
            query = "INSERT INTO BOTSETTINGS (botUsername, botNick, botRealname, botAway, bornTime, maxConnectTime, MaxUptime) VALUES (?, ?, ?, ?, ?, ?, ?)"
            last_row_id = self.sqlite3_insert(query, (username, nickname, realname, away, timestamp, 0, 0))

            for access in v.access_list:  # populate the access type list table
                query = "INSERT INTO VALIDACCESS (accessType, accessFlag, accessName, description) VALUES (?, ?, ?, ?)"
                self.sqlite3_insert(query, (access['name'], access['flag'], access['fullname'], access['desc']))

            for setting in v.settings:  # populate the settings table
                query = "INSERT INTO VALIDSETTINGS (setting, settingType, description) VALUES (?, ?, ?)"
                self.sqlite3_insert(query, (setting['name'], setting['type'], setting['description']))
            return [0, last_row_id]

    def sqlite_channel_exists_exact(self, botId, channel: str) -> bool:
        q = "SELECT 1 FROM CHANNELS WHERE botId = ? AND channelName = ? LIMIT 1"
        return bool(self.sqlite_select(q, (botId, channel)))

    def sqlite_find_channel_case_insensitive(self, botId, channel: str):
        q = "SELECT channelName FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE LIMIT 1"
        rows = self.sqlite_select(q, (botId, channel))
        return rows[0][0] if rows else None

    def sqlite_update_channel_name(self, botId, old_name: str, new_name: str):
        q = "UPDATE CHANNELS SET channelName = ?, lastChangedTime = ? WHERE botId = ? AND channelName = ? COLLATE NOCASE"
        self.sqlite3_update(q, (new_name, time.time(), botId, old_name))

    ##
    # add channel to database
    def sqlite3_addchan(self, channel, user, botId):
        timestamp = time.time()
        query = "INSERT INTO CHANNELS(botId, channelName, addedBy, addedTime, status, lastChangedTime, comment) VALUES (?, ?, ?, ?, ?, ?, ?)"
        data = [botId, channel, user, timestamp, 0, timestamp, ""]
        last_row_id = self.sqlite3_insert(query, data)
        return last_row_id

    def sqlite3_delchan(self, channel, botId):
        self.sqlite3_update("DELETE FROM CHANNELS WHERE channelName COLLATE NOCASE = ? AND botId = ?", (channel, botId))

    ##
    # get stored channels
    def sqlite3_channels(self, botId):
        query = "SELECT channelName from CHANNELS where botId = '{}'".format(botId)
        return self.sqlite_select(query)

    ###
    # get number of stored users
    def sqlite_usersNumber(self, botId):
        query = "SELECT COUNT(*) from USERS where botId = '{}'".format(botId)
        check = self.sqlite_select(query)
        return check[0][0]

    ###
    # check if there is a boss owner.
    def sqlite_isBossOwner(self, botId):
        query = ("SELECT COUNT(*) from USERS, GLOBALACCESS, VALIDACCESS where USERS.botId = GLOBALACCESS.botId and "
                 "GLOBALACCESS.botId = '{}' and GLOBALACCESS.accessId = VALIDACCESS.accessId and "
                 "VALIDACCESS.accessFlag = 'N'").format(botId)
        check = self.sqlite_select(query)
        return check[0][0]

    ##
    # check if valid channel
    def sqlite_channel_settings(self, botId):
        return self.sqlite_select(
            "SELECT c.channelName, v.setting, s.settingValue FROM SETTINGS s JOIN CHANNELS c ON c.id = s.channelId "
            "JOIN VALIDSETTINGS v ON v.id = s.settingId WHERE s.botId = ?", (botId,))

    def sqlite_set_channel_setting(self, botId, channel, name, value, who=""):
        """Store a channel setting; None removes it."""
        found = self.sqlite_select("SELECT id FROM VALIDSETTINGS WHERE setting = ? ORDER BY id LIMIT 1", (name,))
        setting = found[0][0] if found else self.sqlite3_insert(
            "INSERT INTO VALIDSETTINGS (setting, settingType, description) VALUES (?, 1, '')", (name,))
        channels = self.sqlite_select(
            "SELECT id FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE", (botId, channel))
        for (channel_id,) in channels or ():
            self.sqlite3_update("DELETE FROM SETTINGS WHERE botId = ? AND channelId = ? AND settingId = ?",
                                (botId, channel_id, setting))
            if value is not None:
                self.sqlite3_insert(
                    "INSERT INTO SETTINGS (botId, channelId, settingId, timeSet, setBy, readOnly, settingValue) "
                    "VALUES (?, ?, ?, ?, ?, 0, ?)", (botId, channel_id, setting, time.time(), who, value))

    def sqlite_channel_words(self, botId):
        return self.sqlite_select(
            "SELECT c.channelName, w.list, w.id, w.word FROM CHANNELWORDS w JOIN CHANNELS c ON c.id = w.channelId "
            "WHERE w.botId = ? ORDER BY w.id", (botId,))

    def sqlite_add_channel_word(self, botId, channel, name, word, who=""):
        self.sqlite3_insert(
            "INSERT INTO CHANNELWORDS (botId, channelId, list, word, addedBy, added) SELECT ?, id, ?, ?, ?, ? "
            "FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE",
            (botId, name, word, who, time.time(), botId, channel))

    def sqlite_remove_channel_word(self, botId, word_id):
        self.sqlite3_update("DELETE FROM CHANNELWORDS WHERE botId = ? AND id = ?", (botId, word_id))

    def sqlite_access_hosts(self, botId, channel):
        """(user name, host mask) of everybody who has access globally or on this channel."""
        return self.sqlite_select(
            "SELECT u.username, h.hostname FROM USERSHOSTNAMES h JOIN USERS u ON u.id = h.userId "
            "WHERE h.botId = ? AND NOT EXISTS (SELECT 1 FROM SUSPENDS s WHERE s.botId = h.botId AND s.userId = u.id "
            "AND (s.channelId IS NULL OR s.channelId = (SELECT id FROM CHANNELS WHERE botId = h.botId "
            "AND channelName = ? COLLATE NOCASE)) AND (s.expires = 0 OR s.expires > ?)) "
            "AND (EXISTS (SELECT 1 FROM GLOBALACCESS g WHERE g.userId = u.id AND g.botId = h.botId) "
            "OR EXISTS (SELECT 1 FROM CHANNELACCESS a JOIN CHANNELS c ON c.id = a.channelId "
            "WHERE a.userId = u.id AND a.botId = h.botId AND c.channelName = ? COLLATE NOCASE))",
            (botId, channel or "", int(time.time()), channel or ""))

    # users: names, hosts and levels
    def sqlite_user_named(self, botId, name):
        rows = self.sqlite_select("SELECT id, username FROM USERS WHERE botId = ? AND username = ? COLLATE NOCASE "
                                  "ORDER BY username = ? DESC LIMIT 1", (botId, name, name))
        return rows[0] if rows else None

    def sqlite_rename_user(self, botId, userId, name):
        self.sqlite3_update("UPDATE USERS SET username = ? WHERE botId = ? AND id = ?", (name, botId, userId))

    def sqlite_remove_user_host(self, botId, userId, host):
        self.sqlite3_update("DELETE FROM USERSHOSTNAMES WHERE botId = ? AND userId = ? AND hostname = ?",
                            (botId, userId, host))

    def sqlite_all_user_hosts(self, botId, only_access=False):
        """(user id, name, host mask)"""
        return self.sqlite_select(
            "SELECT u.id, u.username, h.hostname FROM USERSHOSTNAMES h JOIN USERS u ON u.id = h.userId "
            "WHERE h.botId = ? AND h.hostname IS NOT NULL" + (
                " AND (u.id IN (SELECT userId FROM GLOBALACCESS) OR u.id IN (SELECT userId FROM CHANNELACCESS))"
                if only_access else ""), (botId,)) or []

    def sqlite_user_accesses(self, botId, userId):
        """(channel, flag) for each access of a user; channel None: everywhere."""
        return self.sqlite_select(
            "SELECT NULL, v.accessFlag FROM GLOBALACCESS g JOIN VALIDACCESS v ON v.accessId = g.accessId "
            "WHERE g.botId = ? AND g.userId = ? UNION ALL SELECT c.channelName, v.accessFlag FROM CHANNELACCESS a "
            "JOIN VALIDACCESS v ON v.accessId = a.accessId JOIN CHANNELS c ON c.id = a.channelId "
            "WHERE a.botId = ? AND a.userId = ?", (botId, userId, botId, userId)) or []

    # suspended access
    def sqlite_suspended(self, botId, userId=None, channel=None):
        """(name, channel or None, by, expires or 0, reason, level of who did it) of what counts on the channel."""
        return self.sqlite_select(
            "SELECT u.username, c.channelName, s.addedBy, s.expires, s.reason, s.level FROM SUSPENDS s "
            "JOIN USERS u ON u.id = s.userId LEFT JOIN CHANNELS c ON c.id = s.channelId "
            "WHERE s.botId = ? AND (? IS NULL OR s.userId = ?) AND (s.expires = 0 OR s.expires > ?) "
            "AND (s.channelId IS NULL OR c.channelName = ? COLLATE NOCASE) ORDER BY s.id",
            (botId, userId, userId, int(time.time()), channel or "")) or []

    def sqlite_suspend(self, botId, userId, channel, who, level, expires, reason):
        now = int(time.time())
        self.sqlite3_update("DELETE FROM SUSPENDS WHERE expires > 0 AND expires <= ?", (now,))
        self.sqlite3_insert(
            "INSERT INTO SUSPENDS (botId, userId, channelId, addedBy, level, added, expires, reason) VALUES (?, ?, "
            "(SELECT id FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE), ?, ?, ?, ?, ?)",
            (botId, userId, botId, channel, who, level, now, expires, reason))

    def sqlite_unsuspend(self, botId, userId, channel):
        self.sqlite3_update(
            "DELETE FROM SUSPENDS WHERE botId = ? AND userId = ? AND (channelId IS NULL OR channelId IN "
            "(SELECT id FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE))",
            (botId, userId, botId, channel))

    # automatic op and voice
    def sqlite_automodes(self, botId, userId, channel):
        return [r[0] for r in self.sqlite_select(
            "SELECT a.mode FROM AUTOMODES a LEFT JOIN CHANNELS c ON c.id = a.channelId WHERE a.botId = ? "
            "AND a.userId = ? AND (a.channelId IS NULL OR c.channelName = ? COLLATE NOCASE)",
            (botId, userId, channel)) or ()]

    def sqlite_automodes_of(self, botId, channel):
        return self.sqlite_select(
            "SELECT u.username, a.mode, c.channelName FROM AUTOMODES a JOIN USERS u ON u.id = a.userId "
            "LEFT JOIN CHANNELS c ON c.id = a.channelId WHERE a.botId = ? "
            "AND (a.channelId IS NULL OR c.channelName = ? COLLATE NOCASE) ORDER BY u.username",
            (botId, channel)) or []

    def sqlite_set_automode(self, botId, userId, channel, mode, on, who=""):
        """Returns whether it was on before."""
        where = ("botId = ? AND userId = ? AND mode = ? AND channelId IS "
                 "(SELECT id FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE)")
        values = (botId, userId, mode, botId, channel)
        had = bool(self.sqlite_select(f"SELECT 1 FROM AUTOMODES WHERE {where}", values))
        if had and not on:
            self.sqlite3_update(f"DELETE FROM AUTOMODES WHERE {where}", values)
        elif on and not had:
            self.sqlite3_insert(
                "INSERT INTO AUTOMODES (botId, userId, mode, channelId, addedBy) VALUES (?, ?, ?, "
                "(SELECT id FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE), ?)", (*values, who))
        return had

    # ignored users and users exempt from bans: (id, mask, channel, by, added, expires or 0, reason)
    def sqlite_ignores(self, botId):
        return self.sqlite_select("SELECT id, host, NULL, addedBy, added, expires, reason FROM IGNORES "
                                  "WHERE botId = ? AND host IS NOT NULL ORDER BY id DESC", (botId,)) or []

    def sqlite_put_ignore(self, botId, mask, seconds, reason, who):
        now = int(time.time())
        self.sqlite3_insert("INSERT INTO IGNORES (botId, host, added, expires, reason, addedBy) VALUES (?, ?, ?, ?, ?, ?)",
                            (botId, mask, now, now + seconds if seconds else 0, reason, who))
        self.lists_version += 1

    def sqlite_remove_ignore(self, botId, ignore_id):
        self.sqlite3_update("DELETE FROM IGNORES WHERE botId = ? AND id = ?", (botId, ignore_id))
        self.lists_version += 1

    def sqlite_exempts(self, botId):
        return self.sqlite_select(
            "SELECT e.id, e.mask, c.channelName, e.addedBy, e.added, e.expires, e.reason FROM EXEMPTS e "
            "LEFT JOIN CHANNELS c ON c.id = e.channelId WHERE e.botId = ? ORDER BY e.id DESC", (botId,)) or []

    def sqlite_put_exempt(self, botId, channel, mask, seconds, reason, who):
        now = int(time.time())
        self.sqlite3_update("DELETE FROM EXEMPTS WHERE expires > 0 AND expires <= ?", (now,))
        self.sqlite3_insert(
            "INSERT INTO EXEMPTS (botId, channelId, mask, addedBy, added, expires, reason) VALUES (?, "
            "(SELECT id FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE), ?, ?, ?, ?, ?)",
            (botId, botId, channel, mask, who, now, now + seconds if seconds else 0, reason))
        self.lists_version += 1

    def sqlite_remove_exempt(self, botId, exempt_id):
        self.sqlite3_update("DELETE FROM EXEMPTS WHERE botId = ? AND id = ?", (botId, exempt_id))
        self.lists_version += 1

    def sqlite_copy_access(self, botId, source, target, who):
        """Give the users of a channel the same access on another one, where they have none. How many."""
        rows = self.sqlite_select(
            "SELECT a.userId, a.accessId FROM CHANNELACCESS a JOIN CHANNELS c ON c.id = a.channelId WHERE a.botId = ? "
            "AND c.channelName = ? COLLATE NOCASE AND NOT EXISTS (SELECT 1 FROM CHANNELACCESS b JOIN CHANNELS d "
            "ON d.id = b.channelId WHERE b.botId = a.botId AND b.userId = a.userId AND d.channelName = ? COLLATE NOCASE)",
            (botId, source, target)) or []
        for user_id, access_id in rows:
            self.sqlite_add_channel_access(botId, target, user_id, access_id, who)
        return len(rows)

    # votes, notes and aliases
    def sqlite_votes(self, botId, channel, only_open=False):
        """(id, name, options, only users with access, added by, end or 0, closed)"""
        return self.sqlite_select(
            "SELECT v.id, v.name, v.options, v.onlyAccess, v.addedBy, v.ends, v.closed FROM VOTES v "
            "JOIN CHANNELS c ON c.id = v.channelId WHERE v.botId = ? AND c.channelName = ? COLLATE NOCASE"
            + (" AND v.closed = 0 AND (v.ends = 0 OR v.ends > ?)" if only_open else "") + " ORDER BY v.id",
            (botId, channel) + ((int(time.time()),) if only_open else ())) or []

    def sqlite_add_vote(self, botId, channel, name, options, only_access, who, ends):
        return self.sqlite3_insert(
            "INSERT INTO VOTES (botId, channelId, name, options, onlyAccess, addedBy, added, ends) SELECT ?, id, ?, ?, ?, ?, "
            "?, ? FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE",
            (botId, name, options, int(only_access), who, int(time.time()), ends, botId, channel))

    def sqlite_change_vote(self, vote_id, ends, closed):
        self.sqlite3_update("UPDATE VOTES SET ends = ?, closed = ? WHERE id = ?", (ends, int(closed), vote_id))

    def sqlite_remove_vote(self, vote_id):
        self.sqlite3_update("DELETE FROM VOTECHOICES WHERE voteId = ?", (vote_id,))
        self.sqlite3_update("DELETE FROM VOTES WHERE id = ?", (vote_id,))

    def sqlite_vote_choices(self, vote_id):
        return self.sqlite_select("SELECT nick, letter, added FROM VOTECHOICES WHERE voteId = ? ORDER BY id", (vote_id,)) or []

    def sqlite_cast_vote(self, vote_id, nick, who, host, letter):
        """False when this user, or somebody from the same host, has voted before."""
        if self.sqlite_select("SELECT 1 FROM VOTECHOICES WHERE voteId = ? AND (who = ? OR host = ?)", (vote_id, who, host)):
            return False
        self.sqlite3_insert("INSERT INTO VOTECHOICES (voteId, nick, who, host, letter, added) VALUES (?, ?, ?, ?, ?, ?)",
                            (vote_id, nick, who, host, letter, int(time.time())))
        return True

    def sqlite_username(self, botId, userId):
        found = self.sqlite_select("SELECT username FROM USERS WHERE botId = ? AND id = ?", (botId, userId))
        return found[0][0] if found else None

    def sqlite_notes(self, botId, userId):
        return self.sqlite_select("SELECT id, sender, text, added, isRead FROM NOTES WHERE botId = ? AND userId = ? "
                                  "ORDER BY id", (botId, userId)) or []

    def sqlite_unread_notes(self, botId):
        if self._unread is None or botId not in self._unread:
            rows = self.sqlite_select("SELECT userId, COUNT(*) FROM NOTES WHERE botId = ? AND isRead = 0 GROUP BY userId",
                                      (botId,))
            self._unread = {**(self._unread or {}), botId: dict(rows or ())}
        return self._unread[botId]

    def sqlite_add_note(self, botId, userId, sender, text):
        self.sqlite3_insert("INSERT INTO NOTES (botId, userId, sender, text, added) VALUES (?, ?, ?, ?, ?)",
                            (botId, userId, sender, text, int(time.time())))
        self._unread = None

    def sqlite_read_note(self, botId, note_id):
        self.sqlite3_update("UPDATE NOTES SET isRead = 1 WHERE botId = ? AND id = ?", (botId, note_id))
        self._unread = None

    def sqlite_remove_notes(self, botId, userId, note_ids):
        for note_id in note_ids:
            self.sqlite3_update("DELETE FROM NOTES WHERE botId = ? AND userId = ? AND id = ?", (botId, userId, note_id))
        self._unread = None

    def sqlite_expire_notes(self, botId):
        """Remove the read notes of users who set noteexpire, when they are older than that. Returns how many."""
        old = ("FROM NOTES WHERE botId = ? AND isRead = 1 AND added < ? - (SELECT CAST(s.settingValue AS INTEGER) "
               "FROM USERSSETTINGS s WHERE s.botId = NOTES.botId AND s.userId = NOTES.userId AND s.setting = 'noteexpire')")
        values = (botId, int(time.time()))
        count = self.sqlite_select(f"SELECT COUNT(*) {old}", values)[0][0]
        if count:
            self.sqlite3_update(f"DELETE {old}", values)
        return count

    def sqlite_aliases(self, botId):
        if self._aliases is None or botId not in self._aliases:
            found = {}
            for user_id, name, commands in self.sqlite_select(
                    "SELECT userId, name, commands FROM ALIASES WHERE botId = ?", (botId,)) or ():
                found.setdefault(user_id, {})[name] = commands
            self._aliases = {**(self._aliases or {}), botId: found}
        return self._aliases[botId]

    def sqlite_set_alias(self, botId, userId, name, commands):
        """None removes it."""
        self.sqlite3_update("DELETE FROM ALIASES WHERE botId = ? AND userId = ? AND name = ?", (botId, userId, name))
        if commands:
            self.sqlite3_insert("INSERT INTO ALIASES (botId, userId, name, commands) VALUES (?, ?, ?, ?)",
                                (botId, userId, name, commands))
        self._aliases = None

    def sqlite_bot_value(self, botId, name):
        """Something the bot remembers for itself, as text; None when there is nothing."""
        found = self.sqlite_select("SELECT value FROM BOTVALUES WHERE botId = ? AND name = ?", (botId, name))
        return found[0][0] if found else None

    def sqlite_set_bot_value(self, botId, name, value):
        self.sqlite3_insert("INSERT OR REPLACE INTO BOTVALUES (botId, name, value) VALUES (?, ?, ?)", (botId, name, value))

    def sqlite_public_stats(self, botId, channel):
        """1 when everybody may see the web statistics of the channel, 0 when not."""
        if not self.sqlite_select("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'STATS_PRIVACY'"):
            return 1
        found = self.sqlite_select("SELECT MIN(public_stats) FROM STATS_PRIVACY WHERE botId = ? AND channel = ? "
                                   "COLLATE NOCASE", (botId, channel))
        return 1 if not found or found[0][0] is None else found[0][0]

    def sqlite_set_public_stats(self, botId, channel, public):
        if not self.sqlite_select("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'STATS_PRIVACY'"):
            return
        self.sqlite3_insert("INSERT OR IGNORE INTO STATS_PRIVACY (botId, channel) VALUES (?, ?)", (botId, channel))
        self.sqlite3_update("UPDATE STATS_PRIVACY SET public_stats = ? WHERE botId = ? AND channel = ? COLLATE NOCASE",
                            (public, botId, channel))

    def sqlite_channel_quote(self, channel, but):
        """(id, quote, author) of any quote added on the channel; the one with the id `but` only when there is no other."""
        if not self.sqlite_select("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'QUOTES'"):
            return None
        found = self.sqlite_select("SELECT id, quote, author FROM QUOTES WHERE channel = ? COLLATE NOCASE "
                                   "ORDER BY id = ?, RANDOM() LIMIT 1", (channel, but))
        return found[0] if found else None

    def sqlite_validchan(self, channel):
        query = "SELECT id FROM CHANNELS WHERE channelName = ? COLLATE NOCASE"
        check = self.sqlite_select(query, (channel,))
        return bool(check)

    # auto suspend SQL procedure
    def sqlite_auto_suspend_channel(self, channel, reason):
        timestamp = time.time()
        self.sqlite3_insert("UPDATE CHANNELS SET status = 1, comment = ?, lastChangedTime = ? WHERE channelName COLLATE NOCASE = ?", (reason , timestamp, channel))
        print(f"[INFO] Marked channel {channel} as suspended in DB")

    def sqlite_unsuspend_auto_channel(self, channel):
        """Lift the suspension that the bot gave itself (status 1). One given with a command would have another status."""
        found = self.sqlite_select("SELECT 1 FROM CHANNELS WHERE channelName COLLATE NOCASE = ? AND status = 1", (channel,))
        if found:
            self.sqlite3_update("UPDATE CHANNELS SET status = 0, comment = NULL, lastChangedTime = ? "
                                "WHERE channelName COLLATE NOCASE = ? AND status = 1", (time.time(), channel))
        return bool(found)

    # get max connect time si max uptime
    def sqlite_get_bot_stats(self, bot_id):
        query = """
            SELECT maxConnectTime, maxUptime 
            FROM botsettings 
            WHERE botId = ?
        """
        result = self.sqlite_select(query, (bot_id,))
        if result:
            return result[0]  # (maxConnectTime, maxUptime)
        return (0, 0)

    # check if channel is suspended
    def sqlite_is_channel_suspended(self, channel):
        query = "SELECT status FROM CHANNELS WHERE channelName COLLATE NOCASE = ?"
        result = self.sqlite_select(query, (channel,))
        if result and result[0][0] == 1:
            return True
        return False

    # ✅ MODIFICAT: guardian-ready (stop_event, beat) + așteptare întreruptibilă
    def sqlite_update_uptime(self, selfbot, botId, stop_event, beat):
        while not stop_event.is_set():
            beat()  # puls pentru supraveghere
            timestamp = time.time()
            uptime_duration = int(timestamp - selfbot.current_start_time) if selfbot.current_start_time else 0
            connect_duration = int(timestamp - selfbot.current_connect_time) if selfbot.current_connect_time else 0

            current_max_uptime = self.sqlite_get_max_uptime(botId)
            current_max_connect = self.sqlite_get_max_ontime(botId)

            try:
                if uptime_duration > current_max_uptime:
                    self.sqlite3_insert(
                        "UPDATE BOTSETTINGS SET maxUptime = ? WHERE botId = ?",
                        (uptime_duration, botId)
                    )

                if getattr(selfbot, "connected", False) and connect_duration > current_max_connect:
                    self.sqlite3_insert(
                        "UPDATE BOTSETTINGS SET maxConnectTime = ? WHERE botId = ?",
                        (connect_duration, botId)
                    )
            except Exception as e:
                logger.error("uptime loop error: %s", e, exc_info=True)

            # înlocuiește sleep(60) cu așteptare întreruptibilă
            if stop_event.wait(60):
                break

    def sqlite_get_max_uptime(self, botId):  # get maximum uptime
        query = "SELECT maxUptime from BOTSETTINGS where botId = '{}'".format(botId)
        check = self.sqlite_select(query)
        if check:
            return check[0][0]
        else:
            return 0

    def sqlite_get_max_ontime(self, botId):  # get maximum connect time
        query = "SELECT maxConnectTime from BOTSETTINGS where botId = '{}'".format(botId)
        check = self.sqlite_select(query)
        if check:
            return check[0][0]
        else:
            return 0

    def sqlite_add_user(self, botId, username, password):
        timestamp = time.time()
        query = "INSERT INTO USERS (botid, username, password, added) VALUES (?, ?, ?, ?)"
        data = [botId, username, password, timestamp]
        last_row_id = self.sqlite3_insert(query, data)
        return last_row_id

    def sqlite_add_user_host(self, botId, userId, hostname):
        query = "INSERT INTO USERSHOSTNAMES (botid, userId, hostname) VALUES (?, ?, ?)"
        data = [botId, userId, hostname]
        self.sqlite3_insert(query, data)

    def sqlite_add_local_access(self, botId, userId, channelId, accessId, addedBy):
        timestamp = time.time()
        query = (
            "INSERT INTO CHANNELACCESS (botid, accessId, channelId, userId, addedBy, lastModifiedBy, lastModified, "
            "autoop, autovoice, autohalfop) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)")
        data = [botId, accessId, channelId, userId, addedBy, "N/A", timestamp, 0, 0, 0]
        self.sqlite3_insert(query, data)

    def sqlite_add_global_access(self, botId, userId, accessId, addedBy):
        timestamp = time.time()

        check_query = """
            SELECT 1 FROM GLOBALACCESS
            WHERE botId = ? AND userId = ?
        """
        exists = self.sqlite_select(check_query, (botId, userId))

        if exists:
            # UPDATE
            update_query = """
                UPDATE GLOBALACCESS
                SET accessId = ?, lastModifiedBy = ?, lastModified = ?
                WHERE botId = ? AND userId = ?
            """
            self.sqlite3_update(update_query, (accessId, addedBy, timestamp, botId, userId))
        else:
            # INSERT
            insert_query = """
                INSERT INTO GLOBALACCESS
                (botid, accessId, userId, addedBy, lastModifiedBy, lastModified,
                 autoop, autovoice, autohalfop)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """
            data = [botId, accessId, userId, addedBy, "N/A", timestamp, 0, 0, 0]
            self.sqlite3_insert(insert_query, data)

    def sqlite_get_access_id(self, flag):
        flags = list(flag)
        placeholders = ','.join(['?'] * len(flags))
        query = f"SELECT accessId FROM VALIDACCESS WHERE accessFlag IN ({placeholders})"
        check = self.sqlite_select(query, flags)
        if check:
            return check[0][0]
        else:
            return 0

    def sqlite_check_global_access(self, botId, userId, accessId):
        query = "SELECT COUNT(*) from GLOBALACCESS where botId = '{}' and userId = '{}' and accessId = '{}'".format(botId, userId, accessId)
        result = self.sqlite_select(query)
        return result[0][0]

    def sqlite_check_channel_access(self, botId, userId, accessId, channel):
        query = ("""
            SELECT COUNT(*) 
            FROM CHANNELACCESS ca
            JOIN CHANNELS ch ON ch.id = ca.channelId
            WHERE ch.channelName = ? COLLATE NOCASE
              AND ch.botId = ?
              AND ca.botId = ?
              AND ca.userId = ?
              and ca.accessId = ?
        """)
        result = self.sqlite_select(query, (channel, botId, botId, userId, accessId))
        return result[0][0]

    def sqlite_has_access_flags(self, botId, userId, flags, channel=None):
        flags_list = list(flags)
        placeholders = ','.join(['?'] * len(flags_list))

        if channel:
            query = f"""
                SELECT 1 FROM CHANNELACCESS ca
                JOIN VALIDACCESS va ON ca.accessId = va.accessId
                JOIN CHANNELS ch ON ca.channelId = ch.id
                WHERE ca.botId = ? AND ca.userId = ? AND ch.channelName = ? COLLATE NOCASE AND va.accessFlag IN ({placeholders})
                AND NOT EXISTS (SELECT 1 FROM SUSPENDS s WHERE s.botId = ca.botId AND s.userId = ca.userId
                    AND (s.channelId IS NULL OR s.channelId = ca.channelId) AND (s.expires = 0 OR s.expires > ?))
                LIMIT 1
            """
            params = [botId, userId, channel] + flags_list + [int(time.time())]
        else:
            query = f"""
                SELECT 1 FROM GLOBALACCESS ga
                JOIN VALIDACCESS va ON ga.accessId = va.accessId
                WHERE ga.botId = ? AND ga.userId = ? AND va.accessFlag IN ({placeholders})
                AND NOT EXISTS (SELECT 1 FROM SUSPENDS s WHERE s.botId = ga.botId AND s.userId = ga.userId
                    AND s.channelId IS NULL AND (s.expires = 0 OR s.expires > ?))
                LIMIT 1
            """
            params = [botId, userId] + flags_list + [int(time.time())]

        return bool(self.sqlite_select(query, tuple(params)))

    def sqlite_handle(self, botId, nickname, nick_host):
        full = f"{nickname}!{nick_host}"

        query = """
                SELECT u.id, u.username
                FROM USERS u
                         JOIN USERSHOSTNAMES h ON h.userId = u.id AND h.botId = u.botId
                WHERE u.botId = ?
                  AND ? LIKE REPLACE(REPLACE(REPLACE(REPLACE(REPLACE(h.hostname, '\\', '\\\\'), '%', '\\%'), '_', '\\_'),
                                             '*', '%'), '?', '_') ESCAPE '\\'
                    COLLATE NOCASE
                  AND h.hostname NOT GLOB '*![*]@[*]'
                    LIMIT 1 \
                """
        # nick!*@* (and *!*@*) fit anybody with the nick: those wait for the network's service, see core/user_login.py
        rows = self.sqlite_select(query, (botId, full))
        return rows[0] if rows else None

    def sqlite_account_users(self, botId, nickname):
        """The users saved as nick!*@* for this nick: (id, username)."""
        return [tuple(r) for r in self.sqlite_select(
            "SELECT u.id, u.username FROM USERS u JOIN USERSHOSTNAMES h ON h.userId = u.id AND h.botId = u.botId "
            "WHERE u.botId = ? AND h.hostname = ? COLLATE NOCASE", (botId, f"{nickname}!*@*"))]

    # host for user exists
    def sqlite_check_user_host_exists(self, botId, userId, hostname):
        query = "SELECT 1 FROM USERSHOSTNAMES WHERE botId = ? AND userId = ? AND LOWER(hostname) = LOWER(?) LIMIT 1"
        result = self.sqlite_select(query, (botId, userId, hostname))
        return bool(result)

    def sqlite_has_local_access(self, botId, userId, channel):
        query = """
            SELECT 1 FROM CHANNELACCESS ca
            JOIN CHANNELS ch ON ca.channelId = ch.id
            WHERE ca.botId = ? AND ca.userId = ? AND ch.channelName COLLATE NOCASE = ?
            LIMIT 1
        """
        return bool(self.sqlite_select(query, (botId, userId, channel)))

    def sqlite_get_channel_id(self, botId, channel_name):
        query = "SELECT id FROM CHANNELS WHERE botId = ? AND channelName COLLATE NOCASE = ?"
        result = self.sqlite_select(query, (botId, channel_name))
        return result[0][0] if result else None

    def sqlite_create_user_with_host(self, botId, nickname, host):
        userId = self.sqlite_add_user(botId, nickname, "")
        self.sqlite_add_user_host(botId, userId, host)
        return userId

    def sqlite_get_user_channel_access_id(self, botId, userId, channel):
        query = """
            SELECT ca.accessId
            FROM CHANNELACCESS ca
            JOIN CHANNELS ch ON ca.channelId = ch.id
            WHERE ca.botId = ? AND ca.userId = ? AND ch.channelName COLLATE NOCASE = ?
        """
        result = self.sqlite_select(query, (botId, userId, channel))
        return result[0][0] if result else None

    def sqlite_get_flag_by_access_id(self, accessId):
        query = "SELECT accessFlag FROM VALIDACCESS WHERE accessId = ?"
        result = self.sqlite_select(query, (accessId,))
        return result[0][0] if result else None

    def sqlite_list_users_by_access(self, botId, channel, flag):
        query = """
            SELECT u.username, va.accessFlag, va.accessName
            FROM USERS u
            JOIN CHANNELACCESS ca ON ca.userId = u.id
            JOIN VALIDACCESS va ON va.accessId = ca.accessId
            JOIN CHANNELS ch ON ch.id = ca.channelId
            WHERE ch.channelName COLLATE NOCASE = ? AND ch.botId = ? AND va.accessFlag = ?
        """
        return self.sqlite_select(query, (channel, botId, flag))

    def sqlite_get_max_flag(self, botId, userId, channel=None):
        flag_priority = {
            'N': 1, 'n': 2, 'm': 3, 'M': 4,
            'A': 5, 'O': 6, 'V': 7, 'P': 8, 'B': 9
        }

        flags = []

        query = """
                        SELECT va.accessFlag FROM VALIDACCESS va
                        JOIN GLOBALACCESS ga ON ga.accessId = va.accessId
                        WHERE ga.botId = ? AND ga.userId = ?
                    """
        results = self.sqlite_select(query, (botId, userId))
        flags = [row[0] for row in results]
        if not flags:
            query = """
                            SELECT va.accessFlag FROM VALIDACCESS va
                            JOIN CHANNELACCESS ca ON ca.accessId = va.accessId
                            JOIN CHANNELS ch ON ca.channelId = ch.id
                            WHERE ca.botId = ? AND ca.userId = ? AND ch.channelName COLLATE NOCASE = ?
                        """
            results = self.sqlite_select(query, (botId, userId, channel))
            flags = [row[0] for row in results]
            if not flags:
                return None
            else:
                return min(flags, key=lambda f: flag_priority.get(f, 100))
        else:
            return min(flags, key=lambda f: flag_priority.get(f, 100))

    def sqlite_list_all_global_access(self, botId):
        query = """
            SELECT u.username, va.accessFlag
            FROM USERS u
            JOIN GLOBALACCESS ga ON u.id = ga.userId
            JOIN VALIDACCESS va ON ga.accessId = va.accessId
            WHERE ga.botId = ?
        """
        return self.sqlite_select(query, (botId,))

    def sqlite_list_all_channel_access(self, botId, channel):
        query = """
            SELECT u.username, va.accessFlag
            FROM USERS u
            JOIN CHANNELACCESS ca ON u.id = ca.userId
            JOIN CHANNELS ch ON ca.channelId = ch.id
            JOIN VALIDACCESS va ON ca.accessId = va.accessId
            WHERE ca.botId = ? AND ch.channelName COLLATE NOCASE = ?
        """
        return self.sqlite_select(query, (botId, channel))

    def sqlite_list_global_users_by_flag(self, botId, flag):
        query = """
            SELECT u.username
            FROM USERS u
            JOIN GLOBALACCESS ga ON u.id = ga.userId
            JOIN VALIDACCESS va ON ga.accessId = va.accessId
            WHERE ga.botId = ? AND va.accessFlag = ?
        """
        return [row[0] for row in self.sqlite_select(query, (botId, flag))]

    def sqlite_get_user_by_handle(self, botId, handle):
        """
        Return userId for a given handle (account name) regardless of host, or None.
        """
        rows = self.sqlite_select(
            "SELECT id FROM USERS WHERE botId = ? AND username = ? LIMIT 1",
            [botId, handle]
        )
        if rows:
            r = rows[0]
            return r[0] if isinstance(r, (list, tuple)) else r
        return None

    def sqlite_get_user_by_hostmask(self, botId, hostmask):
        """
        Return userId owning an exact hostmask entry (e.g. *!*@193.226.56.130) from USERSHOSTS.
        Adjust table/column names if yours differ.
        """
        rows = self.sqlite_select(
            "SELECT userId FROM USERSHOSTS WHERE botId = ? AND host = ? LIMIT 1",
            [botId, hostmask]
        )
        if rows:
            r = rows[0]
            return r[0] if isinstance(r, (list, tuple)) else r
        return None

    def sqlite_add_channel_access(self, botId, channel, userId, accessId, addedBy):
        chan_id_query = "SELECT id FROM CHANNELS WHERE botId = ? AND channelName COLLATE NOCASE = ?"
        channelId = self.sqlite_select(chan_id_query, (botId, channel))

        if not channelId:
            return False
        channelId = channelId[0][0]
        check_query = "SELECT * FROM CHANNELACCESS WHERE botId = ? AND channelId = ? AND userId = ?"
        exists = self.sqlite_select(check_query, (botId, channelId, userId))

        now = datetime.datetime.now()
        if exists:
            # Update
            update_query = """
                UPDATE CHANNELACCESS
                SET accessId = ?, lastModifiedBy = ?, lastModified = ?
                WHERE botId = ? AND channelId = ? AND userId = ?
            """
            self.sqlite3_insert(update_query, (accessId, addedBy, now, botId, channelId, userId))
        else:
            # Insert
            insert_query = """
                INSERT INTO CHANNELACCESS (botId, accessId, channelId, userId, addedBy, lastModifiedBy, lastModified)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            self.sqlite3_insert(insert_query, (botId, accessId, channelId, userId, addedBy, addedBy, now))
        return True

    def sqlite_delete_global_access(self, botId, userId):
        query = "DELETE FROM GLOBALACCESS WHERE botId = ? AND userId = ?"
        self.sqlite3_update(query, (botId, userId))

    def sqlite_delete_channel_access(self, botId, userId, channel):
        channel_id_query = "SELECT id FROM CHANNELS WHERE botId = ? AND channelName = ? COLLATE NOCASE"
        result = self.sqlite_select(channel_id_query, (botId, channel))
        if not result:
            return False
        channelId = result[0][0]
        query = "DELETE FROM CHANNELACCESS WHERE botId = ? AND userId = ? AND channelId = ?"
        self.sqlite3_update(query, (botId, userId, channelId))
        return True

    def sqlite_delete_user(self, botId, userId):
        queries = [
            "DELETE FROM USERSHOSTNAMES WHERE botId = ? AND userId = ?",
            "DELETE FROM USERSSETTINGS WHERE botId = ? AND userId = ?",
            "DELETE FROM GLOBALACCESS WHERE botId = ? AND userId = ?",
            "DELETE FROM CHANNELACCESS WHERE botId = ? AND userId = ?",
            "DELETE FROM USERLOGINS WHERE botId = ? AND userId = ?",
            "DELETE FROM SUSPENDS WHERE botId = ? AND userId = ?",
            "DELETE FROM AUTOMODES WHERE botId = ? AND userId = ?",
            "DELETE FROM NOTES WHERE botId = ? AND userId = ?",
            "DELETE FROM ALIASES WHERE botId = ? AND userId = ?",
            "DELETE FROM USERS WHERE botId = ? AND id = ?"
        ]
        for q in queries:
            self.sqlite3_update(q, (botId, userId))
        self._unread = self._aliases = None

    def sqlite_get_channel_info(self, botId, channel):
        query = """
            SELECT addedBy, addedTime, status, comment
            FROM CHANNELS
            WHERE botId = ? AND channelName COLLATE NOCASE = ?
            COLLATE NOCASE
        """
        result = self.sqlite_select(query, (botId, channel))
        return result[0] if result else None

    def sqlite_get_user_added_time(self, botId, userId):
        query = "SELECT added FROM USERS WHERE botId = ? AND id = ?"
        result = self.sqlite_select(query, (botId, userId))
        return result[0][0] if result else None

    def sqlite_get_user_hosts(self, botId, userId):
        query = "SELECT hostname FROM USERSHOSTNAMES WHERE botId = ? AND userId = ?"
        results = self.sqlite_select(query, (botId, userId))
        return [row[0] for row in results]

    def sqlite_get_user_logins(self, botId, userId):
        query = "SELECT nick, host, timestamp FROM USERLOGINS WHERE botId = ? AND userId = ? ORDER BY timestamp DESC"
        return self.sqlite_select(query, (botId, userId))

    def sqlite_user_has_global_access(self, botId, userId):
        query = "SELECT 1 FROM GLOBALACCESS WHERE botId = ? AND userId = ? LIMIT 1"
        return bool(self.sqlite_select(query, (botId, userId)))

    def sqlite_user_has_channel_access(self, botId, userId, channel):
        query = """
            SELECT 1
            FROM CHANNELACCESS ca
            JOIN CHANNELS ch ON ca.channelId = ch.id
            WHERE ca.botId = ? AND ch.channelName COLLATE NOCASE = ? AND ca.userId = ?
            COLLATE NOCASE LIMIT 1
        """
        return bool(self.sqlite_select(query, (botId, channel, userId)))

    def sqlite_get_user_settings(self, botId, userId):
        query = "SELECT setting, settingValue FROM USERSSETTINGS WHERE botId = ? AND userId = ?"
        results = self.sqlite_select(query, (botId, userId))
        return {row[0]: row[1] for row in results}

    def sqlite_get_user_audit(self, botId, userId):
        query_gl = "SELECT addedBy, lastModifiedBy FROM GLOBALACCESS WHERE botId = ? AND userId = ?"
        gl = self.sqlite_select(query_gl, (botId, userId))
        if gl:
            return gl[0]

        query_ch = """
            SELECT ca.addedBy, lastModifiedBy FROM CHANNELACCESS ca
            JOIN CHANNELS ch ON ca.channelId = ch.id
            WHERE ca.botId = ? AND ca.userId = ?
            LIMIT 1
        """
        ch = self.sqlite_select(query_ch, (botId, userId))
        return ch[0] if ch else (None, None)

    def create_seen_tables(self):
        """
        Creates SEEN if missing (including join_ts) + indexes & unique key.
        """
        self.sqlite3_execute("""
                            CREATE TABLE IF NOT EXISTS SEEN
                            (
                                id
                                INTEGER
                                PRIMARY
                                KEY
                                AUTOINCREMENT,
                                botId
                                INTEGER
                                NOT
                                NULL,
                                channel
                                TEXT
                                NOT
                                NULL,
                                nick
                                TEXT
                                NOT
                                NULL,
                                host
                                TEXT,
                                ident
                                TEXT,
                                last_event
                                TEXT
                                NOT
                                NULL,   -- JOIN|PART|KICK|QUIT|NICK
                                reason
                                TEXT,   -- optional (kick/part reason)
                                last_ts
                                INTEGER
                                NOT
                                NULL,   -- last activity timestamp
                                join_ts
                                INTEGER -- last JOIN timestamp (persisted)
                            );
                            """)
        # Migration: Add join_ts column if it doesn't exist (for old databases)
        # CRITICAL: Must check BEFORE attempting ALTER to avoid duplicate column error
        try:
            # Check if column exists using PRAGMA
            columns_check = self.sqlite_select("PRAGMA table_info(SEEN)", ())
            if columns_check:
                column_names = [row[1] for row in columns_check]

                # Only add if missing
                if 'join_ts' not in column_names:
                    logger.info("🔄 Migrating SEEN table: adding join_ts column")
                    self.sqlite3_execute("ALTER TABLE SEEN ADD COLUMN join_ts INTEGER")
                    logger.info("✅ SEEN migration complete")
                else:
                    logger.debug("SEEN table already has join_ts column, skipping migration")
        except Exception as e:
            # Log but don't crash - table might already be correct
            logger.warning(f"SEEN migration check failed (non-critical): {e}")
        self.sqlite3_execute("""
                            CREATE UNIQUE INDEX IF NOT EXISTS idx_seen_unique
                                ON SEEN(botId, channel, nick COLLATE NOCASE);
                            """)
        self.sqlite3_execute("CREATE INDEX IF NOT EXISTS idx_seen_ts ON SEEN(last_ts DESC);")
        self.sqlite3_execute("CREATE INDEX IF NOT EXISTS idx_seen_host ON SEEN(host);")

    # statistics that are counts: rebuilt from IRC_EVENTS when channel names are joined
    _STATS_COUNTERS = ("STATS_DAILY", "STATS_HOURLY", "STATS_CHANNEL", "STATS_WORDS_DAILY", "STATS_REPLY_PAIRS")

    def sqlite_merge_channel_spellings(self):
        """IRC ignores case in channel names. Up to 1.1.0 the bot did not, so #BT and #bt were stored
        apart: seen, quotes, bans and statistics. They are joined once under the name in CHANNELS."""
        tables = {}
        for (t,) in self.sqlite_select("SELECT name FROM sqlite_master WHERE type = 'table' AND name != 'CHANNELS'"):
            cols = [c[1] for c in self.sqlite_select(f"PRAGMA table_info({t})")]
            if "channel" in cols:
                tables[t] = "botId" in cols
        spellings = {}
        for t, has_bot in tables.items():
            bot_col = "botId" if has_bot else "NULL"
            for bot, chan in self.sqlite_select(f"SELECT DISTINCT {bot_col}, channel FROM {t} WHERE channel LIKE '#%'"):
                spellings.setdefault((bot, chan.lower()), set()).add(chan)
        stored = {}
        for bot, c in self.sqlite_select("SELECT botId, channelName FROM CHANNELS"):
            stored[(bot, c.lower())] = stored[(None, c.lower())] = c  # QUOTES has no botId
        merges = []
        for key, names in spellings.items():
            name = stored.get(key) or min(names)
            if names - {name}:
                merges.append((key[0], name))
        if not merges:
            return

        recount = False
        if "IRC_EVENTS" in tables and "STATS_DAILY" in tables and "STATS_AGGREGATOR_STATE" in [
                t for (t,) in self.sqlite_select("SELECT name FROM sqlite_master WHERE type = 'table'")]:
            first_ts = self.sqlite_select("SELECT MIN(ts) FROM IRC_EVENTS")[0][0]
            first_day = self.sqlite_select("SELECT MIN(date) FROM STATS_DAILY")[0][0]
            recount = first_day is None or (
                first_ts is not None and time.strftime("%Y-%m-%d", time.localtime(first_ts)) <= first_day)

        for bot, name in merges:
            if "SEEN" in tables and bot is not None:  # one row for each person: the newest
                self.sqlite3_update(
                    "DELETE FROM SEEN WHERE botId = ? AND channel = ? COLLATE NOCASE AND rowid NOT IN ("
                    "SELECT (SELECT s.rowid FROM SEEN s WHERE s.botId = g.botId AND s.channel = ? COLLATE NOCASE "
                    "AND s.nick = g.nick COLLATE NOCASE ORDER BY s.last_ts DESC LIMIT 1) "
                    "FROM (SELECT DISTINCT botId, LOWER(nick) AS nick FROM SEEN WHERE botId = ? "
                    "AND channel = ? COLLATE NOCASE) g)", (bot, name, name, bot, name))
            public = None
            if "STATS_PRIVACY" in tables and bot is not None:
                public = self.sqlite_select("SELECT MIN(public_stats) FROM STATS_PRIVACY "
                                            "WHERE botId = ? AND channel = ? COLLATE NOCASE", (bot, name))[0][0]
            for t, has_bot in tables.items():
                if recount and t in self._STATS_COUNTERS or has_bot != (bot is not None):
                    continue  # counts are emptied below and counted again
                where = ("botId = ? AND " if has_bot else "") + "channel = ? COLLATE NOCASE AND channel != ?"
                args = ((bot,) if has_bot else ()) + (name, name)
                self.sqlite3_update(f"UPDATE OR IGNORE {t} SET channel = ? WHERE {where}", (name, *args))
                if t not in self._STATS_COUNTERS:  # what is left would be a second copy; counts are kept
                    self.sqlite3_update(f"DELETE FROM {t} WHERE {where}", args)
            if public is not None:
                self.sqlite3_update("UPDATE STATS_PRIVACY SET public_stats = ? WHERE botId = ? AND channel = ?",
                                    (public, bot, name))
        if recount:
            for t in self._STATS_COUNTERS:
                if t in tables:
                    self.sqlite3_update(f"DELETE FROM {t}", ())
            self.sqlite3_update("INSERT OR REPLACE INTO STATS_AGGREGATOR_STATE (id, last_processed_id) VALUES (1, 0)", ())
        logger.info(f"Joined the spellings of {len(merges)} channel(s): "
                    f"{', '.join(n for _, n in merges)}" + ("; the statistics are counted again" if recount else ""))

    def sqlite3_createTables(self):
        users_query = """ CREATE TABLE IF NOT EXISTS USERS (
                               botId INTEGER NOT NULL,
                               id INTEGER PRIMARY KEY AUTOINCREMENT,
                               username TEXT NOT NULL,
                               password TEXT,
                               added TIMESTAMP,
                               FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId) ON UPDATE NO ACTION ON DELETE CASCADE
                        ); """
        users_hostnames = """ CREATE TABLE IF NOT EXISTS USERSHOSTNAMES (
                                botId INTEGER NOT NULL,
                                userId INTEGER NOT NULL,
                                hostname TEXT,
                                FOREIGN KEY (userId) REFERENCES USERS(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                                FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId) ON UPDATE NO ACTION ON DELETE CASCADE
        );"""
        users_settings = """ CREATE TABLE IF NOT EXISTS USERSSETTINGS (
                                botId INTEGER NOT NULL,
                                userId INTEGER NOT NULL,
                                setting TEXT,
                                settingValue TEXT,
                                FOREIGN KEY (userId) REFERENCES USERS(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                                FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId) ON UPDATE NO ACTION ON DELETE CASCADE
        );"""
        channels_query = """ CREATE TABLE IF NOT EXISTS CHANNELS (
                                 botId INTEGER NOT NULL,
                                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                                 channelName TEXT NOT NULL,
                                 addedBy TEXT,
                                 addedTime TIMESTAMP,
                                 status INTEGER,
                                 lastChangedTime TIMESTAMP,
                                 comment TEXT,
                                 FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId) ON UPDATE NO ACTION ON DELETE CASCADE
                        ); """
        channel_settings = """ CREATE TABLE IF NOT EXISTS SETTINGS (
                                   botId INTEGER NOT NULL,
                                   channelId INTEGER NOT NULL,
                                   settingId INTEGER NOT NULL,
                                   timeSet TIMESTAMP,
                                   setBy TEXT,
                                   readOnly INTEGER,
                                   settingValue TEXT,
                                   FOREIGN KEY (channelId) REFERENCES CHANNELS(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                                   FOREIGN KEY (settingId) REFERENCES VALIDSETTINGS(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                                   FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId) ON UPDATE NO ACTION ON DELETE CASCADE
                        ); """
        channel_words = """ CREATE TABLE IF NOT EXISTS CHANNELWORDS (
                                id INTEGER PRIMARY KEY AUTOINCREMENT,
                                botId INTEGER NOT NULL,
                                channelId INTEGER NOT NULL,
                                list TEXT NOT NULL,
                                word TEXT NOT NULL,
                                addedBy TEXT,
                                added TIMESTAMP,
                                FOREIGN KEY (channelId) REFERENCES CHANNELS(id) ON UPDATE NO ACTION ON DELETE CASCADE
                        ); """
        valid_settings = """ CREATE TABLE IF NOT EXISTS VALIDSETTINGS (
                                 id INTEGER PRIMARY KEY AUTOINCREMENT,
                                 setting TEXT NOT NULL,
                                 settingType INTEGER,
                                 description TEXT
                        ); """
        channel_access = """ CREATE TABLE IF NOT EXISTS CHANNELACCESS (
                                botId INTEGER NOT NULL,
                                accessId INTEGER NOT NULL,
                                channelId INTEGER NOT NULL,
                                userId INTEGER NOT NULL,
                                addedBy TEXT,
                                lastModifiedBy TEXT,
                                lastModified TIMESTAMP,
                                autoop INTEGER,
                                autovoice INTEGER,
                                autohalfop INTEGER,
                                FOREIGN KEY (userId) REFERENCES USERS(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                                FOREIGN KEY (accessId) REFERENCES VALIDACCESS(accessId) ON UPDATE NO ACTION ON DELETE CASCADE,
                                FOREIGN KEY (channelId) REFERENCES CHANNELS(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                                FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId) ON UPDATE NO ACTION ON DELETE CASCADE
                        );"""
        global_access = """ CREATE TABLE IF NOT EXISTS GLOBALACCESS (
                                botId INTEGER NOT NULL,
                                accessId INTEGER NOT NULL,
                                userId INTEGER NOT NULL,
                                addedby TEXT,
                                lastModifiedBy TEXT,
                                lastModified TIMESTAMP,
                                autoop INTEGER,
                                autovoice INTEGER,
                                autohalfop INTEGER,
                                FOREIGN KEY (userId) REFERENCES USERS(id) ON UPDATE NO ACTION ON DELETE CASCADE,
                                FOREIGN KEY (accessId) REFERENCES VALIDACCESS(accessId) ON UPDATE NO ACTION ON DELETE CASCADE,
                                FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId) ON UPDATE NO ACTION ON DELETE CASCADE
        );"""
        valid_access = """ CREATE TABLE IF NOT EXISTS VALIDACCESS (
                                accessId INTEGER PRIMARY KEY AUTOINCREMENT,
                                accessType VARCHAR(32),
                                accessFlag VARCHAR(32),
                                accessName VARCHAR(32),
                                description TEXT
        );"""
        bot_settings = """ CREATE TABLE IF NOT EXISTS BOTSETTINGS (
                                botId INTEGER PRIMARY KEY AUTOINCREMENT,
                                botUsername VARCHAR(32),
                                botNick VARCHAR(32),
                                botRealname TEXT,
                                botAway TEXT,
                                bornTime TIMESTAMP,
                                maxConnectTime INTEGER,
                                maxUptime INTEGER
        );"""

        user_logins = """
            CREATE TABLE IF NOT EXISTS USERLOGINS (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                botId INTEGER NOT NULL,
                userId INTEGER,
                nick TEXT,
                host TEXT,
                success INTEGER NOT NULL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId),
                FOREIGN KEY (userId) REFERENCES USERS(id)
            );
            """

        ignores = """
            CREATE TABLE IF NOT EXISTS IGNORES (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            botId INTEGER NOT NULL,
            host TEXT,
            added TIMESTAMP,
            expires TIMESTAMP,
            reason TEXT,
            FOREIGN KEY (botId) REFERENCES BOTSETTINGS(botId)
            )
        """

        bans_local = """
        CREATE TABLE IF NOT EXISTS bans_local (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    botId TEXT NOT NULL,
    channel TEXT NOT NULL,                 -- channel where ban is set (like '#BT')
    setter_userId INTEGER,                 -- user id who set the ban (nullable)
    setter_nick TEXT,                      -- textual nick who set the ban (best-effort)
    ban_mask TEXT NOT NULL,                -- the mask string as given (or normalized)
    ban_type TEXT NOT NULL,                -- 'mask' | 'regex'
    sticky INTEGER DEFAULT 0,              -- 1 = sticky, 0 = not sticky
    reason TEXT,
    created_at INTEGER NOT NULL,           -- epoch seconds
    duration_seconds INTEGER,              -- null=permanent, else seconds
    expires_at INTEGER,                    -- epoch seconds, null if permanent
    last_action_at INTEGER,                -- epoch seconds when bot last applied a ban using this mask
    times_applied INTEGER DEFAULT 0        -- how many times bot applied the ban
)
        """

        bans_global = """
        CREATE TABLE IF NOT EXISTS bans_global (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    botId TEXT NOT NULL,
    setter_userId INTEGER,
    setter_nick TEXT,
    ban_mask TEXT NOT NULL,
    ban_type TEXT NOT NULL,                -- 'mask' | 'regex'
    sticky INTEGER DEFAULT 0,
    reason TEXT,
    created_at INTEGER NOT NULL,
    duration_seconds INTEGER,
    expires_at INTEGER,
    last_action_at INTEGER,
    times_applied INTEGER DEFAULT 0
)
        """


        self.sqlite3_execute(bot_settings)
        self.sqlite3_execute(valid_settings)
        self.sqlite3_execute(channels_query)
        self.sqlite3_execute(users_query)
        self.sqlite3_execute(users_settings)
        self.sqlite3_execute(users_hostnames)
        self.sqlite3_execute(channel_settings)
        self.sqlite3_execute(valid_access)
        self.sqlite3_execute(channel_access)
        self.sqlite3_execute(global_access)
        self.sqlite3_execute(user_logins)
        self.sqlite3_execute(ignores)
        self.create_seen_tables()
        self.sqlite3_execute(channel_words)
        # channelId NULL: on all channels; expires 0: until it is removed
        owner = ("FOREIGN KEY (channelId) REFERENCES CHANNELS(id) ON DELETE CASCADE, "
                 "FOREIGN KEY (userId) REFERENCES USERS(id) ON DELETE CASCADE")
        self.sqlite3_execute(f"""CREATE TABLE IF NOT EXISTS SUSPENDS (
            id INTEGER PRIMARY KEY AUTOINCREMENT, botId INTEGER NOT NULL, userId INTEGER NOT NULL, channelId INTEGER,
            addedBy TEXT, level INTEGER, added INTEGER, expires INTEGER NOT NULL DEFAULT 0, reason TEXT, {owner})""")
        self.sqlite3_execute(f"""CREATE TABLE IF NOT EXISTS AUTOMODES (
            id INTEGER PRIMARY KEY AUTOINCREMENT, botId INTEGER NOT NULL, userId INTEGER NOT NULL, channelId INTEGER,
            mode TEXT NOT NULL, addedBy TEXT, {owner})""")
        self.sqlite3_execute("""CREATE TABLE IF NOT EXISTS EXEMPTS (
            id INTEGER PRIMARY KEY AUTOINCREMENT, botId INTEGER NOT NULL, channelId INTEGER, mask TEXT NOT NULL,
            addedBy TEXT, added INTEGER, expires INTEGER NOT NULL DEFAULT 0, reason TEXT,
            FOREIGN KEY (channelId) REFERENCES CHANNELS(id) ON DELETE CASCADE)""")
        of_channel = "FOREIGN KEY (channelId) REFERENCES CHANNELS(id) ON DELETE CASCADE"
        of_user = "FOREIGN KEY (userId) REFERENCES USERS(id) ON DELETE CASCADE"
        self.sqlite3_execute(f"""CREATE TABLE IF NOT EXISTS VOTES (
            id INTEGER PRIMARY KEY AUTOINCREMENT, botId INTEGER NOT NULL, channelId INTEGER NOT NULL, name TEXT NOT NULL,
            options TEXT NOT NULL, onlyAccess INTEGER NOT NULL DEFAULT 0, addedBy TEXT, added INTEGER,
            ends INTEGER NOT NULL DEFAULT 0, closed INTEGER NOT NULL DEFAULT 0, {of_channel})""")
        self.sqlite3_execute("""CREATE TABLE IF NOT EXISTS VOTECHOICES (
            id INTEGER PRIMARY KEY AUTOINCREMENT, voteId INTEGER NOT NULL, nick TEXT, who TEXT NOT NULL, host TEXT,
            letter TEXT NOT NULL, added INTEGER, FOREIGN KEY (voteId) REFERENCES VOTES(id) ON DELETE CASCADE)""")
        self.sqlite3_execute(f"""CREATE TABLE IF NOT EXISTS NOTES (
            id INTEGER PRIMARY KEY AUTOINCREMENT, botId INTEGER NOT NULL, userId INTEGER NOT NULL, sender TEXT,
            text TEXT NOT NULL, added INTEGER, isRead INTEGER NOT NULL DEFAULT 0, {of_user})""")
        self.sqlite3_execute(f"""CREATE TABLE IF NOT EXISTS ALIASES (
            id INTEGER PRIMARY KEY AUTOINCREMENT, botId INTEGER NOT NULL, userId INTEGER NOT NULL, name TEXT NOT NULL,
            commands TEXT NOT NULL, {of_user})""")
        self.sqlite3_execute("CREATE TABLE IF NOT EXISTS BOTVALUES (botId INTEGER NOT NULL, name TEXT NOT NULL, value TEXT, "
                             "PRIMARY KEY (botId, name))")
        if "addedBy" not in [column[1] for column in self.sqlite_select("PRAGMA table_info(IGNORES)") or ()]:
            self.sqlite3_execute("ALTER TABLE IGNORES ADD COLUMN addedBy TEXT")
        self.sqlite3_execute(bans_local)
        self.sqlite3_execute(bans_global)
        # a master has access on all channels; those of one channel, from older versions, become managers there
        old = self.sqlite_select("SELECT COUNT(*) FROM CHANNELACCESS WHERE accessId IN (SELECT accessId FROM VALIDACCESS "
                                 "WHERE accessFlag = 'm')")
        if old and old[0][0]:
            self.sqlite3_update("UPDATE CHANNELACCESS SET accessId = (SELECT accessId FROM VALIDACCESS WHERE accessFlag = 'M') "
                                "WHERE accessId IN (SELECT accessId FROM VALIDACCESS WHERE accessFlag = 'm')", ())
            logger.info(f"{old[0][0]} masters of one channel are managers there now; a master has access on all channels")
        self.sqlite_merge_channel_spellings()

        indexes = [
            "CREATE INDEX IF NOT EXISTS idx_users_bot ON USERS(botId)",
            "CREATE INDEX IF NOT EXISTS idx_users_username ON USERS(botId, username COLLATE NOCASE)",
            "CREATE INDEX IF NOT EXISTS idx_hosts_user ON USERSHOSTNAMES(botId, userId)",
            "CREATE INDEX IF NOT EXISTS idx_hosts_hostname ON USERSHOSTNAMES(botId, hostname COLLATE NOCASE)",
            "CREATE INDEX IF NOT EXISTS idx_channels_name ON CHANNELS(botId, channelName COLLATE NOCASE)",
            "CREATE INDEX IF NOT EXISTS idx_channelaccess_keys ON CHANNELACCESS(botId, channelId, userId)",
            "CREATE INDEX IF NOT EXISTS idx_globalaccess_keys ON GLOBALACCESS(botId, userId)",
            "CREATE INDEX IF NOT EXISTS idx_validaccess_flag ON VALIDACCESS(accessFlag)",
            "CREATE INDEX IF NOT EXISTS idx_userlogins_user ON USERLOGINS(botId, userId, timestamp)",
            "CREATE INDEX IF NOT EXISTS idx_suspends_user ON SUSPENDS(botId, userId)",
            "CREATE INDEX IF NOT EXISTS idx_automodes_user ON AUTOMODES(botId, userId)",
            "CREATE INDEX IF NOT EXISTS idx_ignores_bot_host ON IGNORES(botId, host)",
            "CREATE INDEX IF NOT EXISTS idx_bans_global_bot ON bans_global(botId)",
            "CREATE INDEX IF NOT EXISTS idx_bans_global_expires ON bans_global(expires_at)"
        ]
        for q in indexes:
            self.sqlite3_execute(q)
