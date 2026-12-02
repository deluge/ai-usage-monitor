from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from json_types import Usage


# 2026-11-24 12:00:00 UTC, the time all tests using freezegun run at.
NOW = 1795521600

USAGE: "Usage" = {"five_hour": {"utilization": 12.0}, "seven_day": {"utilization": 34.0}}
USAGE_WITH_RESETS: "Usage" = {
    "five_hour": {"utilization": 42.0, "resets_at": "2026-11-24T14:30:00+00:00"},
    "seven_day": {"utilization": 87.5, "resets_at": "2026-11-27T09:00:00+00:00"},
}
