# BlackBoT

A modular IRC channel bot written in Python, with complete channel protection, moderation commands, web statistics and a manager for running several bots side by side.

BlackBoT brings the commands and protections of the [BlackTools](https://github.com/tclscripts) TCL script to a standalone bot. Eggdrop is not required.

- **Moderation** – kicks, 12 types of ban, sticky and timed bans, regular expressions, global bans
- **24 protections** – advertising, bad words, floods, join floods, bad nicknames, proxies and more, each with its own settings per channel
- **Channel automation** – channel limit, topic, greetings, announcements, clone scan, idle users, bad channels, votes
- **Undernet X support** – log in to X, and kick, ban and set topics through it
- **Built-in manual** – `!man` explains every command and setting on IRC
- **Web statistics** – activity pages for each channel and user
- **Easy to set up** – a Launcher that installs, creates, starts and watches your bots
- **Multiple bots** – each with its own configuration, database and logs
- **Low maintenance** – automatic updates, automatic restart after a crash or reboot, code reload without leaving IRC
- **Plugins** – weather, seen, quotes, YouTube titles, IP lookup, horoscope, or your own

## Contents

**Tutorial:** [Create your bot in 6 steps](#create-your-bot-in-6-steps) · [Undernet: logging in to X](#undernet-logging-in-to-x) · [Keep the bot running](#keep-the-bot-running) · [Add another bot](#add-another-bot) · [Configuration](#configuration) · [Troubleshooting](#troubleshooting)

**Reference:** [Using commands](#using-commands) · [Access levels](#access-levels) · [Commands](#command-reference) · [Channel settings](#channel-settings) · [Protections](#protections) · [Automatic modules](#automatic-modules) · [Several channels](#several-channels) · [Web statistics](#web-statistics) · [Maintenance](#maintenance) · [Privacy](#privacy)

## Create your bot in 6 steps

You need Python 3.10 or newer and Git, on Linux, macOS or Windows. On Debian or Ubuntu:

```bash
sudo apt install git python3 python3-venv
```

On Windows, write `python` instead of `python3` in all the commands below.

### 1. Download and set up

```bash
git clone https://github.com/tclscripts/BlackBoT.git
cd BlackBoT
python3 Launcher.py setup
```

This creates a virtual environment in the bot's folder and installs the packages there. Nothing is installed system-wide.

### 2. Create the bot

```bash
python3 Launcher.py manager create
```

The manager asks a few questions. Press Enter to accept the value in brackets.

| Question | What to answer |
|---|---|
| Instance name | A short name for this bot, such as `mybot`. Letters, digits and underscores. It names the bot's folder and is used in the commands below. |
| Bot nickname | The nickname on IRC |
| IRC username, real name | Shown in `/whois` |
| Network | Pick it from the list: Libera.Chat, OFTC, Undernet, QuakeNet, Rizon, DALnet, EFnet, or another network. The servers, TLS and the login service are then suggested for it. |
| IRC servers | Enter keeps the network's server. Separate several servers with commas; a server without a port gets 6667, or 6697 with TLS. |
| Use SSL/TLS | Suggested where the network offers it. A client certificate (CertFP) is optional. |
| Channels | For example `#mychannel,#other` |
| Login of the bot | The bot's account on the network: X on Undernet, Q on QuakeNet, NickServ elsewhere. Passwords are typed twice and never shown, and are kept only in the bot's `.env`. On NickServ the bot can log in with SASL, before it joins anything (Libera.Chat); otherwise it sends IDENTIFY. When someone else has its nick, it asks NickServ to free it. See [Undernet: logging in to X](#undernet-logging-in-to-x). |
| User modes | `+x` hides the bot's host on Undernet and QuakeNet, after it has logged in |
| Host saved for new users | How the bot recognizes users: `1` `*!*@host`, `2` `*!ident@host`, `3` `nick!ident@host`, or `4` `nick!*@*` only while the user is logged in to NickServ, X or Q with an account of the same name. The manager recommends one for the network: `1` on Undernet and QuakeNet (with `+x` the host carries the account), `4` where there is NickServ. See [How users log in](#how-users-log-in). |
| How users log in | With a password (the safest), or by host only, without a password |
| Environment, ports, advanced settings | Press Enter to keep the suggested values |
| Auto-start with 'start all' | Only for `Manager.py start`. Restarting after a reboot is set in [Keep the bot running](#keep-the-bot-running). |
| Start instance now | `y` starts the bot at once, so you can skip the start command in step 3 |

### 3. Start it

```bash
python3 Launcher.py start mybot
python3 Launcher.py logs mybot
```

The log shows the connection, the login and the channels joined.

### 4. Become the owner

Do this right after the first start: **the first user who says hello becomes the owner.** In a private message to the bot:

```
/msg MyBot hello
/msg MyBot pass <choose a password>
```

The bot recognizes you by your host. From another host, log in with `/msg MyBot auth <username> <password>`; `/msg MyBot auth save` remembers that host.

`hello` can also choose how users are recognized, for example `/msg MyBot hello 4 host`: the type of host and the login, as in [How users log in](#how-users-log-in). With type 4 the bot also saves your current host, so that you never lock yourself out.

### How users log in

Two choices, made when the bot is created and changed later by an owner with `!botset`:

| | |
|---|---|
| `!botset hostmask <1-4>` | The host saved for new users: `1` `*!*@host`, `2` `*!ident@host`, `3` `nick!ident@host`, `4` `nick!*@*`. Users added before keep their hosts. `!add` can choose another one for some users: `!add op Nick -4`. |
| `!botset login password` | Users log in with `auth` after setting a password with `pass`. When the bot sees them on a channel from a saved host, it logs them in by itself. This is the default. |
| `!botset login host` | Users are listened to as soon as their host fits, without a password. Whoever has the same host has the same access, so use it with types 2 or 3. |

A host `nick!*@*` gives access only while the user is logged in to the network's service (NickServ, X or Q) with an account named like the nick or like the user. The bot asks the server with `/whois` and runs the command as soon as the answer comes, without a password; someone who only borrows the nick gets nothing. `!botset` alone shows the current choices. Owners only.

### 5. Prepare the channel

Give the bot op, so that it can kick and ban. On Undernet it can also work through X, without op.

More channels are added on IRC, and stay after a restart:

```
!addchan #channel
```

Let others help, with the level `voice`, `op`, `admin` or `manager`; see [Access levels](#access-levels). They must be on the channel when you add them:

```
!add op nick
```

### 6. Turn on protections

Everything is off until you turn it on. A good start:

```
!set +antipub
!set +antichanflood
!set +antirepeat
!set +antijoinflood
```

`!man protections` lists all of them, `!man antipub` explains one, and `!help` shows your commands.

## Undernet: logging in to X

With an X account the bot can hide its host and kick, ban and set topics through X.

1. Register a username for the bot at [cservice.undernet.org](https://cservice.undernet.org). Use a separate one, not your own: X limits how many clients may be logged in with the same username.
2. Enter the username and password when you create the bot. For an existing bot, edit `instances/<name>/.env`:

   ```
   BLACKBOT_UNDERNET_AUTH_ENABLED=true
   BLACKBOT_UNDERNET_USERNAME=<username>
   BLACKBOT_UNDERNET_PASSWORD=<password>
   BLACKBOT_USER_MODES=+x
   ```

3. Restart the bot: `python3 Launcher.py restart <name>`. The log shows whether X accepted the login.
4. Give that username access on your channel, for example level 100:

   ```
   /msg X adduser #channel <username> 100
   ```

5. Optionally, let the bot do everything through X on that channel: `!set +xonly`. The level of the bans is `xbanlevel` (normally 100) and may not be above the bot's own level at X.

The other networks work in the same way, with `BLACKBOT_QUAKENET_...` for Q and `BLACKBOT_NICKSERV_...` for NickServ.

## Keep the bot running

```bash
python3 Launcher.py autostart on mybot
```

The bot now comes back within 5 minutes after a reboot or a crash. This adds one line to your own crontab; root is not needed. A bot that you stop with `stop` or `!die` stays stopped until you start it. `autostart off` removes the line. Available on Linux and macOS.

Everyday commands; the bot's name can be omitted when there is only one:

| Command | Action |
|---|---|
| `python3 Launcher.py` | Open the menu, with all the actions below |
| `python3 Launcher.py status` | Show every bot: state, uptime, autostart |
| `python3 Launcher.py start [bot]` | Start |
| `python3 Launcher.py stop [bot]` | Stop |
| `python3 Launcher.py restart [bot]` | Restart |
| `python3 Launcher.py logs [bot]` | Show the end of the log |
| `python3 Launcher.py autostart [on\|off] [bot]` | Restart after a reboot or crash |
| `python3 Launcher.py manager` | Create, edit and delete bots |
| `python3 Launcher.py validate` | Check the installation |
| `python3 Launcher.py repair` | Reinstall every package |

## Add another bot

Several bots run from the same folder, each with its own configuration, database, log and web port. Repeat steps 2 to 4 with another name:

```bash
python3 Launcher.py manager create
python3 Launcher.py start secondbot
python3 Launcher.py autostart on secondbot
```

To delete a bot, run `python3 Launcher.py manager` and choose *Delete instance*.

## Configuration

The settings of a bot are in `instances/<name>/.env`. Edit the file, then restart the bot. It contains passwords, so never share it. The manager changes the users, the login and the bot's service login without editing the file: `python3 Launcher.py manager`, then *Advanced*.

| Setting | Meaning |
|---|---|
| `BLACKBOT_NICKNAME`, `BLACKBOT_ALTNICK` | Nickname, and the one used when it is taken |
| `BLACKBOT_USERNAME`, `BLACKBOT_REALNAME` | Ident and real name |
| `BLACKBOT_SERVERS` | Servers as `host:port`, separated by commas |
| `BLACKBOT_SSL_USE` | `true` for TLS connections |
| `BLACKBOT_SOURCE_IP` | Local IP address to connect from, on servers with several |
| `BLACKBOT_CHANNELS` | Channels joined at the start |
| `BLACKBOT_UNDERNET_...`, `BLACKBOT_QUAKENET_...`, `BLACKBOT_NICKSERV_...` | Login on the network |
| `BLACKBOT_NICKSERV_SASL` | `true`: log in to NickServ with SASL while connecting (Libera.Chat) |
| `BLACKBOT_DEFAULT_HOSTNAME`, `BLACKBOT_LOGIN_MODE` | Host type of new users (1-4) and `password` or `host`; see [How users log in](#how-users-log-in). An owner's `!botset` comes first. |
| `BLACKBOT_USER_MODES` | Modes the bot sets on itself, such as `+x` |
| `BLACKBOT_COMMAND_CHAR` | Command character, normally `!` |
| `BLACKBOT_AUTO_UPDATE_ENABLED` | `false` turns automatic updates off |
| `BLACKBOT_AUTO_UPDATE_INTERVAL` | Minutes between checks for a new version |
| `BLACKBOT_LOG_LEVEL` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `STATS_API_ENABLED`, `STATS_API_HOST`, `STATS_API_PORT` | [Web statistics](#web-statistics) |
| `BLACKBOT_MONITOR_STATUS` | See [Privacy](#privacy) |

What belongs to a channel, such as protections, ban times and messages, is set on IRC with `!set`.

## Troubleshooting

| Problem | What to do |
|---|---|
| The bot does not start or connect | `python3 Launcher.py logs <name>` shows the reason. `python3 Launcher.py validate` checks the installation, `repair` reinstalls the packages. |
| It does not answer to commands | Check that it recognizes you: `/msg MyBot auth <username> <password>`. |
| It does not kick or ban | It needs op on the channel, or `+xonly` with access at X. Users with access are never kicked or banned. |
| X refuses the login | Check the username and password in `.env`, and that nobody else is logged in with that username. |
| It answers "I have no op" | Give it op, or turn on `+xonly`. Some modules always need op; see [What the bot needs](#what-the-bot-needs). |
| The bot is on the channel without op | With access at X, `!set +xtools` lets it ask X for op by itself. |
| A protection does nothing | `!man <protection>` shows whether it is on. Test it with a user that has no access. |

## Using commands

Commands can be given in three ways:

| Where | Example |
|---|---|
| On a channel, with the command character (`!` by default) | `!op nick` |
| On a channel, with the bot's nickname | `BlackBoT op nick` |
| In private or over DCC chat, with the channel first | `op #channel nick` |

A channel written as the first argument makes the command work on that channel: `!b #channel nick`.

### Help and manual

| Command | Shows |
|---|---|
| `!help` | Your access level and the available topics |
| `!help <topic>` | The commands of a topic, limited to those you may use |
| `!man <command>` | Description, syntax, examples, settings and required access |
| `!man <setting>` | What a channel setting does and its current value |
| `!man protections` | All protections, and those active on the channel |
| `!help automatic` | The commands of the automatic modules |

### Choosing how the bot answers

Every user with access can choose how to receive the bot's answers. The choice applies only to that user.

```
!myset output notice     by notice
!myset output chan       on the channel
!myset output msg        by private message
!myset output reset      back to normal
```

### Language

The bot answers in English or Romanian. Each user can choose a language, and each channel can have its own:

```
!myset lang ro           your answers, on every channel
!myset lang reset        back to the language of the channel
!set lang ro             the channel: answers, messages of the bot, normal kick and ban reasons
```

A user's own choice comes first, then the channel's, then English. Reasons and messages that you wrote yourself are never translated. `!help` and `!man` follow the same choice; the commands themselves are written the same way in every language. The technical reports (`!status`, `!dns`, `!asn`, `!user`) and the answers of the plugins are in English.

To add a language, copy `core/lang_ro.py` (answers) and `core/help_ro.py` (help and manual), translate the texts on the right, and list the new files in `core/lang.py`.

## Access levels

| Flag | Level | Scope |
|---|---|---|
| `N` | Boss owner | All channels |
| `n` | Owner | All channels |
| `m` | Master | All channels |
| `M` | Manager | One channel |
| `A` | Admin | One channel |
| `O` | Op | One channel |
| `V` | Voice | One channel |
| `P` | Protected from kicks, bans and protections | – |
| `B` | Bot, also protected | – |

`!help` shows each user only what they can use: the commands of their level, without those turned off on the channel. Each level includes the commands of the levels below it, with a few exceptions shown by `!man <command>`.

A master has every command of the channels, on all of them, and can add or remove channels. The commands that concern the bot itself stay with the owners: `!nick`, `!away`, `!restart`, `!die`, `!jump`, `!rehash`, `!broadcast`, `!bt`, `!cp`, `!link`, `!botlink` and plugins.

What counts on all channels is only for owners and masters: the word `global`, bans given in private without a channel, and `!ignore`. Access on one channel never gives rights on another one. `!hello` works for anybody until the bot has an owner, and never again after that.

Users with access cannot be kicked or banned by the moderation commands or by the protections.

## Command reference

`<required>` `[optional]`. Every command is documented in full by `!man <command>`.

### Channel – op and above

| Command | Action |
|---|---|
| `!k <nick\|mask> [reason]` | Kick a user, or everybody a mask covers |
| `!warn <nick> [reason]` | Kick as a final warning |
| `!o`, `!v`, `!ho` `[nick] ...` | Give op, voice or halfop, or take it from those who have it |
| `!op`, `!deop`, `!voice`, `!devoice`, `!hop`, `!hdeop` `[nick]` | Give or take a status |
| `!mode <modes> [values]` | Change the channel's modes |
| `!t <text>` | Set the topic |
| `!i <nick>` | Invite a user |

Voice users may also use `!v`, `!voice`, `!devoice` and `!i`.

### Bans – op and above

Syntax: `!<command> <nick|mask> [time] [global] [reason]`. Times look like `30m`, `12h` or `7d`; `0` is permanent.

| Command | Purpose | Normal duration |
|---|---|---|
| `!b` | General ban; also accepts `-regex` | 2 days |
| `!stick` | Set again whenever somebody removes it | 2 days |
| `!black` | Blacklist | Permanent |
| `!n` | Inappropriate nickname | 2 hours |
| `!id` | Inappropriate ident | 2 hours |
| `!mb` | Abusive IRC client | 2 days |
| `!dr` | Drone | 15 days |
| `!vr` | Infected computer | 3 days |
| `!bw` | Abusive behavior | 1 day |
| `!spam` | Advertising | 7 days |
| `!bot` | Unwanted bot | 7 days |
| `!troll` | Persistent troll | Permanent |

| Command | Action |
|---|---|
| `!ub <nick\|mask\|ID> [global]` | Remove bans (also `!unban`) |
| `!sb <nick\|mask\|ID> [global]` | Search the stored bans |
| `!banlist [all\|global\|regex\|<who set them>] [page]` | List the stored bans |
| `!gag <nick> [time] [reason]`, `!gag list` | Let a user stay without writing, normally for 10 minutes |
| `!ungag <nick\|mask>` | Let them write again |
| `!ban <nick\|mask\|regex> [options]` | Ban with options: `-regex -sticky -d 1h30m -reason "text" -g` |

Examples:

```
!b nick
!b nick 12h Read the channel rules
!b *!*@*.example.com 0
!b -regex ^bad[0-9]+!.*@ 7d
!ub 42
```

Global bans are reserved for the bot's owners and masters. Masks that cover a user with access, or most of the channel, are refused.

### Settings and protections – manager and above

| Command | Action |
|---|---|
| `!set` | List all settings |
| `!set +name`, `!set -name` | Turn a setting on or off |
| `!set <name> <value>` | Give a setting a value |
| `!unset <name>` | Return a setting to its normal value |
| `!show [name]` | Show what is set on the channel (op and above) |
| `!purge <reason>` | The bot leaves the channel for good and forgets its users, settings and word lists. It asks for the same command again within a minute. |
| `!antipub`, `!badword`, `!antispam`, `!badnick`, `!badident`, `!badhost`, `!badrealname`, `!badquitpart` `<add\|del\|list>` | Manage the word list of a protection |

### Automatic modules

What each one does is described in [Automatic modules](#automatic-modules).

| Command | Action | Access |
|---|---|---|
| `!limit <on\|off\|set <number>>` | Keep the channel limit above the number of users | Admin |
| `!topic [set [text]\|unset]` | Store the topic that the bot brings back | Op |
| `!r` | Set the stored topic now | Op |
| `!greet`, `!leave` `<on\|off\|set <message>\|unset>` | Message for those who join or part | Admin |
| `!anunt <on\|off\|add\|del\|list> [text\|number]` | Announcements shown now and then | Admin |
| `!clonescan [on\|off\|add\|del\|list] [mask\|number]` | Scan for clones now; manage the exceptions | Admin |
| `!badchan <on\|off\|add\|regex\|del\|list> [channel\|number] [global] [reason]` | Channels whose users may not stay here | Manager |
| `!idle <+o\|+v\|+ho\|+b>` or `-`, `!idle <add\|del\|list> [nick\|mask\|number]` | Act on idle users; manage the exceptions | Manager |
| `!securemode <on\|off\|add\|del\|list> [nick\|mask\|number]` | Codes for who joins during a flood of bots; manage the exceptions | Manager |
| `!private <on\|off\|add\|del\|list> [nick\|mask\|number]` | Let in only known users | Manager |
| `/msg MyBot voiceme #channel` | Ask for voice, where `+voiceme` is set | Everybody |

### Help channels – from voice level

These work after `!set +next`; see [Help queue](#help-queue).

| Command | Action | Access |
|---|---|---|
| `!next` | Call the first user in line and give them voice | Voice |
| `!next list` | Show who waits, and for how long | Voice |
| `!helped <nick>` | The user was helped: take their voice | Voice |
| `!skip <nick>` | Move a user to the end of the line | Voice |
| `!noidle <nick>` | Ban for a short time a user who stays without needing help | Operator |

### Several channels – managers and owners

| Command | Action | Access |
|---|---|---|
| `!cp <settings\|userlist\|banlist\|badchans\|words> <#from> <#to\|all>` | Copy what is stored for a channel | Owner |
| `!link <#channel> <#channel> ...`, `!link <all\|list\|reset>`, `!link del <#channel>` | Share the bans between channels | Owner |
| `!disable`, `!enable` `<command\|all> [user] [global]`, `!disable list` | Turn commands off and on | Manager |

They are described in [Several channels](#several-channels).

### Messages

| Command | Action | Access |
|---|---|---|
| `!say <text>` | Speak on the channel | Admin |
| `!act <text>` | Send an action (`/me`) | Admin |
| `!omsg [all] <text>` | Notice to the channel's ops | Op |
| `!msg <nick> <text>` | Private message to a user | Master |
| `!broadcast <text>` | Message to all channels | Owner |
| `!bt <on\|off\|add\|list\|del\|time> [text\|number\|time]` | Autobroadcast: messages shown on all channels now and then | Owner |

### Users – admin and above

| Command | Action |
|---|---|
| `!add <voice\|op\|admin\|manager\|master\|owner> <nick> ... [-1\|-2\|-3\|-4]` | Give access to users who are on the channel. The number chooses the type of host (see [How users log in](#how-users-log-in)) |
| `!delacc <nick> ...` | Take their access on the channel |
| `!del <user>` | Delete a user |
| `!userlist [global]` | List the users with access (op and above) |
| `!info <nick\|#channel>` | Show a user or a channel. The hosts and settings of a user are shown only to those with a higher level |
| `!addhost <user> <mask\|nick>` | Add a host; whoever comes from it is logged in without a password |
| `!delhost <user> [mask\|number]` | Remove a host, or list them |
| `!chuser <user> <new name>` | Rename a user (manager and above) |
| `!suspend <user> [time] [reason]`, `!suspend list` | Suspend a user's access, normally for 2 days |
| `!unsuspend <user>`, `!us <user>` | Give a suspended user their access back |
| `!auto <+o\|-o\|+v\|-v> [user]`, `!auto list` | Op or voice each time a user joins; everybody with access may set their own |
| `!ignore <add\|del\|list> [mask\|nick\|ID] [time] [reason]` | Do not listen to somebody's commands, on any channel (masters and owners) |
| `!exempt <add\|del\|list> [mask\|nick\|ID] [time] [global] [reason]` | Users that bans and protections leave alone (manager and above) |

You can only change users whose level is below your own.

### Your account

| Command | Action |
|---|---|
| `auth <user> <password>`, `deauth` | Log in and out (private message) |
| `auth save` | Remember the current host |
| `pass`, `newpass` | Set or change your password (private message) |
| `!myset <setting> <value>` | Your own settings: `output`, `lang`, `autologin`, `email` and those below |
| `!myset greet <text>` | Your own line, shown when you join a channel with `+greetline`; `reset` removes it |
| `!myset autoinvite <on\|off>` | When somebody kicks you from a channel where you have access, the bot invites you back (it needs op) |
| `!myset noteexpire <30d\|off>` | Remove the notes that you have read when they are older than this |

### Notes and aliases – logged-in users

| Command | Action |
|---|---|
| `!note send <user>[,<user>] <text>` | Leave a note for another user, or for yourself |
| `!note inbox`, `!note read <number>`, `!note del <number\|all>` | Read and remove your notes |
| `!alias add <name> <command> [\| <command>]` | Create your own command |
| `!alias list`, `!alias del <name>` | List or remove your aliases |

An alias runs with your own access. `%1%` stands for the first word written after it, `%2%` for the second and `%*%` for all of them:

```
!alias add lamer b %1% 2d You are a lamer
!lamer badguy
```

### Votes

An admin turns votes on with `!vote on` and opens one:

```
!vote add Pizza or pasta? -option Pizza -option Pasta -time 2d
```

| Command | Action | Access |
|---|---|---|
| `!vote list`, `!vote <number>` | Open and past votes; the options and result of one | Everybody |
| `!vote <number> <letter>` | Vote, once for each user and host | Everybody |
| `!vote end <number>`, `!vote time <number> <DD/MM/YY HH:MM\|2d>` | End a vote, or change its end | Admin |
| `!vote list <number>`, `!vote del <number>` | Who voted; remove a vote | Admin |

With `-type 1` only users with access may vote. `!set +votegreet` tells users who join about the open votes.

### Bot administration – owners

| Command | Action |
|---|---|
| `!addchan`, `!delchan`, `!channels` | Manage the bot's channels (masters too) |
| `!cycle [#channel] [seconds\|reason]` | Leave a channel and join it again, at once or after up to 3600 seconds. While the bot is out, `!channels` shows when it comes back. Masters too. |
| `!join <#channel>` | Join one of the bot's channels now: also during a cycle, after a ban, or when the bot suspended the channel itself after failing to get in. If the bot is banned or the channel is closed, it asks X for an unban or an invite (when logged in to X). A suspension given with a command stays. Masters too. |
| `!rehash` | Load changed code and settings without leaving IRC |
| `!nick <new nick>` | Change the bot's nick until the next restart. The permanent one is `BLACKBOT_NICKNAME` in `.env`. |
| `!away [message\|off]` | Show or change the bot's away message; it is kept after a restart |
| `!botset [hostmask <1-4>\|login <password\|host>]` | How the bot recognizes its users and whether they need a password. See [How users log in](#how-users-log-in) |
| `!restart`, `!die`, `!jump` | Restart, stop, or change the server |
| `!status`, `!uptime` | Resource usage and uptime (masters too) |
| `!update check`, `!update start` | Check for a new version, or install it |
| `!listplugins`, `!plugininfo`, `!loadplugin`, `!unloadplugin`, `!reloadplugin` | Manage plugins |
| `!chat`, `!botlink` | DCC chat and links between bots. `!chat` also works for channel admins; only owners receive the log of the bot there and see the other sessions |

### Tools – everybody

`!dns`, `!ping`, `!asn`, `!version`, `!user`, and the commands of the plugins (`!help modules`).

## Channel settings

Settings belong to one channel and never affect the others. Everything is off until it is turned on, except `+cycle`.

| Setting | Effect |
|---|---|
| `+cycle` | When the bot is alone on the channel without op, it leaves and joins again at once: the server gives op to whoever creates a channel. At most once in 5 minutes. **On** unless turned off with `!set -cycle`. |
| `+xonly` | Kick, ban and set the topic through Undernet's X, even when the bot has no op. The bot must be logged in to X and have access on the channel. |
| `xbanlevel`, `xbantime` | Level and duration of the bans set through X |
| `+showhandle`, `+showid`, `+showtime`, `+showcount`, `+showurl` | Add the user, the ban's ID, its duration, the kick counter or the channel's address to kick reasons |
| `+autoop`, `+autovoice` | Give op or voice to everybody who joins |
| `lang` | Language of the bot on the channel: `en` (normal) or `ro`. See [Language](#language). |
| `+greetline` | When a user with access joins, show the line they chose with `!myset greet` |
| `+forward` | Show here the private messages that the bot receives from users without access. What starts with `!` and anything that looks like a login is left out, with at most 5 messages in 20 seconds. Owners only. |
| `+invisible` | Leave the channel out of `!channels` (owners still see it) and out of the web statistics. Owners only. |
| `general-bantime`, `general-banmask` | Duration and mask type for commands without their own |
| `<command>-reason`, `<command>-bantime`, `<command>-banmask` | Values for one ban command, such as `b-bantime` |

Mask types: `1` `*!*@host` · `2` `*!user@host` · `3` `nick!user@host` · `4` `nick!*@*` · `5` `*!user@*`

## Protections

Turn a protection on with `!set +name` and read about it with `!man name`.

| Protection | Reacts to | Normal punishment |
|---|---|---|
| `antipub` | Channel names and links | Kick, then ban |
| `antibadword` | Bad words | Kick, then ban |
| `antispam` | Advertising sent to the bot in private | Ban |
| `antirepeat` | The same line said repeatedly | Warning, then ban |
| `antichanflood` | Too many lines in a short time | Kick, then ban |
| `antilongtext` | Long lines | Kick, then ban |
| `anticaps` | Lines in capital letters | Warning, then ban |
| `anticolor`, `antibold`, `antiunderline` | Text formatting | Warning, then ban |
| `repetitivechars` | One character repeated many times | Warning, then ban |
| `antinotice`, `antictcp` | Notices and CTCP requests to the channel | Ban |
| `nickflood` | Frequent nickname changes | Warning, then ban |
| `antijoinflood` | Mass joins, and one user joining repeatedly | Closes the channel for 45 seconds; ban |
| `badnick` | Bad nicknames | 30 seconds to change it, then ban |
| `badident`, `badhost`, `badrealname` | Bad ident, host or real name on join | Ban |
| `badquitpart`, `quitpartcolor`, `quitpartmsgflood` | Advertising, formatting or very long text in part and quit messages | Ban |
| `inviteban` | Inviting the bot to other channels | Ban |
| `noproxy` | Joining through a proxy or VPN | Ban |

### Adjusting a protection

Each protection has its own settings; replace `antipub` with the name of another.

| Setting | Meaning |
|---|---|
| `antipub-banmethod` | `1` warn · `2` kick · `3` ban · `4` warn, kick · `5` warn, kick, ban · `6` kick, ban · `7` warn, ban |
| `antipub-bantime`, `antipub-banmask` | Duration and mask type of the ban |
| `antipub-reason`, `antipub-warn` | Texts of the ban and of the warning |
| `antipub-chanmode` | Channel modes set for 45 seconds when it bans |

Protections without warnings, such as `badhost`, have no `-banmethod` or `-warn`. `!man <protection>` lists the exact settings of each, including limits such as `chanflood 4:5` (4 lines in 5 seconds).

Users with access are never punished, unless their access is suspended, and neither are those on the `!exempt` list. Ops, voices and halfops without access are, unless `+oprotect`, `+vprotect` or `+hoprotect` is set.

### Word lists

```
!badword add *word*       everything that contains it
!badword add word         only the word on its own
!badword add +good        an exception
!badword add *word*:3     with its own method (3 = ban)
!badword list
!badword del 3
```

A list starts with a few common entries when its protection is first turned on.

## Automatic modules

These work by themselves once they are turned on for a channel. `!man <module>` lists the settings of each, with their current values.

| Module | Turn on | What it does |
|---|---|---|
| Limit | `!limit on` | Keeps 10 free places (`limit-default`), checked once a minute, so that clones cannot flood in |
| Topic | `!topic set <text>`, `!set +autotopic` | If the topic was changed, brings the stored one back the next time somebody joins. `!set topicrefresh 12h` also sets it again periodically. |
| Greet, leave | `!greet set <message>`, `!greet on` | Sends a message to those who join or part. It may contain `%nick%`, `%chan%`, `%countchan%`, `%count%` and `%time%`. |
| Announcements | `!anunt add <text>`, `!anunt on` | Shows the messages in turn, every 52 minutes (`anunt-showtime`), only while there is activity |
| Clone scan | `!clonescan on` | Every 45 minutes, bans hosts with 3 or more users (`clonescan-maxclone`) |
| Bad channels | `!badchan add #channel`, `!badchan on` | Asks users who are also on a listed channel to leave it, and bans them after 30 seconds if they stay |
| Idle | `!idle +v`, `+o`, `+ho`, `+b` | Takes voice, op or halfop from idle users, or bans idle users who have none |
| Help queue | `!set +next` | On help channels, users wait in line until a helper calls them with `!next` |
| Quote of the day | `!set +quoteofday` | Shows a quote added on the channel, once a day (`quoteofday-showtime`), only while there is activity |
| Help from X | `!set +xtools` | Asks Undernet's X for op, for an unban, or for an invite when the bot cannot join |
| Secure mode | `!securemode on`, then `!mode +Dm` | During a flood of bots, asks everybody who joins for a code before they may write |
| Private | `!private on` | Bans everybody who joins without access or an exception |
| Voice on request | `!set +voiceme` | Users logged in to X ask for voice on a moderated channel |
| Voice for activity | `!set +voiceonmsg` | Gives voice after 7 lines, and takes it after 35 minutes without one |
| Anti-take | `!set +dontdeop`, `!set +dontop` | Ops without access on the bot may not take op from others, or give it |

Bad channels and idle times are read from the IRC server with `/whois`, one user every 5 seconds, so on a large channel a full check takes a while. Secret channels are not visible to the bot.

Users with access and those on the `!exempt` list are never banned by these modules. `!idle +o`, `+v` and `+ho` do take the status of idle users with access, except those who have automatic modes (`!auto`) or were added with `!idle add`.

### What the bot needs

| Modules | Requirement |
|---|---|
| Greet, leave, announcements, votes, notes, aliases | Nothing |
| Topic, and the bans of clone scan, bad channels, private and idle | Op, or `+xonly` with access at X |
| Help from X | The bot logged in to X, with enough access there for op, unban and invite |
| Secure mode | Undernet, the channel modes `+D` and `+m`, and op or `+xonly` |
| Limit, gag, voice modules, anti-take, and taking a status from idle users | Op |

`!topic set` stores the topic even when the bot has no op. Give it op and use `!r` to set it.

### Module settings

Change a value with `!set <setting> <value>` and go back to the normal one with `!unset <setting>`. Times are written as `30m`, `2h` or `1d12h`.

| Module | Setting | Meaning | Normal value |
|---|---|---|---|
| Limit | `limit-default` | Free places | `10` |
| Topic | `topicrefresh` | Set the topic again after each such period | Off |
| Greet, leave | `greet-method`, `leave-method` | `NOTICE` or `PRIVMSG` | `NOTICE` |
| Announcements | `anunt-showtime` | Time between two messages | `52m` |
| Clone scan | `clonescan-maxclone` | Users with the same host that count as clones | `3` |
| | `clonescan-scantime`, `clonescan-bantime` | Time between scans; duration of the bans | `45m`, `3h` |
| Bad channels | `badchan-bmethod` | `1` ask first, `2` ban at once | `1` |
| | `badchan-banwait` | Seconds to leave the channel before the ban | `30` |
| | `badchan-scantime`, `badchan-bantime` | Time between full checks; duration of the bans | `45m`, `6h` |
| | `+showbadchan` | Tell the ops on which channel the user was found | Off |
| Idle | `idleopmax`, `idlehalfopmax`, `idlevoicemax`, `idlebanmax` | How long ops, halfops, voices and the others may be idle | `60m`, `30m`, `30m`, `30m` |
| | `idle-scantime`, `idleban-bantime` | Time between checks; duration of the bans | `45m`, `10m` |
| Gag | `gag-bantime`, `gag-banmask` | Duration and mask type when none is given | `10m`, `2` |
| Private | `private-bantime` | Duration of the bans | `60m` |
| Voice on request | `+nologged` | Also for users who are not logged in to X | Off |
| | `+onlyonmode` | Only while the channel is moderated (`+m`) | Off |
| | `voiceme-showtime` | Time between two messages that explain it | `25m` |
| Voice for activity | `voiceonmsg-linenum`, `voiceonmsg-idletime` | Lines needed; time without a line before the voice is taken | `7`, `35m` |
| Help queue | `next-bantime`, `next-banmask` | Duration and mask type of the bans of `!noidle` | `1m`, `2` |
| Quote of the day | `quoteofday-showtime` | Time between two quotes | `1d` |
| All channels | `+silent` | Keep the messages of `!bt` away from this channel | Off |
| Secure mode | `+strictsecured` | Ask for the code at each join, instead of once a day | Off |

The ban reasons are `clonescan-reason`, `badchan-reason`, `idleban-reason`, `gag-reason`, `private-reason` and `next-reason`.

### Help queue

For channels where users come with questions. Set the channel to moderated, then turn the queue on:

```
!mode +m
!set +next
```

1. Everybody who joins is told their place in line. The ops are told that somebody needs help.
2. A helper gives `!next`: the first user in line gets voice and is asked for the question.
3. When the question is answered, the helper gives `!helped <nick>`: the voice is taken and the user is thanked.

Users with access get voice when they join. Voice given by hand counts like `!next`. The bot needs op, or `+xonly` with access at X.

### Messages on all channels

`!bt` (autobroadcast) shows the bot owner's messages on all channels, one at a time:

```
!bt add Visit our site: http://example.org
!bt time 3h
!bt on
```

Channels without recent activity are left out, and so are those with `!set +silent`. The normal time between two messages is 55 minutes.

## Several channels

### Linked channels

Linked channels share their bans. A ban set on one of them, by a user or by a protection, is set on all of them, and `!ub` removes it from all.

```
!link #one #two
!link list
!link del #two
```

A ban is left out on a channel where it would cover a user with access or most of the users.

### The team's channel

`!set backchan #team` on a channel makes the bot tell `#team` about its bans. Ban, kick and gag commands given on `#team` then work on the main channel, with the access each user has there. The ops of `#team` are told when somebody who is banned on the main channel joins. You must be manager on both channels.

### Copying a channel

`!cp <what> <#from> <#to|all>` copies to another channel only what is not there yet:

| What | Copies |
|---|---|
| `settings` | Settings, with the texts and the stored topic |
| `userlist` | Users and their level |
| `banlist` | Stored bans, with the time they have left |
| `badchans` | The list of `!badchan` |
| `words` | Word lists of the protections |

### Turning commands off

| Command | Action |
|---|---|
| `!disable <command\|all> [user] [global]` | Turn a command off on the channel, for everybody or for one user |
| `!enable <command\|all> [user] [global]` | Turn it on again |
| `!disable list` | What is turned off |

This also works for the commands of plugins. Users with a higher level than the one who turned it off may still use it.

## Web statistics

Each bot can serve web pages with the activity of its channels:

- `http://<server>:<port>/ui/<channel>` – messages, words, top talkers, activity by hour, records, who talks to whom
- `http://<server>:<port>/profile/<channel>/<nick>` – activity and habits of one user

Each bot gets its own port when it is created, starting with 8000. It can be changed in the bot's `.env`:

```
STATS_API_ENABLED=true
STATS_API_HOST=0.0.0.0
STATS_API_PORT=8000
```

With `0.0.0.0` the pages are open to everybody who can reach the server; use `127.0.0.1` to keep them on the server itself.

## Maintenance

- **Updates.** The bot checks GitHub for a new version and installs it by itself, including its libraries. `!update check` and `!update start` do the same on request.
- **Reloading.** `!rehash` loads changed files and settings while the bot stays on IRC. Files with errors are refused and the running code is kept. The answer says when a restart is needed.
- **Plugins.** Place Python files in `modules/custom/`; the existing ones are good examples.

## Privacy

- The bot stores channel activity in its own local database for `!seen` and for the statistics.
- It reports its status to [uptime.tclscripts.net](https://uptime.tclscripts.net), where running bots are listed. `BLACKBOT_MONITOR_STATUS=false` in `.env` turns this off.
- `noproxy` sends the hosts of joining users to ip-api.com. It is off by default.

## Contributing

Bug reports, feature requests and pull requests are welcome on [GitHub](https://github.com/tclscripts/BlackBoT/issues).

## License

BlackBoT is free software under the [GNU General Public License v3](LICENSE).
