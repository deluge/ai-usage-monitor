"""
Types of the JSON data: the usage response, the credentials and settings.json.

Only for mypy: the code imports them in an `if TYPE_CHECKING:` block, at runtime the
data are plain dicts (MicroPython has no typing module).
"""

from typing import Any, Literal, NotRequired, TypedDict

# Usage response of /api/oauth/usage. It has more windows (e.g. "seven_day_opus"),
# but only these are shown. A window is null if it doesn't apply to the account.

class Window(TypedDict, total=False):
    utilization: float | None  # percent, 0 to 100
    resets_at: str | None  # "2025-10-29T09:00:00.123456+00:00"

class Usage(TypedDict, total=False):
    five_hour: Window | None
    seven_day: Window | None

# credentials.json, as Claude Code writes it (it has more keys, which are kept).

class OAuth(TypedDict):
    accessToken: str
    refreshToken: str
    expiresAt: NotRequired[int]  # milliseconds since 1970

class Credentials(TypedDict):
    claudeAiOauth: OAuth

# Response of the token endpoints.

class TokenResponse(TypedDict):
    access_token: str
    refresh_token: NotRequired[str]
    expires_in: NotRequired[int]  # seconds

# settings.json: each section holds the keyword arguments of one class.

SectionName = Literal["wifi", "timezone", "display", "api", "monitor"]
Section = dict[str, Any]

class Settings(TypedDict, total=False):
    wifi: Section
    timezone: Section
    display: Section
    api: Section
    monitor: Section
