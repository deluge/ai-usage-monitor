import calendar
import os
from typing import TYPE_CHECKING

import pytest
from freezegun import freeze_time
from PIL import ImageFont

from display_usage import utils
from display_usage.utils import (
    Timezone,
    expand_user,
    format_reset_current,
    format_reset_weekly,
    format_updated_at,
    load_font,
    log,
    parse_reset,
    parse_retry_after,
    project_dir,
    read_window,
    sunday_of_month,
    unix_time,
)
from testing.fakes.data import NOW


if TYPE_CHECKING:
    from json_types import Window


def utc(year, month, day, hour, minute, second):
    return calendar.timegm((year, month, day, hour, minute, second, 0, 0, 0))


class TestLog:
    def test_message_goes_to_stderr(self, capsys):
        log("Hello")

        assert capsys.readouterr().err == "Hello\n"


@freeze_time("2026-11-24 12:00:00")
class TestUnixTime:
    def test_returns_seconds_since_1970(self):
        assert unix_time() == NOW

    def test_2000_epoch_is_converted(self, monkeypatch):
        # Some MicroPython ports count from 2000.
        monkeypatch.setattr(utils, "EPOCH_OFFSET", 946_684_800)
        monkeypatch.setattr(utils.time, "time", lambda: NOW - 946_684_800)

        assert unix_time() == NOW


class TestParseReset:
    @pytest.mark.parametrize("value", [None, ""])
    def test_empty_value_returns_none(self, value):
        assert parse_reset(value) is None

    @pytest.mark.parametrize(
        "value",
        [
            "2026-11-24T17:30:00+00:00",
            "2026-11-24T17:30:00.123456+00:00",
            "2026-11-24T17:30:00Z",
            "2026-11-24T17:30:00",
            "2026-11-24T19:00:00+01:30",
            "2026-11-24T12:30:00.5-05:00",
        ],
    )
    def test_timestamp_formats_return_utc_seconds(self, value):
        assert parse_reset(value) == utc(2026, 11, 24, 17, 30, 0)


class TestSundayOfMonth:
    @pytest.mark.parametrize(
        "year, month, week, day",
        [
            (2026, 3, -1, 29),
            (2026, 10, -1, 25),
            (2026, 3, 2, 8),
            (2026, 11, 1, 1),
            (2026, 2, 1, 1),  # the 1st is a Sunday
            (2026, 12, -1, 27),  # last Sunday of the year (wraps into next January)
            (2027, 3, -1, 28),
        ],
    )
    def test_returns_day_of_month(self, year, month, week, day):
        assert sunday_of_month(year, month, week) == day


class TestTimezone:
    def test_invalid_dst_raises_value_error(self):
        with pytest.raises(ValueError):
            Timezone(1, dst="asia")

    def test_without_offset_uses_system_timezone(self):
        assert Timezone().localtime(NOW)[:6] == (2026, 11, 24, 12, 0, 0)

    def test_fixed_offset_is_added(self):
        timezone = Timezone(5.5)

        assert timezone.localtime(NOW)[:6] == (2026, 11, 24, 17, 30, 0)
        assert timezone.offset(utc(2026, 7, 1, 12, 0, 0)) == 5.5 * 3600

    @pytest.mark.parametrize(
        "moment, offset",
        [
            (utc(2026, 3, 29, 0, 59, 59), 3600),
            (utc(2026, 3, 29, 1, 0, 0), 7200),
            (utc(2026, 7, 1, 12, 0, 0), 7200),
            (utc(2026, 10, 25, 0, 59, 59), 7200),
            (utc(2026, 10, 25, 1, 0, 0), 3600),
        ],
    )
    def test_eu_summer_time(self, moment, offset):
        assert Timezone(1, dst="eu").offset(moment) == offset

    @pytest.mark.parametrize(
        "moment, offset",
        [
            (utc(2026, 3, 8, 6, 59, 59), -5 * 3600),  # 01:59:59 EST
            (utc(2026, 3, 8, 7, 0, 0), -4 * 3600),  # 02:00 EST becomes 03:00 EDT
            (utc(2026, 11, 1, 5, 59, 59), -4 * 3600),  # 01:59:59 EDT
            (utc(2026, 11, 1, 6, 0, 0), -5 * 3600),  # 02:00 EDT becomes 01:00 EST
        ],
    )
    def test_us_summer_time(self, moment, offset):
        assert Timezone(-5, dst="us").offset(moment) == offset

    def test_localtime_with_summer_time(self):
        local = Timezone(1, dst="eu").localtime(utc(2026, 7, 1, 12, 0, 0))

        assert local[:6] == (2026, 7, 1, 14, 0, 0)


@freeze_time("2026-11-24 12:00:00")
class TestFormatResetCurrent:
    def test_unknown_reset_shows_placeholder(self):
        assert format_reset_current(None, Timezone()) == "Reset: --"

    def test_shows_time_and_remaining_time(self):
        reset_at = utc(2026, 11, 24, 14, 5, 30)

        assert format_reset_current(reset_at, Timezone()) == "Reset 14:05 (2h05)"
        assert format_reset_current(reset_at, Timezone(1)) == "Reset 15:05 (2h05)"

    def test_reset_in_the_past_shows_zero(self):
        reset_at = utc(2026, 11, 24, 11, 0, 0)

        assert format_reset_current(reset_at, Timezone()) == "Reset 11:00 (0h00)"


class TestFormatResetWeekly:
    def test_unknown_reset_shows_placeholder(self):
        assert format_reset_weekly(None, Timezone()) == "Reset: --"

    def test_shows_weekday_date_and_time(self):
        reset_at = utc(2026, 11, 27, 9, 5, 0)

        assert format_reset_weekly(reset_at, Timezone()) == "Reset Fri 27.11. 09:05"

    def test_date_changes_with_timezone(self):
        reset_at = utc(2026, 11, 27, 23, 30, 0)

        assert format_reset_weekly(reset_at, Timezone(1)) == "Reset Sat 28.11. 00:30"


class TestFormatUpdatedAt:
    def test_without_offset_uses_system_timezone(self):
        assert (
            format_updated_at(utc(2026, 11, 24, 9, 5, 0), Timezone()) == "Data from Tue 09:05"
        )

    def test_offset_can_change_the_day(self):
        updated_at = utc(2026, 11, 24, 23, 30, 0) + 0.75  # time.time() has fractions

        assert format_updated_at(updated_at, Timezone(1)) == "Data from Wed 00:30"


@freeze_time("2026-11-24 12:00:00")
class TestReadWindow:
    def test_missing_window_is_empty(self):
        assert read_window(None) == (None, None)
        assert read_window({}) == (None, None)

    def test_active_window_returns_utilization_and_reset(self):
        window: Window = {"utilization": 42.0, "resets_at": "2026-11-24T14:30:00+00:00"}

        assert read_window(window) == (42.0, utc(2026, 11, 24, 14, 30, 0))

    def test_without_reset_time_returns_none(self):
        assert read_window({"utilization": 0.0, "resets_at": None}) == (0.0, None)

    @pytest.mark.parametrize("resets_at", ["2026-11-24T12:00:00+00:00", "2026-11-24T09:00:00Z"])
    def test_expired_window_is_empty(self, resets_at):
        assert read_window({"utilization": 87.0, "resets_at": resets_at}) == (0.0, None)


class TestProjectDir:
    def test_contains_pyproject(self):
        assert os.path.isfile(os.path.join(project_dir(), "pyproject.toml"))


class TestExpandUser:
    def test_tilde_becomes_home_folder(self, monkeypatch):
        monkeypatch.setenv("HOME", "/home/pi")

        assert expand_user("~/creds.json") == "/home/pi/creds.json"

    def test_path_stays_without_os_path(self, monkeypatch):
        monkeypatch.setattr(utils, "expanduser", None)

        assert expand_user("~/creds.json") == "~/creds.json"


@freeze_time("2026-11-24 12:00:00")
class TestParseRetryAfter:
    @pytest.mark.parametrize("value", [None, "", "soon"])
    def test_unusable_value_returns_none(self, value):
        assert parse_retry_after(value) is None

    def test_seconds_are_returned(self):
        assert parse_retry_after(" 300 ") == 300

    def test_http_date_returns_seconds_from_now(self):
        assert parse_retry_after("Tue, 24 Nov 2026 12:05:00 GMT") == 300

    def test_http_date_in_the_past_is_negative(self):
        assert parse_retry_after("Tue, 24 Nov 2026 11:00:00 GMT") == -3600

    def test_http_date_is_unusable_on_micropython(self, monkeypatch):
        monkeypatch.setattr(utils, "parsedate_to_datetime", None)

        assert parse_retry_after("Tue, 24 Nov 2026 12:05:00 GMT") is None
        assert parse_retry_after("300") == 300


class TestLoadFont:
    def test_existing_truetype_font_is_loaded(self, monkeypatch, tmp_path):
        font_file = tmp_path / "DejaVuSans-Bold.ttf"
        font_file.touch()
        loaded = []
        monkeypatch.setattr(ImageFont, "truetype", lambda *args: loaded.append(args))

        load_font(11, f"{tmp_path}/")

        assert loaded == [(str(font_file), 11)]

    def test_missing_fonts_fall_back_to_default(self, tmp_path):
        font = load_font(11, f"{tmp_path}/")

        assert isinstance(font, ImageFont.ImageFont | ImageFont.FreeTypeFont)
