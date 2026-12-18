"""
The help and the manual in Romanian, without diacritics. How a text is written: see core/lang.py.

Each line of a description in commands_map.py, channel_settings.py or a plugin is one text here, without the name of
its section ("Notes: ..."). The syntax of the commands is not translated. A text that is not here stays English.
"""
TEXTS = {
    # ── sections and titles ──
    "Usage": "Folosire",
    "Notes": "Note",
    "Example": "Exemplu",
    "Examples": "Exemple",
    "Channel": "Canal",
    "Output": "Raspuns",
    "Output includes": "Raspunsul cuprinde",
    "Extras": "In plus",
    "Subcommands": "Subcomenzi",
    "Description": "Descriere",
    "Allowed settings": "Setari posibile",
    "Default period": "Perioada normala",
    "Normally": "De obicei",
    "Admins": "Pentru admini",
    "Settings": "Setari",
    "Methods": "Metode",
    "Types": "Tipuri",
    "For": "Pentru",
    "Now on {c}": "Acum pe {}",
    "On now on {c}": "Pornite acum pe {}",
    "Bans": "Banuri",
    "Protections": "Protectii",
    "Automatic": "Automate",
    "Queue": "Coada de ajutor",
    "Messages": "Mesaje",
    "Users": "Useri",
    "Channels": "Canale",
    "Tools": "Unelte",
    "System": "Sistem",
    "Modules": "Module",
    "Account (in private, not on a channel)": "Cont (in privat, nu pe canal)",

    # ── the menu ──
    "on": "pornit",
    "off": "oprit",
    "none": "niciunul",
    "nothing": "nimic",
    "everybody": "toata lumea",
    "commands": "comenzi",
    "command": "comanda",
    "settings": "setari",
    "your access": "accesul tau",
    "{} on {c}": "{} pe {}",
    "but you are not logged in": "dar nu esti logat",
    "one command": "o comanda",
    "its manual": "manualul ei",
    "the manual": "manualul",
    "These are word lists. All protections": "Acestea sunt liste de cuvinte. Toate protectiile",
    "You have no {w} commands.": "Nu ai comenzi {}.",
    "There are no module commands for you.": "Nu exista comenzi de module pentru tine.",
    "You have no access to {w}.": "Nu ai acces la {}.",
    "You have no access to the commands of {}.": "Nu ai acces la comenzile lui {}.",
    "is turned off on {c}.": "este oprita pe {}.",
    "There is no command or topic \"{}\". Try {w}": "Nu exista comanda sau subiectul \"{}\". Incearca {}",
    "turns one on": "porneste una",
    "explains it": "o explica",
    "explained by": "explicate cu",
    "its words": "cuvintele ei",
    "users with access are never punished": "userii cu access nu sunt pedepsiti niciodata",
    "ops, voices and halfops are, unless +oprotect, +vprotect, +hoprotect":
        "cei cu op, voice si halfop sunt, daca nu pui +oprotect, +vprotect, +hoprotect",
    "brings back the normal value": "revine la valoarea normala",
    "No description.": "Fara descriere.",

    # ── lines of several commands ──
    "In private, or for another channel, write the channel first: {}":
        "In privat, sau pentru alt canal, scrie intai canalul: {}",
    "The time looks like 30m, 12h, 7d; 0 is permanent.": "Timpul se scrie 30m, 12h, 7d; 0 inseamna permanent.",
    "{} A time looks like 30m, 12h or 7d; 0 is until you remove it.":
        "{t} Timpul se scrie 30m, 12h sau 7d; 0 inseamna pana il scoti.",
    "for {w}, mask type {n}, reason \"{}\"": "pentru {}, masca de tip {}, motivul \"{}\"",
    "for ever, mask type {n}, reason \"{}\"": "permanent, masca de tip {}, motivul \"{}\"",
    "The word list of the protection {w}.": "Lista de cuvinte a protectiei {}.",
    "{} : everything that contains it": "{} : tot ce il contine",
    "{} : only the word alone": "{} : doar cuvantul singur",
    "{} : an exception": "{} : o exceptie",
    "{} : with its own method, see {}": "{} : cu metoda lui, vezi {}",
    "{} : now": "{} : acum",
    "{} : now and then": "{} : din cand in cand",
    "Users with access and exempt users are always left alone. {}":
        "Userii cu access si cei cu exempt sunt lasati mereu in pace. {t}",

    # ── channel and bot ──
    "Send a private greeting to the owner when the bot is fresh/just started.":
        "Prima comanda pentru un robotel nou: cine o da devine ownerul lui.",
    "Become the owner of a new bot, before anybody else does.":
        "Prima comanda pentru un robotel nou: cine o da devine ownerul lui.",
    "The number is the type of host saved for users: 1 *!*@host, 2 *!ident@host, 3 nick!ident@host, 4 nick!*@* while logged in to NickServ, X or Q with an account of that name. password: users log in with auth; host: their host is enough. Without them the .env of the bot decides; botset changes them later.":
        "Numarul e tipul de host salvat pentru useri: 1 *!*@host, 2 *!ident@host, 3 nick!ident@host, 4 nick!*@* cat timp sunt logati la NickServ, X sau Q cu un cont cu acel nume. password: userii se logheaza cu auth; host: le ajunge hostul. Fara ele decide .env-ul robotelului; botset le schimba mai tarziu.",
    "How the bot knows its users: the type of host saved for new users, and whether they need a password.":
        "Cum isi recunoaste robotelul userii: tipul de host salvat pentru userii noi si daca le trebuie parola.",
    "Host types: 1 *!*@host, 2 *!ident@host, 3 nick!ident@host, 4 nick!*@* only while the user is logged in to NickServ, X or Q with an account of that name. login host: users are listened to as soon as their host fits, without auth. Users added before keep their hosts.":
        "Tipuri de host: 1 *!*@host, 2 *!ident@host, 3 nick!ident@host, 4 nick!*@* doar cat timp userul e logat la NickServ, X sau Q cu un cont cu acel nume. login host: userii sunt ascultati imediat ce hostul se potriveste, fara auth. Userii adaugati inainte isi pastreaza hosturile.",
    "Join and register a channel in the database.": "Intra pe un canal si il salveaza in baza de date.",
    "Persists in DB and bot will rejoin on next start.": "Canalul ramane salvat, robotelul intra pe el la fiecare pornire.",
    "Part and unregister a channel from the database.": "Iese de pe un canal si il scoate din baza de date.",
    "Removes from DB; bot will no longer auto-join.": "Canalul e scos din baza de date; robotelul nu mai intra singur pe el.",
    "Send a message to a channel.": "Trimite un mesaj pe un canal.",
    "Respects flood limits and message splitting.": "Mesajele lungi sunt impartite si trimise fara flood.",
    "Switch to the next server from settings.": "Trece la urmatorul server din setari.",
    "Disconnects and reconnects to the next entry.": "Se deconecteaza si se conecteaza la urmatorul din lista.",
    "Restart the bot process gracefully.": "Reporneste robotelul.",
    "Saves state where applicable; reconnects after restart.": "Se conecteaza din nou dupa repornire.",
    "Shut down the bot process.": "Opreste robotelul.",
    "The bot will not reconnect automatically after this.": "Dupa asta robotelul nu se mai conecteaza singur.",
    "Load changed files and settings without leaving IRC.":
        "Incarca fisierele si setarile schimbate fara sa iasa de pe IRC.",
    "If a file has an error, the bot keeps running the old code. Changes to BlackBoT.py need a restart.":
        "Daca un fisier are o eroare, robotelul merge mai departe cu codul vechi. Pentru schimbari in BlackBoT.py e nevoie de restart.",
    "Give +o (operator) to yourself or to a target.": "Da op (+o) tie sau altcuiva.",
    "Defaults to caller if no nick provided.": "Fara nick, tie.",
    "Leave the channel and join it again, at once or after some seconds.": "Iese de pe canal si intra inapoi, imediat sau dupa cateva secunde.",
    "!cycle 600 : back in 10 minutes": "!cycle 600 : inapoi in 10 minute",
    "At most 3600 seconds. Meanwhile !channels shows when I come back, and !join brings me back before. Alone on a channel without op, I cycle on my own: !set -cycle turns it off.":
        "Cel mult 3600 de secunde. Intre timp !channels arata cand revin, iar !join ma aduce inapoi mai devreme. Cand sunt singur pe un canal fara op, fac cycle singur: !set -cycle opreste asta.",
    "Join one of my channels now: also during a cycle, after a ban, or when I suspended it myself.":
        "Intru acum pe unul din canalele mele: si in timpul unui cycle, dupa un ban sau cand l-am suspendat singur.",
    "When I am banned or the channel is closed and I am logged in to X, I ask X for an unban or an invite. Once I am in, the suspension that I gave the channel myself is lifted; one given with a command stays.":
        "Daca sunt banat sau canalul e inchis si sunt logat la X, ii cer lui X unban sau invite. Dupa ce intru, suspendarea pusa de mine se ridica; cea data cu o comanda ramane.",
    "Leave and join again at once when the bot is alone on the channel without op: the server gives op to who creates a channel. On unless turned off, at most once in 5 minutes.":
        "Iese si intra imediat inapoi cand robotelul e singur pe canal fara op: serverul da op celui care creeaza canalul. Pornit pana e oprit, cel mult o data la 5 minute.",
    "Show how long the bot process has been running.": "Arata de cat timp merge robotelul.",
    "List registered channels and their status.": "Lista canalelor salvate si starea lor.",
    "Give +v (voice) to yourself or to a target.": "Da voice (+v) tie sau altcuiva.",
    "Remove +o from yourself or a target.": "Ia op-ul, tie sau altcuiva.",
    "Remove +v from yourself or a target.": "Ia voice-ul, tie sau altcuiva.",
    "Give +h (half-op) to yourself or to a target.": "Da halfop (+h) tie sau altcuiva.",
    "Remove +h (half-op) from yourself or a target.": "Ia halfop-ul, tie sau altcuiva.",
    "Show bot version string (CTCP VERSION handler also available).":
        "Arata versiunea robotelului (merge si cu CTCP VERSION).",
    "Check for a new release or start the updater.": "Verifica daca exista o versiune noua sau porneste actualizarea.",
    "check = compare local vs remote version; start = download+merge and restart.":
        "check = compara versiunea de aici cu cea publicata; start = descarca, instaleaza si reporneste.",
    "Show internal runtime info.": "Arata date despre functionarea robotelului.",
    "uptime, CPU%, RSS memory, threads, Python and OS info.":
        "de cat timp merge, procesorul, memoria, threadurile, versiunea de Python si sistemul.",
    "Change my nick.": "Imi schimba nickul.",
    "The new nick stays until I am restarted. The permanent one is in the .env file of the bot: BLACKBOT_NICKNAME.":
        "Nickul nou ramane pana la restart. Cel permanent este in fisierul .env al robotelului: BLACKBOT_NICKNAME.",
    "Show or change my away message.": "Arata sau schimba mesajul meu de away.",
    "It is kept after a restart. Without a message it shows the one used now.":
        "Ramane si dupa restart. Fara mesaj, il arata pe cel de acum.",
    "Make me leave a channel for good and forget its users, settings and word lists.":
        "Ies definitiv de pe canal si ii uit userii, setarile si listele de cuvinte.",
    "This cannot be undone, so I ask for the same command again within a minute.":
        "Nu se mai poate da inapoi, asa ca cer aceeasi comanda inca o data in cel mult un minut.",

    # ── account ──
    "Set your account password (PM only).": "Iti pui parola la cont (doar in privat).",
    "First-time set only. Use newpass to change later.": "Doar prima data. Dupa aceea o schimbi cu newpass.",
    "Change your existing password (PM only).": "Iti schimbi parola (doar in privat).",
    "You must already have a password set.": "Trebuie sa ai deja o parola.",
    "Authenticate or manage trusted hosts (PM only).": "Te logheaza pe robotel (doar in privat).",
    "auth save — save current host as trusted.": "auth save : tine minte hostul de acum.",
    "Required for commands that need flags; host is stored as a trusted login.":
        "E nevoie de el pentru comenzile cu access; hostul este tinut minte.",
    "Deauthenticate yourself from the current host.": "Te delogheaza de pe hostul de acum.",
    "Removes the current host from active sessions; use auth again to log in.":
        "Ca sa te loghezi din nou folosesti auth.",
    "Change your user settings.": "Iti schimbi setarile tale.",
    "output is how you get my answers to commands on a channel: by notice, on the channel or in private. Only for you.":
        "output: cum primesti raspunsurile la comenzile date pe canal: prin notice, pe canal sau in privat. Doar pentru tine.",
    "greet is a line that I show when you join a channel with +greetline; reset removes it.":
        "greet: o linie pe care o arat cand intri pe un canal cu +greetline; reset o scoate.",
    "lang is the language of my answers, on any channel; reset uses the one of the channel.":
        "lang: limba in care iti raspund, pe orice canal; cu reset folosesc limba canalului.",
    "botlink, botlink_ip and botlink_port are for the bot's owners.": "botlink, botlink_ip si botlink_port sunt pentru ownerii robotelului.",
    "autoinvite: when somebody kicks you from a channel where you have access, I invite you back.":
        "autoinvite: cand cineva te da afara de pe un canal unde ai access, te invit inapoi.",
    "noteexpire: notes that you have read are removed when they are older than this.":
        "noteexpire: notele citite se sterg cand sunt mai vechi de atat.",
    "Some settings may require re-authentication.": "Pentru unele setari trebuie sa te loghezi din nou.",

    # ── users ──
    "Give access on the channel to users who are on it.": "Da access pe canal unor useri care sunt pe el.",
    "The number is the type of host (see botset); without it the choice of the bot is used. A level below your own. owner and master are for all channels, the others for this one. A master has every command of the channels, but not those of the owners, such as die, restart or rehash.":
        "Numarul e tipul de host (vezi botset); fara el se foloseste alegerea robotelului. Doar un nivel sub al tau. owner si master sunt pentru toate canalele, celelalte doar pentru acesta. Un master are toate comenzile canalelor, dar nu si pe cele ale ownerilor, cum ar fi die, restart sau rehash.",
    "A level below your own. owner and master are for all channels, the others for this one. A master has every command of the channels, but not those of the owners, such as die, restart or rehash.":
        "Doar un nivel sub al tau. owner si master sunt pentru toate canalele, celelalte doar pentru acesta. Un master are toate comenzile canalelor, dar nu si pe cele ale ownerilor, cum ar fi die, restart sau rehash.",
    "List the users with access on the channel, or on all channels.":
        "Lista userilor cu access pe canal sau pe toate canalele.",
    "Take the access on the channel from users who are on it.": "Ia accessul pe canal unor useri care sunt pe el.",
    "From an owner or master it takes the access on all channels.":
        "Unui owner sau master ii ia accessul de pe toate canalele.",
    "Delete a user, with all their access, hosts and settings. This cannot be undone.":
        "Sterge un user, cu tot accessul, hosturile si setarile lui. Nu se mai poate da inapoi.",
    "Show info about a user or channel.": "Arata date despre un user sau un canal.",
    "Can include last seen data, modes, or registration state.":
        "De exemplu accessul, hosturile, ultima logare sau modurile.",
    "Add a host to a user. Who comes from it is logged in without a password.":
        "Adauga un host unui user. Cine vine de pe el este logat fara parola.",
    "Your own hosts, or those of users with a lower level. Masks that fit many people are refused.":
        "Hosturile tale sau ale userilor cu nivel mai mic. Mastile care se potrivesc la multa lume sunt refuzate.",
    "Remove a host from a user, or list the hosts.": "Scoate un host al unui user sau arata hosturile.",
    "Who was logged in from that host is logged out.": "Cine era logat de pe acel host este delogat.",
    "Change the name of a user. Access, hosts and password stay the same.":
        "Schimba numele unui user. Accessul, hosturile si parola raman la fel.",
    "Suspend the access of a user for a while (normally 2 days).":
        "Suspenda accessul unui user pentru un timp (de obicei 2 zile).",
    "Only users with a lower level. While suspended, kicks, bans and protections work on them too.":
        "Doar useri cu nivel mai mic. Cat e suspendat, kickurile, banurile si protectiile merg si pe el.",
    "Give a suspended user their access back.": "Da inapoi accessul unui user suspendat.",
    "Give op or voice to a user each time they join.": "Da op sau voice unui user de fiecare data cand intra.",
    "{} : yourself": "{} : tie",
    "For others you need the level admin. For everybody who joins: {}":
        "Pentru altii trebuie sa fii admin. Pentru toti cei care intra: {}",
    "Do not listen to the commands of somebody, on any channel.": "Nu asculta comenzile cuiva, pe niciun canal.",
    "Normally for 6 hours. Protections still watch them.":
        "De obicei pentru 6 ore. Protectiile il urmaresc in continuare.",
    "Users that are never banned by the stored bans, the ban commands or the protections.":
        "Useri care nu primesc niciodata ban de la banurile salvate, de la comenzile de ban sau de la protectii.",
    "global is for the bot's owners and masters.": "global este pentru ownerii si masterii robotelului.",

    # ── help and man ──
    "Show the commands you can use, by topic.": "Arata comenzile pe care le poti folosi, pe subiecte.",
    "In private, help #channel shows what you can use on that channel.":
        "In privat, help #canal arata ce poti folosi pe acel canal.",
    "The manual of a command or setting: what it does, examples, its settings and who may use it.":
        "Manualul unei comenzi sau setari: ce face, exemple, setarile ei si cine o poate folosi.",

    # ── bans and kicks ──
    "Ban a user or a hostmask (local or global) and store it in the DB.":
        "Da ban unui user sau unei masti (pe canal sau global) si salveaza banul.",
    "!ban badguy → resolve nick to host and ban": "!ban badguy : ban pe hostul lui",
    "!ban *!*@bad.example -sticky → wildcard host ban, kept enforced": "!ban *!*@bad.example -sticky : ban pe host, pus mereu inapoi",
    "!ban ^.*@.*\\.evil\\.com$ -regex → regex ban on host": "!ban ^.*@.*\\.evil\\.com$ -regex : ban cu regex pe host",
    "Stores who set the ban, when, duration, reason, sticky flag.":
        "Se salveaza cine a pus banul, cand, pentru cat timp, motivul si daca e sticky.",
    "Local ban: run in a channel; Global ban: run in PM or pass -g; only for the bot's owners and masters.":
        "Ban pe canal: da comanda pe canal; ban global: in privat sau cu -g, doar pentru ownerii si masterii robotelului.",
    "Sticky bans are re-applied on join and can be periodically enforced.":
        "Un ban sticky este pus din nou cand cineva il scoate.",
    "Regex requires -regex; wildcard masks support * and ?.": "Pentru regex e nevoie de -regex; in masti merg * si ?.",
    "Realname matching supported when mask includes :realname (e.g., *!*@*:John Doe).":
        "Merge si dupa realname, cu masca de forma *!*@*:John Doe.",
    "Remove bans by nick, mask or ID. Wildcards work too.": "Scoate banuri dupa nick, masca sau ID. Merge si cu * si ?.",
    "{} : every ban that covers this user": "{} : toate banurile care se potrivesc la acest user",
    "{} : the ban with this ID": "{} : banul cu acest ID",
    "Bans set on the channel by somebody else are removed too when the mask matches.":
        "Sunt scoase si banurile puse pe canal de altcineva, daca masca se potriveste.",
    "Global bans are removed only by the bot's owners and masters.": "Banurile globale le scot doar ownerii si masterii robotelului.",
    "Search the stored bans by nick, mask or ID.": "Cauta in banurile salvate dupa nick, masca sau ID.",
    "{} : the bans that cover this user": "{} : banurile care se potrivesc la acest user",
    "List the stored bans of the channel, the newest first.": "Lista banurilor salvate ale canalului, cele mai noi primele.",
    "Kick a user, or everybody a mask covers.": "Da afara un user sau pe toti cei care se potrivesc la o masca.",
    "Users who have access on the bot are not kicked.": "Userii cu access pe robotel nu sunt dati afara.",
    "With +xonly the kick goes through X.": "Cu +xonly kickul se da prin X.",
    "Kick a user as a warning and tell them in private that it was the last one.":
        "Da afara un user ca avertisment si ii spune in privat ca a fost ultimul.",
    "This is w of BlackTools; here {w} shows the weather.": "Este comanda w din BlackTools; aici {} arata vremea.",
    "Ban a user, by nick, mask or regex.": "Da ban unui user, dupa nick, masca sau regex.",
    "{} : permanent": "{} : permanent",
    "Users who have access on the bot are not banned, nor masks that cover them or most of the channel.":
        "Nu primesc ban userii cu access pe robotel si nici mastile care ii cuprind pe ei sau cea mai mare parte a canalului.",
    "With global the ban works on all channels; only for the bot's owners and masters.":
        "Cu global banul e pe toate canalele; doar pentru ownerii si masterii robotelului.",
    "Ban that the bot sets again when somebody removes it.": "Ban pe care robotelul il pune la loc cand cineva il scoate.",
    "Permanent ban (blacklist).": "Ban permanent (blacklist).",
    "Ban a nickname.": "Ban pe nick.",
    "Ban an ident.": "Ban pe ident.",
    "Ban a user by ident, with a reason about the IRC client.": "Ban pe ident, cu un motiv despre clientul de IRC.",
    "Ban a drone.": "Ban pentru o drona.",
    "Ban a user with a virus.": "Ban pentru un user cu virus.",
    "Ban a user for abusive behavior.": "Ban pentru comportament abuziv.",
    "Ban a user for spam.": "Ban pentru spam.",
    "Ban a bot.": "Ban pentru un bot.",
    "Permanent ban of a troll.": "Ban permanent pentru un troll.",
    "Let a user stay on the channel, but not write.": "Lasa un user pe canal, dar fara sa poata scrie.",
    "The bot sets a ban without a kick. It is taken away while the user is not on the channel.":
        "Robotelul pune un ban fara kick. Banul e scos cat timp userul nu e pe canal.",
    "Let a gagged user write again.": "Lasa un user cu gag sa scrie din nou.",

    # ── channel ──
    "Give op, or take it from who has it.": "Da op sau il ia celui care il are.",
    "Give voice, or take it from who has it.": "Da voice sau il ia celui care il are.",
    "Give halfop, or take it from who has it.": "Da halfop sau il ia celui care il are.",
    "Change the modes of the channel.": "Schimba modurile canalului.",
    "Set the topic.": "Pune topicul.",
    "With +showhandle the topic says who set it.": "Cu +showhandle topicul arata cine l-a pus.",
    "Invite a user to the channel.": "Invita un user pe canal.",
    "Send an action (/me) to the channel.": "Trimite o actiune (/me) pe canal.",
    "Send a private message to a user.": "Trimite un mesaj privat unui user.",
    "Send a notice to the ops of a channel, or of all channels where you have access.":
        "Trimite un notice celor cu op de pe canal sau de pe toate canalele unde ai access.",
    "Send a message to all channels.": "Trimite un mesaj pe toate canalele.",
    "Change a setting of the channel. Without a setting it lists them all.":
        "Schimba o setare a canalului. Fara setare, le arata pe toate.",
    "Each setting is explained by man, such as {}": "Fiecare setare e explicata de man, de exemplu {}",
    "Bring a setting of the channel back to its normal value.": "Readuce o setare a canalului la valoarea normala.",
    "Show one setting of the channel, or all that were changed.":
        "Arata o setare a canalului sau toate cele care au fost schimbate.",

    # ── automatic things ──
    "Keep the limit of the channel a little above the number of users.":
        "Tine limita canalului putin peste numarul de useri.",
    "{} : 15 free places": "{} : 15 locuri libere",
    "The limit is checked once a minute, so a flood of clones finds only these free places.":
        "Limita se verifica o data pe minut, deci un flood de clone gaseste doar aceste locuri libere.",
    "Store the topic that the bot brings back. Without a text: the topic of now.":
        "Salveaza topicul pe care robotelul il pune la loc. Fara text: topicul de acum.",
    "{w} +autotopic brings it back when it was changed, {w} topicrefresh 12h sets it again now and then.":
        "{} +autotopic il pune la loc cand a fost schimbat, {} topicrefresh 12h il pune din nou din cand in cand.",
    "Set the stored topic now.": "Pune acum topicul salvat.",
    "Send a message to everybody who joins.": "Trimite un mesaj tuturor celor care intra.",
    "Send a message to everybody who parts.": "Trimite un mesaj tuturor celor care ies.",
    "~ in the message starts a new line.": "~ in mesaj incepe un rand nou.",
    "When many join or leave at once nobody gets it.": "Cand intra sau ies multi deodata, nu il primeste nimeni.",
    "Messages shown on the channel now and then, one at a time, while there is activity.":
        "Mesaje aratate pe canal din cand in cand, pe rand, cat timp e activitate.",
    "%chan% and %botnick% are filled in; ~ starts a new line.": "%chan% si %botnick% se completeaza singure; ~ incepe un rand nou.",
    "Look for clones now and ban them, or change who is left alone.":
        "Cauta clone acum si le da ban, sau schimba cine e lasat in pace.",
    "Hidden hosts of Undernet are no clones.": "Hosturile ascunse de pe Undernet nu sunt clone.",
    "Channels whose users may not stay here.": "Canale ai caror useri nu au voie sa stea aici.",
    "Others are asked to leave that channel, then banned. The server does not show secret channels. global changes the lists of all channels.":
        "Celorlalti li se cere sa iasa de pe acel canal, apoi primesc ban. Serverul nu arata canalele secrete. global schimba listele tuturor canalelor.",
    "Take op, voice or halfop from idle users, or ban idle users.":
        "Ia op, voice sau halfop userilor inactivi, sau le da ban.",
    "{} : take voice": "{} : ia voice",
    "{} : ban who has no mode": "{} : ban celor fara niciun mod",
    "Users with automatic modes (auto) keep them.": "Userii cu moduri automate (auto) le pastreaza.",
    "Only users with access, and those added here, may join the channel.":
        "Pe canal pot intra doar userii cu access si cei adaugati aici.",
    "Who is already on the channel stays.": "Cine e deja pe canal ramane.",
    "Ask for voice on a channel that is moderated.": "Cere voice pe un canal moderat.",
    "In private, {} Only where +voiceme is set.": "In privat, {} Doar unde e pus +voiceme.",
    "Against floods of bots on Undernet, and who is let in without a code.":
        "Impotriva floodului de boti pe Undernet, si cine e lasat fara cod.",
    "While the channel has the modes +D and +m, who joins is hidden. The bot asks them for a code in private, then gives voice. Users with access, exempt users and those with ident get it at once.":
        "Cat timp canalul are modurile +D si +m, cine intra este ascuns. Robotelul ii cere un cod in privat, apoi ii da voice. Userii cu access, cei cu exempt si cei cu ident il primesc imediat.",
    "Answer the code that the bot sent you, to be able to write on a channel.":
        "Raspunzi cu codul primit de la robotel, ca sa poti scrie pe canal.",
    "In private: {}": "In privat: {}",

    # ── tools ──
    "Votes on the channel. Admins open them, with {w} on first.": "Voturi pe canal. Le deschid adminii, dupa {} on.",
    "{} : the options and the result": "{} : variantele si rezultatul",
    "{} : vote": "{} : votezi",
    "{} : who voted": "{} : cine a votat",
    "One vote for each user and host. -type 1 lets only users with access vote.":
        "Un vot pentru fiecare user si host. Cu -type 1 voteaza doar userii cu access.",
    "Notes for other users of the bot, or for yourself.": "Note pentru alti useri ai robotelului sau pentru tine.",
    "The user is told when they join. Works in private too, which is better.":
        "Userul este anuntat cand intra. Merge si in privat, ceea ce e mai bine.",
    "Your own commands, made of commands of the bot.": "Comenzile tale, facute din comenzi ale robotelului.",
    "%1% is the first word you write after it, %2% the second, %*% all. They work only for you, with your own access.":
        "%1% este primul cuvant scris dupa ea, %2% al doilea, %*% toate. Merg doar pentru tine, cu accessul tau.",
    "Copy what is stored for a channel to another one.": "Copiaza ce e salvat pentru un canal pe alt canal.",
    "{} : the word lists of the protections": "{} : listele de cuvinte ale protectiilor",
    "What the other channel already has is kept. backchan and link are not copied.":
        "Ce are deja celalalt canal ramane. backchan si link nu se copiaza.",
    "Linked channels share their bans: a ban on one, by a user or a protection, is set on all.":
        "Canalele legate au banuri comune: un ban de pe unul, dat de un user sau de o protectie, e pus pe toate.",
    "ub removes the ban from all of them. A ban is left out where it covers a user with access. The bans of idle and private stay on their channel.":
        "ub scoate banul de pe toate. Banul nu se pune unde ar cuprinde un user cu access. Banurile de la idle si private raman pe canalul lor.",
    "Turn a command off on the channel, for everybody or for one user.":
        "Opreste o comanda pe canal, pentru toti sau pentru un user.",
    "Users with a higher level than yours may still use it. Commands such as help, auth and enable always work. global is for the bot's owners and masters.":
        "Userii cu nivel mai mare decat al tau o pot folosi in continuare. Comenzi ca help, auth si enable merg mereu. global este pentru ownerii si masterii robotelului.",
    "Turn on a command that was turned off with disable.": "Porneste o comanda oprita cu disable.",
    "Smart DNS: hostname → A/AAAA, IP → rDNS (PTR).": "Cauta in DNS: din host IP-urile, din IP hostul.",
    "Ping a host (IPv4 or IPv6).": "Da ping la un host (IPv4 sau IPv6).",
    "Show who owns an AS number.": "Arata cui ii apartine un numar AS.",
    "User Analytics - Behavioral insights and statistics.": "Statistici despre useri.",
    "profile <nick> [days] - Complete user behavioral profile": "profile <nick> [days] - profilul complet al unui user",
    "sentiment <nick> [days] - Sentiment analysis (positive/negative/neutral)":
        "sentiment <nick> [days] - tonul mesajelor (pozitiv/negativ/neutru)",
    "partners <nick> [days] - Top conversation partners": "partners <nick> [days] - cu cine vorbeste cel mai mult",
    "active <nick> [days] - Peak activity times (hours/days)": "active <nick> [days] - cand e cel mai activ (ore/zile)",
    "compare <nick1> <nick2> [days] - Compare two users side-by-side": "compare <nick1> <nick2> [days] - compara doi useri",
    "link <nick> - Get link to web analytics dashboard": "link <nick> - linkul catre statisticile de pe web",
    "{} - Alice's profile for last 30 days": "{} - profilul lui Alice pe ultimele 30 de zile",
    "{} - Bob's sentiment analysis": "{} - tonul mesajelor lui Bob",
    "{} - Who Charlie talks to most": "{} - cu cine vorbeste Charlie cel mai mult",
    "{} - Alice's peak hours/days": "{} - orele si zilele cele mai active ale lui Alice",
    "{} - Compare Alice and Bob": "{} - compara pe Alice cu Bob",
    "{} - Get web dashboard link": "{} - linkul catre pagina web",
    "{n} days": "{} de zile",
    "DCC chat utilities.": "Chat DCC cu robotelul.",
    "!chat — open a DCC chat to you (alias: !chat open)": "!chat : deschide un chat DCC cu tine (la fel ca !chat open)",
    "!chat list — list active DCC sessions (owners)": "!chat list : sesiunile DCC active (ownerii)",
    "!chat close — close your own DCC session": "!chat close : inchide sesiunea ta DCC",
    "Manage bot-to-bot DCC links.": "Legaturi DCC intre roboti.",
    "!botlink add <nick> – mark user as a bot peer (USERSSETTINGS.botlink=1) and schedule auto-connect":
        "!botlink add <nick> : adauga un robotel si se conecteaza singur la el",
    "!botlink del <nick> – unmark and remove from auto-connect": "!botlink del <nick> : il scoate",
    "!botlink list – list peers + DCC sessions (tagged [BOT] if linked)": "!botlink list : robotii si sesiunile DCC ([BOT] = legat)",
    "!botlink connect [nick] – force connect to peer (or all if omitted)": "!botlink connect [nick] : se conecteaza acum la unul sau la toti",
    "!botlink disconnect [nick] – close DCC with peer (or all)": "!botlink disconnect [nick] : inchide legatura cu unul sau cu toti",
    "List loaded plugins.": "Lista pluginurilor incarcate.",
    "Load a plugin module.": "Incarca un plugin.",
    "Unload a plugin module.": "Scoate un plugin.",
    "Reload a plugin module.": "Reincarca un plugin.",
    "Show plugin info.": "Arata date despre un plugin.",

    # ── help channels, autobroadcast ──
    "Help channels: call the first one who waits in line and give them voice.":
        "Canale de ajutor: cheama primul user de la rand si ii da voice.",
    "{} : who waits, and for how long": "{} : cine asteapta si de cat timp",
    "{w} +next turns the queue on; the channel should have the mode +m. Who joins is told their place in line. Voice given by hand also counts.":
        "{} +next porneste coada; canalul ar trebui sa aiba modul +m. Cine intra afla al catelea e la rand. Se ia in calcul si voice-ul dat de mana.",
    "Help channels: the user was helped, take their voice.": "Canale de ajutor: userul a fost ajutat, ii ia voice.",
    "Help channels: move a user to the end of the line.": "Canale de ajutor: muta un user la coada.",
    "Help channels: ban for a short time who stays there without waiting for help.":
        "Canale de ajutor: ban scurt pentru cine sta acolo fara sa astepte ajutor.",
    "Normally for 1 minute: {}": "De obicei pentru 1 minut: {}",
    "Autobroadcast: messages shown on all channels now and then, one at a time.":
        "Autobroadcast: mesaje aratate din cand in cand pe toate canalele, pe rand.",
    "Not shown on quiet channels, nor on those with {w} +silent. %chan% and %botnick% are filled in; ~ starts a new line.":
        "Nu apar pe canalele fara activitate si nici pe cele cu {} +silent. %chan% si %botnick% se completeaza singure; ~ incepe un rand nou.",

    # ── syntax that is explained ──
    "!set {w} <time, such as 30m, 12h, 7d; 0 is permanent>": "!set {} <timp, de exemplu 30m, 12h, 7d; 0 = permanent>",
    "!set {w} <number>": "!set {} <numar>",
    "!set {w} <how many>:<seconds>": "!set {} <cate>:<secunde>",
    "!set {w} <modes, such as m or mr>": "!set {} <moduri, de exemplu m sau mr>",

    # ── settings ──
    "warn": "avertisment",
    "kick": "kick",
    "ban": "ban",
    "warn, kick": "avertisment, kick",
    "warn, kick, ban": "avertisment, kick, ban",
    "kick, ban": "kick, ban",
    "warn, ban": "avertisment, ban",
    "{} Normally: {}.": "{t} De obicei: {t}.",
    "Reason of the kicks and bans of {w}.": "Motivul kickurilor si banurilor date de {}.",
    "Time of the bans of {w} (normally {}).": "Timpul banurilor date de {} (normal {}).",
    "Mask type of the bans of {w} (normally {}).": "Tipul de masca al banurilor date de {} (normal {}).",
    "Modes set on the channel for 45 seconds when {w} bans.": "Modurile puse pe canal timp de 45 de secunde cand {} da ban.",
    "What {w} says as a warning.": "Ce spune {} ca avertisment.",
    "How {w} punishes (normally {}).": "Cum pedepseste {} (normal {}).",
    "Reason of {w} when none is given.": "Motivul pentru {} cand nu scrii unul.",
    "Time of {w} when none is given (normally {}).": "Timpul pentru {} cand nu scrii unul (normal {}).",
    "Mask type of {w} (normally {}).": "Tipul de masca pentru {} (normal {}).",
    "{w}: how the message is sent.": "{}: cum se trimite mesajul.",
    "{w}: the time of the bans.": "{}: timpul banurilor.",
    "{w}: the reason of the bans.": "{}: motivul banurilor.",
    "{w}: mask type of the bans.": "{}: tipul de masca al banurilor.",
    "{w}: mask type.": "{}: tipul de masca.",
    "{w}: the time when none is given.": "{}: timpul cand nu scrii unul.",
    "{w}: the reason when none is given.": "{}: motivul cand nu scrii unul.",
    "Kick, ban and set the topic through X, also when the bot has no op. The bot must be logged in to X and have access there.":
        "Da kick, ban si pune topicul prin X, si cand robotelul nu are op. Robotelul trebuie sa fie logat la X si sa aiba access acolo.",
    "Level of the bans set through X (1-500, not above the bot's access at X).":
        "Nivelul banurilor puse prin X (1-500, cel mult accessul robotelului la X).",
    "Hours of the bans set through X (1-336). 0: as long as the ban itself.":
        "Orele banurilor puse prin X (1-336). 0: cat tine banul.",
    "Show in kicks and topics who gave the command.": "Arata in kickuri si topicuri cine a dat comanda.",
    "Show the ban's ID in the kick reason.": "Arata ID-ul banului in motivul kickului.",
    "Show in the kick reason how long the ban lasts.": "Arata in motivul kickului cat tine banul.",
    "Show in the kick reason how many kicks the bot gave on the channel.":
        "Arata in motivul kickului cate kickuri a dat robotelul pe canal.",
    "Show the address from the url setting in the ban reason.": "Arata in motivul banului adresa din setarea url.",
    "Address shown in the ban reason with +showurl, such as the channel's page.":
        "Adresa aratata in motivul banului cu +showurl, de exemplu pagina canalului.",
    "Time of the bans whose command has no time of its own set.": "Timpul banurilor a caror comanda nu are un timp al ei.",
    "Mask type of the bans whose command has no type of its own set.":
        "Tipul de masca al banurilor a caror comanda nu are un tip al ei.",
    "What warn tells the user in private.": "Ce ii spune warn userului in privat.",
    "Give op to everybody who joins. For one user: {}": "Da op tuturor celor care intra. Pentru un singur user: {}",
    "Give voice to everybody who joins. For one user: {}": "Da voice tuturor celor care intra. Pentru un singur user: {}",
    "How the protections punish, when they have no method of their own set.":
        "Cum pedepsesc protectiile care nu au o metoda a lor.",
    "The protections leave the channel's ops alone.": "Protectiile ii lasa in pace pe cei cu op.",
    "The protections leave users with voice alone.": "Protectiile ii lasa in pace pe cei cu voice.",
    "The protections leave halfops alone.": "Protectiile ii lasa in pace pe cei cu halfop.",
    "antirepeat: the same line so many times, each within so many seconds of the one before.":
        "antirepeat: aceeasi linie de atatea ori, fiecare la cel mult atatea secunde dupa cea dinainte.",
    "antichanflood: so many lines in so many seconds.": "antichanflood: atatea linii in atatea secunde.",
    "nickflood: so many nick changes in so many seconds.": "nickflood: atatea schimbari de nick in atatea secunde.",
    "antijoinflood: so many users joining in so many seconds close the channel.":
        "antijoinflood: canalul se inchide cand intra atatia useri in atatea secunde.",
    "antijoinflood: the modes that close the channel for 45 seconds.":
        "antijoinflood: modurile care inchid canalul timp de 45 de secunde.",
    "antijoinflood: so many joins of one user in so many seconds.":
        "antijoinflood: de cate ori intra acelasi user in atatea secunde.",
    "antilongtext: from how many characters a line is too long.": "antilongtext: de la cate caractere e prea lunga o linie.",
    "anticaps: how many percent of a line of 20 characters or more.":
        "anticaps: cat la suta dintr-o linie de cel putin 20 de caractere.",
    "repetitivechars: how many repeats of a character are still allowed.":
        "repetitivechars: de cate ori se mai poate repeta un caracter.",
    "quitpartmsgflood: from how many characters a message is too long.":
        "quitpartmsgflood: de la cate caractere e prea lung un mesaj.",
    "badnick: seconds to change the nick; 0 bans at once.": "badnick: cate secunde are ca sa-si schimbe nickul; cu 0 ban imediat.",
    "antispam: send a private message to everybody who joins. A spambot answers it with its advertising. Servers limit such messages when many users join.":
        "antispam: trimite un mesaj privat tuturor celor care intra. Un spambot raspunde cu reclama lui. Serverele limiteaza astfel de mesaje cand intra multi useri.",
    "antispam: the message of spamjoinmessage.": "antispam: mesajul de la spamjoinmessage.",
    "Keep the channel's limit a little above the number of users, so that a flood of clones cannot come in at once.":
        "Tine limita canalului putin peste numarul de useri, ca un flood de clone sa nu poata intra deodata.",
    "limit: how many places stay free.": "limit: cate locuri raman libere.",
    "Bring back the topic stored with topic set when somebody changed it. It is checked when a user joins.":
        "Pune la loc topicul salvat cu topic set cand cineva l-a schimbat. Se verifica atunci cand intra un user.",
    "The topic that autotopic brings back (topic set <text>).": "Topicul pe care il pune la loc autotopic (topic set <text>).",
    "Set the stored topic again each time this period passes, such as 12h.":
        "Pune din nou topicul salvat de fiecare data cand trece acest timp, de exemplu 12h.",
    "Send the message of greet set to everybody who joins.": "Trimite mesajul de la greet set tuturor celor care intra.",
    "greet: the message. It may contain %nick%, %chan%, %count% (joins counted), %countchan% (users now) and %time%; ~ starts a new line.":
        "greet: mesajul. Poate contine %nick%, %chan%, %count% (cate intrari au fost), %countchan% (cati useri sunt acum) si %time%; ~ incepe un rand nou.",
    "Send the message of leave set to everybody who parts.": "Trimite mesajul de la leave set tuturor celor care ies.",
    "leave: the message. It may contain %nick% and %chan%; ~ starts a new line.":
        "leave: mesajul. Poate contine %nick% si %chan%; ~ incepe un rand nou.",
    "Show the messages of anunt add on the channel, one at a time, when there is activity.":
        "Arata pe canal mesajele adaugate cu anunt add, pe rand, cand e activitate.",
    "anunt: the time between two messages.": "anunt: timpul dintre doua mesaje.",
    "Look for clones now and then, and ban them. Hidden hosts of Undernet are left alone.":
        "Cauta clone din cand in cand si le da ban. Hosturile ascunse de pe Undernet sunt lasate in pace.",
    "clonescan: from how many users with the same host they are clones.":
        "clonescan: de la cati useri cu acelasi host sunt clone.",
    "clonescan: the time between two scans.": "clonescan: timpul dintre doua cautari.",
    "Ban users who are also on one of the channels of badchan add. The bot asks the server (WHOIS) where each user is, when they join and now and then.":
        "Ban pentru userii care sunt si pe unul dintre canalele din badchan add. Robotelul intreaba serverul (WHOIS) pe ce canale e fiecare user, cand intra si din cand in cand.",
    "badchan: 1 asks the user to leave that channel and bans later, 2 bans at once.":
        "badchan: 1 ii cere userului sa iasa de pe acel canal si da ban mai tarziu, 2 da ban imediat.",
    "badchan: seconds to leave the channel before the ban.": "badchan: cate secunde are ca sa iasa de pe canal inainte de ban.",
    "badchan: the time between two checks of everybody.": "badchan: timpul dintre doua verificari ale tuturor.",
    "badchan: the reason when the channel has none of its own.": "badchan: motivul cand canalul nu are unul al lui.",
    "badchan: tell the channel's ops on which channel the user was found.":
        "badchan: le spune celor cu op pe ce canal a fost gasit userul.",
    "Take op from who is idle for longer than {w}.": "Ia op celui inactiv mai mult decat {}.",
    "Take voice from who is idle for longer than {w}.": "Ia voice celui inactiv mai mult decat {}.",
    "Take halfop from who is idle for longer than {w}.": "Ia halfop celui inactiv mai mult decat {}.",
    "Ban who has neither op nor voice and is idle for longer than {w}.":
        "Da ban celui fara op si fara voice, inactiv mai mult decat {}.",
    "idle: how long ops may be idle.": "idle: cat pot fi inactivi cei cu op.",
    "idle: how long users with voice may be idle.": "idle: cat pot fi inactivi cei cu voice.",
    "idle: how long halfops may be idle.": "idle: cat pot fi inactivi cei cu halfop.",
    "idle: how long the others may be idle, with +idleban.": "idle: cat pot fi inactivi ceilalti, cu +idleban.",
    "idle: the time between two checks.": "idle: timpul dintre doua verificari.",
    "Ban everybody who joins without access on the bot, except those of private add.":
        "Ban pentru toti cei care intra fara access pe robotel, in afara de cei din private add.",
    "Users logged in to X with a hidden host get voice with {} While the channel is moderated (+m) the bot tells them so.":
        "Userii logati la X cu host ascuns primesc voice cu {} Cat timp canalul e moderat (+m) robotelul le spune asta.",
    "voiceme: also for users who are not logged in to X.": "voiceme: si pentru userii care nu sunt logati la X.",
    "voiceme: only while the channel is moderated (+m).": "voiceme: doar cat timp canalul e moderat (+m).",
    "voiceme: the time between two messages about it, while there is activity.":
        "voiceme: timpul dintre doua mesaje despre asta, cat timp e activitate.",
    "Give voice to active users, after some lines, and take it when they are idle.":
        "Da voice userilor activi, dupa cateva linii, si il ia cand sunt inactivi.",
    "voiceonmsg: how many lines, with at most 5 minutes between them.":
        "voiceonmsg: cate linii, cu cel mult 5 minute intre ele.",
    "voiceonmsg: after how long without a line the voice is taken.":
        "voiceonmsg: dupa cat timp fara nicio linie se ia voice.",
    "Ops without access on the bot may not take op from others: they lose theirs.":
        "Cei cu op fara access pe robotel nu au voie sa ia op altora: il pierd pe al lor.",
    "Ops without access on the bot may not give op to others: both lose it.":
        "Cei cu op fara access pe robotel nu au voie sa dea op altora: il pierd amandoi.",
    "Let users vote on the channel (vote).": "Lasa userii sa voteze pe canal (vote).",
    "Tell users who join which votes are open.": "Le spune celor care intra ce voturi sunt deschise.",
    "Ask X for op when the bot has none, for an unban when it is banned and for an invite when it cannot join. The bot must be logged in to X and have access there.":
        "Cere de la X op cand robotelul nu are, unban cand are ban si invitatie cand nu poate intra. Robotelul trebuie sa fie logat la X si sa aiba access acolo.",
    "Against floods of bots, on Undernet: while the channel has the modes +D and +m, the bot asks everybody who joins for a code in private and then gives them voice.":
        "Impotriva floodului de boti, pe Undernet: cat timp canalul are modurile +D si +m, robotelul cere un cod in privat tuturor celor care intra si apoi le da voice.",
    "securemode: ask for a code at each join, also who has given one before.":
        "securemode: cere codul la fiecare intrare, si celor care l-au mai dat.",
    "Linked channels share their bans. The bot's owners set it with link.":
        "Canalele legate au banuri comune. O pun ownerii robotelului, cu link.",
    "The channel of the team, where the bot tells about the bans of this one. Ban commands given there work on this channel.":
        "Canalul echipei, unde robotelul anunta banurile de aici. Comenzile de ban date acolo merg pe acest canal.",
    "The queue of a help channel: who joins waits in line until a helper calls them with next. The channel should be moderated (+m).":
        "Coada unui canal de ajutor: cine intra asteapta la rand pana il cheama cineva cu next. Canalul ar trebui sa fie moderat (+m).",
    "next: the time of the bans of noidle.": "next: timpul banurilor date de noidle.",
    "next: mask type of the bans of noidle.": "next: tipul de masca al banurilor date de noidle.",
    "next: the reason of the bans of noidle.": "next: motivul banurilor date de noidle.",
    "The messages of bt (autobroadcast) are not shown on this channel.":
        "Mesajele de la bt (autobroadcast) nu se arata pe acest canal.",
    "Show now and then a quote that was added on this channel with quote add.":
        "Arata din cand in cand un citat adaugat pe acest canal cu quote add.",
    "quoteofday: the time between two quotes.": "quoteofday: timpul dintre doua citate.",
    "The language of the bot on this channel: en or ro. It is also the one of the normal kick and ban reasons. Users choose their own with myset lang.":
        "Limba robotelului pe acest canal: en sau ro. Este si limba motivelor normale de kick si ban. Fiecare user isi alege limba lui cu myset lang.",
    "When a user with access joins, show the line that they chose with myset greet.":
        "Cand intra un user cu access, arata linia aleasa de el cu myset greet.",
    "Show on this channel the private messages that the bot gets from users without access. Only the bot's owners set it.":
        "Arata pe acest canal mesajele private primite de robotel de la useri fara access. O pun doar ownerii robotelului.",
    "Leave this channel out of the list of channels and out of the web statistics. Only the bot's owners set it.":
        "Scoate acest canal din lista canalelor si din statisticile de pe web. O pun doar ownerii robotelului.",

    # ── protections: the first sentence is also shown alone ──
    "Punish advertising: channel names and links.": "Pedepseste reclama: nume de canale si linkuri.",
    "Punish bad words.": "Pedepseste injuraturile.",
    "Ban who sends advertising to the bot in private, which is what spambots do.":
        "Ban pentru cine ii trimite robotelului reclama in privat, cum fac spambotii.",
    "Punish the same line said again and again.": "Pedepseste aceeasi linie spusa de mai multe ori.",
    "Punish too many lines in a short time.": "Pedepseste prea multe linii in scurt timp.",
    "Punish long lines.": "Pedepseste liniile lungi.",
    "Punish lines in capital letters.": "Pedepseste liniile cu litere mari.",
    "Punish colors.": "Pedepseste culorile.",
    "Punish bold text.": "Pedepseste textul ingrosat.",
    "Punish underlined text.": "Pedepseste textul subliniat.",
    "Punish a character repeated many times, such as aaaaaaaaaaaaaa.":
        "Pedepseste un caracter repetat de multe ori, de exemplu aaaaaaaaaaaaaa.",
    "Punish notices sent to the channel.": "Pedepseste notice-urile trimise pe canal.",
    "Punish CTCP requests sent to the channel (/me is allowed).": "Pedepseste cererile CTCP trimise pe canal (/me e permis).",
    "Punish changing the nick too often.": "Pedepseste schimbarea prea deasa a nickului.",
    "When many users join at once, close the channel for 45 seconds; ban a user who joins again and again.":
        "Cand intra multi useri deodata, inchide canalul 45 de secunde; ban pentru cine tot intra si iese.",
    "Ask users with a bad nick to change it, then ban them.": "Le cere celor cu nick interzis sa-l schimbe, apoi le da ban.",
    "Ban users with a bad ident when they join.": "Ban la intrare pentru cei cu ident interzis.",
    "Ban users with a bad host when they join.": "Ban la intrare pentru cei cu host interzis.",
    "Ban users with a bad real name when they join.": "Ban la intrare pentru cei cu realname interzis.",
    "Ban who leaves with advertising in the part or quit message.": "Ban pentru cine iese cu reclama in mesajul de part sau quit.",
    "Ban who leaves with colors, bold or underline in the message.":
        "Ban pentru cine iese cu culori, text ingrosat sau subliniat in mesaj.",
    "Ban who leaves with a very long message.": "Ban pentru cine iese cu un mesaj foarte lung.",
    "Ban who invites the bot to other channels.": "Ban pentru cine invita robotelul pe alte canale.",
    "Ban users who join through a proxy or VPN. It asks the site ip-api.com about the host of each user who joins, so these hosts are sent there.":
        "Ban pentru cine intra prin proxy sau VPN. Robotelul intreaba site-ul ip-api.com despre hostul fiecarui user care intra, deci aceste hosturi ajung acolo.",

    # ── plugins ──
    "{} -> {}": "{} -> {t}",
    "random / id / search": "la intamplare / dupa ID / cautare",
    "add quote": "adauga un citat",
    "delete quote ({})": "sterge un citat ({})",
    "statistics": "statistici",
    "show this help": "arata acest ajutor",
    "last seen (* and ? supported)": "cand a fost vazut ultima data (merg * si ?)",
    "show weather (or default city)": "arata vremea (fara oras, pentru orasul tau)",
    "save default city": "salveaza orasul tau",
    "set API key ({})": "pune cheia API ({})",
    "show horoscope (or default sign)": "arata horoscopul (fara zodie, pentru zodia ta)",
    "save default sign": "salveaza zodia ta",
    "show title + duration + channel": "arata titlul, durata si canalul",
    "Auto: if a YouTube link is posted, bot prints title (cooldown {w})": "Automat: cand apare un link de YouTube, robotelul arata titlul (pauza {})",
    "IP geolocation lookup (public)": "Arata unde se afla un IP sau un host si al cui este",
}
