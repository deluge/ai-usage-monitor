"""
UsageMonitor: fetches the usage and keeps the display updated.

Your main.py (see README_ESP32_C3.md) creates the monitor and runs it:

    from display_usage.display import OledM1547pEsp32
    from display_usage.monitor import UsageMonitor
    from display_usage.utils import Timezone
    from display_usage.wifi import Wifi

    display = OledM1547pEsp32(timezone=Timezone(utc_offset=1, dst="eu"))
    UsageMonitor(display, Wifi(ssid="my-wifi", password="secret")).run()

Every value has a default in the __init__ of its class; pass an argument to change it.
"""

import time

from display_usage.api import TOKEN_URLS, ClaudeApi
from display_usage.errors import CredentialsMissing, HttpError, WifiError
from display_usage.utils import log, parse_retry_after


TYPE_CHECKING = False  # MicroPython has no typing module; mypy treats this as True
if TYPE_CHECKING:
    from typing import Protocol

    from json_types import Usage

    from display_usage.display import BaseDisplay

    class ApiClient(Protocol):
        """What the monitor needs from ClaudeApi."""

        credentials_file: str

        def fetch_usage(self) -> "Usage": ...

    class WifiConnection(Protocol):
        """What the monitor needs from display_usage.wifi.Wifi."""

        ssid: str
        error_retry_delay: float
        wait_delay: float

        def connect(self) -> bool: ...


class UsageMonitor:
    def __init__(
        self,
        oled: "BaseDisplay",
        wifi: "WifiConnection | None" = None,
        api: "ApiClient | None" = None,
        api_request_interval: float = 120,  # seconds; don't go too low
        display_refresh_interval: float = 30,  # seconds; updates the countdown
        stale_after: float = 600,  # seconds until the display says how old the usage is
        frame_delay: float = 0.5,  # seconds per frame of the loading animation
        auth_retry_delays: "tuple[float, ...]" = (10, 30, 120, 600),  # after each failed login
        auth_failures_before_message: int = 3,  # failed logins before a message
        api_error_retry_delay: float = 60,
        rate_limit_base_delay: float = 120,  # doubles after each rate limit up to the max
        rate_limit_max_delay: float = 900,
        no_credentials_retry_delay: float = 30,
        network_error_retry_delay: float = 15,
    ) -> None:
        """Without an api the monitor uses ClaudeApi(); the delays are in seconds."""
        self.api = api or ClaudeApi()
        self.oled = oled
        self.wifi = wifi
        self.api_request_interval = api_request_interval
        self.display_refresh_interval = display_refresh_interval
        self.stale_after = stale_after
        self.frame_delay = frame_delay
        self.auth_retry_delays = auth_retry_delays
        self.auth_failures_before_message = auth_failures_before_message
        self.api_error_retry_delay = api_error_retry_delay
        self.rate_limit_base_delay = rate_limit_base_delay
        self.rate_limit_max_delay = rate_limit_max_delay
        self.no_credentials_retry_delay = no_credentials_retry_delay
        self.network_error_retry_delay = network_error_retry_delay
        self.usage: Usage | None = None
        self.error: tuple[str, ...] | None = None
        self.fatal = False
        self.updated_at = 0.0  # time.time() of the last successful fetch
        self.auth_failures = 0
        self.rate_limit_failures = 0

    def fetch_once(self) -> float:
        """Fetch usage once and return how many seconds to wait before the next fetch."""
        try:
            if self.wifi and not self.wifi.connect():
                return self.wifi.wait_delay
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
            return self.api_error_retry_delay

        delay = self.auth_retry_delays[min(self.auth_failures, len(self.auth_retry_delays) - 1)]
        self.auth_failures += 1
        log(f"Auth failure #{self.auth_failures}, retrying in {delay}s")
        # Keep the loading screen up while the early retries are pending.
        if self.auth_failures >= self.auth_failures_before_message:
            if error.code == 400:  # the token endpoint rejected the refresh token
                self.show_fatal_error("Login expired", "HTTP 400", "New credentials")
            else:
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
                self.rate_limit_base_delay * 2**self.rate_limit_failures,
                self.rate_limit_max_delay,
            )
        else:
            delay = min(
                max(retry_after, self.network_error_retry_delay),
                self.rate_limit_max_delay,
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
        return self.no_credentials_retry_delay

    def handle_wifi_error(self, error: WifiError) -> float:
        assert self.wifi is not None  # only the Wi-Fi raises WifiError
        log(f"Wi-Fi {self.wifi.ssid}: {error}")
        self.show_fatal_error("Wi-Fi error", self.wifi.ssid, str(error))
        return self.wifi.error_retry_delay

    def handle_network_error(self, error: Exception) -> float:
        log(f"Network error: {error}")
        if self.usage is None:
            self.error = ("No network?", str(error)[:20])
        return self.network_error_retry_delay

    def show_fatal_error(self, *lines: str) -> None:
        self.error = lines
        self.fatal = True

    def render_usage(self) -> None:
        # With known usage, only auth, API and Wi-Fi errors set self.error: show them
        # rather than silently freezing on old numbers (the next good fetch clears it).
        if self.error:
            self.oled.show_message(*self.error)
        elif self.usage is not None:
            stale_after = max(self.stale_after, 3 * self.api_request_interval)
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
            time.sleep(self.frame_delay)
            fetch_in -= self.frame_delay
            render_in -= self.frame_delay
