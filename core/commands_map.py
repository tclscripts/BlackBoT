# commands_map.py

from core.environment_config import config

# ───────────────────────────────────────────────
# Implemented commands with their configuration
# ───────────────────────────────────────────────

# What "help" shows together, in this order. A command that is not here appears under "bot".
command_groups = {
    'channel': ['op', 'deop', 'voice', 'devoice', 'hop', 'hdeop', 'cycle', 'say', 'channels', 'addchan', 'delchan'],
    'bans': ['ban', 'unban'],
    'users': ['userlist', 'info', 'add', 'delacc', 'del'],
    'account': ['hello', 'auth', 'deauth', 'pass', 'newpass', 'myset'],
    'tools': ['user', 'dns', 'ping', 'asn', 'version'],
    'bot': ['status', 'uptime', 'update', 'restart', 'rehash', 'jump', 'die', 'chat', 'botlink',
            'listplugins', 'plugininfo', 'loadplugin', 'unloadplugin', 'reloadplugin'],
}

command_definitions = [
    {'name': 'hello',
     'description': 'Send a private greeting to the owner when the bot is fresh/just started.\nUsage: !hello',
     'flags': '-', 'id': '1'},

    {'name': 'addchan',
     'description': 'Join and register a channel in the database.\nUsage: !addchan #channel\nNotes: Persists in DB and bot will rejoin on next start.',
     'flags': 'Nn', 'id': '2'},

    {'name': 'delchan',
     'description': 'Part and unregister a channel from the database.\nUsage: !delchan #channel\nNotes: Removes from DB; bot will no longer auto-join.',
     'flags': 'Nn', 'id': '3'},

    {'name': 'say',
     'description': 'Send a message to a channel.\nUsage: !say [#channel] <text>\nNotes: Respects flood limits and message splitting.',
     'flags': 'NnMA', 'id': '4'},

    {'name': 'jump',
     'description': 'Switch to the next server from settings.\nUsage: !jump\nNotes: Disconnects and reconnects to the next entry.',
     'flags': 'Nn', 'id': '5'},

    {'name': 'restart',
     'description': 'Restart the bot process gracefully.\nUsage: !restart\nNotes: Saves state where applicable; reconnects after restart.',
     'flags': 'Nn', 'id': '6'},

    {'name': 'die',
     'description': 'Shut down the bot process.\nUsage: !die\nNotes: The bot will not reconnect automatically after this.',
     'flags': 'Nn', 'id': '7'},

    {'name': 'rehash',
     'description': 'Load changed files and settings without leaving IRC.\nUsage: !rehash\nNotes: If a file has an error, the bot keeps running the old code. Changes to BlackBoT.py need a restart.',
     'flags': 'Nn', 'id': '48'},

    {'name': 'op',
     'description': 'Give +o (operator) to yourself or to a target.\nUsage: !op [nick]\nNotes: Defaults to caller if no nick provided.',
     'flags': 'NnmMAO', 'id': '8'},

    {'name': 'cycle',
     'description': 'Leave and immediately rejoin the current channel.\nUsage: !cycle [#channel]\nNotes: Useful for regaining ops when channel has +i/+k changes.',
     'flags': 'Nn', 'id': '9'},

    {'name': 'uptime',
     'description': 'Show how long the bot process has been running.\nUsage: !uptime',
     'flags': 'Nn', 'id': '10'},

    {'name': 'channels',
     'description': 'List registered channels and their status.\nUsage: !channels\nOutput: #chan:ok | #chan:suspended | #chan:no-op | #chan:offline',
     'flags': 'Nn', 'id': '11'},

    {'name': 'pass',
     'description': 'Set your account password (PM only).\nUsage: pass <password>\nNotes: First-time set only. Use newpass to change later.',
     'flags': '-', 'id': '12'},

    {'name': 'newpass',
     'description': 'Change your existing password (PM only).\nUsage: newpass <new_password>\nNotes: You must already have a password set.',
     'flags': '-', 'id': '13'},

    {'name': 'auth',
     'description': 'Authenticate or manage trusted hosts (PM only).\nUsage: auth <username> <password>\nExtras: auth save  — save current host as trusted.\nNotes: Required for commands that need flags; host is stored as a trusted login.',
     'flags': '-', 'id': '14'},

    {'name': 'voice',
     'description': 'Give +v (voice) to yourself or to a target.\nUsage: !voice [nick]\nNotes: Defaults to caller if no nick provided.',
     'flags': 'NnmMAOV', 'id': '15'},

    {'name': 'deop',
     'description': 'Remove +o from yourself or a target.\nUsage: !deop [nick]',
     'flags': 'NnmMAO', 'id': '16'},

    {'name': 'devoice',
     'description': 'Remove +v from yourself or a target.\nUsage: !devoice [nick]',
     'flags': 'NnmMAOV', 'id': '17'},

    {'name': 'hop',
     'description': 'Give +h (half-op) to yourself or to a target.\nUsage: !hop [nick]',
     'flags': 'NnmMAO', 'id': '18'},

    {'name': 'hdeop',
     'description': 'Remove +h (half-op) from yourself or a target.\nUsage: !hdeop [nick]',
     'flags': 'NnmMAO', 'id': '19'},

    {'name': 'version',
     'description': 'Show bot version string (CTCP VERSION handler also available).\nUsage: !version',
     'flags': '-', 'id': '20'},

    {'name': 'add',
     'description': 'Grant flags to a user (global or per-channel).\nUsage: !add <nick> <flags> [#channel]\nNotes: Without #channel it applies globally; otherwise locally.',
     'flags': 'NnmMA', 'id': '21'},

    {'name': 'userlist',
     'description': 'List users with access and their flags (global or per-channel).\nUsage: !userlist [#channel]\nNotes: Without channel shows global entries.',
     'flags': 'NnmMAO', 'id': '22'},

    {'name': 'delacc',
     'description': 'Remove flags from a user (global or per-channel).\nUsage: !delacc <nick> [#channel]\nNotes: If channel is omitted, removes global flags.',
     'flags': 'NnmMA', 'id': '23'},

    {'name': 'del',
     'description': 'Delete a user/account from the bot’s DB.\nUsage: !del <nick>\nWarning: This is irreversible.',
     'flags': 'NnmMA', 'id': '24'},

    {'name': 'info',
     'description': 'Show info about a user or channel.\nUsage: !info <nick|#channel>\nNotes: Can include last seen data, modes, or registration state.',
     'flags': 'NnmMAOV', 'id': '25'},

    {'name': 'update',
     'description': 'Check for a new release or start the updater.\nUsage: !update check | !update start\nNotes: check = compare local vs remote version; start = download+merge and restart.',
     'flags': 'N', 'id': '26'},

    {'name': 'deauth',
     'description': 'Deauthenticate yourself from the current host.\nUsage: !deauth\nNotes: Removes the current host from active sessions; use auth again to log in.',
     'flags': '-', 'id': '27'},

    {'name': 'myset',
     'description': 'Change your user settings.\nUsage: !myset <setting> <value>\nAllowed settings: email, greet, autologin (on|off), botlink, botlink_ip, botlink_port.\nNotes: Some settings may require re-authentication.',
     'flags': '-', 'id': '28'},

    {'name': 'update',
     'description': 'Alias/variant of update.\nUsage: !update check | !update start\nNotes: Same behavior as the other update entry (ID 26).',
     'flags': 'N', 'id': '29'},

    {'name': 'status',
     'description': 'Show internal runtime info.\nUsage: !status\nOutput includes: uptime, CPU%, RSS memory, threads, Python and OS info.',
     'flags': 'Nn', 'id': '30'},
    {'name': 'help',
     'description': 'Show the commands you can use, by topic.\n'
                    'Usage: !help [topic|command]\n'
                    'Examples:\n'
                    '  !help bans\n'
                    '  !help ban\n'
                    '  !help modules\n'
                    'Notes: In private, help #channel shows what you can use on that channel.',
     'flags': '-', 'id': '32'},
    {'name': 'ban',
    'description': 'Ban a user or a hostmask (local or global) and store it in the DB.\n'
                'Usage:\n'
                '  !ban <nick|mask|regex> [-regex] [-sticky] [-d 1h30m] [-reason "text"]\n'
                'Examples:\n'
                '  !ban badguy                       → resolve nick to host and ban\n'
                '  !ban *!*@bad.example -sticky      → wildcard host ban, kept enforced\n'
                '  !ban ^.*@.*\\.evil\\.com$ -regex   → regex ban on host\n'
                'Notes:\n'
                '- Stores who set the ban, when, duration, reason, sticky flag.\n'
                '- Local ban: run in a channel; Global ban: run in PM or pass -g (if supported by your cmd).\n'
                '- Sticky bans are re-applied on join and can be periodically enforced.\n'
                '- Regex requires -regex; wildcard masks support * and ?.\n'
                '- Realname matching supported when mask includes :realname (e.g., *!*@*:John Doe).',
    'flags': 'NnmMAO',
    'id': '33'},
    {'name': 'chat', "description": (
            "DCC chat utilities.\n"
            f"Usage: {config.char}chat [open|list|close]\n"
            f"• {config.char}chat — open a DCC chat to you (alias: {config.char}chat open)\n"
            f"• {config.char}chat list — list active DCC sessions\n"
            f"• {config.char}chat close — close your own DCC session"
        ), 'flags': 'NnMmA', 'id': '34'},
{
    "id": "35",
    "name": "botlink",
    "flags": "Nn",
    "description": (
        "Manage bot-to-bot DCC links.\n"
        f"Usage: {config.char}botlink <add|del|list|connect|disconnect> [nick]\n"
        f"• {config.char}botlink add <nick>          – mark user as a bot peer (USERSSETTINGS.botlink=1) and schedule auto-connect\n"
        f"• {config.char}botlink del <nick>          – unmark and remove from auto-connect\n"
        f"• {config.char}botlink list                – list peers + DCC sessions (tagged [BOT] if linked)\n"
        f"• {config.char}botlink connect [nick]      – force connect to peer (or all if omitted)\n"
        f"• {config.char}botlink disconnect [nick]   – close DCC with peer (or all)\n"
    ),

},
    {'name': 'dns',
    'description': f'Smart DNS: hostname → A/AAAA, IP → rDNS (PTR).\nUsage: {config.char}dns <host|ip>',
    'flags': '-', 'id': '36'},
{
    'name': 'ping',
    'description': f'Ping a host (IPv4 or IPv6).\nUsage: {config.char}ping <host|ip>',
    'flags': '-',  # public command
    'id': '37'
},
{
    'name': 'asn',
    'description': f'Show who owns an AS number.\nUsage: {config.char}asn <AS number> [full]',
    'flags': '-',  # public
    'id': '39'
},
{
    'name': 'unban',
    'description': 'Remove a ban by mask, by nick (resolved via WHO/WHOIS), or by ID.\n'
                   'Usage:\n'
                   '  !unban <mask|nick|id:NUMBER>\n'
                   'Examples:\n'
                   '  !unban *!*@bad.host\n'
                   '  !unban badguy             → resolves host and removes matching bans\n'
                   '  !unban id:40              → removes a specific ban by ID\n'
                   'Notes:\n'
                   '- If a nick is provided, the bot attempts WHO lookups to resolve ident@host.\n'
                   '- Matches both local and global bans.\n'
                   '- Removing by ID always removes exactly one ban.',
    'flags': 'NnmMAO',
    'id': '40'
},
{
    'name': 'user',
    'description': (
        'User Analytics - Behavioral insights and statistics.\n'
        'Usage: !user <subcommand> <args>\n'
        '\n'
        'Subcommands:\n'
        '  profile <nick> [days]    - Complete user behavioral profile\n'
        '  sentiment <nick> [days]  - Sentiment analysis (positive/negative/neutral)\n'
        '  partners <nick> [days]   - Top conversation partners\n'
        '  active <nick> [days]     - Peak activity times (hours/days)\n'
        '  compare <nick1> <nick2> [days] - Compare two users side-by-side\n'
        '  link <nick>              - Get link to web analytics dashboard\n'
        '\n'
        'Examples:\n'
        '  !user profile alice 30   - Alice\'s profile for last 30 days\n'
        '  !user sentiment bob      - Bob\'s sentiment analysis\n'
        '  !user partners charlie   - Who Charlie talks to most\n'
        '  !user active alice       - Alice\'s peak hours/days\n'
        '  !user compare alice bob  - Compare Alice and Bob\n'
        '  !user link alice         - Get web dashboard link\n'
        '\n'
        'Default period: 30 days'
    ),
    'flags': '-',  # Public command (anyone can use)
    'id': '41'  # Adjust ID based on last ID in your commands_map.py
},
{
    'name': 'listplugins',
    'description': 'List loaded plugins.\nUsage: !listplugins',
    'flags': 'Nn',
    'id': '43'
},
{
    'name': 'loadplugin',
    'description': 'Load a plugin module.\nUsage: !loadplugin <plugin_name>',
    'flags': 'Nn',
    'id': '44'
},
{
    'name': 'unloadplugin',
    'description': 'Unload a plugin module.\nUsage: !unloadplugin <plugin_name>',
    'flags': 'Nn',
    'id': '45'
},
{
    'name': 'reloadplugin',
    'description': 'Reload a plugin module.\nUsage: !reloadplugin <plugin_name>',
    'flags': 'Nn',
    'id': '46'
},
{
    'name': 'plugininfo',
    'description': 'Show plugin info.\nUsage: !plugininfo <plugin_name>',
    'flags': 'Nn',
    'id': '47'
}
]