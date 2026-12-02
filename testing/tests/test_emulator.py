import os

import pytest
from freezegun import freeze_time

from desktop import emulator as emulator_module
from desktop.emulator import DISPLAYS, LIT, STATUS_DOT, OledM1547pEmulator, create_monitor
from display_usage.api import ClaudeApi
from display_usage.utils import project_dir
from testing.fakes.data import NOW, USAGE_WITH_RESETS
from testing.fakes.project import PROJECT_SETTINGS


def lit_pixels(emulator, kind=LIT):
    return {
        (i % emulator.WIDTH, i // emulator.WIDTH)
        for i, value in enumerate(emulator.pixels)
        if value == kind
    }


class TestOledM1547pEmulator:
    def test_init_starts_blank_with_the_esp32_fonts(self, emulator, esp32_oled):
        assert emulator.pixels == bytearray(128 * 64)
        assert emulator.timezone.utc_offset is None
        for name in ("font", "font_small"):
            assert emulator.textlength("Current", getattr(emulator, name)) == (
                esp32_oled.textlength("Current", getattr(esp32_oled, name))
            )

    @freeze_time("2026-11-24 12:00:00")
    @pytest.mark.parametrize(
        "method, args",
        [
            ("show_loading", (1,)),
            ("show_loading", (3,)),
            ("show_message", ("No credentials", "", "credentials_desktop.json")),
            ("show_message", ("Ünknown çhars", "~{|}")),
            ("show_usage", (USAGE_WITH_RESETS,)),
            ("show_usage", (USAGE_WITH_RESETS, NOW - 3600)),
            ("show_usage", ({"five_hour": {"utilization": 100}},)),
        ],
    )
    def test_screens_match_the_esp32_pixel_for_pixel(self, emulator, esp32_oled, method, args):
        getattr(emulator, method)(*args)
        getattr(esp32_oled, method)(*args)

        assert lit_pixels(emulator) == esp32_oled.device.pixels
        assert lit_pixels(emulator)

    def test_show_passes_a_snapshot(self, emulator, shown_frames):
        emulator.rectangle(0, 0, 0, 0, fill=True)
        emulator.show()
        emulator.clear()

        assert shown_frames == [bytes([1]) + bytes(128 * 64 - 1)]

    def test_show_without_callback_draws_nothing(self):
        emulator = OledM1547pEmulator()
        emulator.show_loading()

        assert lit_pixels(emulator)

    def test_clear_blanks_the_pixels(self, emulator):
        emulator.show_loading()

        emulator.clear()

        assert not lit_pixels(emulator)

    @pytest.mark.parametrize(
        "fill, expected",
        [
            (
                False,
                {
                    (10, 20),
                    (11, 20),
                    (12, 20),
                    (10, 21),
                    (12, 21),
                    (10, 22),
                    (11, 22),
                    (12, 22),
                },
            ),
            (True, {(column, row) for column in (10, 11, 12) for row in (20, 21, 22)}),
        ],
    )
    def test_rectangle_includes_both_corners(self, emulator, fill, expected):
        emulator.rectangle(10.7, 20.2, 12.9, 22.0, fill=fill)

        assert lit_pixels(emulator) == expected

    def test_pixels_outside_the_screen_are_clipped(self, emulator):
        emulator.rectangle(-5, -5, 200, 100, fill=True)
        emulator.text(120, 58, "Weekly", emulator.font)

        assert len(emulator.pixels) == 128 * 64
        assert sum(emulator.pixels) == 128 * 64


@freeze_time("2026-11-24 12:00:00")
class TestSessionDot:
    def test_dot_follows_the_current_reset_text(self, emulator):
        emulator.show_usage(USAGE_WITH_RESETS)

        reset_right = emulator.textlength("Reset 14:30 (2h30)", emulator.font_small)
        dot = lit_pixels(emulator, STATUS_DOT)
        assert len(dot) == 21
        assert min(column for column, _ in dot) == reset_right + 4
        assert max(column for column, _ in dot) == reset_right + 8
        assert {row for _, row in dot} == {18, 19, 20, 21, 22}

    def test_dot_follows_an_unknown_reset(self, emulator):
        emulator.show_usage({})

        reset_right = emulator.textlength("Reset: --", emulator.font_small)
        assert min(column for column, _ in lit_pixels(emulator, STATUS_DOT)) == reset_right + 4

    @pytest.mark.parametrize(
        "method, args", [("show_loading", ()), ("show_message", ("Rate limited",))]
    )
    def test_other_screens_have_no_dot(self, emulator, method, args):
        getattr(emulator, method)(*args)

        assert not lit_pixels(emulator, STATUS_DOT)


class TestCreateMonitor:
    def test_settings_build_the_monitor(self, monkeypatch, tmp_path, shown_frames):
        monkeypatch.chdir(tmp_path)
        for name, value in [
            ("TIMEZONE_UTC_OFFSET", 1),
            ("TIMEZONE_DST", "eu"),
            ("API_TIMEOUT", 5),
            ("MONITOR_API_REQUEST_INTERVAL", 300),
            ("MONITOR_DISPLAY_REFRESH_INTERVAL", 10),
        ]:
            monkeypatch.setattr(PROJECT_SETTINGS, name, value)

        monitor = create_monitor(OledM1547pEmulator, shown_frames.append)

        assert os.getcwd() == project_dir()
        assert isinstance(monitor.api, ClaudeApi)
        assert (monitor.api.credentials_file, monitor.api.timeout) == (
            "credentials_desktop.json",
            5,
        )
        assert monitor.wifi is None
        assert isinstance(monitor.oled, OledM1547pEmulator)
        assert monitor.oled.on_show == shown_frames.append
        assert (monitor.oled.timezone.utc_offset, monitor.oled.timezone.dst) == (3600, "eu")
        assert (monitor.api_request_interval, monitor.display_refresh_interval) == (300, 10)

    def test_board_settings_are_ignored(self, monkeypatch, tmp_path, shown_frames):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setattr(PROJECT_SETTINGS, "WIFI_SSID", "Home")
        monkeypatch.setattr(PROJECT_SETTINGS, "DISPLAY_FLIP", True)

        monitor = create_monitor(OledM1547pEmulator, shown_frames.append)

        assert monitor.wifi is None


class TestDisplays:
    def test_emulator_reads_the_project_settings(self):
        assert emulator_module.settings is PROJECT_SETTINGS

    def test_every_display_has_a_name_and_the_board_size(self):
        assert DISPLAYS == (OledM1547pEmulator,)
        for display_class in DISPLAYS:
            assert display_class.NAME
            assert (display_class.WIDTH, display_class.HEIGHT) == (128, 64)
