"""
UsageMonitor: fetches the usage and keeps the display updated.

Your main.py creates the monitor with the classes of its board and runs it.

Raspberry Pi Zero W (see README_RASPBERRY_PI.md):

    from display_usage.display import OledM1547pPizeroW
    from display_usage.monitor import UsageMonitor

    monitor = UsageMonitor.create(OledM1547pPizeroW)
    monitor.run()

ESP32-C3 (see README_ESP32_C3.md):

    from display_usage.display import OledM1547pEsp32
    from display_usage.monitor import UsageMonitor
    from display_usage.wifi import Wifi

    monitor = UsageMonitor.create(OledM1547pEsp32, Wifi)
    monitor.run()

The settings come from your settings.py next to main.py (see display_usage/settings.py).
"""

import os
import time

from display_usage.api import TOKEN_URLS, ClaudeApi
from display_usage.errors import CredentialsMissing, HttpError, SettingsError, WifiError
from display_usage.utils import (
    MICROPYTHON,
    Timezone,
    log,
    parse_retry_after,
    project_dir,
)


TYPE_CHECKING = False  # MicroPython has no typing module; mypy treats this as True
if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Protocol

    from json_types import Usage

    from display_usage import settings
    from display_usage.display import BaseDisplay

    class ApiClient(Protocol):
        """What the monitor needs from ClaudeApi."""

        credentials_file: str

        def fetch_usage(self) -> "Usage": ...

    class WifiConnection(Protocol):
        """What the monitor needs from display_usage.wifi.Wifi."""

        ssid: str

        def connect(self) -> bool: ...

else:
    try:
        import settings  # your settings.py next to main.py
    except ImportError:
        raise SettingsError("settings.py is missing next to main.py (see the board guide)")


# The valid names with these prefixes; DISPLAY_* names come from the display class.
SETTING_PREFIXES = ("WIFI_", "TIMEZONE_", "API_", "MONITOR_", "DESKTOP_")
SETTING_NAMES = (
    "WIFI_SSID",
    "WIFI_PASSWORD",
    "WIFI_HOSTNAME",
    "WIFI_TX_POWER",
    "WIFI_ERROR_RETRY_DELAY",
    "WIFI_WAIT_DELAY",
    "TIMEZONE_UTC_OFFSET",
    "TIMEZONE_DST",
    "API_CREDENTIALS_FILE",
    "API_TIMEOUT",
    "API_ERROR_RETRY_DELAY",
    "MONITOR_API_REQUEST_INTERVAL",
    "MONITOR_DISPLAY_REFRESH_INTERVAL",
    "DESKTOP_CREDENTIALS_FILE",
    "DESKTOP_SESSIONS_DIRECTORY",
    "DESKTOP_THINKING_TIMEOUT",
)


class UsageMonitor:
    def __init__(
        self,
        api: "ApiClient",
        oled: "BaseDisplay",
        wifi: "WifiConnection | None" = None,
        api_request_interval: float = settings.MONITOR_API_REQUEST_INTERVAL,
        display_refresh_interval: float = settings.MONITOR_DISPLAY_REFRESH_INTERVAL,
    ) -> None:
        self.api = api
        self.oled = oled
        self.wifi = wifi
        self.api_request_interval = api_request_interval
        self.display_refresh_interval = display_refresh_interval
        self.usage: Usage | None = None
        self.error: tuple[str, ...] | None = None
        self.fatal = False
        self.updated_at = 0.0  # time.time() of the last successful fetch
        self.auth_failures = 0
        self.rate_limit_failures = 0

    @classmethod
    def create(
        cls,
        display_class: "type[BaseDisplay]",
        wifi_class: "Callable[..., WifiConnection] | None" = None,
    ) -> "UsageMonitor":
        """Create the monitor with its Wi-Fi, API and display from the settings."""
        cls.check_settings(display_class)
        if not MICROPYTHON:
            # credentials.json is relative to the project folder, wherever main.py is
            # started from. The ESP32 has no project folder.
            os.chdir(project_dir())
        wifi = None
        if wifi_class is not None:
            if not settings.WIFI_SSID:
                raise SettingsError("settings.py needs WIFI_SSID and WIFI_PASSWORD")
            wifi = wifi_class(
                ssid=settings.WIFI_SSID,
                password=settings.WIFI_PASSWORD,
                hostname=settings.WIFI_HOSTNAME,
                tx_power=settings.WIFI_TX_POWER,
            )
        elif settings.WIFI_SSID:
            raise SettingsError("This board doesn't use the Wi-Fi settings in settings.py")
        api = ClaudeApi(
            credentials_file=settings.API_CREDENTIALS_FILE, timeout=settings.API_TIMEOUT
        )
        timezone = Timezone(utc_offset=settings.TIMEZONE_UTC_OFFSET, dst=settings.TIMEZONE_DST)
        display_arguments = {
            name: getattr(settings, "DISPLAY_" + name.upper())
            for name in display_class.SETTINGS
            if getattr(settings, "DISPLAY_" + name.upper()) is not None
        }
        display = display_class(timezone=timezone, **display_arguments)
        return cls(
            api=api,
            oled=display,
            wifi=wifi,
            api_request_interval=settings.MONITOR_API_REQUEST_INTERVAL,
            display_refresh_interval=settings.MONITOR_DISPLAY_REFRESH_INTERVAL,
        )

    @classmethod
    def check_settings(cls, display_class: "type[BaseDisplay]") -> None:
        """Stop on misspelled settings and on display settings the board doesn't use."""
        for name in dir(settings):
            if name.startswith("DISPLAY_"):
                used = name[len("DISPLAY_") :].lower() in display_class.SETTINGS
                if getattr(settings, name) is not None and not used:
                    raise SettingsError(f"{name} isn't used by {display_class.__name__}")
            elif any(name.startswith(prefix) for prefix in SETTING_PREFIXES):
                if name not in SETTING_NAMES:
                    raise SettingsError(f"Unknown setting {name} in settings.py")

    def fetch_once(self) -> float:
        """Fetch usage once and return how many seconds to wait before the next fetch."""
        try:
            if self.wifi and not self.wifi.connect():
                return settings.WIFI_WAIT_DELAY
            usage = self.api.fetch_usage()
        except HttpError as error:
            return self.handle_http_error(error)
        except CredentialsMissing:
            return self.handle_missing_credentials()
        except WifiError as error:
            return self.handle_wifi_error(error)
        except Exception as error:  # no network yet, timeout, ...
            return self.handle_network_error(error)

        self.auth_failures = 0
        self.rate_limit_failures = 0
        self.usage, self.error = usage, None
        self.updated_at = time.time()
        return self.api_request_interval

    def handle_http_error(self, error: HttpError) -> float:
        log(f"HTTP {error.code} from {error.url}: {error.body}")
        if error.code == 429:
            return self.handle_rate_limit(error)
        if not self.is_auth_error(error):
            self.show_fatal_error("API error", f"HTTP {error.code}", "")
            return settings.API_ERROR_RETRY_DELAY

        delay = settings.AUTH_RETRY_DELAYS[
            min(self.auth_failures, len(settings.AUTH_RETRY_DELAYS) - 1)
        ]
        self.auth_failures += 1
        log(f"Auth failure #{self.auth_failures}, retrying in {delay}s")
        # Keep the loading screen up while the early retries are pending.
        if self.auth_failures >= settings.AUTH_FAILURES_BEFORE_MESSAGE:
            self.show_fatal_error("API error", f"HTTP {error.code}", "Check token")
        return delay

    def is_auth_error(self, error: HttpError) -> bool:
        """401/403 anywhere, or 400 from the token endpoint (refresh token rejected)."""
        return error.code in (401, 403) or (error.code == 400 and error.url in TOKEN_URLS)

    def handle_rate_limit(self, error: HttpError) -> float:
        """
        Wait as long as the server asks, or back off exponentially.

        The last known usage stays on the display; the message is only shown
        if no usage has been fetched yet.
        """
        retry_after = parse_retry_after(error.headers.get("retry-after"))
        if retry_after is None:
            delay = min(
                settings.RATE_LIMIT_BASE_DELAY * 2**self.rate_limit_failures,
                settings.RATE_LIMIT_MAX_DELAY,
            )
        else:
            delay = min(
                max(retry_after, settings.NETWORK_ERROR_RETRY_DELAY),
                settings.RATE_LIMIT_MAX_DELAY,
            )
        self.rate_limit_failures += 1
        log(f"Rate limited (#{self.rate_limit_failures}), retrying in {delay}s")
        if self.usage is None:
            self.error = ("Rate limited", f"Retry in {(delay + 59) // 60} min", "")
            self.fatal = True  # leave the loading screen
        return delay

    def handle_missing_credentials(self) -> float:
        directory, _, filename = self.api.credentials_file.rpartition("/")
        self.show_fatal_error("No credentials", directory + "/" if directory else "", filename)
        return settings.NO_CREDENTIALS_RETRY_DELAY

    def handle_wifi_error(self, error: WifiError) -> float:
        ssid = self.wifi.ssid if self.wifi else ""  # only the Wi-Fi raises WifiError
        log(f"Wi-Fi {ssid}: {error}")
        self.show_fatal_error("Wi-Fi error", ssid, str(error))
        return settings.WIFI_ERROR_RETRY_DELAY

    def handle_network_error(self, error: Exception) -> float:
        log(f"Network error: {error}")
        if self.usage is None:
            self.error = ("No network?", str(error)[:20])
        return settings.NETWORK_ERROR_RETRY_DELAY

    def show_fatal_error(self, *lines: str) -> None:
        self.error = lines
        self.fatal = True

    def render_usage(self) -> None:
        # With known usage, only auth, API and Wi-Fi errors set self.error: show them
        # rather than silently freezing on old numbers (the next good fetch clears it).
        if self.error:
            self.oled.show_message(*self.error)
        elif self.usage is not None:
            stale_after = max(settings.STALE_AFTER, 3 * self.api_request_interval)
            if time.time() - self.updated_at > stale_after:
                self.oled.show_usage(self.usage, self.updated_at)
            else:
                self.oled.show_usage(self.usage)
        else:
            self.oled.show_loading()

    def run(self) -> None:
        dots = 1
        fetch_in: float = 0
        render_in: float = 0
        while True:
            if fetch_in <= 0:
                fetch_in = self.fetch_once()
                render_in = 0
            if self.usage is None and not self.fatal:
                self.oled.show_loading(dots)
                dots = dots % 3 + 1
            elif render_in <= 0:
                self.render_usage()
                render_in = self.display_refresh_interval
            time.sleep(settings.FRAME_DELAY)
            fetch_in -= settings.FRAME_DELAY
            render_in -= settings.FRAME_DELAY
