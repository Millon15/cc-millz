"""Shared settings for the two peer launchers."""
import json
import os
from pathlib import Path
import re
import subprocess

RESUME_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}')


class Failure(Exception):
    def __init__(self, message, status=1, recoverable=False):
        super().__init__(message)
        self.status = status
        self.recoverable = recoverable


def repo_root(cwd=None):
    probe = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=cwd, capture_output=True, text=True)
    return Path(probe.stdout.strip()) if probe.returncode == 0 else Path(cwd or ".").resolve()


def read_profile(cwd=None):
    path = repo_root(cwd) / '.peer-chat.json'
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


def peer_width(profile):
    width, source = resolve_value(profile, 'peer_width', 'PEER_CHAT_PEER_WIDTH', 32)
    if isinstance(width, bool) or not re.fullmatch(r'[0-9]{1,2}', str(width)) or not 5 <= int(width) <= 95:
        raise Failure('peer_width must be a whole percentage from 5 to 95', 2)
    return int(width), source


def split_ratio(width):
    return f'{(100 - width) / 100:.2f}'
