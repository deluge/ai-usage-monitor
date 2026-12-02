import io
import json
import os
import runpy
import sys

import pytest

from desktop import sessions as sessions_module
from desktop.sessions import (
    any_session_thinking,
    hook_command,
    install_hooks,
    main,
    record_event,
    sessions_directory,
)
from display_usage.utils import project_dir
from testing.fakes.project import PROJECT_SETTINGS


SESSION = "0b6c5d2e-1f3a-4c8b-9d7e-6a5f4e3d2c1b"
COMMAND = 'cd "/project" && .venv/bin/python -B -m desktop.sessions'
NOW = 1_800_000_000


def event(name, session_id=SESSION):
    return {"hook_event_name": name, "session_id": session_id, "cwd": "/somewhere"}


def write_session(directory, name, state, age):
    path = directory / name
    path.write_text(state)
    os.utime(path, (NOW - age, NOW - age))


def hooks_of(settings_path):
    return json.loads(settings_path.read_text())["hooks"]


class TestRecordEvent:
    @pytest.mark.parametrize(
        "name, state",
        [
            ("UserPromptSubmit", "thinking"),
            ("PostToolUse", "thinking"),
            ("Stop", "done"),
            ("Notification", "done"),
        ],
    )
    def test_event_writes_the_session_state(self, tmp_path, name, state):
        directory = tmp_path / "sessions"

        record_event(event(name), str(directory))

        assert (directory / SESSION).read_text() == state

    def test_session_end_removes_the_session(self, tmp_path):
        record_event(event("UserPromptSubmit"), str(tmp_path))

        record_event(event("SessionEnd"), str(tmp_path))

        assert os.listdir(tmp_path) == []

    def test_session_end_of_an_unknown_session_is_fine(self, tmp_path):
        record_event(event("SessionEnd"), str(tmp_path))

        assert os.listdir(tmp_path) == []

    @pytest.mark.parametrize(
        "data",
        [
            event("PreCompact"),
            event("Stop", session_id="../../escape"),
            event("Stop", session_id=""),
            {"hook_event_name": "Stop"},
        ],
    )
    def test_unknown_events_and_bad_session_ids_are_ignored(self, tmp_path, data):
        record_event(data, str(tmp_path))

        assert os.listdir(tmp_path) == []


class TestAnySessionThinking:
    @pytest.mark.parametrize(
        "state, age, thinking",
        [
            ("thinking", 0, True),
            ("thinking", 599, True),
            ("thinking", 600, False),
            ("done", 0, False),
        ],
    )
    def test_state_and_age_decide(self, tmp_path, state, age, thinking):
        write_session(tmp_path, SESSION, state, age)

        assert any_session_thinking(str(tmp_path), NOW) is thinking

    def test_one_thinking_session_is_enough(self, tmp_path):
        write_session(tmp_path, "first", "done", 0)
        write_session(tmp_path, "second", "thinking", 10)
        write_session(tmp_path, "third", "done", 5)

        assert any_session_thinking(str(tmp_path), NOW)

    def test_timeout_comes_from_the_settings(self, tmp_path, monkeypatch):
        monkeypatch.setattr(PROJECT_SETTINGS, "DESKTOP_THINKING_TIMEOUT", 30)
        write_session(tmp_path, SESSION, "thinking", 30)

        assert not any_session_thinking(str(tmp_path), NOW)

    @pytest.mark.parametrize("subfolder", ["", "missing"])
    def test_no_sessions_means_not_thinking(self, tmp_path, subfolder):
        assert not any_session_thinking(str(tmp_path / subfolder), NOW)

    def test_session_ending_while_reading_is_skipped(self, tmp_path, monkeypatch):
        write_session(tmp_path, SESSION, "thinking", 0)
        monkeypatch.setattr(os, "listdir", lambda directory: ["gone", SESSION])

        assert any_session_thinking(str(tmp_path), NOW)


class TestInstallHooks:
    def test_missing_settings_get_all_hooks(self, tmp_path):
        settings_path = tmp_path / ".claude" / "settings.json"

        install_hooks(str(settings_path), COMMAND)

        hook = {"type": "command", "command": COMMAND, "timeout": 5}
        assert hooks_of(settings_path) == {
            "UserPromptSubmit": [{"hooks": [hook]}],
            "PostToolUse": [{"matcher": "*", "hooks": [hook]}],
            "Stop": [{"hooks": [hook]}],
            "Notification": [{"hooks": [hook]}],
            "SessionEnd": [{"hooks": [hook]}],
        }
        assert not (tmp_path / ".claude" / "settings.json.tmp").exists()

    def test_other_settings_and_hooks_are_kept(self, tmp_path):
        settings_path = tmp_path / "settings.json"
        other_hook = {"hooks": [{"type": "command", "command": "say done"}]}
        settings_path.write_text(
            json.dumps({"theme": "dark", "hooks": {"Stop": [other_hook], "PreCompact": []}})
        )

        install_hooks(str(settings_path), COMMAND)

        claude_settings = json.loads(settings_path.read_text())
        assert claude_settings["theme"] == "dark"
        assert claude_settings["hooks"]["PreCompact"] == []
        assert claude_settings["hooks"]["Stop"][0] == other_hook
        assert len(claude_settings["hooks"]["Stop"]) == 2

    def test_installing_again_replaces_the_hooks(self, tmp_path):
        settings_path = tmp_path / "settings.json"
        install_hooks(str(settings_path), "old/.venv/bin/python -B -m desktop.sessions")

        install_hooks(str(settings_path), COMMAND)

        for groups in hooks_of(settings_path).values():
            assert [group["hooks"][0]["command"] for group in groups] == [COMMAND]


class TestMain:
    def test_hook_event_is_recorded(self, tmp_path, monkeypatch):
        monkeypatch.setattr(PROJECT_SETTINGS, "DESKTOP_SESSIONS_DIRECTORY", str(tmp_path))

        main([], io.StringIO(json.dumps(event("UserPromptSubmit"))))

        assert (tmp_path / SESSION).read_text() == "thinking"

    @pytest.mark.parametrize("stdin", ["not json", "[1, 2]"])
    def test_broken_input_is_only_logged(self, tmp_path, monkeypatch, capsys, stdin):
        monkeypatch.setattr(PROJECT_SETTINGS, "DESKTOP_SESSIONS_DIRECTORY", str(tmp_path))

        main([], io.StringIO(stdin))

        captured = capsys.readouterr()
        assert captured.out == "", "Claude Code adds the output of some hooks to the prompt"
        assert "Session state not recorded" in captured.err
        assert os.listdir(tmp_path) == []

    def test_unwritable_directory_is_only_logged(self, tmp_path, monkeypatch, capsys):
        (tmp_path / "file").write_text("")
        monkeypatch.setattr(
            PROJECT_SETTINGS, "DESKTOP_SESSIONS_DIRECTORY", str(tmp_path / "file" / "sessions")
        )

        main([], io.StringIO(json.dumps(event("Stop"))))

        assert "Session state not recorded" in capsys.readouterr().err

    def test_install_adds_the_hooks_for_this_folder(self, tmp_path, monkeypatch, capsys):
        settings_path = tmp_path / "settings.json"
        monkeypatch.setattr(sessions_module, "CLAUDE_SETTINGS", str(settings_path))

        main(["install"], io.StringIO(""))

        command = hooks_of(settings_path)["Stop"][0]["hooks"][0]["command"]
        assert command == hook_command()
        assert command == f'cd "{project_dir()}" && .venv/bin/python -B -m desktop.sessions'
        assert str(settings_path) in capsys.readouterr().err

    def test_module_runs_as_hook(self, tmp_path, monkeypatch):
        monkeypatch.setattr(PROJECT_SETTINGS, "DESKTOP_SESSIONS_DIRECTORY", str(tmp_path))
        monkeypatch.setattr(sys, "argv", ["sessions.py"])
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event("Stop"))))
        monkeypatch.delitem(sys.modules, "desktop.sessions")  # runpy runs a fresh copy

        runpy.run_module("desktop.sessions", run_name="__main__")

        assert (tmp_path / SESSION).read_text() == "done"

    def test_sessions_directory_expands_the_home_folder(self, monkeypatch):
        monkeypatch.setenv("HOME", "/Users/someone")

        assert sessions_directory() == "/Users/someone/.cache/ai-usage-monitor/sessions"
