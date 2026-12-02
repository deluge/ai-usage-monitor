from display_usage.utils import (
    Timezone,
    format_reset_current,
    format_reset_weekly,
    format_updated_at,
    read_window,
    ssd1309_spi_class,
)


# The ESP32's driver modules are missing on CPython; the error is raised by OledM1547pEsp32().
ESP32_IMPORT_ERROR: ImportError | None = None
try:
    import ssd1306
    from machine import SPI, Pin

    from display_usage import dejavu_sans_10, dejavu_sans_11
    from display_usage.font import BitmapFont
except ImportError as error:
    ESP32_IMPORT_ERROR = error

TYPE_CHECKING = False  # MicroPython has no typing module; mypy treats this as True
if TYPE_CHECKING:
    from typing import Any

    from json_types import Usage

# The SSD1309 init sequence: MicroPython's ssd1306 driver also sends 0xAD 0x30 (SSD1306
# internal IREF), which makes an SSD1309 show grey vertical streaks below lit pixels.
SSD1309_INIT = (
    0xAE,  # display off
    0xD5, 0x80,  # clock divide ratio / oscillator frequency
    0xA8, 0x3F,  # multiplex ratio: 64 rows
    0xD3, 0x00,  # display offset
    0x40,  # start line 0
    0x8D, 0x14,  # charge pump on (ignored by the SSD1309)
    0x20, 0x00,  # horizontal addressing mode
    0xA1,  # segment remap
    0xC8,  # COM scan direction: remapped
    0xDA, 0x12,  # COM pins configuration
    0xD9, 0xF1,  # pre-charge period
    0xDB, 0x40,  # VCOMH deselect level
    0xA4,  # output follows RAM contents
    0xA6,  # not inverted
    0xAF,  # display on
)  # fmt: skip


class BaseDisplay:
    """
    Screen layout for a 128×64 display, drawn with a few primitives.

    Subclasses (OledM1547pEsp32 below) set up the hardware
    and fonts (self.font, self.font_small) and implement clear(), show(), text(),
    textlength() and rectangle(). Coordinates work like PIL: text() takes the top left
    corner and rectangle() includes both end points.
    """

    WIDTH = 128
    HEIGHT = 64
    FONT_SIZE = 11
    SMALL_FONT_SIZE = 10
    LINE_HEIGHT = 14
    BAR_LEFT = 52  # leaves room for the "Current" / "Weekly" label
    BAR_HEIGHT = 7
    font: "Any"
    font_small: "Any"

    def __init__(self, timezone: Timezone | None = None) -> None:
        """Without a timezone the reset times are shown in UTC (the ESP32 has no timezone)."""
        self.timezone = timezone or Timezone()

    def clear(self) -> None:
        raise NotImplementedError

    def show(self) -> None:
        raise NotImplementedError

    def text(self, left: float, top: float, text: str, font: "Any") -> None:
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
        self.draw_block(0, "Current", current_percent, current_reset)
        self.rectangle(0, 31, self.WIDTH - 1, 31, fill=True)
        self.draw_block(34, "Weekly", weekly_percent, weekly_reset)
        self.show()

    def draw_block(self, top: int, label: str, percent: float | None, reset_text: str) -> None:
        """Draw "label [bar] xx%" with the reset time in the line below."""
        percent = max(0.0, min(100.0, percent or 0.0))
        percent_text = f"{percent:.0f}%"
        percent_left = self.WIDTH - self.textlength(percent_text, self.font)

        self.text(0, top, label, self.font)
        self.draw_bar(top + 3, right=percent_left - 4, percent=percent)
        self.text(percent_left, top, percent_text, self.font)
        self.text(0, top + self.LINE_HEIGHT, reset_text, self.font_small)

    def draw_bar(self, top: int, right: float, percent: float) -> None:
        left, bottom = self.BAR_LEFT, top + self.BAR_HEIGHT
        self.rectangle(left, top, right, bottom)
        fill_width = int((right - left - 2) * percent / 100)
        if fill_width > 0:
            self.rectangle(left + 1, top + 1, left + 1 + fill_width, bottom - 1, fill=True)


class OledM1547pEsp32(BaseDisplay):
    """1.54" 7-pin SPI OLED on the ESP32-C3 Super Mini, driven by MicroPython's ssd1306."""

    def __init__(
        self,
        timezone: Timezone | None = None,
        contrast: int = 200,  # 0-255
        flip: bool = False,  # True turns the picture upside down
        gpio_clock: int = 6,
        gpio_data: int = 7,
        gpio_chip_select: int = 10,
        gpio_data_command: int = 5,
        gpio_reset: int = 4,
        spi_bus: int = 1,
        bus_speed_hz: int = 8_000_000,
        init_sequence: "tuple[int, ...]" = SSD1309_INIT,
    ) -> None:
        if ESP32_IMPORT_ERROR:
            raise ESP32_IMPORT_ERROR
        super().__init__(timezone)
        spi = SPI(spi_bus, baudrate=bus_speed_hz, sck=Pin(gpio_clock), mosi=Pin(gpio_data))
        self.device = ssd1309_spi_class(ssd1306, init_sequence)(
            self.WIDTH,
            self.HEIGHT,
            spi,
            dc=Pin(gpio_data_command),
            res=Pin(gpio_reset),
            cs=Pin(gpio_chip_select),
        )
        self.device.contrast(contrast)
        self.device.rotate(flip)
        # DejaVu Sans in both sizes, pre-rendered by tools/make_esp32_fonts.py.
        self.font = BitmapFont(dejavu_sans_11)
        self.font_small = BitmapFont(dejavu_sans_10)

    def clear(self) -> None:
        self.device.fill(0)

    def show(self) -> None:
        self.device.show()

    def text(self, left: float, top: float, text: str, font: "BitmapFont") -> None:
        font.draw(self.device, int(left), int(top), text)

    def textlength(self, text: str, font: "BitmapFont") -> int:
        return font.textlength(text)

    def rectangle(
        self, left: float, top: float, right: float, bottom: float, fill: bool = False
    ) -> None:
        left, top = int(left), int(top)
        width, height = int(right) - left + 1, int(bottom) - top + 1
        if fill:
            self.device.fill_rect(left, top, width, height, 1)
        else:
            self.device.rect(left, top, width, height, 1)
