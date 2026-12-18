# commands_map.py

from core.channel_settings import BAN_COMMANDS, PROTECTIONS, START_WORDS
from core.environment_config import config

# ───────────────────────────────────────────────
# Implemented commands with their configuration
# ───────────────────────────────────────────────

# What "help" shows together, in this order. A command that is not here appears under "system".
command_groups = {
    'channel': ['k', 'warn', 'o', 'v', 'ho', 'op', 'deop', 'voice', 'devoice', 'hop', 'hdeop', 'mode', 't', 'i',
                'cycle', 'join', 'channels', 'addchan', 'delchan', 'purge'],
    'bans': [*BAN_COMMANDS, 'ub', 'sb', 'banlist', 'gag', 'ungag', 'ban', 'unban'],
    'settings': ['set', 'unset', 'show'],
    'protections': [*START_WORDS],
    'automatic': ['limit', 'topic', 'r', 'greet', 'leave', 'anunt', 'clonescan', 'badchan', 'idle', 'private', 'voiceme', 'securemode'],
    'queue': ['next', 'helped', 'skip', 'noidle'],
    'messages': ['say', 'act', 'msg', 'omsg', 'broadcast', 'bt'],
    'users': ['userlist', 'info', 'add', 'delacc', 'del', 'addhost', 'delhost', 'chuser', 'suspend', 'unsuspend', 'us', 'auto', 'ignore',
              'exempt'],
    'account': ['hello', 'auth', 'deauth', 'pass', 'newpass', 'myset'],
    'channels': ['cp', 'link', 'enable', 'disable'],
    'tools': ['check', 'vote', 'note', 'alias', 'user', 'dns', 'ping', 'asn', 'version'],
    'system': ['status', 'uptime', 'nick', 'away', 'botset', 'update', 'restart', 'rehash', 'jump', 'die', 'chat', 'botlink',
            'listplugins', 'plugininfo', 'loadplugin', 'unloadplugin', 'reloadplugin'],
}

command_definitions = [
    {'name': 'hello',
     'description': 'Become the owner of a new bot, before anybody else does.\nUsage: hello [1-4] [password|host]\n'
                    'Examples:\n  /msg <bot> hello\n  /msg <bot> hello 3 host\n'
                    'Notes: The number is the type of host saved for users: 1 *!*@host, 2 *!ident@host, 3 nick!ident@host, '
                    '4 nick!*@* while logged in to NickServ, X or Q with an account of that name. password: users log in with '
                    'auth; host: their host is enough. Without them the .env of the bot decides; botset changes them later.',
     'flags': '-', 'id': '1'},

    {'name': 'addchan',
     'description': 'Join and register a channel in the database.\nUsage: !addchan #channel\nNotes: Persists in DB and bot will rejoin on next start.',
     'flags': 'Nnm', 'id': '2'},

    {'name': 'delchan',
     'description': 'Part and unregister a channel from the database.\nUsage: !delchan #channel\nNotes: Removes from DB; bot will no longer auto-join.',
     'flags': 'Nnm', 'id': '3'},

    {'name': 'say',
     'description': 'Send a message to a channel.\nUsage: !say [#channel] <text>\nNotes: Respects flood limits and message splitting.',
     'flags': 'NnmMA', 'id': '4'},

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
     'description': 'Leave the channel and join it again, at once or after some seconds.\n'
                    'Usage: !cycle [#channel] [seconds|reason]\nExamples:\n  !cycle\n  !cycle 600 : back in 10 minutes\n'
                    '  !cycle Back soon\nNotes: At most 3600 seconds. Meanwhile !channels shows when I come back, and !join brings '
                    'me back before. Alone on a channel without op, I cycle on my own: !set -cycle turns it off.',
     'flags': 'Nnm', 'id': '9'},

    {'name': 'uptime',
     'description': 'Show how long the bot process has been running.\nUsage: !uptime',
     'flags': 'Nnm', 'id': '10'},

    {'name': 'channels',
     'description': 'List registered channels and their status.\nUsage: !channels\nOutput: #chan:ok | #chan:suspended | #chan:no-op | #chan:offline | #chan:banned | #chan:cycling, back in 5m 10s',
     'flags': 'Nnm', 'id': '11'},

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
     'description': 'Give access on the channel to users who are on it.\nUsage: !add <voice|op|admin|manager|master|owner> <nick> [nick] ... [-1|-2|-3|-4]\nExamples:\n  !add op nick\n  !add op nick -4 : by the nick, while logged in to the service of the network\nNotes: The number is the type of host (see botset); without it the choice of the bot is used. A level below your own. owner and master are for all channels, the others for this one. A master has every command of the channels, but not those of the owners, such as die, restart or rehash.',
     'flags': 'NnmMA', 'id': '21'},

    {'name': 'userlist',
     'description': 'List the users with access on the channel, or on all channels.\nUsage: !userlist [global]',
     'flags': 'NnmMAO', 'id': '22'},

    {'name': 'delacc',
     'description': 'Take the access on the channel from users who are on it.\nUsage: !delacc <nick> [nick] ...\nNotes: From an owner or master it takes the access on all channels.',
     'flags': 'NnmMA', 'id': '23'},

    {'name': 'del',
     'description': 'Delete a user, with all their access, hosts and settings. This cannot be undone.\nUsage: !del <user> [user] ...',
     'flags': 'NnmMA', 'id': '24'},

    {'name': 'info',
     'description': 'Show info about a user or channel.\nUsage: !info <nick|#channel>\nNotes: Can include last seen data, modes, or registration state.',
     'flags': 'NnmMA', 'id': '25'},

    {'name': 'update',
     'description': 'Check for a new release or start the updater.\nUsage: !update check | !update start\nNotes: check = compare local vs remote version; start = download+merge and restart.',
     'flags': 'N', 'id': '26'},

    {'name': 'deauth',
     'description': 'Deauthenticate yourself from the current host.\nUsage: !deauth\nNotes: Removes the current host from active sessions; use auth again to log in.',
     'flags': '-', 'id': '27'},

    {'name': 'myset',
     'description': 'Change your user settings.\nUsage: !myset <setting> <value>\nAllowed settings: email, greet, autologin (on|off), autoinvite (on|off), noteexpire (time|off), lang (en|ro|reset), output (notice|chan|msg|reset), botlink, botlink_ip, botlink_port.\n'
                    'Examples:\n  !myset output notice\n  !myset output show\n  !myset greet Good evening to all\n'
                    '  !myset autoinvite on\n  !myset noteexpire 30d\n  !myset lang ro\n'
                    'Notes:\n- output is how you get my answers to commands on a channel: by notice, on the channel '
                    'or in private. Only for you.\n- greet is a line that I show when you join a channel with +greetline; reset removes it.\n'
                    '- lang is the language of my answers, on any channel; reset uses the one of the channel.\n'
                    '- botlink, botlink_ip and botlink_port are for the bot\'s owners.\n- autoinvite: when somebody kicks you from a channel where you have access, I invite you back.\n'
                    '- noteexpire: notes that you have read are removed when they are older than this.\n- Some settings may require re-authentication.',
     'flags': '-', 'id': '28'},

    {'name': 'update',
     'description': 'Check for a new release or start the updater.\nUsage: !update check | !update start\nNotes: check = compare local vs remote version; start = download+merge and restart.',
     'flags': 'N', 'id': '29'},

    {'name': 'status',
     'description': 'Show internal runtime info.\nUsage: !status\nOutput includes: uptime, CPU%, RSS memory, threads, Python and OS info.',
     'flags': 'Nnm', 'id': '30'},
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
                '- Local ban: run in a channel; Global ban: run in PM or pass -g; only for the bot\'s owners and masters.\n'
                '- Sticky bans are re-applied on join and can be periodically enforced.\n'
                '- Regex requires -regex; wildcard masks support * and ?.\n'
                '- Realname matching supported when mask includes :realname (e.g., *!*@*:John Doe).',
    'flags': 'NnmMAO',
    'id': '33'},
    {'name': 'chat', "description": (
            "DCC chat utilities.\n"
            f"Usage: {config.char}chat [open|list|close]\n"
            f"• {config.char}chat — open a DCC chat to you (alias: {config.char}chat open)\n"
            f"• {config.char}chat list — list active DCC sessions (owners)\n"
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


def _add(number, name, flags, description):
    command_definitions.append({'name': name, 'description': description, 'flags': flags, 'id': str(number)})


_CHANNEL = 'Notes: In private, or for another channel, write the channel first: !{0} #channel ...'
_UNBAN = ('Remove bans by nick, mask or ID. Wildcards work too.\nUsage: !{0} <nick|mask|ID> [global]\n'
          'Examples:\n  !{0} badguy : every ban that covers this user\n  !{0} *!*@bad.example\n  !{0} 40 : the ban with this ID\n'
          'Notes:\n- Bans set on the channel by somebody else are removed too when the mask matches.\n'
          '- Global bans are removed only by the bot\'s owners and masters.')

_add(40, 'unban', 'NnmMAO', _UNBAN.format('unban'))
_add(50, 'ub', 'NnmMAO', _UNBAN.format('ub'))
_add(51, 'sb', 'NnmMAO', 'Search the stored bans by nick, mask or ID.\nUsage: !sb <nick|mask|ID> [global]\n'
     'Examples:\n  !sb badguy : the bans that cover this user\n  !sb *.example.com\n  !sb 40')
_add(52, 'banlist', 'NnmMAO', 'List the stored bans of the channel, the newest first.\n'
     'Usage: !banlist [all|global|regex|<who set them>] [page]\nExamples:\n  !banlist 2\n  !banlist global')
_add(53, 'k', 'NnmMAO', 'Kick a user, or everybody a mask covers.\nUsage: !k <nick|mask> [reason]\n'
     'Notes:\n- Users who have access on the bot are not kicked.\n- With +xonly the kick goes through X.')
_add(54, 'warn', 'NnmMAO', 'Kick a user as a warning and tell them in private that it was the last one.\n'
     'Usage: !warn <nick> [reason]\nNotes: This is w of BlackTools; here !w shows the weather.')
_add(55, 'o', 'NnmMAO', 'Give op, or take it from who has it.\nUsage: !o [nick] [nick] ...')
_add(56, 'v', 'NnmMAOV', 'Give voice, or take it from who has it.\nUsage: !v [nick] [nick] ...')
_add(57, 'ho', 'NnmMAO', 'Give halfop, or take it from who has it.\nUsage: !ho [nick] [nick] ...')
_add(58, 'mode', 'NnmMAO', 'Change the modes of the channel.\nUsage: !mode <+modes|-modes> [values]\n'
     'Examples:\n  !mode +mi\n  !mode +l 50\n  !mode -k secret')
_add(59, 't', 'NnmMAO', 'Set the topic.\nUsage: !t <text>\nNotes: With +showhandle the topic says who set it.')
_add(60, 'i', 'NnmMAOV', 'Invite a user to the channel.\nUsage: !i <nick>')
_add(61, 'act', 'NnmMA', 'Send an action (/me) to the channel.\nUsage: !act <text>')
_add(62, 'msg', 'Nnm', 'Send a private message to a user.\nUsage: !msg <nick> <text>')
_add(63, 'omsg', 'NnmMAO', 'Send a notice to the ops of a channel, or of all channels where you have access.\n'
     'Usage: !omsg [all] <text>')
_add(64, 'broadcast', 'Nn', 'Send a message to all channels.\nUsage: !broadcast <text>')
_add(65, 'set', 'NnmM', 'Change a setting of the channel. Without a setting it lists them all.\n'
     'Usage: !set [+setting|-setting|setting value]\nExamples:\n  !set +showid\n  !set -showid\n  !set b-bantime 3d\n'
     '  !set k-reason Read the rules\nNotes: Each setting is explained by man, such as !man showid.')
_add(66, 'unset', 'NnmM', 'Bring a setting of the channel back to its normal value.\nUsage: !unset <setting>')
_add(67, 'show', 'NnmMAO', 'Show one setting of the channel, or all that were changed.\nUsage: !show [setting]')
_add(68, 'man', '-', 'The manual of a command or setting: what it does, examples, its settings and who may use it.\n'
     'Usage: !man <command|setting>\nExamples:\n  !man b\n  !man xonly')
for _number, (_name, _ban) in enumerate(BAN_COMMANDS.items(), 70):
    _add(_number, _name, 'NnmMAO', f'{_ban.help}\n'
         f"Usage: !{_name} {'<nick|mask>' if _name != 'b' else '[-regex] <nick|mask|regex>'} [time] [global] [reason]\n"
         f'Examples:\n  !{_name} badguy\n  !{_name} badguy 12h Read the rules\n'
         + ('  !b *!*@*.bad.example 0 : permanent\n  !b -regex ^bad[0-9]+!.*@ 7d\n' if _name == 'b' else '')
         + f"Normally: for {_ban.time if _ban.time != '0' else 'ever'}, mask type {_ban.mask}, reason \"{_ban.reason}\"\n"
         'Notes:\n- The time looks like 30m, 12h, 7d; 0 is permanent.\n'
         '- Users who have access on the bot are not banned, nor masks that cover them or most of the channel.\n'
         '- With global the ban works on all channels; only for the bot\'s owners and masters.')
_TIME = 'A time looks like 30m, 12h or 7d; 0 is until you remove it.'
_add(83, 'addhost', 'NnmMA', 'Add a host to a user. Who comes from it is logged in without a password.\n'
     'Usage: !addhost <user> <mask|nick>\nExamples:\n  !addhost john *!john@host.isp.net\n  !addhost john nick\n'
     'Notes: Your own hosts, or those of users with a lower level. Masks that fit many people are refused.')
_add(84, 'delhost', 'NnmMA', 'Remove a host from a user, or list the hosts.\nUsage: !delhost <user> [mask|number]\n'
     'Notes: Who was logged in from that host is logged out.')
_add(85, 'chuser', 'NnmM', 'Change the name of a user. Access, hosts and password stay the same.\n'
     'Usage: !chuser <user> <new name>')
_add(86, 'suspend', 'NnmMA', 'Suspend the access of a user for a while (normally 2 days).\n'
     'Usage: !suspend <user> [time] [reason] | !suspend list\nExamples:\n  !suspend john\n  !suspend john 12h Abuse\n'
     'Notes: Only users with a lower level. While suspended, kicks, bans and protections work on them too. ' + _TIME)
for _number, _name in ((87, 'unsuspend'), (98, 'us')):
    _add(_number, _name, 'NnmMA', f'Give a suspended user their access back.\nUsage: !{_name} <user>')
_add(82, 'auto', 'NnmMAOV', 'Give op or voice to a user each time they join.\n'
     'Usage: !auto <+o|-o|+v|-v> [user] [global] | !auto list\nExamples:\n  !auto +o : yourself\n  !auto +v john\n'
     'Notes: For others you need the level admin. For everybody who joins: !set +autoop or +autovoice.')
_add(88, 'ignore', 'Nnm', 'Do not listen to the commands of somebody, on any channel.\n'
     'Usage: !ignore <add|del|list> [mask|nick|ID] [time] [reason]\nExamples:\n  !ignore add nick\n'
     '  !ignore add *!*@host 1d Flood\n  !ignore del 12\nNotes: Normally for 6 hours. Protections still watch them. ' + _TIME)
_add(89, 'exempt', 'NnmM', 'Users that are never banned by the stored bans, the ban commands or the protections.\n'
     'Usage: !exempt <add|del|list> [mask|nick|ID] [time] [global] [reason]\nExamples:\n  !exempt add nick\n'
     '  !exempt add *!*@host 7d Guest\n  !exempt del 3\nNotes: global is for the bot\'s owners and masters. ' + _TIME)
for _number, _name in enumerate(START_WORDS, 90):
    _flag = next(f for f, p in PROTECTIONS.items() if p.words == _name)
    _add(_number, _name, 'NnmM', f'The word list of the protection {_flag}.\n'
         f'Usage: !{_name} <add|del|list> [word|number|page]\n'
         f'Examples:\n  !{_name} add *word* : everything that contains it\n  !{_name} add word : only the word alone\n'
         f'  !{_name} add +good : an exception\n  !{_name} list\n  !{_name} del 3'
         + ('\n  !badword add *word*:3 : with its own method, see !man antibadword-banmethod' if _name == 'badword' else ''))
_EXCEPT = 'Users with access and exempt users are always left alone. '
_add(100, 'limit', 'NnmMA', 'Keep the limit of the channel a little above the number of users.\n'
     'Usage: !limit <on|off|set <number>>\nExamples:\n  !limit on\n  !limit set 15 : 15 free places\n'
     'Notes: The limit is checked once a minute, so a flood of clones finds only these free places.')
_add(101, 'topic', 'NnmMAO', 'Store the topic that the bot brings back. Without a text: the topic of now.\n'
     'Usage: !topic [set [text]|unset]\nExamples:\n  !topic set Welcome to our channel\n'
     'Notes: !set +autotopic brings it back when it was changed, !set topicrefresh 12h sets it again now and then.')
_add(102, 'r', 'NnmMAO', 'Set the stored topic now.\nUsage: !r')
for _number, _name, _when in ((103, 'greet', 'joins'), (104, 'leave', 'parts')):
    _add(_number, _name, 'NnmMA', f'Send a message to everybody who {_when}.\nUsage: !{_name} <on|off|set <message>|unset>\n'
         f'Examples:\n  !{_name} set Hello %nick%, this is %chan%\n  !{_name} on\n'
         'Notes:\n- ~ in the message starts a new line.\n- When many join or leave at once nobody gets it.')
_add(105, 'anunt', 'NnmMA', 'Messages shown on the channel now and then, one at a time, while there is activity.\n'
     'Usage: !anunt <on|off|add|list|del> [text|page|number]\nExamples:\n  !anunt add Read the rules: http://example.org\n'
     '  !anunt on\n  !anunt del 2\nNotes: %chan% and %botnick% are filled in; ~ starts a new line.')
_add(106, 'clonescan', 'NnmMA', 'Look for clones now and ban them, or change who is left alone.\n'
     'Usage: !clonescan [on|off|add|del|list] [nick|mask|number]\nExamples:\n  !clonescan : now\n  !clonescan on : now and then\n'
     '  !clonescan add *!*@school.example\nNotes: ' + _EXCEPT + 'Hidden hosts of Undernet are no clones.')
_add(107, 'badchan', 'NnmM', 'Channels whose users may not stay here.\n'
     'Usage: !badchan <on|off|add|regex|del|list> [channel|number] [global] [reason]\nExamples:\n  !badchan add #warez*\n'
     '  !badchan add +#warez-help : an exception\n  !badchan regex #[a-z]+[0-9]{4}\n  !badchan del 2\n  !badchan on\n'
     'Notes: ' + _EXCEPT + 'Others are asked to leave that channel, then banned. The server does not show secret channels. '
     'global changes the lists of all channels.')
_add(108, 'idle', 'NnmM', 'Take op, voice or halfop from idle users, or ban idle users.\n'
     'Usage: !idle <+o|-o|+v|-v|+ho|-ho|+b|-b|add|del|list> [nick|mask|number]\nExamples:\n  !idle +v : take voice\n'
     '  !idle +b : ban who has no mode\n  !idle add nick : an exception\n'
     'Notes: Users with automatic modes (auto) keep them.')
_add(109, 'private', 'NnmM', 'Only users with access, and those added here, may join the channel.\n'
     'Usage: !private <on|off|add|del|list> [nick|mask|number]\nExamples:\n  !private add nick\n  !private on\n'
     'Notes: Who is already on the channel stays.')
_add(110, 'gag', 'NnmMAO', 'Let a user stay on the channel, but not write.\nUsage: !gag <nick> [time] [reason] | !gag list\n'
     'Examples:\n  !gag badguy\n  !gag badguy 1h Insults\nNotes: The bot sets a ban without a kick. It is taken away while '
     'the user is not on the channel. ' + _TIME)
_add(111, 'ungag', 'NnmMAO', 'Let a gagged user write again.\nUsage: !ungag <nick|mask>')
_add(112, 'voiceme', '-', 'Ask for voice on a channel that is moderated.\nUsage: !voiceme #channel\n'
     'Notes: In private, /msg <bot> voiceme #channel. Only where +voiceme is set.')
_add(113, 'vote', '-', 'Votes on the channel. Admins open them, with !vote on first.\n'
     'Usage: !vote <number> [letter] | !vote list\nExamples:\n  !vote list\n  !vote 3 : the options and the result\n'
     '  !vote 3 B : vote\nAdmins: !vote add Pizza or pasta? -option Pizza -option Pasta -time 2d\n  !vote end 3\n'
     '  !vote time 3 25/12/26 20:00\n  !vote list 3 : who voted\n  !vote del 3\n'
     'Notes: One vote for each user and host. -type 1 lets only users with access vote.')
_add(114, 'note', '-', 'Notes for other users of the bot, or for yourself.\n'
     'Usage: !note <send|inbox|read|del> [user|number|all] [text]\nExamples:\n  !note send john Call me\n  !note inbox\n'
     '  !note read 2\n  !note del all\nNotes: The user is told when they join. Works in private too, which is better.')
_add(115, 'alias', '-', 'Your own commands, made of commands of the bot.\n'
     'Usage: !alias <add|del|list> [name] [command | command ...]\nExamples:\n  !alias add lamer b %1% 2d You are a lamer\n'
     '  !lamer badguy\n  !alias del lamer\nNotes: %1% is the first word you write after it, %2% the second, %*% all. '
     'They work only for you, with your own access.')
_add(116, 'cp', 'Nn', 'Copy what is stored for a channel to another one.\n'
     'Usage: !cp <settings|userlist|banlist|badchans|words> <#from> <#to|all>\nExamples:\n  !cp settings #one #two\n'
     '  !cp userlist #one all\n  !cp words #one #two : the word lists of the protections\n'
     'Notes: What the other channel already has is kept. backchan and link are not copied.')
_add(117, 'link', 'Nn', 'Linked channels share their bans: a ban on one, by a user or a protection, is set on all.\n'
     'Usage: !link <#channel> <#channel> ... | !link <all|list|reset> | !link del <#channel>\nExamples:\n  !link #one #two\n'
     '  !link del #two\nNotes: ub removes the ban from all of them. A ban is left out where it covers a user with access. '
     'The bans of idle and private stay on their channel.')
_add(118, 'disable', 'NnmM', 'Turn a command off on the channel, for everybody or for one user.\n'
     'Usage: !disable <command|all> [user] [global] | !disable list\nExamples:\n  !disable quote\n  !disable b john\n'
     'Notes: Users with a higher level than yours may still use it. Commands such as help, auth and enable always work. '
     'global is for the bot\'s owners and masters.')
_add(119, 'enable', 'NnmM', 'Turn on a command that was turned off with disable.\n'
     'Usage: !enable <command|all> [user] [global]\nExamples:\n  !enable quote\n  !enable b john\n  !enable all')
_add(120, 'securemode', 'NnmM', 'Against floods of bots on Undernet, and who is let in without a code.\n'
     'Usage: !securemode <on|off|add|del|list> [nick|mask|number]\nExamples:\n  !securemode on\n  !mode +Dm\n'
     '  !securemode add *!*@friend.example\nNotes: While the channel has the modes +D and +m, who joins is hidden. The bot asks '
     'them for a code in private, then gives voice. Users with access, exempt users and those with ident get it at once.')
_add(121, 'check', '-', 'Answer the code that the bot sent you, to be able to write on a channel.\n'
     'Usage: !check #channel <code>\nNotes: In private: /msg <bot> check #channel <code>')
_add(122, 'next', 'NnmMAOV', 'Help channels: call the first one who waits in line and give them voice.\n'
     'Usage: !next [list]\nExamples:\n  !next\n  !next list : who waits, and for how long\n'
     'Notes: !set +next turns the queue on; the channel should have the mode +m. Who joins is told their place in line. '
     'Voice given by hand also counts.')
_add(123, 'helped', 'NnmMAOV', 'Help channels: the user was helped, take their voice.\nUsage: !helped <nick>')
_add(124, 'skip', 'NnmMAOV', 'Help channels: move a user to the end of the line.\nUsage: !skip <nick>')
_add(125, 'noidle', 'NnmMAO', 'Help channels: ban for a short time who stays there without waiting for help.\n'
     'Usage: !noidle <nick>\nNotes: Normally for 1 minute: !set next-bantime 5m')
_add(126, 'bt', 'Nn', 'Autobroadcast: messages shown on all channels now and then, one at a time.\n'
     'Usage: !bt <on|off|add|list|del|time> [text|number|time]\nExamples:\n  !bt add Visit our site: http://example.org\n'
     '  !bt on\n  !bt time 3h\n  !bt del 2\nNotes: Not shown on quiet channels, nor on those with !set +silent. '
     '%chan% and %botnick% are filled in; ~ starts a new line.')
_add(127, 'nick', 'Nn', 'Change my nick.\nUsage: !nick <new nick>\n'
     'Notes: The new nick stays until I am restarted. The permanent one is in the .env file of the bot: BLACKBOT_NICKNAME.')
_add(128, 'away', 'Nn', 'Show or change my away message.\nUsage: !away [message|off]\n'
     'Examples:\n  !away Helping on #help\n  !away off\nNotes: It is kept after a restart. Without a message it shows the one used now.')
_add(129, 'purge', 'NnmM', 'Make me leave a channel for good and forget its users, settings and word lists.\n'
     'Usage: !purge <reason>\nExamples:\n  !purge we moved to another channel\n'
     'Notes: This cannot be undone, so I ask for the same command again within a minute.')
_add(130, 'join', 'Nnm', 'Join one of my channels now: also during a cycle, after a ban, or when I suspended it myself.\n'
     'Usage: !join <#channel>\nNotes: When I am banned or the channel is closed and I am logged in to X, I ask X for an unban '
     'or an invite. Once I am in, the suspension that I gave the channel myself is lifted; one given with a command stays.')
_add(131, 'botset', 'Nn', 'How the bot knows its users: the type of host saved for new users, and whether they need a password.\n'
     'Usage: !botset [hostmask <1-4>|login <password|host>]\nExamples:\n  !botset\n  !botset hostmask 3\n'
     '  !botset login host\nNotes: Host types: 1 *!*@host, 2 *!ident@host, 3 nick!ident@host, 4 nick!*@* only while the user '
     'is logged in to NickServ, X or Q with an account of that name. login host: users are listened to as soon as their host '
     'fits, without auth. Users added before keep their hosts.')
for _command in command_definitions:
    if _command['name'] in command_groups['channel'] + command_groups['bans'] + command_groups['settings'] \
            + command_groups['protections'] + command_groups['users'] + command_groups['automatic'] + command_groups['queue'] + ['vote', 'enable', 'disable'] \
            and int(_command['id']) >= 40 and _command['name'] not in ('channels', 'addchan', 'delchan', 'voiceme', 'join'):
        _command['description'] += '\n' + _CHANNEL.format(_command['name']).replace('Notes', 'Channel')
