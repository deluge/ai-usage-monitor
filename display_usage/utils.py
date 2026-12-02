import os
import sys
import time


try:
    from calendar import timegm
except ImportError:  # MicroPython: its mktime() is UTC and returns an int
    timegm = time.mktime  # type: ignore[assignment]

try:
    from email.utils import parsedate_to_datetime
except ImportError:  # MicroPython: Retry-After only works in seconds there
    parsedate_to_datetime = None  # type: ignore[assignment]

try:
    from os.path import expanduser
except ImportError:  # MicroPython has no os.path and no home folder
    expanduser = None  # type: ignore[assignment]

try:
    from PIL import ImageFont
except ImportError:  # not on the Raspberry Pi
    pass


TYPE_CHECKING = False  # MicroPython has no typing module; mypy treats this as True
if TYPE_CHECKING:
    from types import ModuleType
    from typing import Any

    from json_types import Window

    Font = ImageFont.FreeTypeFont | ImageFont.ImageFont


MICROPYTHON = sys.implementation.name == "micropython"
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
# Some MicroPython ports count seconds from 2000 instead of 1970.
EPOCH_OFFSET = 0 if time.gmtime(0)[0] == 1970 else 946_684_800


def log(message: str) -> None:
    print(message, file=sys.stderr)


def project_dir() -> str:
    """The folder that holds pyproject.toml, main.py, settings.py and credentials.json (Pi)."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def expand_user(path: str) -> str:
    """Expand ~ to the home folder (Pi); the path stays as it is on MicroPython."""
    if expanduser is None:
        return path
    return expanduser(path)


def load_font(
    size: int,
    directory: str,
    names: tuple[str, ...] = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
) -> "Font":
    """The first of the TrueType fonts found in directory (Pi), else PIL's built-in font."""
    for name in names:
        path = directory + name
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def ssd1309_spi_class(driver: "ModuleType", init_sequence: "tuple[int, ...]") -> "Any":
    """
    The SSD1306_SPI class of MicroPython's ssd1306 driver, set up with init_sequence (ESP32).

    Built on first use, as the ssd1306 module only exists on the ESP32.
    """

    class SSD1309_SPI(driver.SSD1306_SPI):  # type: ignore[name-defined]
        def init_display(self) -> None:
            # Called by the driver's constructor, right after the hardware reset.
            for command in init_sequence:
                self.write_cmd(command)
            self.fill(0)
            self.show()

    return SSD1309_SPI


def parse_retry_after(value: str | None) -> int | None:
    """
    Return a Retry-After header (seconds or HTTP date) in seconds from now, or None.

    A date in the past gives a negative number.
    """
    if not value:
        return None
    value = value.strip()
    if value.isdigit():
        return int(value)
    if parsedate_to_datetime is None:
        return None
    try:
        return int(parsedate_to_datetime(value).timestamp() - time.time())
    except (TypeError, ValueError):
        return None


def unix_time() -> int:
    """Seconds since 1970 in UTC, as used by the expiresAt value of the credentials."""
    return int(time.time()) + EPOCH_OFFSET


def parse_reset(iso_timestamp: str | None) -> int | None:
    """Turn "2025-10-29T09:00:00.123456+00:00" into seconds (UTC, same epoch as time.time())."""
    if not iso_timestamp:
        return None
    date, clock = iso_timestamp.split("T")
    year, month, day = (int(part) for part in date.split("-"))
    seconds = timegm(
        (year, month, day, int(clock[0:2]), int(clock[3:5]), int(clock[6:8]), 0, 0)
    )
    zone = clock[8:]
    sign_position = max(zone.find("+"), zone.find("-"))
    if sign_position >= 0:
        sign = -1 if zone[sign_position] == "-" else 1
        hours = int(zone[sign_position + 1 : sign_position + 3])
        minutes = int(zone[sign_position + 4 : sign_position + 6])
        seconds -= sign * (hours * 3600 + minutes * 60)
    return seconds


def sunday_of_month(year: int, month: int, week: int) -> int:
    """Day of the month of the given Sunday: week 1 is the first, -1 the last."""
    if week > 0:
        first_weekday = time.gmtime(timegm((year, month, 1, 0, 0, 0, 0, 0)))[6]
        return 1 + (6 - first_weekday) % 7 + 7 * (week - 1)
    next_month = timegm((year + month // 12, month % 12 + 1, 1, 0, 0, 0, 0, 0))
    last_day = time.gmtime(next_month - 86400)
    return last_day[2] - (last_day[6] + 1) % 7


def read_window(window: "Window | None") -> tuple[float | None, int | None]:
    """
    Return (utilization, reset time) of a usage window ("five_hour", "seven_day").

    Once its reset time has passed, the window is empty until the next fetch
    brings the new one: the old utilization no longer applies.
    """
    window = window or {}
    reset_at = parse_reset(window.get("resets_at"))
    if reset_at is not None and reset_at <= time.time():
        return 0.0, None
    return window.get("utilization"), reset_at


def format_reset_current(reset_at: int | None, timezone: "Timezone") -> str:
    if reset_at is None:
        return "Reset: --"
    local = timezone.localtime(reset_at)
    minutes = max(0, int(reset_at - time.time()) // 60)
    return f"Reset {local[3]:02d}:{local[4]:02d} ({minutes // 60}h{minutes % 60:02d})"


def format_reset_weekly(reset_at: int | None, timezone: "Timezone") -> str:
    if reset_at is None:
        return "Reset: --"
    local = timezone.localtime(reset_at)
    weekday, day, month = WEEKDAYS[local[6]], local[2], local[1]
    return f"Reset {weekday} {day:02d}.{month:02d}. {local[3]:02d}:{local[4]:02d}"


def format_updated_at(updated_at: float, timezone: "Timezone") -> str:
    """Shown instead of the weekly reset while no new data arrives (see the log for why)."""
    local = timezone.localtime(int(updated_at))
    return f"Data from {WEEKDAYS[local[6]]} {local[3]:02d}:{local[4]:02d}"


class Timezone:
    """
    Converts UTC seconds to local time.

    Without a utc_offset it uses the system's timezone, which is right on the Pi.
    The ESP32 has no timezone database (its system time is UTC), so set utc_offset
    and the summer time rule there.
    """

    def __init__(self, utc_offset: float | None = None, dst: str | None = None) -> None:
        if dst not in (None, "eu", "us"):
            raise ValueError("dst must be None, 'eu' or 'us'")
        self.utc_offset = None if utc_offset is None else int(utc_offset * 3600)
        self.dst = dst

    def localtime(self, seconds: float) -> time.struct_time:
        if self.utc_offset is None:
            return time.localtime(seconds)
        return time.gmtime(seconds + self.offset(seconds))

    def offset(self, seconds: float) -> int:
        """Seconds to add to UTC; only used with a utc_offset."""
        utc_offset = self.utc_offset or 0
        if self.dst and self.is_summer_time(seconds, utc_offset):
            return utc_offset + 3600
        return utc_offset

    def is_summer_time(self, seconds: float, utc_offset: int) -> bool:
        year = time.gmtime(seconds)[0]
        if self.dst == "eu":
            # Last Sunday in March to last Sunday in October, 01:00 UTC.
            start = timegm((year, 3, sunday_of_month(year, 3, -1), 1, 0, 0, 0, 0))
            end = timegm((year, 10, sunday_of_month(year, 10, -1), 1, 0, 0, 0, 0))
        else:
            # Second Sunday in March, 02:00 local, to first Sunday in November, 02:00 local.
            start = timegm((year, 3, sunday_of_month(year, 3, 2), 2, 0, 0, 0, 0))
            end = timegm((year, 11, sunday_of_month(year, 11, 1), 1, 0, 0, 0, 0))
            start, end = start - utc_offset, end - utc_offset
        return start <= seconds < end
