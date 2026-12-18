# Manager.py - Unified BlackBoT Configuration & Multi-Instance Manager

import os
import sys
import json
import yaml
import shutil
import signal
import time
import subprocess
from pathlib import Path
from typing import Dict, List
from dataclasses import dataclass, asdict
from datetime import datetime
import re
import platform

from core.instance_control import (
    AutostartError, autostart_enabled, clear_stopped, mark_stopped, set_autostart,
)

# Colors for terminal output
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    UNDERLINE = '\033[4m'
    END = '\033[0m'

def print_header(text: str):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'='*70}{Colors.END}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(70)}{Colors.END}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'='*70}{Colors.END}\n")

def print_success(text: str):
    print(f"{Colors.GREEN}✅ {text}{Colors.END}")

def print_warning(text: str):
    print(f"{Colors.WARNING}⚠️  {text}{Colors.END}")

def print_error(text: str):
    print(f"{Colors.RED}❌ {text}{Colors.END}")

def print_info(text: str):
    print(f"{Colors.BLUE}💡 {text}{Colors.END}")

def print_question(text: str):
    return input(f"{Colors.CYAN}❓ {text}{Colors.END}")


def ask_yes(question: str, default: bool) -> bool:
    answer = print_question(f"{question} [{'Y/n' if default else 'y/N'}]: ").strip().lower()
    return default if not answer else answer.startswith('y')


def ask_password(label: str) -> str:
    """A password typed twice, without showing it. Empty: none."""
    import getpass
    while True:
        first = getpass.getpass(f"{Colors.CYAN}▶ {label}: {Colors.END}")
        if not first:
            return ""
        if getpass.getpass(f"{Colors.CYAN}▶ {label} again: {Colors.END}") == first:
            return first
        print_error("The two passwords differ, try again (Enter for none)")


# The networks offered when a bot is created: servers, the login service and what suits its users.
NETWORKS = {
    "libera": {"name": "Libera.Chat", "servers": "irc.libera.chat", "ssl": True, "service": "nickserv", "sasl": True,
               "hostmask": 4, "modes": ""},
    "oftc": {"name": "OFTC", "servers": "irc.oftc.net", "ssl": True, "service": "nickserv", "sasl": False,
             "hostmask": 4, "modes": ""},
    "undernet": {"name": "Undernet", "servers": "irc.undernet.org", "ssl": False, "service": "x", "hostmask": 1,
                 "modes": "+x"},
    "quakenet": {"name": "QuakeNet", "servers": "irc.quakenet.org", "ssl": False, "service": "q", "hostmask": 1,
                 "modes": "+x"},
    "rizon": {"name": "Rizon", "servers": "irc.rizon.net", "ssl": True, "service": "nickserv", "sasl": False,
              "hostmask": 4, "modes": ""},
    "dalnet": {"name": "DALnet", "servers": "irc.dal.net", "ssl": False, "service": "nickserv", "sasl": False,
               "nickserv_nick": "NickServ@services.dal.net", "hostmask": 4, "modes": ""},
    "efnet": {"name": "EFnet", "servers": "irc.efnet.org", "ssl": False, "service": "none", "hostmask": 2, "modes": ""},
    "other": {"name": "Another network", "servers": "", "ssl": False, "service": "ask", "hostmask": 2, "modes": ""},
}
SERVICE_NAMES = {"nickserv": "NickServ", "x": "X", "q": "Q", "none": "services", "ask": "services"}
HOST_KINDS = {1: "*!*@host          without the ident",
              2: "*!ident@host      with the ident",
              3: "nick!ident@host   with the nick and the ident",
              4: "nick!*@*          by the nick, only while logged in to the service with an account of that name"}

@dataclass
class BotInstanceConfig:
    """Complete configuration for a BlackBoT instance"""
    # Core Identity
    name: str
    nickname: str
    username: str
    realname: str

    # Network Configuration
    servers: List[str]
    port: int = 6667
    ssl_enabled: bool = False

    # Stats / Web UI (FastAPI)
    stats_api_port: int = 8000
    stats_api_host: str = "0.0.0.0"

    ssl_cert_file: str = ""
    ssl_key_file: str = ""

    # Channels
    channels: List[str] = None

    # Authentication - Universal System
    auth_method: str = "none"  # Options: 'none', 'nickserv', 'q', 'x'

    # NickServ Authentication (Libera.Chat, OFTC, etc.)
    nickserv_enabled: bool = False
    nickserv_password: str = ""
    nickserv_account: str = ""  # empty: the bot's nick
    nickserv_nick: str = "NickServ"
    nickserv_sasl: bool = False

    # Users: the type of host saved for new users (1-4) and how they log in (password|host)
    default_hostname: int = 2
    login_mode: str = "password"

    # QuakeNet Q Authentication
    quakenet_auth_enabled: bool = False
    quakenet_username: str = ""
    quakenet_password: str = ""

    # Undernet X Authentication
    undernet_auth_enabled: bool = False
    undernet_username: str = ""
    undernet_password: str = ""

    # User modes (set after connection)
    user_modes: str = ""  # Example: '+x' for IP hiding, '+ix' for invisible+hide

    # Database & Logging
    database: str = ""
    log_level: str = "INFO"
    log_dir: str = "logs"

    # Network & Performance
    dcc_port: int = 51999
    message_delay: float = 1.5
    command_char: str = "!"

    # Environment & Instance
    environment: str = "local"
    enabled: bool = True
    auto_start: bool = False

    # File paths (auto-generated)
    config_file: str = ""
    log_file: str = ""
    pid_file: str = ""

    def __post_init__(self):
        if self.channels is None:
            self.channels = [f"#{self.name}"]
        if not self.database:
            self.database = f"instances/{self.name}/{self.name}.db"
        if not self.config_file:
            self.config_file = f"instances/{self.name}/.env"
        if not self.log_file:
            self.log_file = f"instances/{self.name}/logs/{self.name}.log"
        if not self.pid_file:
            self.pid_file = f"instances/{self.name}/{self.name}.pid"


def _kill_process(pid, force=False):
    system = platform.system().lower()

    if system == "windows":
        if force:
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        else:
            subprocess.run(["taskkill", "/PID", str(pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    else:
        if force:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        else:
            os.killpg(os.getpgid(pid), signal.SIGTERM)


class UnifiedBlackBotManager:
    """Unified manager for all BlackBoT configuration and instance management"""

    def __init__(self):
        self.base_dir = Path(__file__).parent.resolve()
        self.instances_dir = self.base_dir / "instances"
        self.config_dir = self.base_dir / "config"
        self.registry_file = self.base_dir / "instances.json"
        self.instances: Dict[str, BotInstanceConfig] = {}

        # Ensure directories exist
        self.instances_dir.mkdir(exist_ok=True)
        self.config_dir.mkdir(exist_ok=True)

        # Load existing instances
        self.load_instances()
        self._auto_migrate_instances()

        print_info(f"🤖 Unified BlackBoT Manager initialized")
        print_info(f"📁 Base directory: {self.base_dir}")

    def _detect_advanced_config(self) -> bool:
        """Detect if advanced config system is available"""
        required_files = ["config_manager.py", "blackbot_config_integration.py"]
        return all((self.base_dir / f).exists() for f in required_files)


    def load_instances(self):
        """Load instance configurations from registry"""
        if self.registry_file.exists():
            try:
                with open(self.registry_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                self.instances = {}
                for name, config_data in data.get('instances', {}).items():
                    self.instances[name] = BotInstanceConfig(**config_data)

                if self.instances:
                    print_success(f"Loaded {len(self.instances)} instance configurations")

            except Exception as e:
                print_error(f"Failed to load instances registry: {e}")
                self.instances = {}

    def save_instances(self):
        """Save instance configurations to registry"""
        try:
            registry_data = {
                'version': '2.0',
                'created': datetime.now().isoformat(),
                'unified_manager': True,
                # the passwords stay only in the .env of each bot (mode 600)
                'instances': {name: {k: ("" if k.endswith("_password") else v) for k, v in asdict(config).items()}
                              for name, config in self.instances.items()}
            }

            with open(self.registry_file, 'w', encoding='utf-8') as f:
                json.dump(registry_data, f, indent=2)
            try:
                os.chmod(self.registry_file, 0o600)
            except OSError:
                pass

        except Exception as e:
            print_error(f"Failed to save instances registry: {e}")

    def create_instance_interactive(self) -> bool:
        """Interactive instance creation with full configuration"""
        print_header("🆕 Create New BlackBoT Instance")

        try:
            # Instance name
            while True:
                name = print_question("Instance name (alphanumeric, unique): ").strip()
                if name and self._validate_instance_name(name) and name not in self.instances:
                    break
                if name in self.instances:
                    print_error(f"Instance '{name}' already exists")
                else:
                    print_error("Invalid instance name. Use alphanumeric characters and underscores only")

            print_info(f"Creating instance: {name}")
            print()

            # Core Identity
            print(f"{Colors.BOLD}🤖 Bot Identity{Colors.END}")
            nickname = print_question(f"Bot nickname [{name}_bot]: ").strip()
            if not nickname:
                nickname = f"{name}_bot"

            username = print_question(f"IRC username/ident [{name}]: ").strip()
            if not username:
                username = name

            realname = print_question(f"Real name [BlackBoT Instance: {name}]: ").strip()
            if not realname:
                realname = f"BlackBoT Instance: {name}"

            print()

            # Network Configuration
            print(f"{Colors.BOLD}🌐 Network{Colors.END}")
            network = self._choose_network()
            network_type = network["key"]
            servers_input = print_question(f"IRC servers (comma-separated) [{network['servers']}]: ").strip()
            servers_input = servers_input or network["servers"]
            if not servers_input:
                print_error("At least one server is needed")
                return False
            if network_type == "other":
                network_type = self._detect_network_type([servers_input])
                network = dict(NETWORKS.get(network_type, network), key=network_type, servers=servers_input)
                if network_type != "other":
                    print_info(f"Detected network: {network['name']}")

            # Port and SSL
            ssl_enabled = ask_yes("Use SSL/TLS?", network["ssl"])
            port = 6697 if ssl_enabled else 6667
            ssl_cert_file = ""
            ssl_key_file = ""
            if ssl_enabled:
                print_success("SSL enabled (port 6697 unless a server names another one)")
                if ask_yes("Use a client TLS certificate (CertFP)?", False):
                    default_cert = f"instances/{name}/client_cert.pem"
                    default_key = f"instances/{name}/client_key.pem"
                    ssl_cert_file = print_question(f"Path to certificate file (.pem) [{default_cert}]: ").strip() or default_cert
                    ssl_key_file = print_question(f"Path to private key file (.pem) [{default_key}]: ").strip() or default_key
                    print_success(f"TLS client certificate configured: {ssl_cert_file}")

            servers = []
            for server in servers_input.split(','):
                server = server.strip()
                if server:
                    servers.append(server if ':' in server else f"{server}:{port}")

            print()

            # Channels
            print(f"{Colors.BOLD}📺 Channel Configuration{Colors.END}")
            channels_input = print_question(f"Channels (comma-separated) [#{name}]: ").strip()
            if not channels_input:
                channels_input = f"#{name}"

            channels = [c.strip() for c in channels_input.split(',')]
            # Ensure channels start with #
            channels = [c if c.startswith('#') else f"#{c}" for c in channels]

            print()

            # Authentication of the bot to the network's service
            print(f"{Colors.BOLD}🔐 Login of the bot to {SERVICE_NAMES[network['service']]}{Colors.END}")
            login = self._ask_service_login(network, nickname)
            auth_method = login["auth_method"]
            print()

            # User Modes Configuration
            print(f"{Colors.BOLD}🎭 User Modes{Colors.END}")

            # Auto-suggest modes bazat pe rețea
            suggested_modes = network.get("modes", "")
            if network_type == "undernet":
                suggested_modes = "+x"
                print_info("Undernet recommendation: +x (hide your IP address)")
            elif network_type == "quakenet":
                suggested_modes = "+x"
                print_info("QuakeNet recommendation: +x (hide your IP address)")
            elif network_type in ["libera", "oftc"]:
                suggested_modes = ""
                print_info("No special modes recommended for this network")
            else:
                suggested_modes = ""
                print_info("Common modes: +x (hide IP), +i (invisible), +B (bot)")

            print()
            print("User modes are IRC modes set on your nickname after connecting")
            print("Common modes:")
            print("  • +x - Hide your IP/hostname (recommended for Undernet/QuakeNet)")
            print("  • +i - Invisible (don't show in global WHO)")
            print("  • +B - Mark as bot")
            print("  • +ix - Combination (invisible + hide IP)")
            print()

            if suggested_modes:
                user_modes_input = print_question(f"User modes [{suggested_modes}]: ").strip()
                user_modes = user_modes_input if user_modes_input else suggested_modes
            else:
                user_modes_input = print_question("User modes [leave empty for none]: ").strip()
                user_modes = user_modes_input

            if user_modes:
                print_success(f"User modes configured: {user_modes}")
            else:
                print_info("No user modes will be set")

            print()

            # Users of the bot
            print(f"{Colors.BOLD}👥 Users{Colors.END}")
            default_hostname, login_mode = self._ask_users(network)
            print()

            # Advanced Configuration
            print(f"{Colors.BOLD}⚙️ Advanced Configuration{Colors.END}")

            # Environment
            env_options = ['local', 'dev', 'prod', 'test']
            print("Environment types:")
            for i, env in enumerate(env_options, 1):
                desc = {
                    'local': 'Local development (default)',
                    'dev': 'Development environment',
                    'prod': 'Production environment',
                    'test': 'Testing environment'
                }[env]
                print(f"  {i}. {env} - {desc}")

            env_choice = print_question("Choose environment [1-4, default=1]: ").strip()
            try:
                env_idx = int(env_choice) - 1 if env_choice else 0
                environment = env_options[env_idx] if 0 <= env_idx < len(env_options) else 'local'
            except:
                environment = 'local'

            # DCC Port (auto-assign unique)
            dcc_port = self._get_next_available_port()
            print_info(f"Assigned DCC port: {dcc_port}")

            # ─────────────────────────────────────────────
            # Stats API (FastAPI) Port auto-assign
            # ─────────────────────────────────────────────
            stats_api_port = self._get_next_available_stats_port(8000)
            print_info(f"Assigned Stats API port: {stats_api_port}")

            override = print_question(
                f"Change Stats API port? [enter to keep {stats_api_port}]: "
            ).strip()

            if override:
                try:
                    stats_api_port = int(override)
                except:
                    pass

            # Other settings with defaults
            message_delay = 1.5
            advanced = print_question("Configure advanced settings (delays, logging)? [y/N]: ").lower().startswith('y')
            if advanced:
                try:
                    delay_input = print_question(f"Message delay in seconds [{message_delay}]: ").strip()
                    if delay_input:
                        message_delay = float(delay_input)
                except:
                    pass

                log_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR']
                print("Log levels:")
                for i, level in enumerate(log_levels, 1):
                    print(f"  {i}. {level}")

                log_choice = print_question("Choose log level [1-4, default=2]: ").strip()
                try:
                    log_idx = int(log_choice) - 1 if log_choice else 1
                    log_level = log_levels[log_idx] if 0 <= log_idx < len(log_levels) else 'INFO'
                except:
                    log_level = 'INFO'
            else:
                log_level = 'INFO'

            # Auto-start
            auto_start = print_question("Auto-start with 'start all'? [y/N]: ").lower().startswith('y')

            print()

            # Create instance configuration
            config = BotInstanceConfig(
                name=name,
                nickname=nickname,
                username=username,
                realname=realname,
                servers=servers,
                port=port,
                ssl_enabled=ssl_enabled,
                channels=channels,
                auth_method=auth_method,
                nickserv_enabled=login["nickserv_enabled"],
                nickserv_password=login["nickserv_password"],
                nickserv_account=login["nickserv_account"],
                nickserv_nick=login["nickserv_nick"],
                nickserv_sasl=login["nickserv_sasl"],
                quakenet_auth_enabled=login["quakenet_auth_enabled"],
                quakenet_username=login["quakenet_username"],
                quakenet_password=login["quakenet_password"],
                undernet_auth_enabled=login["undernet_auth_enabled"],
                undernet_username=login["undernet_username"],
                undernet_password=login["undernet_password"],
                default_hostname=default_hostname,
                login_mode=login_mode,
                user_modes=user_modes,
                environment=environment,
                dcc_port=dcc_port,
                stats_api_port=stats_api_port,
                stats_api_host="0.0.0.0",
                message_delay=message_delay,
                log_level=log_level,
                auto_start=auto_start,
                ssl_cert_file = ssl_cert_file,
                ssl_key_file = ssl_key_file
            )

            # Create instance files
            if self._create_instance_files(config):
                self.instances[name] = config
                self.save_instances()
                print_success(f"Instance '{name}' created successfully!")

                # Show summary
                self._show_instance_summary(config)

                # Ask to start now
                start_now = print_question("Start instance now? [Y/n]: ").lower()
                if start_now != 'n':
                    return self.start_instance(name)

                return True
            else:
                print_error(f"Failed to create instance '{name}'")
                return False

        except KeyboardInterrupt:
            print(f"\n{Colors.WARNING}Instance creation cancelled{Colors.END}")
            return False
        except Exception as e:
            print_error(f"Error creating instance: {e}")
            return False

    def _choose_network(self) -> dict:
        keys = list(NETWORKS)
        for i, key in enumerate(keys, 1):
            net = NETWORKS[key]
            service = {"nickserv": "NickServ" + (" + SASL" if net.get("sasl") else ""), "x": "X", "q": "Q",
                       "none": "no login service", "ask": "servers of your choice"}[net["service"]]
            where = f"{net['servers']}  " if net["servers"] else ""
            print(f"  {i}. {Colors.CYAN}{net['name']}{Colors.END}  {where}({service})")
        while True:
            choice = print_question(f"Choose the network [1-{len(keys)}, default=1]: ").strip() or "1"
            if choice.isdigit() and 1 <= int(choice) <= len(keys):
                key = keys[int(choice) - 1]
                return dict(NETWORKS[key], key=key)
            print_warning("Choose one of the numbers")

    def _ask_service_login(self, network: dict, nickname: str) -> dict:
        """How the bot logs in to NickServ, X or Q. The passwords are typed twice and never shown."""
        login = {"auth_method": "none", "nickserv_enabled": False, "nickserv_password": "", "nickserv_account": "",
                 "nickserv_nick": network.get("nickserv_nick", "NickServ"), "nickserv_sasl": False,
                 "quakenet_auth_enabled": False, "quakenet_username": "", "quakenet_password": "",
                 "undernet_auth_enabled": False, "undernet_username": "", "undernet_password": ""}
        service = network["service"]
        if service == "ask":
            print("  1. None\n  2. NickServ\n  3. QuakeNet Q\n  4. Undernet X")
            service = {"2": "nickserv", "3": "q", "4": "x"}.get(
                print_question("Login service [1-4, default=1]: ").strip(), "none")
            if service == "nickserv":
                login["nickserv_nick"] = print_question("Service nick [NickServ]: ").strip() or "NickServ"
        if service == "none":
            print_info("The bot will not log in to a service")
            return login
        name = SERVICE_NAMES[service]
        why = "its nick must be registered there" if service == "nickserv" else "it needs a username there"
        if not ask_yes(f"Should the bot log in to {name}? ({why})", True):
            print_info("No login configured")
            return login
        if service == "nickserv":
            account = print_question(f"NickServ account [{nickname}]: ").strip() or nickname
            password = ask_password("NickServ password")
            if not password:
                print_warning("No password: the bot will not log in")
                return login
            sasl = ask_yes("Log in with SASL, before joining anything? (best where the network offers it)",
                           bool(network.get("sasl")))
            login.update(auth_method="nickserv", nickserv_enabled=True, nickserv_password=password,
                         nickserv_account=account, nickserv_sasl=sasl)
            print_success(f"NickServ login as {account}" + (" with SASL" if sasl else " with IDENTIFY")
                          + "; the bot also takes its nick back with GHOST when somebody has it")
            return login
        username = print_question(f"{name} username: ").strip()
        password = ask_password(f"{name} password") if username else ""
        if not (username and password):
            print_warning("No username or password: the bot will not log in")
            return login
        prefix = "quakenet" if service == "q" else "undernet"
        login.update({"auth_method": service, f"{prefix}_auth_enabled": True, f"{prefix}_username": username,
                      f"{prefix}_password": password})
        print_success(f"{name} login as {username}")
        return login

    def _ask_users(self, network: dict):
        """The type of host saved for new users, and whether they log in with a password."""
        best = network.get("hostmask", 2)
        has_accounts = network["service"] in ("nickserv", "x", "q", "ask")
        print("Host saved for new users (owners can change it later with !botset):")
        for number, text in HOST_KINDS.items():
            if number == 4 and not has_accounts:
                continue
            mark = f"  {Colors.GREEN}← recommended here{Colors.END}" if number == best else ""
            print(f"  {number}. {text}{mark}")
        if network["service"] in ("x", "q"):
            print_info("With +x the host is <account>.users.<network>, so type 1 follows the user's account")
        choice = print_question(f"Choose [1-4, default={best}]: ").strip()
        number = int(choice) if choice.isdigit() and int(choice) in HOST_KINDS else best
        if number == 4 and not has_accounts:
            number = 2
        print()
        print("How users log in:")
        print("  1. With a password: pass once, then auth (or by themselves from a saved host)  ← safest")
        print("  2. By host only: no password, the saved host is enough")
        mode = "host" if print_question("Choose [1-2, default=1]: ").strip() == "2" else "password"
        if mode == "host" and number == 1:
            print_warning("Type 1 with login by host: everybody from that host has the user's access")
        print_success(f"New users: {HOST_KINDS[number].split()[0]} ; login: {mode}")
        return number, mode

    def _show_popular_networks(self):
        """Show popular IRC networks for reference"""
        print_info("Popular IRC networks:")
        networks = [
            ("Libera Chat", "irc.libera.chat", "6667/6697 (SSL)"),
            ("OFTC", "irc.oftc.net", "6667/6697 (SSL)"),
            ("Undernet", "irc.undernet.org", "6667"),
            ("QuakeNet", "irc.quakenet.org", "6667"),
            ("Rizon", "irc.rizon.net", "6667/6697 (SSL)"),
        ]

        for name, server, ports in networks:
            print(f"   • {Colors.CYAN}{name}{Colors.END}: {server} ({ports})")
        print()

    def _detect_network_type(self, servers: List[str]) -> str:
        """
        Detectează tipul de rețea bazat pe numele serverului

        Returns:
            str: 'quakenet', 'libera', 'freenode', 'oftc', 'undernet', 'rizon', or 'other'
        """
        # Normalizăm numele serverelor
        servers_lower = ' '.join(servers).lower()

        # Detectare bazată pe keywords
        if 'quakenet' in servers_lower:
            return 'quakenet'
        elif 'undernet' in servers_lower:
            return 'undernet'
        elif 'libera' in servers_lower:
            return 'libera'
        elif 'freenode' in servers_lower:
            return 'freenode'
        elif 'oftc' in servers_lower:
            return 'oftc'
        elif 'rizon' in servers_lower:
            return 'rizon'
        elif 'dal.net' in servers_lower or 'dalnet' in servers_lower:
            return 'dalnet'
        elif 'efnet' in servers_lower:
            return 'efnet'
        else:
            return 'other'

    def _show_instance_summary(self, config: BotInstanceConfig):
        """Show instance configuration summary"""
        print_info("📋 Instance Configuration Summary:")
        print(f"   🤖 Name: {Colors.CYAN}{config.name}{Colors.END}")
        print(f"   🏷️  Nickname: {Colors.CYAN}{config.nickname}{Colors.END}")
        print(f"   🌐 Servers: {Colors.CYAN}{', '.join(config.servers)}{Colors.END}")
        print(f"   📺 Channels: {Colors.CYAN}{', '.join(config.channels)}{Colors.END}")
        print(f"   🌍 Environment: {Colors.CYAN}{config.environment}{Colors.END}")
        print(f"   🔐 SSL: {Colors.CYAN}{'Enabled' if config.ssl_enabled else 'Disabled'}{Colors.END}")
        print(f"   🔌 DCC Port: {Colors.CYAN}{config.dcc_port}{Colors.END}")
        print(f"   💾 Database: {Colors.CYAN}{config.database}{Colors.END}")
        print()

    def _validate_instance_name(self, name: str) -> bool:
        """Validate instance name"""
        return bool(re.match(r'^[a-zA-Z][a-zA-Z0-9_-]*$', name)) and len(name) <= 32

    def _get_next_available_port(self, start_port: int = 52000) -> int:
        """Get next available DCC port"""
        used_ports = {config.dcc_port for config in self.instances.values()}

        port = start_port
        while port in used_ports:
            port += 1

        return port

    def _get_next_available_stats_port(self, start_port: int = 8000) -> int:
        """Get next available Stats API port (avoid conflicts between instances)."""
        used = {getattr(cfg, "stats_api_port", 8000) for cfg in self.instances.values()}

        port = start_port
        while port in used:
            port += 1
        return port

    def _ensure_stats_port_in_env(self, instance_dir: str, cfg) -> None:
        env_path = os.path.join(instance_dir, ".env")
        if not os.path.exists(env_path):
            return

        with open(env_path, "r", encoding="utf-8") as f:
            content = f.read()

        # dacă există deja, nu facem nimic
        if "STATS_API_PORT=" in content:
            return

        # alocăm un port liber (în funcție de instanțele deja încărcate)
        port = getattr(cfg, "stats_api_port", None) or self._get_next_available_stats_port(8000)
        host = getattr(cfg, "stats_api_host", "0.0.0.0")

        patch = (
            "\n# ─────────────────────────────────────────────\n"
            "# Stats / Web UI (FastAPI)\n"
            "# ─────────────────────────────────────────────\n"
            f"STATS_API_ENABLED=true\n"
            f"STATS_API_HOST={host}\n"
            f"STATS_API_PORT={port}\n"
        )

        with open(env_path, "a", encoding="utf-8") as f:
            f.write(patch)

        # opțional: update și în cfg în memorie
        try:
            cfg.stats_api_port = port
            cfg.stats_api_host = host
        except:
            pass

    def _create_instance_files(self, config: BotInstanceConfig) -> bool:
        """Create all files for an instance"""
        try:
            instance_dir = self.instances_dir / config.name
            instance_dir.mkdir(exist_ok=True)

            # Create subdirectories
            (instance_dir / "logs").mkdir(exist_ok=True)
            (instance_dir / "data").mkdir(exist_ok=True)

            # Create .env file
            env_content = self._generate_env_content(config)
            env_path = self.base_dir / config.config_file

            with open(env_path, 'w', encoding='utf-8') as f:
                f.write(env_content)

            os.chmod(env_path, 0o600)  # Secure permissions

            print_success(f"Created configuration files for '{config.name}'")
            return True

        except Exception as e:
            print_error(f"Failed to create instance files: {e}")
            return False

    def _auto_migrate_instances(self):
        """
        Auto-migrate all instances at Manager startup (one-time check)
        Adds Q/X auth settings to old .env files
        """
        if not self.instances:
            return

        # Check if any instances need migration
        needs_migration = []
        for name, config in self.instances.items():
            env_file = self.base_dir / "instances" / name / ".env"
            if env_file.exists():
                with open(env_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                if 'BLACKBOT_QUAKENET_AUTH_ENABLED' not in content:
                    needs_migration.append(name)

        if not needs_migration:
            return  # All instances are up-to-date

        # Show migration prompt
        print()
        print_info(f"🔄 Found {len(needs_migration)} instance(s) that need authentication settings update:")
        for name in needs_migration[:5]:  # Show first 5
            print(f"   • {name}")
        if len(needs_migration) > 5:
            print(f"   ... and {len(needs_migration) - 5} more")
        print()
        print_info("These instances will be automatically updated with new Q/X auth settings")
        print_info("(Settings will be disabled by default, no impact on current behavior)")
        print()

        # Auto-migrate (with option to skip)
        response = input(f"{Colors.CYAN}▶ Auto-migrate now? [Y/n]: {Colors.END}").strip().lower()
        if response == 'n':
            print_warning("⚠️  Migration skipped - will be prompted again at next Manager start")
            print_info("   Or instances will be migrated automatically when started")
            return

        print()
        migrated_count = 0
        for name in needs_migration:
            config = self.instances[name]
            try:
                if self._migrate_instance_env(config):
                    migrated_count += 1
            except Exception as e:
                print_warning(f"⚠️  Failed to migrate {name}: {e}")

        print()
        if migrated_count > 0:
            print_success(f"✅ Successfully migrated {migrated_count} instance(s)")
            print_info("   Backups saved as .env.pre-migration")
            print()

    def _migrate_instance_env(self, config: BotInstanceConfig) -> bool:
        """
        Migrează fișierul .env al unei instanțe cu setările noi de autentificare
        Adaugă automat setările Q/X dacă lipsesc

        Returns:
            bool: True dacă a făcut modificări, False dacă era deja up-to-date
        """
        env_file = self.base_dir / "instances" / config.name / ".env"

        if not env_file.exists():
            return False

        # Citește conținut existent
        with open(env_file, 'r', encoding='utf-8') as f:
            content = f.read()

        needs_migration = (
                ('BLACKBOT_QUAKENET_AUTH_ENABLED' not in content) or
                ('BLACKBOT_UNDERNET_AUTH_ENABLED' not in content) or
                ('BLACKBOT_USER_MODES' not in content)
        )

        print_info(f"🔄 Migrating {config.name} .env with new auth settings...")

        # Găsește unde să inserăm (după NickServ settings)
        lines = content.split('\n')
        insert_index = None

        # Caută după BLACKBOT_NICKSERV_PASSWORD sau BLACKBOT_NICKSERV_BOTNICK
        for i, line in enumerate(lines):
            if 'BLACKBOT_NICKSERV_PASSWORD' in line:
                insert_index = i + 1
                break
            elif 'BLACKBOT_NICKSERV_BOTNICK' in line:
                # Check if next line is not another NICKSERV setting
                if i + 1 < len(lines) and 'BLACKBOT_NICKSERV_PASSWORD' not in lines[i + 1]:
                    insert_index = i + 1
                    break

        if insert_index is None:
            # Fallback: după BLACKBOT_NICKSERV_ENABLED
            for i, line in enumerate(lines):
                if 'BLACKBOT_NICKSERV_ENABLED' in line:
                    insert_index = i + 1
                    break

        if insert_index is None:
            print_warning(f"⚠️  Could not find insertion point in {config.name} .env")
            return False

        # Construiește DOAR ce lipsește
        new_auth_section_lines = []

        # QuakeNet Q (dacă lipsește)
        if 'BLACKBOT_QUAKENET_AUTH_ENABLED' not in content:
            new_auth_section_lines.extend([
                "",
                "# QuakeNet Q Authentication",
                "BLACKBOT_QUAKENET_AUTH_ENABLED=false",
                "BLACKBOT_QUAKENET_USERNAME=",
                "BLACKBOT_QUAKENET_PASSWORD=",
            ])

        # Undernet X (dacă lipsește)
        if 'BLACKBOT_UNDERNET_AUTH_ENABLED' not in content:
            new_auth_section_lines.extend([
                "",
                "# Undernet X Authentication",
                "BLACKBOT_UNDERNET_AUTH_ENABLED=false",
                "BLACKBOT_UNDERNET_USERNAME=",
                "BLACKBOT_UNDERNET_PASSWORD=",
            ])

        # User Modes (dacă lipsește)
        if 'BLACKBOT_USER_MODES' not in content:
            new_auth_section_lines.extend([
                "",
                "# User Modes (set after connection)",
                "BLACKBOT_USER_MODES=",
            ])

        if new_auth_section_lines:
            new_auth_section_lines.append("")

        new_auth_section = '\n'.join(new_auth_section_lines)

        # Inserează
        lines.insert(insert_index, new_auth_section)

        # Scrie înapoi
        new_content = '\n'.join(lines)

        # Backup
        backup_file = env_file.with_suffix('.env.pre-migration')
        if not backup_file.exists():  # Nu suprascrie backup-uri existente
            with open(backup_file, 'w', encoding='utf-8') as f:
                f.write(content)

        with open(env_file, 'w', encoding='utf-8') as f:
            f.write(new_content)

        print_success(f"✅ Migrated {config.name} .env")
        print_info(f"   Backup saved: {backup_file.name}")

        return True


    def _generate_env_content(self, config: BotInstanceConfig) -> str:
        """Generate .env file content with all supported variables"""
        servers_str = ','.join(config.servers)
        channels_str = ','.join(config.channels)

        env_content = f"""# BlackBoT Instance Configuration: {config.name}
# Generated by Unified BlackBoT Manager on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
# This file contains environment variables for this specific instance

# ═══════════════════════════════════════════════════════════════════
# Environment & Instance Identity
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_ENV={config.environment}
BLACKBOT_INSTANCE_NAME={config.name}

# ═══════════════════════════════════════════════════════════════════
# Bot Identity (IRC Persona)
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_NICKNAME={config.nickname}
BLACKBOT_USERNAME={config.username}
BLACKBOT_REALNAME="{config.realname}"
BLACKBOT_AWAY="No Away"
BLACKBOT_ALTNICK={config.nickname}_

# ═══════════════════════════════════════════════════════════════════
# Network & Server Configuration
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_SERVERS={servers_str}
BLACKBOT_PORT={config.port}
BLACKBOT_SSL_USE={str(config.ssl_enabled).lower()}

# TLS client certificate (optional)
BLACKBOT_SSL_CERT_FILE={config.ssl_cert_file}
BLACKBOT_SSL_KEY_FILE={config.ssl_key_file}

# Source IP configuration (leave empty for auto-detection)
BLACKBOT_SOURCE_IP=
BLACKBOT_SOURCE_PORT=3337

# ═══════════════════════════════════════════════════════════════════
# Channel Configuration
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_CHANNELS={channels_str}

# ═══════════════════════════════════════════════════════════════════
# Authentication & Security
# ═══════════════════════════════════════════════════════════════════

# NickServ Authentication (Libera.Chat, OFTC, etc.)
BLACKBOT_NICKSERV_ENABLED={str(config.nickserv_enabled).lower()}
BLACKBOT_NICKSERV_NICK={config.nickserv_nick or "NickServ"}
BLACKBOT_NICKSERV_BOTNICK={config.nickserv_account or config.nickname}
# SASL logs in before the connection is complete (Libera.Chat); without it the bot sends IDENTIFY
BLACKBOT_NICKSERV_SASL={str(config.nickserv_sasl).lower()}
"""

        # ✅ ÎNTOTDEAUNA scrie parola (goală sau completată)
        if config.nickserv_enabled and config.nickserv_password:
            env_content += f"BLACKBOT_NICKSERV_PASSWORD={config.nickserv_password}\n"
        else:
            env_content += "BLACKBOT_NICKSERV_PASSWORD=\n"

        env_content += f"""
# QuakeNet Q Authentication
BLACKBOT_QUAKENET_AUTH_ENABLED={str(config.quakenet_auth_enabled).lower()}
"""

        # ✅ ÎNTOTDEAUNA scrie username și password (goale sau completate)
        if config.quakenet_auth_enabled and config.quakenet_username:
            env_content += f"BLACKBOT_QUAKENET_USERNAME={config.quakenet_username}\n"
        else:
            env_content += "BLACKBOT_QUAKENET_USERNAME=\n"

        if config.quakenet_auth_enabled and config.quakenet_password:
            env_content += f"BLACKBOT_QUAKENET_PASSWORD={config.quakenet_password}\n"
        else:
            env_content += "BLACKBOT_QUAKENET_PASSWORD=\n"

        env_content += f"""
# Undernet X Authentication
BLACKBOT_UNDERNET_AUTH_ENABLED={str(config.undernet_auth_enabled).lower()}
"""

        # ✅ ÎNTOTDEAUNA scrie username și password (goale sau completate)
        if config.undernet_auth_enabled and config.undernet_username:
            env_content += f"BLACKBOT_UNDERNET_USERNAME={config.undernet_username}\n"
        else:
            env_content += "BLACKBOT_UNDERNET_USERNAME=\n"

        if config.undernet_auth_enabled and config.undernet_password:
            env_content += f"BLACKBOT_UNDERNET_PASSWORD={config.undernet_password}\n"
        else:
            env_content += "BLACKBOT_UNDERNET_PASSWORD=\n"

        env_content += f"""
# User Modes (set after connection)
"""

        # ✅ ÎNTOTDEAUNA scrie user_modes (gol sau completat)
        if config.user_modes:
            env_content += f"BLACKBOT_USER_MODES={config.user_modes}\n"
        else:
            env_content += "BLACKBOT_USER_MODES=\n"

        env_content += f"""
        
# ═══════════════════════════════════════════════════════════════════
# Database & Persistence  
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_DATABASE={config.database}

# ═══════════════════════════════════════════════════════════════════
# Logging Configuration
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_LOG_LEVEL={config.log_level}
BLACKBOT_LOG_DIR={config.log_dir}
BLACKBOT_LOG_FILE={config.name}.log
BLACKBOT_LOG_MAX_LINES=100000
BLACKBOT_LOG_BACKUP_COUNT=3

# ═══════════════════════════════════════════════════════════════════
# Performance & Behavior
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_MESSAGE_DELAY={config.message_delay}
BLACKBOT_MESSAGE_MAX_CHARS=450
BLACKBOT_CACHE_SIZE=2000
BLACKBOT_CACHE_TTL=6

# Flood protection
BLACKBOT_PRIVATE_FLOOD_LIMIT=5:3
BLACKBOT_PRIVATE_FLOOD_TIME=2

# ═══════════════════════════════════════════════════════════════════
# Commands & Interaction
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_COMMAND_CHAR={config.command_char}

# ═══════════════════════════════════════════════════════════════════
# Network & DCC Configuration
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_DCC_PORT={config.dcc_port}
BLACKBOT_DCC_PUBLIC_IP=
BLACKBOT_DCC_PORT_RANGE=50000,52000
BLACKBOT_DCC_IDLE_TIMEOUT=600
BLACKBOT_DCC_ALLOW_UNAUTHED=false

# ═══════════════════════════════════════════════════════════════════
# Advanced Features
# ═══════════════════════════════════════════════════════════════════

# Auto-update
BLACKBOT_AUTO_UPDATE_ENABLED=true
BLACKBOT_AUTO_UPDATE_INTERVAL=60

# Monitoring
BLACKBOT_MONITOR_STATUS=true

# BotLink
BLACKBOT_BOTLINK_AUTOCONNECT_GLOBAL=true
BLACKBOT_BOTLINK_AUTOCONNECT_INTERVAL=30

# Authentication & Access
BLACKBOT_MULTIPLE_LOGINS=1
BLACKBOT_AUTO_DEAUTH_TIME=1
BLACKBOT_MAX_ATTEMPT_REJOIN=5

# Users: the host saved for new users: 1 *!*@host, 2 *!ident@host, 3 nick!ident@host,
# 4 nick!*@* only while logged in to NickServ/X/Q with an account of that name. Owners change it with !botset.
BLACKBOT_DEFAULT_HOSTNAME={config.default_hostname}
# password: users log in with auth; host: the saved host is enough
BLACKBOT_LOGIN_MODE={config.login_mode}

# ═══════════════════════════════════════════════════════════════════
# Instance-Specific Files (Auto-Generated)
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_CONFIG_FILE={config.config_file}
BLACKBOT_LOG_FILE_PATH={config.log_file}
BLACKBOT_PID_FILE={config.pid_file}

# ═══════════════════════════════════════════════════════════════════
# Version & Attribution
# ═══════════════════════════════════════════════════════════════════

BLACKBOT_VERSION="BlackBoT: Python Edition"
BLACKBOT_MANAGER_VERSION="Unified Manager 2.0"

# ═══════════════════════════════════════════════════════════════════
# Notes
# ═══════════════════════════════════════════════════════════════════

# This file is automatically generated and managed by the Unified BlackBoT Manager
# You can edit values manually, but structure changes may be overwritten
# For advanced configuration, use config/{config.environment}.yaml if available
# Instance created: {datetime.now().isoformat()}

# ═══════════════════════════════════════════════════════════════════
# Stats
# ═══════════════════════════════════════════════════════════════════

STATS_API_ENABLED=true
STATS_API_HOST=0.0.0.0
STATS_API_PORT={config.stats_api_port}

"""

        return env_content

    def _create_advanced_config_files(self, config: BotInstanceConfig):
        """Create advanced YAML config files if system available"""
        try:
            instance_config_dir = self.instances_dir / config.name / "config"
            instance_config_dir.mkdir(exist_ok=True)

            # Base YAML config template
            yaml_config = {
                'identity': {
                    'nickname': config.nickname,
                    'username': config.username,
                    'realname': config.realname,
                    'altnick': f"{config.nickname}_"
                },
                'server': {
                    'servers': [{'host': s.split(':')[0], 'port': int(s.split(':')[1])} for s in config.servers],
                    'ssl_enabled': config.ssl_enabled,
                },
                'channels': {
                    'channels': config.channels
                },
                'database': {
                    'sqlite3_database': config.database
                },
                'logging': {
                    'log_level': config.log_level,
                    'log_dir': f"instances/{config.name}/logs",
                    'log_file': f"{config.name}.log"
                },
                'dcc': {
                    'listen_port': config.dcc_port
                },
                'performance': {
                    'message_delay': config.message_delay,
                    'cache_size': 2000,
                    'cache_ttl': 6
                }
            }

            # Add authentication if enabled
            if config.nickserv_enabled:
                yaml_config['authentication'] = {
                    'nickserv_enabled': True,
                    'nickserv_password': config.nickserv_password
                }

            # Save environment-specific config
            config_file = instance_config_dir / f"{config.environment}.yaml"
            with open(config_file, 'w', encoding='utf-8') as f:
                yaml.dump(yaml_config, f, default_flow_style=False, indent=2)

            print_info(f"Created advanced YAML config for '{config.name}'")

        except Exception as e:
            print_warning(f"Could not create advanced config: {e}")

    def get_instance_status(self, name: str) -> str:
        """Get status of an instance"""
        if name not in self.instances:
            return "unknown"

        config = self.instances[name]
        pid_file = self.base_dir / config.pid_file

        if not pid_file.exists():
            return "stopped"

        try:
            with open(pid_file, 'r', encoding='utf-8') as f:
                pid = int(f.read().strip())
        except (ValueError, OSError):
            try:
                pid_file.unlink()
            except Exception:
                pass
            return "stopped"

        if os.name == "nt":
            try:
                import psutil
                p = psutil.Process(pid)
                if p.is_running():
                    return "running"
                else:
                    raise psutil.NoSuchProcess(pid)
            except Exception:
                try:
                    pid_file.unlink()
                except Exception:
                    pass
                return "stopped"
        else:
            try:
                os.kill(pid, 0)
                return "running"
            except (OSError, ProcessLookupError):
                try:
                    pid_file.unlink()
                except Exception:
                    pass
                return "stopped"


    def start_instance(self, name: str, background: bool = True) -> bool:
        """Start a bot instance with full environment setup"""
        from core.deps import ensure_packages
        import socket

        if name not in self.instances:
            print_error(f"Instance '{name}' not found")
            return False

        config = self.instances[name]

        if not config.enabled:
            print_warning(f"Instance '{name}' is disabled")
            return False

        # deja rulează?
        if self.get_instance_status(name) == "running":
            print_warning(f"Instance '{name}' is already running")
            return True

        clear_stopped(self.base_dir, name)

        # -----------------------------
        # Helpers (stats port selection)
        # -----------------------------
        def _is_port_free(host: str, port: int) -> bool:
            """Check if (host, port) can be bound now."""
            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    s.bind((host, int(port)))
                return True
            except OSError:
                return False

        def _wait_for_port(host: str, port: int, wait_total: float = 6.0, step: float = 0.25) -> bool:
            deadline = time.time() + wait_total
            while time.time() < deadline:
                if _is_port_free(host, port):
                    return True
                time.sleep(step)
            return _is_port_free(host, port)

        def _pick_free_port(host: str, start_port: int, used_ports: set[int], max_tries: int = 200) -> int:
            # 1) încearcă întâi portul dorit, cu WAIT (fix pentru restart)
            if start_port not in used_ports:
                if _wait_for_port(host, start_port, wait_total=6.0, step=0.25):
                    return int(start_port)

            # 2) altfel, următoarele
            p = int(start_port) + 1
            for _ in range(max_tries):
                if p not in used_ports and _is_port_free(host, p):
                    return p
                p += 1

            return int(start_port)

        def _to_bool_str(v: str) -> str:
            return str(v).strip().lower()

        def _ensure_stats_env(env: dict, env_file_path) -> None:
            """
            Ensures STATS_API_* are present.
            If port is busy, auto-increments to next free.
            Also patches .env for old instances lacking variables.
            """
            # ----- desired defaults -----
            default_host = getattr(config, "stats_api_host", "0.0.0.0")
            default_port = getattr(config, "stats_api_port", 8000)
            default_enabled = "true"

            # ----- read existing -----
            api_enabled = env.get("STATS_API_ENABLED", default_enabled)
            api_host = env.get("STATS_API_HOST", default_host)
            api_port_raw = env.get("STATS_API_PORT", str(default_port))

            # normalize
            api_host = (api_host or default_host).strip()
            try:
                api_port = int(str(api_port_raw).strip())
            except Exception:
                api_port = int(default_port)

            # Build "used ports" from other instances (best-effort)
            used_ports = set()
            try:
                for inst_name, inst_cfg in self.instances.items():
                    if inst_name == name:
                        continue
                    p = getattr(inst_cfg, "stats_api_port", None)
                    if isinstance(p, int):
                        used_ports.add(p)
            except Exception:
                pass

            # If old bots don't have stats_api_port set in config, we at least
            # avoid conflicts by checking bind() anyway.
            chosen = api_port

            # Only bother if stats api is enabled
            if _to_bool_str(api_enabled) in ("1", "true", "yes", "y", "on", "enable", "enabled"):
                if not _is_port_free(api_host, chosen) or chosen in used_ports:
                    new_port = _pick_free_port(api_host, chosen, used_ports)
                    if new_port != chosen:
                        print_warning(f"Stats API port {chosen} is busy; switching to {new_port}")
                        chosen = new_port

            # Write back into env (process env)
            env["STATS_API_ENABLED"] = str(api_enabled).strip() or default_enabled
            env["STATS_API_HOST"] = api_host
            env["STATS_API_PORT"] = str(chosen)

            # Keep config updated in-memory (so summaries / future allocations can see it)
            try:
                config.stats_api_host = api_host
                config.stats_api_port = int(chosen)
            except Exception:
                pass

            # Patch .env if missing OR if we had to switch port
            try:
                if env_file_path and env_file_path.exists():
                    with open(env_file_path, "r", encoding="utf-8", errors="replace") as f:
                        raw = f.read()

                    needs_enabled = "STATS_API_ENABLED=" not in raw
                    needs_host = "STATS_API_HOST=" not in raw
                    needs_port = "STATS_API_PORT=" not in raw

                    # If port existed but we switched due to busy, update it in file
                    switched = False
                    if not needs_port:
                        # naive replace line
                        import re
                        new_raw, n = re.subn(
                            r"(?m)^\s*STATS_API_PORT\s*=\s*.*$",
                            f"STATS_API_PORT={chosen}",
                            raw
                        )
                        if n > 0 and new_raw != raw:
                            raw = new_raw
                            switched = True

                    if needs_enabled or needs_host or needs_port:
                        patch = (
                            "\n# ═══════════════════════════════════════════════════════════════════\n"
                            "# Stats\n"
                            "# ═══════════════════════════════════════════════════════════════════\n"
                        )
                        if needs_enabled:
                            patch += f"STATS_API_ENABLED={env['STATS_API_ENABLED']}\n"
                        if needs_host:
                            patch += f"STATS_API_HOST={env['STATS_API_HOST']}\n"
                        if needs_port:
                            patch += f"STATS_API_PORT={env['STATS_API_PORT']}\n"

                        raw = raw.rstrip() + "\n" + patch

                    if (needs_enabled or needs_host or needs_port) or switched:
                        with open(env_file_path, "w", encoding="utf-8", errors="replace") as f:
                            f.write(raw)
                        print_info(f"📌 Updated .env stats settings for '{name}' (STATS_API_PORT={chosen})")
            except Exception as e:
                print_warning(f"Could not patch .env stats variables: {e}")

        try:
            print_info(f"Starting instance '{name}'...")

            # env de bază
            env = os.environ.copy()

            # încarcă .env dacă există
            env_file = self.base_dir / config.config_file
            if env_file.exists():
                print(f"📋 Loading configuration from {config.config_file}")
                with open(env_file, 'r', encoding='utf-8', errors='replace') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            key, value = line.split('=', 1)
                            env[key.strip()] = value.strip().strip('"\'')
            else:
                # dacă nu există, nu e fatal, dar stats autofix va putea doar să seteze env runtime
                pass

            # ═══════════════════════════════════════════════════════════════════
            # STATS PORT AUTO-FIX (pentru multi-instante + roboți vechi)
            # ═══════════════════════════════════════════════════════════════════
            _ensure_stats_env(env, env_file)

            # variabile pentru instanță
            env.update({
                'BLACKBOT_INSTANCE_NAME': config.name,
                'BLACKBOT_CONFIG_FILE': config.config_file,
                'BLACKBOT_ENV': config.environment,
                'PYTHONPATH': str(self.base_dir)
            })

            # determină fișierul de startup
            startup_file = None
            for option in ("BlackBoT.py",):
                if (self.base_dir / option).exists():
                    startup_file = option
                    break

            if not startup_file:
                print_error("No startup file found (BlackBoT.py)")
                return False

            # alegem executabilul Python
            python_exec = sys.executable
            if os.name == "nt" and python_exec.lower().endswith("python.exe"):
                candidate = python_exec[:-len("python.exe")] + "pythonw.exe"
                if os.path.exists(candidate):
                    python_exec = candidate

            # pachetele de care ai nevoie acum (poți extinde lista)
            required = ["fastapi", "uvicorn", "pydantic"]

            ok, _details = ensure_packages(required, python_exec=python_exec, env=env, cwd=str(self.base_dir))
            if not ok:
                print_error("❌ Dependency installation failed. Check pip / permissions / venv.")
                return False
            print_success("✅ Dependencies OK")

            cmd = [python_exec, startup_file]

            if background:
                # ---- BACKGROUND MODE ----
                log_path = self.base_dir / config.log_file
                log_path.parent.mkdir(parents=True, exist_ok=True)
                print_info(f"Starting in background, logging to {config.log_file}")

                if os.name == "nt":
                    # Windows: fără consolă, detașat de terminalul părinte
                    creationflags = 0
                    creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                    creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
                    creationflags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)

                    with open(log_path, 'a', encoding='utf-8', errors='replace') as log_file:
                        process = subprocess.Popen(
                            cmd,
                            cwd=self.base_dir,
                            env=env,
                            stdout=log_file,
                            stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL,
                            creationflags=creationflags,
                            close_fds=True,
                        )
                else:
                    # Linux / macOS
                    with open(log_path, 'a', encoding='utf-8', errors='replace') as log_file:
                        process = subprocess.Popen(
                            cmd,
                            cwd=self.base_dir,
                            env=env,
                            stdout=log_file,
                            stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL,
                            start_new_session=True,
                            close_fds=True,
                        )

                # PID file
                pid_file = self.base_dir / config.pid_file
                pid_file.parent.mkdir(parents=True, exist_ok=True)
                with open(pid_file, 'w', encoding='utf-8', errors='replace') as f:
                    f.write(str(process.pid))

                # verificăm dacă a pornit ok
                time.sleep(3)
                if self.get_instance_status(name) == "running":
                    from pathlib import Path as _P
                    py_cmd = _P(sys.executable).name or "python"
                    this_script = _P(sys.argv[0]).name
                    print_success(f"Instance '{name}' started successfully (PID: {process.pid})")
                    print_info(f"📋 Log file: {config.log_file}")
                    # util: arată portul stats
                    try:
                        print_info(
                            f"🌐 Stats UI: http://{env.get('STATS_API_HOST', '0.0.0.0')}:{env.get('STATS_API_PORT', '8000')}/ui/<channel>")
                    except Exception:
                        pass
                    return True
                else:
                    print_error(f"Instance '{name}' failed to start")
                    try:
                        with open(log_path, 'r', encoding='utf-8', errors='replace') as f:
                            lines = f.readlines()[-10:]
                            if lines:
                                print_error("Last few log lines:")
                                for line in lines:
                                    print("   " + line.rstrip())
                    except Exception:
                        pass
                    return False

            else:
                # ---- FOREGROUND MODE ----
                print_info(f"Starting instance '{name}' in foreground...")
                result = subprocess.run(cmd, cwd=self.base_dir, env=env)
                return result.returncode == 0

        except Exception as e:
            print_error(f"Failed to start instance '{name}': {e}")
            return False

    def stop_instance(self, name: str, force: bool = False) -> bool:
        """Stop a bot instance"""
        if name not in self.instances:
            print_error(f"Instance '{name}' not found")
            return False

        config = self.instances[name]
        mark_stopped(self.base_dir, name)

        if self.get_instance_status(name) == "stopped":
            print_info(f"Instance '{name}' is already stopped")
            return True

        try:
            pid_file = self.base_dir / config.pid_file
            if not pid_file.exists():
                print_warning(f"PID file not found for '{name}'")
                return True

            with open(pid_file, 'r', encoding='utf-8', errors='replace') as f:
                pid = int(f.read().strip())

            print_info(f"Stopping instance '{name}' (PID: {pid})")

            if os.name == "nt":
                # 🔹 Windows: folosim taskkill
                try:
                    if force:
                        # direct hard-kill
                        subprocess.run(
                            ["taskkill", "/PID", str(pid), "/F", "/T"],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            check=False,
                        )
                        print_success(f"Force stopped instance '{name}'")
                    else:
                        # 1) încercăm politicos (fără /F)
                        subprocess.run(
                            ["taskkill", "/PID", str(pid)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            check=False,
                        )
                        print_info(f"Sent termination signal to '{name}'")

                        time.sleep(2)

                        check = subprocess.run(
                            ["tasklist", "/FI", f"PID eq {pid}"],
                            capture_output=True,
                            text=True,
                        )
                        if str(pid) in (check.stdout or ""):
                            print_warning(f"Instance '{name}' didn't terminate gracefully, force killing...")
                            subprocess.run(
                                ["taskkill", "/PID", str(pid), "/F", "/T"],
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                                check=False,
                            )
                        else:
                            print_success(f"Instance '{name}' stopped gracefully")
                except Exception as e:
                    print_error(f"Failed to stop instance '{name}' via taskkill: {e}")
                    return False

            else:
                # 🔹 Linux / macOS: folosim kill / killpg
                try:
                    import psutil

                    # alegem semnalul
                    sig = signal.SIGKILL if force else signal.SIGTERM

                    # încercăm să luăm PGID (process group id)
                    try:
                        pgid = os.getpgid(pid)
                    except Exception:
                        pgid = None

                    if pgid and pgid > 1:
                        # omorâm întregul group (bot + copii)
                        os.killpg(pgid, sig)
                    else:
                        # fallback: doar procesul
                        os.kill(pid, sig)

                    if not force:
                        # oprirea curată durează ~10s; abia apoi dăm KILL
                        deadline = time.time() + 20
                        while psutil.pid_exists(pid) and time.time() < deadline:
                            time.sleep(0.5)
                        if psutil.pid_exists(pid):
                            print_warning(f"Instance '{name}' didn't terminate gracefully, force killing...")
                            try:
                                if pgid and pgid > 1:
                                    os.killpg(pgid, signal.SIGKILL)
                                else:
                                    os.kill(pid, signal.SIGKILL)
                            except ProcessLookupError:
                                pass

                    # dacă am ajuns aici, am trimis semnalele de stop
                    print_success(f"Stop signal sent to instance '{name}'")

                except Exception as e:
                    print_error(f"Failed to stop instance '{name}' on POSIX: {e}")
                    return False

            return True

        except (ValueError, OSError, ProcessLookupError) as e:
            print_error(f"Failed to stop instance '{name}': {e}")
            return False

    def list_instances_detailed(self):
        """Show detailed list of all instances"""
        if not self.instances:
            print_info("No instances configured")
            return

        print_header("🤖 BlackBoT Instances - Detailed View")

        for name, config in self.instances.items():
            status = self.get_instance_status(name)
            status_color = Colors.GREEN if status == "running" else Colors.RED if status == "stopped" else Colors.WARNING
            status_emoji = "🟢" if status == "running" else "🔴" if status == "stopped" else "🟡"

            print(f"{status_emoji} {Colors.BOLD}{name}{Colors.END} ({status_color}{status}{Colors.END})")
            print(f"   🏷️  Nickname: {config.nickname}")
            print(f"   🌐 Servers: {', '.join(config.servers)}")
            print(f"   📺 Channels: {', '.join(config.channels)}")
            print(f"   🌍 Environment: {config.environment}")
            print(f"   🔐 SSL: {'Enabled' if config.ssl_enabled else 'Disabled'}")
            print(f"   🔌 DCC Port: {config.dcc_port}")
            print(f"   💾 Database: {config.database}")
            print(f"   📋 Config: {config.config_file}")

            if status == "running":
                try:
                    pid_file = self.base_dir / config.pid_file
                    if pid_file.exists():
                        with open(pid_file, 'r', encoding='utf-8', errors='replace') as f:
                            pid = f.read().strip()
                        print(f"   🆔 PID: {pid}")
                except:
                    pass

            print()

    def show_status_table(self):
        """Show compact status table"""
        if not self.instances:
            print_info("No instances configured")
            return

        print_header("🤖 BlackBoT Multi-Instance Status")

        print(f"{'Name':<20} {'Nickname':<15} {'Status':<10} {'Environment':<10} {'DCC':<6} {'Channels':<25}")
        print("─" * 100)

        for name, config in self.instances.items():
            status = self.get_instance_status(name)
            status_color = Colors.GREEN if status == "running" else Colors.RED if status == "stopped" else Colors.WARNING

            channels_str = ','.join(config.channels[:2])  # Show first 2 channels
            if len(config.channels) > 2:
                channels_str += f",+{len(config.channels)-2}"

            print(f"{name:<20} {config.nickname:<15} {status_color}{status:<10}{Colors.END} "
                  f"{config.environment:<10} {config.dcc_port:<6} {channels_str:<25}")

        print()

        # Show summary
        running = sum(1 for name in self.instances if self.get_instance_status(name) == "running")
        total = len(self.instances)
        print(f"📊 Summary: {Colors.GREEN}{running} running{Colors.END}, {Colors.BLUE}{total-running} stopped{Colors.END}, {Colors.BOLD}{total} total{Colors.END}")

    def start_all_autostart(self):
        """Start all instances marked for auto-start"""
        auto_start_instances = [name for name, config in self.instances.items() if config.auto_start and config.enabled]

        if not auto_start_instances:
            print_info("No instances configured for auto-start")
            return

        print_info(f"Starting {len(auto_start_instances)} auto-start instances...")

        started = 0
        for name in auto_start_instances:
            if self.start_instance(name):
                started += 1
            time.sleep(2)  # Brief pause between starts

        print_success(f"Started {started}/{len(auto_start_instances)} instances")

    def stop_all_instances(self):
        """Stop all running instances"""
        running_instances = [name for name in self.instances if self.get_instance_status(name) == "running"]

        if not running_instances:
            print_info("No running instances to stop")
            return

        print_info(f"Stopping {len(running_instances)} running instances...")

        stopped = 0
        for name in running_instances:
            if self.stop_instance(name):
                stopped += 1

        print_success(f"Stopped {stopped}/{len(running_instances)} instances")

    def delete_instance(self, name: str, keep_data: bool = False) -> bool:
        """Delete an instance"""
        if name not in self.instances:
            print_error(f"Instance '{name}' not found")
            return False

        # Stop if running
        if self.get_instance_status(name) == "running":
            print_info(f"Stopping running instance '{name}'...")
            self.stop_instance(name)

        try:
            if autostart_enabled(self.base_dir, name):
                set_autostart(self.base_dir, name, False)
        except AutostartError as e:
            print_warning(f"Autostart entry not removed: {e}")

        try:
            config = self.instances[name]
            instance_dir = self.instances_dir / name

            if not keep_data and instance_dir.exists():
                shutil.rmtree(instance_dir)
                print_success(f"Deleted instance directory for '{name}'")
            elif keep_data:
                print_info(f"Kept instance data for '{name}' (as requested)")

            # Remove from registry
            del self.instances[name]
            self.save_instances()

            print_success(f"Instance '{name}' deleted successfully")
            return True

        except Exception as e:
            print_error(f"Failed to delete instance '{name}': {e}")
            return False


def show_main_menu(manager: UnifiedBlackBotManager):
    """Show main interactive menu"""
    while True:
        print_header("🤖 Unified BlackBoT Manager")

        print(f"{Colors.BOLD}System Status:{Colors.END}")
        print(f"   📁 Base Directory: {manager.base_dir}")
        print(f"   🤖 Instances: {len(manager.instances)}")
        running = sum(1 for name in manager.instances if manager.get_instance_status(name) == "running")
        print(f"   ▶️  Running: {running}")
        print()

        print(f"{Colors.BOLD}Available Actions:{Colors.END}")
        print("  1. 🆕 Create new instance (interactive)")
        print("  2. 📋 List instances (detailed)")
        print("  3. 📊 Show status table")
        print("  4. ▶️  Start instance")
        print("  5. ⏹️  Stop instance")
        print("  6. 🗑️  Delete instance")
        print("  7. 🚀 Start all auto-start instances")
        print("  8. ⛔ Stop all running instances")
        print("  9. ⚙️  Instance management (advanced)")
        print("  10. 📄 Export instance configurations")
        print("  11. ❌ Exit")

        try:
            choice = input(f"\n{Colors.CYAN}Choose action [1-11]: {Colors.END}").strip()

            if choice == "1":
                manager.create_instance_interactive()
            elif choice == "2":
                manager.list_instances_detailed()
            elif choice == "3":
                manager.show_status_table()
            elif choice == "4":
                start_instance_interactive(manager)
            elif choice == "5":
                stop_instance_interactive(manager)
            elif choice == "6":
                delete_instance_interactive(manager)
            elif choice == "7":
                manager.start_all_autostart()
            elif choice == "8":
                manager.stop_all_instances()
            elif choice == "9":
                show_advanced_menu(manager)
            elif choice == "10":
                export_configurations(manager)
            elif choice == "11":
                print_info("Goodbye!")
                break
            else:
                print_warning("Invalid choice, please try again")

        except KeyboardInterrupt:
            print(f"\n{Colors.WARNING}Exiting...{Colors.END}")
            break
        except Exception as e:
            print_error(f"Error: {e}")

        if choice != "12":
            input(f"\n{Colors.CYAN}Press Enter to continue...{Colors.END}")

def start_instance_interactive(manager: UnifiedBlackBotManager):
    """Interactive instance start"""
    available = [name for name, config in manager.instances.items() if config.enabled]
    if not available:
        print_info("No enabled instances available")
        return

    print("Available instances:")
    for i, name in enumerate(available, 1):
        status = manager.get_instance_status(name)
        config = manager.instances[name]
        status_emoji = "🟢" if status == "running" else "🔴"
        print(f"  {i}. {status_emoji} {name} ({config.nickname}) - {status}")

    try:
        choice = int(input(f"{Colors.CYAN}Choose instance to start [1-{len(available)}]: {Colors.END}"))
        if 1 <= choice <= len(available):
            name = available[choice - 1]

            foreground = input(f"{Colors.CYAN}Start in foreground (for debugging)? [y/N]: {Colors.END}").lower().startswith('y')
            manager.start_instance(name, background=not foreground)
        else:
            print_error("Invalid choice")
    except (ValueError, KeyboardInterrupt):
        print_warning("Operation cancelled")

def stop_instance_interactive(manager: UnifiedBlackBotManager):
    """Interactive instance stop"""
    running = [name for name in manager.instances if manager.get_instance_status(name) == "running"]

    if not running:
        print_info("No running instances")
        return

    print("Running instances:")
    for i, name in enumerate(running, 1):
        config = manager.instances[name]
        print(f"  {i}. 🟢 {name} ({config.nickname})")

    try:
        choice = int(input(f"{Colors.CYAN}Choose instance to stop [1-{len(running)}]: {Colors.END}"))
        if 1 <= choice <= len(running):
            name = running[choice - 1]
            force = input(f"{Colors.CYAN}Force stop (kill immediately)? [y/N]: {Colors.END}").lower().startswith('y')
            manager.stop_instance(name, force)
        else:
            print_error("Invalid choice")
    except (ValueError, KeyboardInterrupt):
        print_warning("Operation cancelled")

def delete_instance_interactive(manager: UnifiedBlackBotManager):
    """Interactive instance deletion"""
    available = list(manager.instances.keys())
    if not available:
        print_info("No instances available")
        return

    print("Available instances:")
    for i, name in enumerate(available, 1):
        status = manager.get_instance_status(name)
        config = manager.instances[name]
        print(f"  {i}. {name} ({config.nickname}) - {status}")

    try:
        choice = int(input(f"{Colors.CYAN}Choose instance to delete [1-{len(available)}]: {Colors.END}"))
        if 1 <= choice <= len(available):
            name = available[choice - 1]

            # Confirmation
            print_warning(f"This will permanently delete instance '{name}'")
            confirm = input(f"{Colors.RED}Type 'DELETE' to confirm: {Colors.END}")
            if confirm == "DELETE":
                keep_data = input(f"{Colors.CYAN}Keep instance data files? [y/N]: {Colors.END}").lower().startswith('y')
                manager.delete_instance(name, keep_data)
            else:
                print_info("Deletion cancelled")
        else:
            print_error("Invalid choice")
    except (ValueError, KeyboardInterrupt):
        print_warning("Operation cancelled")

def show_advanced_menu(manager: UnifiedBlackBotManager):
    """Show advanced management options"""
    while True:
        print_header("⚙️  Advanced Instance Management")

        print("Advanced options:")
        print("  1. 🔧 Edit instance configuration")
        print("  2. 📁 Browse instance files")
        print("  3. 📊 Instance resource usage")
        print("  4. 🔄 Reload instance configurations")
        print("  5. 🧪 Test instance connectivity")
        print("  6. 📝 View instance logs")
        print("  7. 👥 Users and login (host type, password)")
        print("  8. 🔐 Login of the bot to NickServ, X or Q")
        print("  9. 🔙 Back to main menu")

        try:
            choice = input(f"\n{Colors.CYAN}Choose option [1-9]: {Colors.END}").strip()

            if choice == "1":
                edit_instance_config(manager)
            elif choice == "2":
                browse_instance_files(manager)
            elif choice == "3":
                show_resource_usage(manager)
            elif choice == "4":
                manager.load_instances()
                print_success("Instance configurations reloaded")
            elif choice == "5":
                test_instance_connectivity(manager)
            elif choice == "6":
                view_instance_logs(manager)
            elif choice == "7":
                edit_users_and_login(manager)
            elif choice == "8":
                edit_service_login(manager)
            elif choice == "9":
                break
            else:
                print_warning("Invalid choice")

        except KeyboardInterrupt:
            break

        if choice != "9":
            input(f"\n{Colors.CYAN}Press Enter to continue...{Colors.END}")

def _pick_instance(manager: UnifiedBlackBotManager, action: str):
    available = list(manager.instances.keys())
    if not available:
        print_info("No instances available")
        return None
    for i, name in enumerate(available, 1):
        print(f"  {i}. {name}")
    choice = print_question(f"Choose instance to {action} [1-{len(available)}]: ").strip()
    if choice.isdigit() and 1 <= int(choice) <= len(available):
        return available[int(choice) - 1]
    print_warning("Operation cancelled")
    return None


def _read_env(env_file: Path) -> dict:
    values = {}
    for line in env_file.read_text(encoding="utf-8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.lstrip().startswith("#"):
            values[key.strip()] = value.strip()
    return values


def _set_env_values(env_file: Path, values: dict):
    """Change these lines of the .env, or add them at the end; the rest stays as it was."""
    lines = env_file.read_text(encoding="utf-8").splitlines()
    left = dict(values)
    for i, line in enumerate(lines):
        key = line.partition("=")[0].strip()
        if key in left and not line.lstrip().startswith("#"):
            lines[i] = f"{key}={left.pop(key)}"
    lines += [f"{key}={value}" for key, value in left.items()]
    env_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.chmod(env_file, 0o600)


def _network_of(env: dict) -> dict:
    key = UnifiedBlackBotManager._detect_network_type(None, [env.get("BLACKBOT_SERVERS", "")])
    return dict(NETWORKS.get(key, NETWORKS["other"]), key=key)


def edit_users_and_login(manager: UnifiedBlackBotManager):
    name = _pick_instance(manager, "change")
    if not name:
        return
    config = manager.instances[name]
    env_file = manager.base_dir / config.config_file
    if not env_file.exists():
        print_error("Configuration file not found")
        return
    env = _read_env(env_file)
    print_info(f"Now: host type {env.get('BLACKBOT_DEFAULT_HOSTNAME', '1')}, login {env.get('BLACKBOT_LOGIN_MODE', 'password')}")
    number, mode = manager._ask_users(_network_of(env))
    _set_env_values(env_file, {"BLACKBOT_DEFAULT_HOSTNAME": number, "BLACKBOT_LOGIN_MODE": mode})
    config.default_hostname, config.login_mode = number, mode
    manager.save_instances()
    print_success("Saved. It counts after a restart of the bot; an owner's !botset on IRC comes before it.")


def edit_service_login(manager: UnifiedBlackBotManager):
    name = _pick_instance(manager, "change")
    if not name:
        return
    config = manager.instances[name]
    env_file = manager.base_dir / config.config_file
    if not env_file.exists():
        print_error("Configuration file not found")
        return
    env = _read_env(env_file)
    network = _network_of(env)
    nickname = env.get("BLACKBOT_NICKNAME", config.nickname)
    print_info(f"Network: {network['name']}")
    login = manager._ask_service_login(network, nickname)
    _set_env_values(env_file, {
        "BLACKBOT_NICKSERV_ENABLED": str(login["nickserv_enabled"]).lower(),
        "BLACKBOT_NICKSERV_NICK": login["nickserv_nick"] or "NickServ",
        "BLACKBOT_NICKSERV_BOTNICK": login["nickserv_account"] or nickname,
        "BLACKBOT_NICKSERV_PASSWORD": login["nickserv_password"],
        "BLACKBOT_NICKSERV_SASL": str(login["nickserv_sasl"]).lower(),
        "BLACKBOT_QUAKENET_AUTH_ENABLED": str(login["quakenet_auth_enabled"]).lower(),
        "BLACKBOT_QUAKENET_USERNAME": login["quakenet_username"],
        "BLACKBOT_QUAKENET_PASSWORD": login["quakenet_password"],
        "BLACKBOT_UNDERNET_AUTH_ENABLED": str(login["undernet_auth_enabled"]).lower(),
        "BLACKBOT_UNDERNET_USERNAME": login["undernet_username"],
        "BLACKBOT_UNDERNET_PASSWORD": login["undernet_password"],
    })
    for key in ("nickserv_enabled", "nickserv_account", "nickserv_nick", "nickserv_sasl", "quakenet_auth_enabled",
                "quakenet_username", "undernet_auth_enabled", "undernet_username", "auth_method"):
        setattr(config, key, login[key])
    manager.save_instances()
    print_success("Saved. It counts after a restart of the bot.")


def edit_instance_config(manager: UnifiedBlackBotManager):
    """Edit instance configuration"""
    available = list(manager.instances.keys())
    if not available:
        print_info("No instances available")
        return

    print("Available instances:")
    for i, name in enumerate(available, 1):
        print(f"  {i}. {name}")

    try:
        choice = int(input(f"{Colors.CYAN}Choose instance to edit [1-{len(available)}]: {Colors.END}"))
        if 1 <= choice <= len(available):
            name = available[choice - 1]
            config = manager.instances[name]
            env_file = manager.base_dir / config.config_file

            if env_file.exists():
                print_info(f"Opening {config.config_file} for editing...")
                if os.name == "nt":
                    editor = os.environ.get("EDITOR", "notepad")
                else:
                    editor = os.environ.get("EDITOR", "nano")
                subprocess.run([editor, str(env_file)])
                print_success("Configuration file edited")
            else:
                print_error("Configuration file not found")
    except (ValueError, KeyboardInterrupt):
        print_warning("Operation cancelled")

def browse_instance_files(manager: UnifiedBlackBotManager):
    """Browse instance files"""
    available = list(manager.instances.keys())
    if not available:
        print_info("No instances available")
        return

    print("Available instances:")
    for i, name in enumerate(available, 1):
        print(f"  {i}. {name}")

    try:
        choice = int(input(f"{Colors.CYAN}Choose instance [1-{len(available)}]: {Colors.END}"))
        if 1 <= choice <= len(available):
            name = available[choice - 1]
            instance_dir = manager.instances_dir / name

            print_info(f"Instance '{name}' files:")
            for item in sorted(instance_dir.rglob('*')):
                if item.is_file():
                    rel_path = item.relative_to(instance_dir)
                    size = item.stat().st_size
                    print(f"   📄 {rel_path} ({size} bytes)")
                elif item.is_dir() and item != instance_dir:
                    rel_path = item.relative_to(instance_dir)
                    print(f"   📁 {rel_path}/")
    except (ValueError, KeyboardInterrupt):
        print_warning("Operation cancelled")

def show_resource_usage(manager: UnifiedBlackBotManager):
    """Show resource usage for running instances"""
    import psutil

    running_instances = [name for name in manager.instances if manager.get_instance_status(name) == "running"]

    if not running_instances:
        print_info("No running instances")
        return

    print_header("📊 Instance Resource Usage")

    for name in running_instances:
        config = manager.instances[name]
        pid_file = manager.base_dir / config.pid_file

        try:
            with open(pid_file, 'r', encoding='utf-8', errors='replace') as f:
                pid = int(f.read().strip())

            process = psutil.Process(pid)

            # Memory usage
            memory_info = process.memory_info()
            memory_mb = memory_info.rss / (1024 * 1024)

            # CPU usage
            cpu_percent = process.cpu_percent(interval=1.0)

            # Uptime
            create_time = process.create_time()
            uptime = time.time() - create_time
            uptime_str = f"{int(uptime//3600):02d}:{int((uptime%3600)//60):02d}:{int(uptime%60):02d}"

            print(f"🤖 {Colors.BOLD}{name}{Colors.END} (PID: {pid})")
            print(f"   💾 Memory: {memory_mb:.1f} MB")
            print(f"   🔥 CPU: {cpu_percent:.1f}%")
            print(f"   ⏱️  Uptime: {uptime_str}")
            print()

        except Exception as e:
            print_warning(f"Could not get stats for {name}: {e}")

def test_instance_connectivity(manager: UnifiedBlackBotManager):
    """Test connectivity for instance servers"""
    available = list(manager.instances.keys())
    if not available:
        print_info("No instances available")
        return

    print("Available instances:")
    for i, name in enumerate(available, 1):
        print(f"  {i}. {name}")

    try:
        choice = int(input(f"{Colors.CYAN}Choose instance to test [1-{len(available)}]: {Colors.END}"))
        if 1 <= choice <= len(available):
            name = available[choice - 1]
            config = manager.instances[name]

            print_info(f"Testing connectivity for instance '{name}'...")

            for server in config.servers:
                host, port = server.split(':')
                port = int(port)

                try:
                    import socket
                    sock = socket.create_connection((host, port), timeout=5)
                    sock.close()
                    print_success(f"✅ {host}:{port} - Connection successful")
                except Exception as e:
                    print_error(f"❌ {host}:{port} - Connection failed: {e}")
    except (ValueError, KeyboardInterrupt):
        print_warning("Operation cancelled")

def view_instance_logs(manager: UnifiedBlackBotManager):
    """View instance logs"""
    available = list(manager.instances.keys())
    if not available:
        print_info("No instances available")
        return

    print("Available instances:")
    for i, name in enumerate(available, 1):
        config = manager.instances[name]
        log_file = manager.base_dir / config.log_file
        status = "📄" if log_file.exists() else "❌"
        print(f"  {i}. {status} {name}")

    try:
        choice = int(input(f"{Colors.CYAN}Choose instance [1-{len(available)}]: {Colors.END}"))
        if 1 <= choice <= len(available):
            name = available[choice - 1]
            config = manager.instances[name]
            log_file = manager.base_dir / config.log_file

            if log_file.exists():
                lines = int(input(f"{Colors.CYAN}Show last how many lines [50]: {Colors.END}") or "50")

                try:
                    with open(log_file, 'r', encoding='utf-8', errors='replace') as f:
                        log_lines = f.readlines()

                    print_header(f"📝 Last {lines} lines from {name}")
                    for line in log_lines[-lines:]:
                        print(line.rstrip())

                except Exception as e:
                    print_error(f"Could not read log file: {e}")
            else:
                print_error("Log file not found")
    except (ValueError, KeyboardInterrupt):
        print_warning("Operation cancelled")

def export_configurations(manager: UnifiedBlackBotManager):
    """Export instance configurations"""
    if not manager.instances:
        print_info("No instances to export")
        return

    export_file = f"blackbot_instances_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

    try:
        export_data = {
            'export_date': datetime.now().isoformat(),
            'manager_version': '2.0',
            'instances': {name: asdict(config) for name, config in manager.instances.items()}
        }

        with open(export_file, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, indent=2)

        print_success(f"Configurations exported to: {export_file}")
        print_info(f"Exported {len(manager.instances)} instance configurations")

    except Exception as e:
        print_error(f"Export failed: {e}")



def main():
    """Main entry point"""
    if len(sys.argv) > 1:
        # Command line interface
        manager = UnifiedBlackBotManager()

        command = sys.argv[1].lower()

        if command in ['list', 'ls', 'status']:
            manager.show_status_table()
        elif command == 'start':
            if len(sys.argv) > 2:
                manager.start_instance(sys.argv[2])
            else:
                manager.start_all_autostart()
        elif command == 'stop':
            if len(sys.argv) > 2:
                manager.stop_instance(sys.argv[2])
            else:
                manager.stop_all_instances()
        elif command in ['restart', 'reload']:
            if len(sys.argv) > 2:
                name = sys.argv[2]
                if manager.stop_instance(name):
                    time.sleep(2)
                    manager.start_instance(name)
            else:
                print_error("Instance name required for restart")
        elif command in ['create', 'new']:
            manager.create_instance_interactive()
        elif command in ['delete', 'remove', 'rm']:
            if len(sys.argv) > 2:
                keep = '--keep-data' in sys.argv
                manager.delete_instance(sys.argv[2], keep)
            else:
                print_error("Instance name required for delete")
        elif command == 'detailed':
            manager.list_instances_detailed()
        elif command == 'export':
            export_configurations(manager)
        elif command in ['help', '--help', '-h']:
            print(f"""Unified BlackBoT Manager - Command Line Interface

Usage: {sys.argv[0]} [command] [options]

Commands:
  list, status         Show status table of all instances
  detailed            Show detailed instance information
  start [name]        Start specific instance or all auto-start instances
  stop [name]         Stop specific instance or all running instances
  restart [name]      Restart specific instance
  create, new         Create new instance (interactive)
  delete [name]       Delete instance
  export              Export all configurations
  help                Show this help

Examples:
  {sys.argv[0]} list                 # Show all instances
  {sys.argv[0]} start bot1           # Start instance 'bot1'
  {sys.argv[0]} start                # Start all auto-start instances
  {sys.argv[0]} stop                 # Stop all running instances
  {sys.argv[0]} create               # Create new instance
  {sys.argv[0]} delete bot1 --keep-data  # Delete but keep data

For interactive mode, run without arguments: {sys.argv[0]}
""")
        else:
            print_error(f"Unknown command: {command}")
            print_info(f"Use '{sys.argv[0]} help' for available commands")
    else:
        # Interactive mode
        manager = UnifiedBlackBotManager()
        show_main_menu(manager)

if __name__ == "__main__":
    main()
