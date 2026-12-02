import network
import ntptime

from display_usage.errors import WifiError
from display_usage.utils import log


TYPE_CHECKING = False  # MicroPython has no typing module; mypy treats this as True
if TYPE_CHECKING:
    # MicroPython's time module has these, CPython's (and so its type information) doesn't.
    def ticks_ms() -> int: ...
    def ticks_diff(new: int, old: int) -> int: ...

else:
    from time import ticks_diff, ticks_ms


CLOCK_SYNC_INTERVAL = 6 * 3600 * 1000  # milliseconds; the ESP32's clock drifts
WIFI_ERRORS = {
    network.STAT_WRONG_PASSWORD: "Wrong password",
    network.STAT_NO_AP_FOUND: "Not found",
}


class Wifi:
    def __init__(
        self,
        ssid: str,
        password: str,
        hostname: str = "usage-monitor",
        tx_power: float | None = None,  # dBm; try 8.5 if the ESP32 doesn't connect
        error_retry_delay: float = 15,  # seconds to wait after a Wi-Fi error
        wait_delay: float = 1,  # seconds between checks while connecting
    ) -> None:
        self.ssid = ssid
        self.password = password
        self.error_retry_delay = error_retry_delay
        self.wait_delay = wait_delay
        network.hostname(hostname)
        self.wlan = network.WLAN(network.STA_IF)
        self.wlan.active(True)
        if tx_power is not None:
            self.wlan.config(txpower=tx_power)
        self.last_clock_sync: int | None = None

    def connect(self) -> bool:
        """
        Start connecting if needed and return True once connected and the clock is set.

        Raises WifiError if the last attempt failed for a known reason.
        """
        if self.wlan.isconnected():
            self.sync_clock()
            return True
        status = self.wlan.status()
        if status == network.STAT_CONNECTING:
            return False
        log(f"Connecting to Wi-Fi {self.ssid}")
        try:
            self.wlan.connect(self.ssid, self.password)
        except OSError as error:  # the Wi-Fi driver is still busy
            log(f"Wi-Fi: {error}")
        if status in WIFI_ERRORS:
            raise WifiError(WIFI_ERRORS[status])
        return False

    def sync_clock(self) -> None:
        """Set the clock from the internet on first use and then every few hours."""
        if (
            self.last_clock_sync is not None
            and ticks_diff(ticks_ms(), self.last_clock_sync) < CLOCK_SYNC_INTERVAL
        ):
            return
        ntptime.settime()
        self.last_clock_sync = ticks_ms()
        log("Clock synced.")
