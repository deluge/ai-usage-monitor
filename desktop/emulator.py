"""
Displays emulated on the desktop: the same screens as on the boards, as a pixel buffer.

desktop/app.py shows the pixels in a window; this module has no macOS dependency.
"""

import os
from collections.abc import Callable
from typing import TYPE_CHECKING

from display_usage import dejavu_sans_10, dejavu_sans_11
from display_usage.api import ClaudeApi
from display_usage.display import BaseDisplay
from display_usage.errors import SettingsError
from display_usage.font import BitmapFont
from display_usage.monitor import UsageMonitor
from display_usage.utils import Timezone, project_dir


if TYPE_CHECKING:
    from display_usage import settings
else:
    try:
        import settings  # your settings.py in the project folder
    except ImportError:
        raise SettingsError("settings.py is missing in the project folder (see README.md)")

LIT = 1
STATUS_DOT = 2  # the Claude session dot, colored by desktop/app.py
# The round 5×5 dot: (first column, width) of each row.
DOT_ROWS = ((1, 3), (0, 5), (0, 5), (0, 5), (1, 3))
DOT_GAP = 4  # between the current reset text and the dot


def create_monitor(
    display_class: "type[OledM1547pEmulator]", on_show: Callable[[bytes], None]
) -> UsageMonitor:
    """
    The monitor for an emulated display, with its own credentials file.

    The WIFI_* and DISPLAY_* settings belong to the board and are ignored here.
    """
    os.chdir(project_dir())
    api = ClaudeApi(
        credentials_file=settings.DESKTOP_CREDENTIALS_FILE, timeout=settings.API_TIMEOUT
    )
    timezone = Timezone(utc_offset=settings.TIMEZONE_UTC_OFFSET, dst=settings.TIMEZONE_DST)
    return UsageMonitor(
        api=api,
        oled=display_class(timezone=timezone, on_show=on_show),
        api_request_interval=settings.MONITOR_API_REQUEST_INTERVAL,
        display_refresh_interval=settings.MONITOR_DISPLAY_REFRESH_INTERVAL,
    )


class OledM1547pEmulator(BaseDisplay):
    """
    The 1.54" 128×64 SSD1309 OLED, drawn pixel for pixel like OledM1547pEsp32.

    pixels holds one byte per pixel (LIT or STATUS_DOT), row by row; show() passes a copy
    to on_show. The usage screen gets the session dot after the current reset time.
    """

    NAME = '1.54" OLED 128×64 (SSD1309)'

    def __init__(
        self,
        timezone: Timezone | None = None,
        on_show: Callable[[bytes], None] | None = None,
    ) -> None:
        super().__init__(timezone)
        self.on_show = on_show
        self.pixels = bytearray(self.WIDTH * self.HEIGHT)
        self.font = BitmapFont(dejavu_sans_11)
        self.font_small = BitmapFont(dejavu_sans_10)

    def clear(self) -> None:
        self.pixels = bytearray(self.WIDTH * self.HEIGHT)

    def show(self) -> None:
        if self.on_show is not None:
            self.on_show(bytes(self.pixels))

    def pixel(self, column: int, row: int, value: int = LIT) -> None:
        if 0 <= column < self.WIDTH and 0 <= row < self.HEIGHT:
            self.pixels[row * self.WIDTH + column] = value

    def draw_block(self, top: int, label: str, percent: float | None, reset_text: str) -> None:
        super().draw_block(top, label, percent, reset_text)
        if label == "Current":
            left = int(self.textlength(reset_text, self.font_small)) + DOT_GAP
            self.draw_dot(left, top + self.LINE_HEIGHT + 4)

    def draw_dot(self, left: int, top: int) -> None:
        for row, (first_column, width) in enumerate(DOT_ROWS):
            for column in range(first_column, first_column + width):
                self.pixel(left + column, top + row, STATUS_DOT)

    def text(self, left: float, top: float, text: str, font: BitmapFont) -> None:
        left, top = int(left), int(top)
        for i, char in enumerate(text):
            _, x_offset, y_offset, width, height, start = font.glyph(char)
            row_bytes = (width + 7) // 8  # MONO_HLSB, see tools/make_esp32_fonts.py
            for row in range(height):
                for column in range(width):
                    bits = font.data[start + row * row_bytes + column // 8]
                    if bits & (0x80 >> (column % 8)):
                        self.pixel(left + x_offset + column, top + y_offset + row)
            left += font.advance(text, i)

    def textlength(self, text: str, font: BitmapFont) -> int:
        return font.textlength(text)

    def rectangle(
        self, left: float, top: float, right: float, bottom: float, fill: bool = False
    ) -> None:
        left, top, right, bottom = int(left), int(top), int(right), int(bottom)
        for row in range(top, bottom + 1):
            for column in range(left, right + 1):
                if fill or row in (top, bottom) or column in (left, right):
                    self.pixel(column, row)


# The displays the app offers at the start.
DISPLAYS = (OledM1547pEmulator,)
