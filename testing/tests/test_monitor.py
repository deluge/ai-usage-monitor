import os

import pytest
from freezegun import freeze_time

from display_usage import monitor as monitor_module
from display_usage.api import TOKEN_URLS, USAGE_URL, ClaudeApi
from display_usage.display import BaseDisplay
from display_usage.errors import CredentialsMissing, SettingsError, WifiError
from display_usage.monitor import UsageMonitor
from display_usage.settings import (
    API_ERROR_RETRY_DELAY,
    AUTH_RETRY_DELAYS,
    NETWORK_ERROR_RETRY_DELAY,
    NO_CREDENTIALS_RETRY_DELAY,
    RATE_LIMIT_MAX_DELAY,
    STALE_AFTER,
    WIFI_ERROR_RETRY_DELAY,
    WIFI_WAIT_DELAY,
)
from display_usage.utils import Timezone, project_dir
from testing.fakes.api import FakeApi, FakeWifi, http_error
from testing.fakes.data import NOW, USAGE
from testing.fakes.project import PROJECT_SETTINGS as settings


class StopLoop(Exception):
    pass


class RecordingDisplay(BaseDisplay):
    SETTINGS = ("contrast", "flip")

    def __init__(self, timezone=None, contrast=200, flip=False):
        super().__init__(timezone)
        self.contrast = contrast
        self.flip = flip


class RecordingWifi:
    def __init__(self, ssid, password, hostname="usage-monitor", tx_power=None):
        self.ssid = ssid
        self.password = password
        self.hostname = hostname
        self.tx_power = tx_power

    def connect(self):
        return True


def make_monitor(display, *results, wifi=None):
    return UsageMonitor(FakeApi(*results), display, wifi=wifi)


def state(monitor):
    return {"usage": monitor.usage, "error": monitor.error, "fatal": monitor.fatal}


class TestSuccess:
    def test_usage_is_kept_until_next_request(self, display):
        monitor = make_monitor(display, USAGE)

        assert monitor.fetch_once() == monitor.api_request_interval
        assert state(monitor) == {"usage": USAGE, "error": None, "fatal": False}

    def test_failures_are_reset_and_error_cleared(self, display):
        monitor = make_monitor(display, http_error(USAGE_URL, 500), USAGE)
        monitor.auth_failures = 2
        monitor.rate_limit_failures = 2

        monitor.fetch_once()
        assert monitor.error is not None

        monitor.fetch_once()
        assert monitor.error is None
        assert (monitor.auth_failures, monitor.rate_limit_failures) == (0, 0)

    @freeze_time("2026-11-24 12:00:00")
    def test_time_is_remembered(self, display):
        monitor = make_monitor(display, USAGE)

        monitor.fetch_once()

        assert monitor.updated_at == NOW


class TestAuthErrors:
    def test_retry_delays_grow_then_repeat(self, display):
        errors = [http_error(USAGE_URL, 401) for _ in range(len(AUTH_RETRY_DELAYS) + 2)]
        monitor = make_monitor(display, *errors)

        delays = [monitor.fetch_once() for _ in errors]

        assert delays == [*AUTH_RETRY_DELAYS, AUTH_RETRY_DELAYS[-1], AUTH_RETRY_DELAYS[-1]]

    def test_message_only_after_repeated_failures(self, display):
        monitor = make_monitor(display, *[http_error(USAGE_URL, 403) for _ in range(3)])

        monitor.fetch_once()
        monitor.fetch_once()
        assert state(monitor) == {"usage": None, "error": None, "fatal": False}

        monitor.fetch_once()
        assert monitor.error == ("API error", "HTTP 403", "Check token")
        assert monitor.fatal is True

    @pytest.mark.parametrize(
        "url, code, expected",
        [
            (USAGE_URL, 401, True),
            (USAGE_URL, 403, True),
            (TOKEN_URLS[0], 401, True),
            (TOKEN_URLS[1], 400, True),
            (USAGE_URL, 400, False),
            (USAGE_URL, 500, False),
        ],
    )
    def test_is_auth_error(self, display, url, code, expected):
        assert make_monitor(display).is_auth_error(http_error(url, code)) is expected


class TestApiError:
    def test_message_is_shown(self, display):
        monitor = make_monitor(display, http_error(USAGE_URL, 500))

        assert monitor.fetch_once() == API_ERROR_RETRY_DELAY
        assert monitor.error == ("API error", "HTTP 500", "")
        assert monitor.fatal is True


class TestRateLimit:
    def test_retry_after_seconds_are_used(self, display):
        error = http_error(USAGE_URL, 429, headers={"Retry-After": "90"})
        monitor = make_monitor(display, error)

        assert monitor.fetch_once() == 90
        assert monitor.error == ("Rate limited", "Retry in 2 min", "")
        assert monitor.fatal is True

    def test_exponential_backoff(self, display):
        errors = [http_error(USAGE_URL, 429) for _ in range(5)]
        monitor = make_monitor(display, *errors)

        assert [monitor.fetch_once() for _ in errors] == [120, 240, 480, 900, 900]

    def test_keeps_known_usage(self, display):
        monitor = make_monitor(display, USAGE, http_error(USAGE_URL, 429))
        monitor.fetch_once()

        monitor.fetch_once()

        assert state(monitor) == {"usage": USAGE, "error": None, "fatal": False}

    @freeze_time("2026-11-24 12:00:00")
    @pytest.mark.parametrize(
        "retry_after, delay",
        [
            ("1", NETWORK_ERROR_RETRY_DELAY),
            ("99999", RATE_LIMIT_MAX_DELAY),
            ("Tue, 24 Nov 2026 11:00:00 GMT", NETWORK_ERROR_RETRY_DELAY),  # in the past
        ],
    )
    def test_retry_after_is_clamped(self, display, retry_after, delay):
        error = http_error(USAGE_URL, 429, headers={"retry-after": retry_after})
        monitor = make_monitor(display, error)

        assert monitor.fetch_once() == delay


class TestMissingCredentials:
    def test_message_names_the_file(self, display):
        monitor = make_monitor(display, CredentialsMissing())

        assert monitor.fetch_once() == NO_CREDENTIALS_RETRY_DELAY
        assert monitor.error == ("No credentials", "", "credentials.json")
        assert monitor.fatal is True

    def test_message_names_the_folder(self, display):
        monitor = UsageMonitor(
            FakeApi(CredentialsMissing(), credentials_file="~/login/credentials.json"), display
        )

        monitor.fetch_once()

        assert monitor.error == ("No credentials", "~/login/", "credentials.json")


class TestWifi:
    def test_waits_until_connected(self, display):
        monitor = make_monitor(display, USAGE, wifi=FakeWifi(False, True))

        assert monitor.fetch_once() == WIFI_WAIT_DELAY
        assert monitor.usage is None
        assert monitor.fetch_once() == monitor.api_request_interval
        assert monitor.usage == USAGE

    def test_error_message_is_shown(self, display):
        monitor = make_monitor(display, wifi=FakeWifi(WifiError("Wrong password")))

        assert monitor.fetch_once() == WIFI_ERROR_RETRY_DELAY
        assert monitor.error == ("Wi-Fi error", "Home", "Wrong password")
        assert monitor.fatal is True


class TestNetworkError:
    def test_without_usage_shows_message(self, display):
        monitor = make_monitor(display, TimeoutError("timed out"))

        assert monitor.fetch_once() == NETWORK_ERROR_RETRY_DELAY
        assert state(monitor) == {
            "usage": None,
            "error": ("No network?", "timed out"),
            "fatal": False,
        }

    def test_keeps_known_usage(self, display):
        monitor = make_monitor(display, USAGE, OSError("x" * 50))
        monitor.fetch_once()

        monitor.fetch_once()

        assert state(monitor) == {"usage": USAGE, "error": None, "fatal": False}


class TestRenderUsage:
    def test_without_usage_shows_loading(self, display):
        make_monitor(display).render_usage()

        assert display.last_call == ("loading", 3)

    def test_usage_is_shown(self, display):
        monitor = make_monitor(display, USAGE)
        monitor.fetch_once()

        monitor.render_usage()

        assert display.last_call == ("usage", USAGE)

    def test_error_without_usage_is_shown(self, display):
        monitor = make_monitor(display, TimeoutError("timed out"))
        monitor.fetch_once()

        monitor.render_usage()

        assert display.last_call == ("message", ("No network?", "timed out"))

    def test_error_replaces_known_usage(self, display):
        monitor = make_monitor(display, USAGE, http_error(USAGE_URL, 500))
        monitor.fetch_once()
        monitor.fetch_once()

        monitor.render_usage()

        assert display.last_call == ("message", ("API error", "HTTP 500", ""))


class TestStaleUsage:
    def render_after(self, display, seconds, *errors, interval=120):
        monitor = make_monitor(display, USAGE, *errors)
        monitor.api_request_interval = interval
        with freeze_time("2026-11-24 12:00:00") as frozen:
            for _ in range(len(errors) + 1):
                monitor.fetch_once()
            frozen.tick(seconds)
            monitor.render_usage()
        return display.last_call

    def test_fresh_usage_is_shown_plain(self, display):
        assert self.render_after(display, STALE_AFTER, OSError("down")) == ("usage", USAGE)

    def test_network_error_shows_age(self, display):
        last_call = self.render_after(display, STALE_AFTER + 1, OSError("down"))

        assert last_call == ("usage", USAGE, NOW)

    def test_rate_limit_shows_age(self, display):
        error = http_error(USAGE_URL, 429)

        last_call = self.render_after(display, STALE_AFTER + 1, error)

        assert last_call == ("usage", USAGE, NOW)

    def test_long_request_interval_waits_for_three_missed_fetches(self, display):
        assert self.render_after(display, 3 * 600, interval=600) == ("usage", USAGE)
        assert self.render_after(display, 3 * 600 + 1, interval=600) == ("usage", USAGE, NOW)


class TestRun:
    def run(self, monitor, monkeypatch, frames):
        sleeps = []

        def sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) == frames:
                raise StopLoop

        monkeypatch.setattr(monitor_module.time, "sleep", sleep)
        with pytest.raises(StopLoop):
            monitor.run()
        return sleeps

    def test_loading_animation_until_usage_arrives(self, display, monkeypatch):
        monitor = make_monitor(display, USAGE, wifi=FakeWifi(False, False, False, False, True))

        sleeps = self.run(monitor, monkeypatch, frames=10)

        # Wi-Fi is checked every WIFI_WAIT_DELAY (2 frames) and connects on the 5th check.
        assert display.calls == [
            *[("loading", dots) for dots in (1, 2, 3, 1, 2, 3, 1, 2)],
            ("usage", USAGE),
        ]
        assert sleeps == [0.5] * 10

    def test_redraws_and_fetches_on_schedule(self, display, monkeypatch):
        monitor = make_monitor(display, USAGE, {"five_hour": {}})
        monitor.api_request_interval = 3
        monitor.display_refresh_interval = 1

        self.run(monitor, monkeypatch, frames=8)

        # Redraw every 2 frames (1 s), new data after 6 frames (3 s), shown right away.
        assert [call[1] for call in display.calls] == [USAGE, USAGE, USAGE, {"five_hour": {}}]

    def test_error_leaves_loading_screen(self, display, monkeypatch):
        monitor = make_monitor(display, http_error(USAGE_URL, 500))

        self.run(monitor, monkeypatch, frames=1)

        assert display.calls == [("message", ("API error", "HTTP 500", ""))]


class TestCreate:
    def test_unchanged_settings_build_every_part(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)

        monitor = UsageMonitor.create(RecordingDisplay)

        api = monitor.api
        assert isinstance(api, ClaudeApi)
        assert (api.credentials_file, api.timeout) == ("credentials.json", 20)
        assert monitor.wifi is None
        assert isinstance(monitor.oled, RecordingDisplay)
        assert (monitor.oled.contrast, monitor.oled.flip) == (200, False)
        assert monitor.oled.timezone.utc_offset is None
        assert (monitor.api_request_interval, monitor.display_refresh_interval) == (120, 30)

    def test_pi_changes_to_the_project_folder(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)

        UsageMonitor.create(RecordingDisplay)

        assert os.getcwd() == project_dir()

    def test_esp32_stays_in_its_folder(self, monkeypatch, on_micropython, tmp_path):
        monkeypatch.setattr(settings, "WIFI_SSID", "Home")
        monkeypatch.chdir(tmp_path)

        UsageMonitor.create(RecordingDisplay, RecordingWifi)

        assert os.getcwd() == str(tmp_path)

    def test_every_setting_is_passed_to_its_class(self, monkeypatch, tmp_path):
        for name, value in [
            ("WIFI_SSID", "Home"),
            ("WIFI_PASSWORD", "secret"),
            ("WIFI_HOSTNAME", "claude"),
            ("WIFI_TX_POWER", 8.5),
            ("TIMEZONE_UTC_OFFSET", 1),
            ("TIMEZONE_DST", "eu"),
            ("DISPLAY_CONTRAST", 50),
            ("DISPLAY_FLIP", True),
            ("API_CREDENTIALS_FILE", "/tmp/login.json"),
            ("API_TIMEOUT", 5),
            ("MONITOR_API_REQUEST_INTERVAL", 300),
            ("MONITOR_DISPLAY_REFRESH_INTERVAL", 10),
        ]:
            monkeypatch.setattr(settings, name, value)
        monkeypatch.chdir(tmp_path)

        monitor = UsageMonitor.create(RecordingDisplay, RecordingWifi)

        wifi, display, api = monitor.wifi, monitor.oled, monitor.api
        assert isinstance(wifi, RecordingWifi)
        assert isinstance(display, RecordingDisplay)
        assert isinstance(api, ClaudeApi)
        assert (wifi.ssid, wifi.password, wifi.hostname, wifi.tx_power) == (
            "Home",
            "secret",
            "claude",
            8.5,
        )
        assert isinstance(display.timezone, Timezone)
        assert (display.timezone.utc_offset, display.timezone.dst) == (3600, "eu")
        assert (display.contrast, display.flip) == (50, True)
        assert (api.credentials_file, api.timeout) == ("/tmp/login.json", 5)
        assert (monitor.api_request_interval, monitor.display_refresh_interval) == (300, 10)

    def test_wifi_board_needs_wifi_setting(self, monkeypatch, tmp_path):
        monkeypatch.chdir(tmp_path)

        with pytest.raises(SettingsError, match="settings.py needs WIFI_SSID"):
            UsageMonitor.create(RecordingDisplay, RecordingWifi)

    def test_board_without_wifi_rejects_wifi_settings(self, monkeypatch, tmp_path):
        monkeypatch.setattr(settings, "WIFI_SSID", "Home")
        monkeypatch.chdir(tmp_path)

        with pytest.raises(SettingsError, match="doesn't use the Wi-Fi settings"):
            UsageMonitor.create(RecordingDisplay)

    @pytest.mark.parametrize(
        "name",
        ["WIFI_PASWORD", "TIMEZONE_OFFSET", "API_TIME_OUT", "MONITOR_X"],
    )
    def test_unknown_setting_raises_settings_error(self, monkeypatch, name):
        monkeypatch.setattr(settings, name, 1, raising=False)

        with pytest.raises(SettingsError, match=f"Unknown setting {name} in settings.py"):
            UsageMonitor.create(RecordingDisplay)

    @pytest.mark.parametrize("name", ["DISPLAY_ROTATE", "DISPLAY_FLIPP"])
    def test_display_setting_the_board_doesnt_use_raises_settings_error(
        self, monkeypatch, name
    ):
        monkeypatch.setattr(settings, name, 2, raising=False)

        with pytest.raises(SettingsError, match=f"{name} isn't used by RecordingDisplay"):
            UsageMonitor.create(RecordingDisplay)

    def test_invalid_value_raises_value_error(self, monkeypatch, tmp_path):
        monkeypatch.setattr(settings, "TIMEZONE_DST", "asia")
        monkeypatch.chdir(tmp_path)

        with pytest.raises(ValueError, match="dst must be"):
            UsageMonitor.create(RecordingDisplay)


class TestOverriddenSettings:
    def test_retry_delay_is_used(self, monkeypatch, display):
        monkeypatch.setattr(settings, "API_ERROR_RETRY_DELAY", 5)
        monitor = make_monitor(display, http_error(USAGE_URL, 500))

        assert monitor.fetch_once() == 5

    def test_stale_after_is_used(self, monkeypatch, display):
        monkeypatch.setattr(settings, "STALE_AFTER", 2000)
        monitor = make_monitor(display, USAGE, OSError("down"))
        with freeze_time("2026-11-24 12:00:00") as frozen:
            monitor.fetch_once()
            frozen.tick(1000)
            monitor.fetch_once()
            monitor.render_usage()

        assert display.last_call == ("usage", USAGE)
