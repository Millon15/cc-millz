#!/usr/bin/env bash
exec python3 - "$0" "$@" <<'PY'
import argparse
from dataclasses import dataclass
import importlib.util
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time


class Failure(Exception):
    def __init__(self, message, status=1, recoverable=False):
        super().__init__(message)
        self.status = status
        self.recoverable = recoverable


@dataclass(frozen=True)
class Config:
    profile_file: str | None
    values: dict
    sources: dict


@dataclass(frozen=True)
class Peer:
    harness: str
    harness_source: str
    model: str | None
    model_source: str

    def label(self):
        return f'{self.harness}({self.model})' if self.model else self.harness


PEER_FORMS = 'claude | codex | <h>:<model> | <h>(<model>)'
RESUME_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}')


def arguments():
    parser = argparse.ArgumentParser(description='Start a peer in the other agterm pane.')
    parser.add_argument('peer', nargs='?', help=PEER_FORMS)
    parser.add_argument('--harness', choices=('claude', 'codex'))
    parser.add_argument('--model')
    parser.add_argument('--restart', action='store_true')
    parser.add_argument('--topic-dir', help='topic directory an embedded Codex peer may write (--add-dir)')
    parser.add_argument('--resume', metavar='SESSION',
                        help='resume a saved session of the peer harness instead of starting a new one: '
                             'its session id or name, or "last" for the most recent')
    parser.add_argument('--explain', action='store_true')
    fallback = parser.add_mutually_exclusive_group()
    fallback.add_argument('--fallback', help=f'{PEER_FORMS} to start when the peer cannot; default: the other harness')
    fallback.add_argument('--no-fallback', action='store_const', const='none', dest='fallback')
    args = parser.parse_args(sys.argv[2:])
    if args.resume is not None and not RESUME_ID.fullmatch(args.resume):
        parser.error('--resume takes a session id or name (letters, digits, ".", "_", "-") or "last"')
    if args.peer is not None:
        try:
            harness, model = parse_peer(args.peer)
        except Failure as error:
            parser.error(str(error))
        if args.harness and args.harness != harness:
            parser.error('positional peer conflicts with --harness')
        if args.model is not None and model is not None and args.model != model:
            parser.error('positional peer conflicts with --model')
        args.harness = harness
        args.model = args.model if args.model is not None else model
    return args


def repo_root():
    probe = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    return Path(probe.stdout.strip()) if probe.returncode == 0 else Path.cwd()


def read_profile():
    path = repo_root() / '.peer-chat.json'
    if not path.exists():
        return None, {}
    try:
        data = json.loads(path.read_text())
        if not isinstance(data, dict):
            raise ValueError('expected an object')
        return str(path), data
    except (OSError, ValueError) as error:
        raise Failure(f'unparseable {path}: {error}', 2) from error


def resolve_value(profile, key, env, default, cli=None):
    if cli is not None:
        return cli, f'detected:cli:{key}'
    if os.environ.get(env):
        return os.environ[env], f'detected:env:{env}'
    if key in profile:
        return profile[key], 'profile'
    return default, 'default'


def resolve_peer(profile, args):
    configured = configured_peer(profile)
    requested = requested_peer(configured, args)
    if not os.environ.get('PEER_CHAT_PEER_HARNESS'):
        return requested
    if requested.harness == configured.harness and configured.model in (None, requested.model):
        return requested
    if args.resume and args.harness and requested.harness != configured.harness:
        raise Failure(f'--resume names a {requested.harness} session, but the PEER_CHAT_PEER_HARNESS preset '
                      f'{configured.label()} would start {configured.harness}; unset the preset to resume it', 2)
    print(f'peer-chat-spawn: the PEER_CHAT_PEER_HARNESS preset {configured.label()} '
          f'overrides the requested {requested.label()}', file=sys.stderr)
    return configured


def configured_peer(profile):
    """The env-or-profile pair; a profile model counts only for the profile's own harness."""
    harness, harness_source = resolve_value(profile, 'peer_harness', 'PEER_CHAT_PEER_HARNESS', 'codex')
    model, model_source = resolve_value(profile, 'peer_model', 'PEER_CHAT_PEER_MODEL', None)
    if model_source == 'profile' and profile.get('peer_harness', 'codex') != harness:
        return Peer(harness, harness_source, None, 'default')
    return Peer(harness, harness_source, model, model_source)


def requested_peer(configured, args):
    harness = args.harness or configured.harness
    harness_source = 'detected:cli:peer_harness' if args.harness else configured.harness_source
    if args.model is not None:
        return Peer(harness, harness_source, args.model, 'detected:cli:peer_model')
    if harness == configured.harness:
        return Peer(harness, harness_source, configured.model, configured.model_source)
    return Peer(harness, harness_source, None, 'default')


def resolve_config(args):
    path, profile = read_profile()
    peer = resolve_peer(profile, args)
    values = {'peer_harness': peer.harness, 'peer_model': peer.model}
    sources = {'peer_harness': peer.harness_source, 'peer_model': peer.model_source}
    specs = [(f'{name}_command', f'PEER_CHAT_{name.upper()}_COMMAND', name, None)
             for name in ('claude', 'codex')]
    specs += [('peer_args', 'PEER_CHAT_PEER_ARGS', [], None),
              ('codex_mode', 'PEER_CHAT_CODEX_MODE', 'embedded', None),
              ('start_timeout', 'PEER_CHAT_START_TIMEOUT', 30, None),
              ('peer_width', 'PEER_CHAT_PEER_WIDTH', 32, None)]
    for key, env, default, cli in specs:
        values[key], sources[key] = resolve_value(profile, key, env, default, cli)
    values['peer_fallback'], sources['peer_fallback'] = resolve_value(
        profile, 'peer_fallback', 'PEER_CHAT_PEER_FALLBACK', other_harness(values['peer_harness']), args.fallback)
    if sources['peer_args'].startswith('detected:env:'):
        try:
            values['peer_args'] = json.loads(values['peer_args'])
        except ValueError as error:
            raise Failure('PEER_CHAT_PEER_ARGS must be a JSON string array', 2) from error
    validate_config(values)
    values['start_timeout'] = int(values['start_timeout'])
    values['peer_width'] = int(values['peer_width'])
    return Config(path, values, sources)


def other_harness(harness):
    return 'claude' if harness == 'codex' else 'codex'


def parse_peer(value, setting='peer'):
    match = re.fullmatch(r'(claude|codex)(?::([^()]+)|\(([^()]+)\))?', value) if isinstance(value, str) else None
    if match:
        harness, colon_model, parenthesised_model = match.groups()
        model = colon_model if colon_model is not None else parenthesised_model
        if model is None or valid_model(model):
            return harness, model
    forms = f'none | {PEER_FORMS}' if setting == 'peer_fallback' else PEER_FORMS
    raise Failure(f'{setting} must be {forms}, got {value!r}', 2)


def valid_model(value):
    return (valid_text(value) and not value.startswith('-')
            and not any(c in '()' or 127 <= ord(c) <= 159 for c in value))


def valid_text(value):
    return isinstance(value, str) and bool(value) and not any(ord(c) < 32 for c in value)


def validate_config(values):
    if values['peer_harness'] not in ('claude', 'codex'):
        raise Failure('peer_harness must be claude or codex', 2)
    if values['codex_mode'] not in ('embedded', 'daemon'):
        raise Failure('codex_mode must be embedded or daemon', 2)
    model = values['peer_model']
    if model is not None and not valid_model(model):
        raise Failure('peer_model must be a nonempty model name', 2)
    fallback = values['peer_fallback']
    if fallback != 'none':
        parse_peer(fallback, 'peer_fallback')
    argv = values['peer_args']
    if not isinstance(argv, list) or not all(isinstance(v, str) and not any(ord(c) < 32 for c in v) for v in argv):
        raise Failure('peer_args must be an array of strings without control characters', 2)
    if any(v in ('--model', '-m') or v.startswith('--model=') for v in argv):
        raise Failure('set peer_model instead of passing --model in peer_args', 2)
    timeout = values['start_timeout']
    if isinstance(timeout, bool) or not str(timeout).isdigit() or int(timeout) < 1:
        raise Failure('start_timeout must be a positive whole number of seconds', 2)
    width = values['peer_width']
    if isinstance(width, bool) or not re.fullmatch(r'[0-9]{1,2}', str(width)) or not 5 <= int(width) <= 95:
        raise Failure('peer_width must be a whole percentage from 5 to 95', 2)
    for harness in ('claude', 'codex'):
        command = values[f'{harness}_command']
        if not valid_text(command) or any(c.isspace() for c in command):
            raise Failure(f'{harness}_command must be one executable name or path', 2)
    if Path(values['claude_command']).name == Path(values['codex_command']).name:
        raise Failure('claude_command and codex_command must identify different executables', 2)


def topic_grant_dir(value):
    """The canonical topic directory to grant, created when missing."""
    path = Path(value).expanduser().absolute()
    if path.is_symlink():
        raise Failure(f'--topic-dir {value} is a symlink; pass the topic directory itself', 2)
    canonical = path.resolve()
    if names_default_topic(Path(os.path.normpath(path))):
        if not is_default_topic(canonical):
            raise Failure(f'--topic-dir {value} resolves outside <repo>/tmp/peer-chat', 2)
    elif not holds_state(canonical):
        raise Failure(f'--topic-dir {value} holds no state.json and is not <repo>/tmp/peer-chat/<slug>', 2)
    canonical.mkdir(parents=True, exist_ok=True)
    return canonical


def names_default_topic(path):
    """<repo>/tmp/peer-chat/<name> as written, with only the part above tmp/ resolved."""
    return (path.parent.name == 'peer-chat' and path.parent.parent.name == 'tmp'
            and path.parents[2].resolve() == repo_root().resolve())


def holds_state(directory):
    state = directory / 'state.json'
    return state.is_file() and not state.is_symlink()


def is_default_topic(directory):
    return (directory.parent == repo_root().resolve() / 'tmp' / 'peer-chat'
            and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]*', directory.name) is not None)


def topic_grant(values, topic):
    """The directory to pass as --add-dir; only an embedded Codex peer can take one."""
    if topic is None or values['peer_harness'] != 'codex':
        return None
    if '--no-daemon' in values['peer_args'] or values['codex_mode'] == 'embedded':
        return topic
    print(f'peer-chat-spawn: no topic grant in daemon mode for {topic}', file=sys.stderr)
    return None


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


class Terminal:
    def __init__(self, config):
        self.config = config.values
        self.session = os.environ.get('AGTERM_SESSION_ID', '')
        self.window = os.environ.get('AGTERM_WINDOW_ID', '')
        self.own_pane = os.environ.get('AGTERM_PANE', '')
        self.own_id = os.environ.get('AGTERM_PANE_ID', '')
        self.socket = os.environ.get('AGTERM_SOCKET', '')
        if os.environ.get('AGTERM_ENABLED') != '1':
            raise Failure('not inside agterm (AGTERM_ENABLED unset)', 4)
        if not self.session or self.own_pane not in ('left', 'right'):
            raise Failure('AGTERM_SESSION_ID and AGTERM_PANE=left|right are required', 4)

    def ctl(self, *args, text=None):
        argv = ['agtermctl', *args]
        if self.window:
            argv += ['--window', self.window]
        if self.socket:
            argv += ['--socket', self.socket]
        result = subprocess.run(argv, input=text, capture_output=True, text=True)
        if result.returncode:
            raise Failure(f'agtermctl {args[0]} failed: {result.stderr.strip()}')
        return result.stdout

    def node(self):
        nodes = [node for node in walk(json.loads(self.ctl('tree', '--json')))
                 if str(node.get('id', '')).lower() == self.session.lower()]
        if len(nodes) != 1:
            raise Failure(f'expected one agterm session {self.session}, found {len(nodes)}', 4)
        return nodes[0]

    def foreground(self, node, pane):
        return node.get('foreground' if pane == 'left' else 'splitForeground', [])

    def pane_id(self, node, pane):
        return next((surface.get('paneID') for surface in node.get('surfaces', [])
                     if surface.get('kind') == pane), None)

    def pane_role(self, node, token):
        for pane in ('left', 'right'):
            if self.pane_id(node, pane) == token:
                return pane
        raise Failure(f'unknown pane id: {token}')

    def harness(self, node, pane):
        foreground = self.foreground(node, pane)
        if not isinstance(foreground, list):
            raise Failure(f'invalid foreground for {pane} pane', 4)
        matches = [name for name in ('claude', 'codex') if any(
            re.search(r'(?:^|[/\s])' + re.escape(Path(self.config[f'{name}_command']).name) + r'(?:$|\s)', str(part))
            for part in foreground)]
        if len(matches) > 1:
            raise Failure(f'ambiguous harness in {pane} pane', 4)
        return matches[0] if matches else None

    def validate_caller(self):
        node = self.node()
        if self.own_id:
            self.own_pane = self.pane_role(node, self.own_id)
        if self.own_pane == 'right' and not node.get('hasSplit'):
            raise Failure('the caller right pane no longer exists', 4)
        if not self.harness(node, self.own_pane):
            raise Failure(f'the caller {self.own_pane} pane is not a known harness', 4)
        self.own_id = self.pane_id(node, self.own_pane)
        if not self.own_id:
            raise Failure(f'the caller {self.own_pane} pane has no live pane id', 4)
        self.peer_pane = 'right' if self.own_pane == 'left' else 'left'
        self.peer_id = self.pane_id(node, self.peer_pane)
        return node

    def bind_peer(self):
        self.show_split()
        if not self.peer_id:
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                node = self.node()
                if self.pane_role(node, self.own_id) != self.own_pane:
                    raise Failure('the caller moved before the peer pane was bound')
                self.peer_id = self.pane_id(node, self.peer_pane)
                if self.peer_id:
                    return
                time.sleep(0.1)
            raise Failure(f'the peer {self.peer_pane} pane has no live pane id')

    def peer_foreground(self):
        node = self.node()
        return self.foreground(node, self.pane_role(node, self.peer_id))

    def peer_harness(self):
        node = self.node()
        return self.harness(node, self.pane_role(node, self.peer_id))

    def text(self):
        return self.ctl('session', 'text', '--pane-id', self.peer_id, '--target', self.session)

    def turn(self, harness, turn_state):
        try:
            return turn_state(self.text(), harness)
        except Failure:
            return 'unknown'

    def type(self, text):
        self.ctl('session', 'type', '--stdin', '--pane-id', self.peer_id, '--target', self.session, text=text)

    def show_split(self):
        node = self.node()
        if not node.get('split'):
            self.ctl('session', 'split', 'on', '--target', self.session)
        if not node.get('hasSplit'):
            self.size_new_peer_pane()

    def size_new_peer_pane(self):
        caller_share = (100 - self.config['peer_width']) / 100
        try:
            self.ctl('session', 'resize', '--split-ratio', f'{caller_share:.2f}', '--target', self.session)
        except Failure as error:
            print(f'peer-chat-spawn: the peer pane keeps the default width: {error}', file=sys.stderr)

    def wait(self, predicate, timeout, failure, recoverable=False):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(0.1)
        raise Failure(f'{failure}; read it with: {self.read_hint()}', recoverable=recoverable)

    def read_hint(self):
        hint = ['agtermctl', 'session', 'text', '--pane-id', self.peer_id, '--target', self.session]
        if self.socket:
            hint += ['--socket', self.socket]
        return shlex.join(hint)

    def require_shell(self):
        if self.peer_foreground():
            raise Failure(f'the {self.peer_pane} pane became busy; nothing launched')

    def quit(self, harness):
        command = '/quit' if harness == 'codex' else '/exit'
        pattern = r'(?m)^\s*[›»❯]\s*' + re.escape(command) + r'\s*$'
        visible = lambda: bool(re.search(pattern, self.text()))
        if not visible():
            self.type(command)
        self.wait(visible, float(os.environ.get('PEER_CHAT_QUIT_SETTLE', '3')),
                  f'{command} did not appear; no Return sent')
        if self.peer_harness() != harness:
            raise Failure('target harness changed before restart Return')
        self.type('\n')
        self.wait(lambda: not self.peer_foreground(), self.config['start_timeout'],
                  f'the {self.peer_pane} pane did not return to a shell after {command}')


def claude_plugin_args(plugin_root):
    registry = Path(os.environ.get('CLAUDE_CONFIG_DIR', str(Path.home() / '.claude'))) / 'plugins/installed_plugins.json'
    if not registry.exists():
        return ['--plugin-dir', str(plugin_root)]
    try:
        records = json.loads(registry.read_text()).get('plugins', {}).get('peer-chat@cc-millz', [])
        usable = [record for record in records if record.get('scope') == 'user'
                  and record.get('installPath') and Path(record['installPath']).is_dir()]
        if not usable:
            return ['--plugin-dir', str(plugin_root)]
        version = json.loads((plugin_root / '.claude-plugin/plugin.json').read_text())['version']
        if usable[0].get('version') != version:
            print(f"peer-chat-spawn: warning: Claude user peer-chat {usable[0].get('version')} differs from launcher {version}", file=sys.stderr)
        return []
    except (OSError, ValueError, TypeError, AttributeError) as error:
        raise Failure(f'cannot verify Claude peer-chat install: {error}', 2) from error


def resume_args(harness, session):
    """`codex resume <id>` is a subcommand that takes the same flags after it; Claude resumes with an option."""
    if session is None:
        return []
    if harness == 'codex':
        return ['resume', '--last' if session == 'last' else session]
    return ['--continue'] if session == 'last' else ['--resume', session]


def launch_argv(config, terminal, plugin_root, grant, resume=None):
    values = config.values
    harness, model = values['peer_harness'], values['peer_model']
    context = {'AGTERM_ENABLED': '1', 'AGTERM_SESSION_ID': terminal.session, 'AGTERM_WINDOW_ID': terminal.window,
               'AGTERM_PANE': terminal.peer_pane, 'AGTERM_PANE_ID': terminal.peer_id,
               'PEER_CHAT_NAME': ' '.join(value for value in (harness, model) if value),
               'PEER_CHAT_CLAUDE_COMMAND': values['claude_command'],
               'PEER_CHAT_CODEX_COMMAND': values['codex_command']}
    if terminal.socket:
        context['AGTERM_SOCKET'] = terminal.socket
    argv = [values[f'{harness}_command'], *values['peer_args'], *resume_args(harness, resume)]
    if model:
        argv += ['--model', model]
    env_prefix = ['env', *(f'{key}={value}' for key, value in context.items())]
    if harness == 'claude':
        return [*env_prefix, *argv, *claude_plugin_args(plugin_root)]
    argv += codex_daemon_args(values)
    if grant:
        argv += ['--add-dir', str(grant)]
    # The process env reaches Codex hooks (the peer-mode hook reads PEER_CHAT_NAME); the
    # shell_environment_policy flags reach its shell tools.
    for key, value in context.items():
        argv += ['-c', f'shell_environment_policy.set.{key}={json.dumps(value)}']
    if not resume and '--no-daemon' in argv and os.getenv('PEER_CHAT_DELIVERY') != 'legacy':
        argv.append('Reply READY and wait for peer mail. Do not start any task.')
    return [*env_prefix, *argv]


def load_turn_state(plugin_root):
    """turn_state(screen, agent) lives in the sibling peer-chat-paste.py; a missing or broken sibling reads as unknown."""
    path = plugin_root / 'scripts' / 'peer-chat-paste.py'
    try:
        spec = importlib.util.spec_from_file_location('peer_chat_paste', path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # dataclasses resolve annotations through sys.modules (Python 3.14)
        spec.loader.exec_module(module)
        return module.turn_state
    except Exception:
        return lambda screen, agent: 'unknown'


def has_option(argv, option, short=None):
    return any(value == option or value.startswith(option + '=')
               or (short and value.startswith(short)) for value in argv)


def codex_daemon_args(values):
    argv = values['peer_args']
    if has_option(argv, '--remote'):
        raise Failure('peer-chat selects the Codex runtime; remove --remote from peer_args', 2)
    if '--no-daemon' in argv:
        return []
    if values['codex_mode'] == 'embedded':
        return ['--no-daemon']
    if (has_option(argv, '--profile', '-p') or '--oss' in argv
            or '--strict-config' in argv or '--dangerously-bypass-hook-trust' in argv):
        raise Failure('these Codex options need local config processing; add --no-daemon to peer_args', 2)
    start_codex_daemon(values)
    codex_home = Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex').expanduser().absolute()
    socket = codex_home / 'app-server-control' / 'app-server-control.sock'
    args = ['--remote', f'unix://{socket}']
    if not has_option(argv, '--cd', '-C'):
        args += ['--cd', str(Path.cwd())]
    return args


def start_codex_daemon(values):
    command = [values['codex_command'], 'app-server', 'daemon', 'start']
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=values['start_timeout'])
    except subprocess.TimeoutExpired as error:
        raise Failure('Codex daemon startup timed out; retry or add --no-daemon to peer_args',
                      recoverable=True) from error
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip() or f'exit {result.returncode}'
        raise Failure(f'Codex daemon startup failed: {detail}; retry or add --no-daemon to peer_args',
                      recoverable=True)


def require_tools(config):
    for tool in ('agtermctl', 'peer-chat.py', config.values[f"{config.values['peer_harness']}_command"]):
        if not shutil.which(tool):
            raise Failure(f'{tool} not on PATH; run peer-chat-install.sh or install the selected harness', 3,
                          recoverable=tool == config.values[f"{config.values['peer_harness']}_command"])


def spawn(config, args, plugin_root, topic):
    try:
        return spawn_peer(config, args, plugin_root, topic)
    except Failure as error:
        # A saved session belongs to one harness, so a resume never falls back to the other one.
        if not error.recoverable or config.values['peer_fallback'] == 'none' or args.resume:
            raise
        reason = str(error)
    fallback = fallback_config(config)
    print(f"peer-chat-spawn: {config.values['peer_harness']} unavailable ({reason}); "
          f"falling back to {config.values['peer_fallback']}", file=sys.stderr)
    result = spawn_peer(fallback, args, plugin_root, topic)
    result['fallback_from'] = config.values['peer_harness']
    return result


def fallback_config(config):
    harness, model = parse_peer(config.values['peer_fallback'])
    values = {**config.values, 'peer_harness': harness, 'peer_model': model, 'peer_fallback': 'none'}
    sources = {**config.sources, 'peer_harness': 'fallback', 'peer_model': 'fallback', 'peer_fallback': 'fallback'}
    return Config(config.profile_file, values, sources)


def spawn_peer(config, args, plugin_root, topic):
    require_tools(config)
    terminal = Terminal(config)
    node = terminal.validate_caller()
    running = terminal.harness(node, terminal.peer_pane)
    if terminal.foreground(node, terminal.peer_pane) and not running:
        raise Failure(f'the {terminal.peer_pane} pane is busy with an unknown program')
    wanted = config.values['peer_harness']
    turn_state = load_turn_state(plugin_root)
    if running and not args.restart:
        if args.resume:
            raise Failure(f'the {terminal.peer_pane} pane already runs {running}; '
                          f'add --restart to replace it with the resumed session')
        if running != wanted:
            raise Failure(f'the peer runs {running}; use --restart to replace it with {wanted}', recoverable=True)
        terminal.bind_peer()
        turn = terminal.turn(running, turn_state)
        if turn == 'working':
            print(f"peer-chat-spawn: the {terminal.peer_pane} pane's {running} is mid-turn; "
                  'a send queues behind its current task; --restart replaces it', file=sys.stderr)
        if topic:
            print('peer-chat-spawn: existing thread; no new topic grant applied', file=sys.stderr)
        return report('already', terminal, config, False, turn, None)
    grant = topic_grant(config.values, topic)
    terminal.bind_peer()
    launch_peer(terminal, config, running, launch_argv(config, terminal, plugin_root, grant, args.resume))
    turn = await_composer(terminal, wanted, turn_state, config.values['start_timeout'])
    terminal.ctl('session', 'focus', terminal.pane_role(terminal.node(), terminal.own_id), '--target', terminal.session)
    state = 'resumed' if args.resume else 'restarted' if running else 'started'
    return report(state, terminal, config, True, turn, grant, args.resume)


def launch_peer(terminal, config, running, argv):
    wanted = config.values['peer_harness']
    launcher = write_launcher(argv)
    try:
        line = shlex.join(['/bin/sh', str(launcher)]) + '\n'
        if len(line.encode()) >= MAX_TYPED_LINE:
            raise Failure(f'the launcher path {launcher} makes a typed line of {len(line.encode())} bytes, '
                          f'over the {MAX_TYPED_LINE}-byte tty limit; set TMPDIR to a shorter directory', 2)
        if running:
            terminal.quit(running)
        terminal.wait(lambda: bool(terminal.text().strip()), 5, 'the peer shell drew no prompt')
        terminal.require_shell()
        terminal.type(line)
        terminal.wait(lambda: terminal.peer_harness() == wanted,
                      config.values['start_timeout'], f'{wanted} did not appear in the {terminal.peer_pane} pane',
                      recoverable=True)
    finally:
        launcher.unlink(missing_ok=True)


def await_composer(terminal, wanted, turn_state, timeout):
    """The peer's turn once its composer shows; a harness that exits meanwhile fails with the pane's last lines."""
    deadline = time.monotonic() + timeout
    while True:
        screen = read_screen(terminal)
        if terminal.peer_harness() != wanted:
            raise Failure(f'{wanted} exited during startup: {last_screen_lines(terminal, screen)}', recoverable=True)
        if screen is None:
            return 'unknown'
        turn = turn_state(screen, wanted)
        if turn != 'unknown':
            return turn
        if time.monotonic() >= deadline:
            print(f'peer-chat-spawn: {wanted} is running but shows no composer yet; '
                  f'read it with: {terminal.read_hint()}', file=sys.stderr)
            return 'unknown'
        time.sleep(0.1)


def read_screen(terminal):
    try:
        return terminal.text()
    except Failure:
        return None


def last_screen_lines(terminal, earlier_screen, count=5):
    """The pane's last lines after the exit, else the screen read just before it."""
    screen = read_screen(terminal) or earlier_screen
    if screen is None:
        return 'the pane could not be read'
    lines = [line.strip() for line in screen.splitlines() if line.strip()]
    return ' | '.join(lines[-count:]) or 'the pane is empty'


# The pane gets one short line: macOS keeps only 1024 bytes (MAX_CANON) of a line typed
# before the shell's line editor starts, and the full launch argv outgrows that.
MAX_TYPED_LINE = 1024


def write_launcher(argv):
    fd, name = tempfile.mkstemp(prefix='peer-chat-launch-', suffix='.sh')
    with os.fdopen(fd, 'w') as script:
        script.write('exec ' + shlex.join(argv) + '\n')
    return Path(name)


def report(state, terminal, config, launched, peer_turn, grant, resumed=None):
    return {'state': state, 'session': terminal.session, 'pane': terminal.peer_pane,
            'harness': config.values['peer_harness'], 'requested_model': config.values['peer_model'],
            'launched': launched, 'peer_turn': peer_turn, 'topic_grant': str(grant) if grant else None,
            'resumed': resumed}


def main():
    args = arguments()
    config = resolve_config(args)
    if args.explain:
        result = {'plugin': 'peer-chat', 'profile_file': config.profile_file,
                  'values': config.values, 'sources': config.sources}
    else:
        topic = topic_grant_dir(args.topic_dir) if args.topic_dir else None
        result = spawn(config, args, Path(sys.argv[1]).resolve().parent.parent, topic)
    print(json.dumps(result, separators=(',', ':')))


try:
    main()
except Failure as error:
    print(f'peer-chat-spawn: {error}', file=sys.stderr)
    sys.exit(error.status)
except (OSError, ValueError) as error:
    print(f'peer-chat-spawn: {error}', file=sys.stderr)
    sys.exit(1)
PY
