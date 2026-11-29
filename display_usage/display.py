from display_usage.utils import (
    Timezone,
    format_reset_current,
    format_reset_weekly,
    format_updated_at,
    read_window,
)


TYPE_CHECKING = False  # MicroPython has no typing module; mypy treats this as True
if TYPE_CHECKING:
    from typing import Any

    from display_usage.json_types import Usage


class BaseDisplay:
    """Screen layout for a 128×64 display, drawn with a few primitives.

    Subclasses (display_usage/pizerow/, display_usage/esp32/) set up the hardware and fonts
    (self.font, self.font_small) and implement clear(), show(), text(), textlength()
    and rectangle(). Coordinates work like PIL: text() takes the top left corner and
    rectangle() includes both end points.
    """

    WIDTH = 128
    HEIGHT = 64
    FONT_SIZE = 11
    SMALL_FONT_SIZE = 10
    LINE_HEIGHT = 14
    BAR_LEFT = 52  # leaves room for the "Current" / "Weekly" label
    BAR_HEIGHT = 7

    # Fonts of the subclass, handed back to text() and textlength().
    font: "Any"
    font_small: "Any"

    def __init__(self, timezone: Timezone | None = None) -> None:
        self.timezone = timezone or Timezone()

    def clear(self) -> None:
        raise NotImplementedError

    def show(self) -> None:
        raise NotImplementedError

    def text(self, x: float, y: float, text: str, font: "Any") -> None:
        raise NotImplementedError

    def textlength(self, text: str, font: "Any") -> float:
        raise NotImplementedError

    def rectangle(
        self, left: float, top: float, right: float, bottom: float, fill: bool = False
    ) -> None:
        raise NotImplementedError

    def show_message(self, *lines: str) -> None:
        self.clear()
        for i, line in enumerate(lines):
            self.text(0, i * self.LINE_HEIGHT, line, self.font)
        self.show()

    def show_loading(self, dots: int = 3) -> None:
        self.clear()
        self.text(0, 26, "Loading" + "." * dots, self.font)
        self.show()

    def show_usage(self, usage: "Usage", updated_at: float | None = None) -> None:
        """Draw the usage; pass updated_at (seconds) to show that the data is old."""
        current_percent, current_reset_at = read_window(usage.get("five_hour"))
        weekly_percent, weekly_reset_at = read_window(usage.get("seven_day"))
        current_reset = format_reset_current(current_reset_at, self.timezone)
        if updated_at is None:
            weekly_reset = format_reset_weekly(weekly_reset_at, self.timezone)
        else:
            weekly_reset = format_updated_at(updated_at, self.timezone)
        self.clear()
        self._draw_block(0, "Current", current_percent, current_reset)
        self.rectangle(0, 31, self.WIDTH - 1, 31, fill=True)
        self._draw_block(34, "Weekly", weekly_percent, weekly_reset)
        self.show()

    def _draw_block(self, top: int, label: str, percent: float | None, reset_text: str) -> None:
        """Draw "label [bar] xx%" with the reset time in the line below."""
        percent = max(0.0, min(100.0, percent or 0.0))
        percent_text = f"{percent:.0f}%"
        percent_left = self.WIDTH - self.textlength(percent_text, self.font)

        self.text(0, top, label, self.font)
        self._draw_bar(top + 3, right=percent_left - 4, percent=percent)
        self.text(percent_left, top, percent_text, self.font)
        self.text(0, top + self.LINE_HEIGHT, reset_text, self.font_small)

    def _draw_bar(self, top: int, right: float, percent: float) -> None:
        left, bottom = self.BAR_LEFT, top + self.BAR_HEIGHT
        self.rectangle(left, top, right, bottom)
        fill_width = int((right - left - 2) * percent / 100)
        if fill_width > 0:
            self.rectangle(left + 1, top + 1, left + 1 + fill_width, bottom - 1, fill=True)
