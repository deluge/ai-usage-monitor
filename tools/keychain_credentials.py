"""
Save the Claude Code login from the macOS keychain as credentials.json for the board.

Keeps only the keys the board reads and sets expiresAt to 0, so the board refreshes
the token right away. Never prints the token. Run it from the project folder:

    uv run python -B -m tools.keychain_credentials [credentials.json]
"""

import json
import os
import subprocess
import sys
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from json_types import Credentials

KEYCHAIN_SERVICE = "Claude Code-credentials"
DEFAULT_FILE = "credentials.json"


def read_keychain(service: str = KEYCHAIN_SERVICE) -> str:
    try:
        result = subprocess.run(
            ["security", "find-generic-password", "-s", service, "-w"],
            capture_output=True,
            text=True,
            check=True,
        )
    except FileNotFoundError:
        raise SystemExit(
            "The keychain needs macOS: save credentials.json by hand (see README)."
        )
    except subprocess.CalledProcessError:
        raise SystemExit(f'No "{service}" in the keychain: log in with "claude auth login".')
    return result.stdout


def board_credentials(keychain_text: str) -> "Credentials":
    try:
        oauth = json.loads(keychain_text)["claudeAiOauth"]
        return {
            "claudeAiOauth": {
                "accessToken": oauth["accessToken"],
                "refreshToken": oauth["refreshToken"],
                "expiresAt": 0,
            }
        }
    except (ValueError, KeyError, TypeError):
        raise SystemExit("The keychain entry holds no Claude login (claudeAiOauth).")


def write_credentials(credentials: "Credentials", path: str) -> None:
    temporary_path = path + ".tmp"
    # Created with mode 600, so the token is never readable by others, not even briefly.
    descriptor = os.open(temporary_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w") as temporary_handle:
        json.dump(credentials, temporary_handle, indent=2)
        temporary_handle.write("\n")
    os.chmod(temporary_path, 0o600)  # an older .tmp file keeps its mode
    os.rename(temporary_path, path)


def main(arguments: list[str]) -> None:
    path = arguments[0] if arguments else DEFAULT_FILE
    write_credentials(board_credentials(read_keychain()), path)
    print(f"Saved the login from the keychain in {path}.")


if __name__ == "__main__":
    main(sys.argv[1:])
