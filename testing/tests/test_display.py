import pytest
from freezegun import freeze_time

from display_usage import display as display_module
from display_usage.display import BaseDisplay, OledM1547pEsp32
from display_usage.utils import Timezone
from testing.fakes.data import NOW, USAGE_WITH_RESETS
from testing.fakes.display import PrimitivesDisplay
from testing.fakes.micropython import Pin


USAGE = USAGE_WITH_RESETS


def bar_fill(screen, top):
    # Right edge of the filled part of the bar starting at top, or None if it is empty.
    for _, rect_top, right, _, fill in screen.rectangles():
        if fill and rect_top == top + 1:
            return right
    return None


def pixels_in(oled, left, top, right, bottom):
    return {
        (column, row)
        for column, row in oled.device.pixels
        if left <= column <= right and top <= row <= bottom
    }


class TestBaseDisplay:
    def test_init_without_timezone_uses_system_timezone(self):
        assert BaseDisplay().timezone.utc_offset is None

    def test_init_keeps_timezone(self):
        timezone = Timezone(1)

        assert BaseDisplay(timezone).timezone is timezone

    @pytest.mark.parametrize(
        "method, args",
        [
            ("clear", ()),
            ("show", ()),
            ("text", (0, 0, "x", None)),
            ("textlength", ("x", None)),
            ("rectangle", (0, 0, 1, 1)),
        ],
    )
    def test_primitives_raise_not_implemented(self, method, args):
        with pytest.raises(NotImplementedError):
            getattr(BaseDisplay(), method)(*args)

    def test_show_message_draws_one_line_each(self, screen):
        screen.show_message("First", "Second")

        assert screen.calls == [
            ("clear",),
            ("text", 0, 0, "First", "font"),
            ("text", 0, 14, "Second", "font"),
            ("show",),
        ]

    @pytest.mark.parametrize("dots, text", [(1, "Loading."), (3, "Loading...")])
    def test_show_loading_draws_dots(self, screen, dots, text):
        screen.show_loading(dots)

        assert screen.calls == [("clear",), ("text", 0, 26, text, "font"), ("show",)]

    def test_show_loading_defaults_to_three_dots(self, screen):
        screen.show_loading()

        assert screen.texts() == ["Loading..."]


@freeze_time("2026-11-24 12:00:00")
class TestShowUsage:
    def test_layout_draws_both_blocks(self, screen):
        screen.show_usage(USAGE)

        assert screen.calls[0] == ("clear",)
        assert screen.calls[-1] == ("show",)
        # "42%" is 18 px wide: it starts at 110 and the bar ends 4 px before it.
        # The bar is 52 px wide inside, 42% of it fills 21 px.
        assert screen.calls[1:-1] == [
            ("text", 0, 0, "Current", "font"),
            ("rectangle", 52, 3, 106, 10, False),
            ("rectangle", 53, 4, 53 + 21, 9, True),
            ("text", 110, 0, "42%", "font"),
            ("text", 0, 14, "Reset 14:30 (2h30)", "small"),
            ("rectangle", 0, 31, 127, 31, True),
            ("text", 0, 34, "Weekly", "font"),
            ("rectangle", 52, 37, 106, 44, False),
            ("rectangle", 53, 38, 53 + 45, 43, True),
            ("text", 110, 34, "88%", "font"),
            ("text", 0, 48, "Reset Fri 27.11. 09:00", "small"),
        ]

    def test_reset_times_use_timezone(self):
        screen = PrimitivesDisplay(Timezone(1))

        screen.show_usage(USAGE)

        assert "Reset 15:30 (2h30)" in screen.texts()
        assert "Reset Fri 27.11. 10:00" in screen.texts()

    @pytest.mark.parametrize(
        "utilization, text, fill",
        [(0, "0%", None), (None, "0%", None), (100, "100%", 53 + 46), (250, "100%", 53 + 46)],
    )
    def test_utilization_is_clamped(self, screen, utilization, text, fill):
        screen.show_usage({"five_hour": {"utilization": utilization}})

        assert screen.texts()[1] == text
        assert bar_fill(screen, 3) == fill

    def test_expired_window_is_empty(self, screen):
        screen.show_usage(
            {"five_hour": {"utilization": 90, "resets_at": "2026-11-24T11:59:00+00:00"}}
        )

        assert screen.texts()[:3] == ["Current", "0%", "Reset: --"]
        assert bar_fill(screen, 3) is None

    def test_old_data_replaces_weekly_reset(self, screen):
        updated_at = NOW - 3600

        screen.show_usage(USAGE, updated_at=updated_at)

        assert screen.texts()[-1] == "Data from Tue 11:00"
        assert "Reset Fri 27.11. 09:00" not in screen.texts()
        assert "Reset 14:30 (2h30)" in screen.texts()

    def test_old_data_uses_timezone(self):
        screen = PrimitivesDisplay(Timezone(1))

        screen.show_usage(USAGE, updated_at=NOW - 3600)

        assert screen.texts()[-1] == "Data from Tue 12:00"

    def test_missing_data_shows_placeholders(self, screen):
        screen.show_usage({"five_hour": None})

        assert screen.texts() == ["Current", "0%", "Reset: --", "Weekly", "0%", "Reset: --"]


class TestOledM1547pEsp32:
    def test_init_sets_up_spi_and_pins(self, esp32_oled):
        device = esp32_oled.device
        assert (device.width, device.height) == (128, 64)
        assert (device.spi.bus, device.spi.baudrate) == (1, 8_000_000)
        assert (device.spi.sck, device.spi.mosi) == (Pin(6), Pin(7))
        assert (device.dc, device.res, device.cs) == (Pin(5), Pin(4), Pin(10))
        assert device.settings == {"contrast": 200, "rotate": False}
        assert esp32_oled.timezone.utc_offset is None

    def test_init_sends_ssd1309_sequence(self):
        device = OledM1547pEsp32().device

        assert device.commands == list(display_module.SSD1309_INIT)
        assert 0xAD not in device.commands  # SSD1306 IREF command causes streaks on an SSD1309
        assert device.pixels == set()
        assert device.shown == 1

    def test_other_init_sequence_is_sent(self):
        device = OledM1547pEsp32(init_sequence=(0xAE, 0xAF)).device

        assert device.commands == [0xAE, 0xAF]

    def test_missing_driver_raises_import_error(self, monkeypatch):
        error = ImportError("no module named 'ssd1306'")
        monkeypatch.setattr(display_module, "ESP32_IMPORT_ERROR", error)

        with pytest.raises(ImportError, match="ssd1306"):
            OledM1547pEsp32()

    def test_init_passes_options(self):
        timezone = Timezone(1, dst="eu")

        oled = OledM1547pEsp32(timezone=timezone, contrast=50, flip=True)

        assert oled.timezone is timezone
        assert oled.device.settings == {"contrast": 50, "rotate": True}

    def test_small_font_is_narrower(self, esp32_oled):
        font, font_small = esp32_oled.font, esp32_oled.font_small

        assert esp32_oled.textlength("Current", font) > esp32_oled.textlength(
            "Current", font_small
        )

    def test_clear_and_show_empty_the_screen(self, esp32_oled):
        esp32_oled.rectangle(0, 0, 9, 9, fill=True)

        esp32_oled.clear()
        esp32_oled.show()

        assert esp32_oled.device.pixels == set()
        assert esp32_oled.device.shown == 1

    def test_rectangle_draws_outline_or_filled(self, esp32_oled):
        esp32_oled.rectangle(10, 10, 19, 14)
        esp32_oled.rectangle(30, 10, 39, 14, fill=True)

        assert len(pixels_in(esp32_oled, 10, 10, 19, 14)) == 2 * 10 + 2 * 3
        assert len(pixels_in(esp32_oled, 30, 10, 39, 14)) == 10 * 5

    def test_text_stays_within_textlength(self, esp32_oled):
        esp32_oled.text(0, 0, "Hi", esp32_oled.font)

        assert esp32_oled.device.pixels
        rightmost = max(column for column, _ in esp32_oled.device.pixels)
        assert rightmost < esp32_oled.textlength("Hi", esp32_oled.font)

    def test_show_message_draws_lines(self, esp32_oled):
        esp32_oled.show_message("First", "", "Third")

        assert pixels_in(esp32_oled, 0, 0, 127, 13)
        assert not pixels_in(esp32_oled, 0, 14, 127, 27)
        assert pixels_in(esp32_oled, 0, 28, 127, 41)
        assert esp32_oled.device.shown == 1

    @freeze_time("2026-11-24 12:00:00")
    def test_show_usage_draws_both_blocks_and_divider(self, esp32_oled):
        esp32_oled.show_usage(USAGE)

        assert len(pixels_in(esp32_oled, 0, 31, 127, 31)) == 128
        assert pixels_in(esp32_oled, 0, 0, 127, 30)
        assert pixels_in(esp32_oled, 0, 32, 127, 63)
        assert esp32_oled.device.shown == 1
