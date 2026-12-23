import json
import os
import stat
import subprocess
from typing import TYPE_CHECKING

import pytest

from tools import keychain_credentials
from tools.keychain_credentials import board_credentials, main, read_keychain, write_credentials


if TYPE_CHECKING:
    from json_types import Credentials

KEYCHAIN_TEXT = json.dumps(
    {
        "claudeAiOauth": {
            "accessToken": "new-access",
            "refreshToken": "new-refresh",
            "expiresAt": 1795000000000,
            "scopes": ["user:inference"],
            "subscriptionType": "max",
        }
    }
)
BOARD_CREDENTIALS: "Credentials" = {
    "claudeAiOauth": {
        "accessToken": "new-access",
        "refreshToken": "new-refresh",
        "expiresAt": 0,
    }
}


class FakeRun:
    def __init__(self, stdout="", error=None):
        self.stdout = stdout
        self.error = error
        self.calls = []

    def __call__(self, command, **kwargs):
        self.calls.append(command)
        if self.error is not None:
            raise self.error
        return subprocess.CompletedProcess(command, 0, stdout=self.stdout)


def file_mode(path):
    return stat.S_IMODE(os.stat(path).st_mode)


class TestReadKeychain:
    def test_read_keychain_returns_the_password_of_the_service(self, monkeypatch):
        run = FakeRun(stdout=KEYCHAIN_TEXT)
        monkeypatch.setattr(keychain_credentials.subprocess, "run", run)
        assert read_keychain() == KEYCHAIN_TEXT
        assert run.calls == [
            ["security", "find-generic-password", "-s", "Claude Code-credentials", "-w"]
        ]

    @pytest.mark.parametrize(
        "error, message",
        [
            (FileNotFoundError(), "needs macOS"),
            (subprocess.CalledProcessError(44, "security"), "claude auth login"),
        ],
    )
    def test_read_keychain_failure_exits_with_message(self, monkeypatch, error, message):
        monkeypatch.setattr(keychain_credentials.subprocess, "run", FakeRun(error=error))
        with pytest.raises(SystemExit, match=message):
            read_keychain()


class TestBoardCredentials:
    def test_board_credentials_keeps_tokens_and_resets_expiry(self):
        assert board_credentials(KEYCHAIN_TEXT) == BOARD_CREDENTIALS

    @pytest.mark.parametrize(
        "keychain_text",
        ["not json", "[]", '{"other": {}}', '{"claudeAiOauth": {"accessToken": "a"}}'],
    )
    def test_board_credentials_without_login_exits_with_message(self, keychain_text):
        with pytest.raises(SystemExit, match="claudeAiOauth"):
            board_credentials(keychain_text)


class TestWriteCredentials:
    def test_write_credentials_writes_json_readable_only_by_owner(self, tmp_path):
        path = tmp_path / "credentials.json"
        write_credentials(BOARD_CREDENTIALS, str(path))
        assert json.loads(path.read_text()) == BOARD_CREDENTIALS
        assert file_mode(path) == 0o600
        assert not (tmp_path / "credentials.json.tmp").exists()

    def test_write_credentials_replaces_file_and_tightens_old_temporary(self, tmp_path):
        path = tmp_path / "credentials.json"
        path.write_text("old")
        temporary = tmp_path / "credentials.json.tmp"
        temporary.write_text("stale")
        temporary.chmod(0o644)
        write_credentials(BOARD_CREDENTIALS, str(path))
        assert json.loads(path.read_text()) == BOARD_CREDENTIALS
        assert file_mode(path) == 0o600


class TestMain:
    @pytest.mark.parametrize("arguments", [[], ["other.json"]])
    def test_main_saves_keychain_login(self, monkeypatch, tmp_path, capsys, arguments):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(keychain_credentials.subprocess, "run", FakeRun(KEYCHAIN_TEXT))
        main(arguments)
        path = tmp_path / (arguments[0] if arguments else "credentials.json")
        assert json.loads(path.read_text()) == BOARD_CREDENTIALS
        output = capsys.readouterr().out
        assert path.name in output
        assert "new-access" not in output
