"""
Whether a Claude Code session on this Mac is thinking, for the dot of the desktop app.

Claude Code hooks (added by `make mac-hooks`) run this module with the event as JSON on
stdin; each session keeps its state in a file of its own.
"""

import json
import os
import re
import sys
from typing import TYPE_CHECKING, Any, TextIO

from display_usage.errors import SettingsError
from display_usage.utils import log, project_dir


if TYPE_CHECKING:
    from display_usage import settings
else:
    try:
        import settings  # your settings.py in the project folder
    except ImportError:
        raise SettingsError("settings.py is missing in the project folder (see README.md)")

THINKING = "thinking"
DONE = "done"
# The state each hook event leaves; None removes the session.
EVENT_STATES = {
    "UserPromptSubmit": THINKING,
    "PostToolUse": THINKING,
    "Stop": DONE,
    "Notification": DONE,  # waiting for you, e.g. for a permission
    "SessionEnd": None,
}
SESSION_ID = re.compile(r"^[A-Za-z0-9-]+$")  # becomes a file name
HOOK_MODULE = "desktop.sessions"
CLAUDE_SETTINGS = "~/.claude/settings.json"
HOOK_TIMEOUT = 5  # seconds


def sessions_directory() -> str:
    return os.path.expanduser(settings.DESKTOP_SESSIONS_DIRECTORY)


def record_event(event: dict[str, Any], directory: str) -> None:
    name = event.get("hook_event_name")
    session_id = str(event.get("session_id", ""))
    if name not in EVENT_STATES or not SESSION_ID.match(session_id):
        return
    path = os.path.join(directory, session_id)
    state = EVENT_STATES[name]
    if state is None:
        try:
            os.remove(path)
        except FileNotFoundError:
            pass
        return
    os.makedirs(directory, exist_ok=True)
    with open(path, "w") as handle:
        handle.write(state)


def any_session_thinking(directory: str, now: float) -> bool:
    """
    True if a session thinks and its last hook event isn't older than the timeout.

    The timeout ends sessions interrupted with Esc, which send no Stop event.
    """
    try:
        names = os.listdir(directory)
    except FileNotFoundError:
        return False
    for name in names:
        path = os.path.join(directory, name)
        try:
            if now - os.path.getmtime(path) >= settings.DESKTOP_THINKING_TIMEOUT:
                continue
            with open(path) as handle:
                if handle.read() == THINKING:
                    return True
        except FileNotFoundError:  # the session just ended
            continue
    return False


def hook_command() -> str:
    return f'cd "{project_dir()}" && .venv/bin/python -B -m {HOOK_MODULE}'


def install_hooks(settings_path: str, command: str) -> None:
    """Add the hooks to Claude Code's settings, replacing earlier ones of this module."""
    try:
        with open(settings_path) as handle:
            claude_settings = json.load(handle)
    except FileNotFoundError:
        claude_settings = {}
    hooks = claude_settings.setdefault("hooks", {})
    for event in EVENT_STATES:
        groups = [
            group
            for group in hooks.get(event, [])
            if not any(HOOK_MODULE in hook.get("command", "") for hook in group["hooks"])
        ]
        group: dict[str, Any] = {
            "hooks": [{"type": "command", "command": command, "timeout": HOOK_TIMEOUT}]
        }
        if event == "PostToolUse":
            group = {"matcher": "*", **group}
        hooks[event] = [*groups, group]
    os.makedirs(os.path.dirname(settings_path), exist_ok=True)
    temporary_path = settings_path + ".tmp"
    with open(temporary_path, "w") as handle:
        json.dump(claude_settings, handle, indent=2)
        handle.write("\n")
    os.replace(temporary_path, settings_path)


def main(arguments: list[str], stdin: TextIO) -> None:
    if arguments == ["install"]:
        install_hooks(os.path.expanduser(CLAUDE_SETTINGS), hook_command())
        log(f"Added the hooks to {CLAUDE_SETTINGS}")
        return
    try:
        record_event(json.load(stdin), sessions_directory())
    except (ValueError, AttributeError, OSError) as error:  # never break Claude Code
        log(f"Session state not recorded: {error}")


if __name__ == "__main__":
    main(sys.argv[1:], sys.stdin)
