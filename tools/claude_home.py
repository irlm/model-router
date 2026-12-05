"""Where Claude Code keeps its files on this machine.

CLAUDE_CONFIG_DIR moves the whole folder (a second profile, a test machine); without it the folder is
~/.claude. Every path the tools read or write under it goes through here, read when asked, so a test or a
second profile changes it with the variable alone.
"""
import os
import subprocess
from pathlib import Path


def sh(argv, cwd=None, timeout=30):
    """(rc, stdout, stderr) of a command, the one runner status.py and upgrade.py share; a missing program or a timeout is
    rc 127 with the reason in stderr."""
    try:
        p = subprocess.run(argv, cwd=str(cwd) if cwd else None, capture_output=True, text=True, timeout=timeout,
                           encoding='utf-8', errors='replace')
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 127, '', str(e)


def config_dir():
    return Path(os.environ.get('CLAUDE_CONFIG_DIR') or (Path.home() / '.claude'))


def agents_dir():
    """The agent files Claude Code loads, folders under it included."""
    return config_dir() / 'agents'


def unused_dir():
    """Where tools/prune_agents.py parks the agent files nothing calls (--revert brings them back)."""
    return config_dir() / 'agents.unused'


def projects_dir():
    """The transcripts, one folder per working directory."""
    return config_dir() / 'projects'
