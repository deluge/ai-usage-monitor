# AI Usage Monitor

[![CI](https://github.com/deluge/ai-usage-monitor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/deluge/ai-usage-monitor/actions/workflows/ci.yml)
[![codecov](https://codecov.io/github/deluge/ai-usage-monitor/branch/main/graph/badge.svg)](https://codecov.io/github/deluge/ai-usage-monitor)

A small desk display for your Claude usage limits: a 1.54" OLED shows your **current** (5-hour) and **weekly** usage with a progress bar and the reset time. It runs on a **Raspberry Pi Zero W** or an **ESP32-C3 Super Mini** and needs no keyboard, monitor or browser.

![Display preview: loading screen and usage screen](docs/preview.png)

## Setup

1. **Choose your board** and follow its guide for wiring and installation:

   | Board | Guide |
   |---|---|
   | Raspberry Pi Zero W / Zero 2 W | [README_RASPBERRY_PI.md](README_RASPBERRY_PI.md) |
   | ESP32-C3 Super Mini | [README_ESP32_C3.md](README_ESP32_C3.md) |
2. **Get the display** (below) and wire it as the guide shows.
3. **Save your Claude login** as `credentials.json` ([how](#get-your-claude-login-credentials)).
4. **Configure** the board in `settings.py` and start it with `main.py` ([Configuration](#configuration)).
5. **Log in again on your computer** once the display shows your usage ([why](#log-in-again-on-your-computer)).

## The display

Both boards use the same module: 1.54" OLED, 128×64, 7-pin SPI (SSD1309 controller; SSD1306 variants work too), plus 7 female-to-female jumper wires.

![1.54" OLED module oled_m154_7p, front and back](docs/displays/oled_m154_7p/display.png)

Wire by the labels printed on your module (`GND`, `VCC`, `SCL`, `SDA`, `RES`, `DC`, `CS`), as the pin order differs between sellers. `VCC` accepts 3.3–5 V. The text color is fixed by the display you buy.

## Get your Claude login credentials

You need [Claude Code](https://claude.com/claude-code) on your computer, logged in with your Claude account (`claude`, then `/login`). A token from `claude setup-token` does **not** work (HTTP 403).

Read the stored credentials:

- **macOS:** `security find-generic-password -s "Claude Code-credentials" -w`
- **Windows:** `%USERPROFILE%\.claude\.credentials.json`
- **Linux:** `cat ~/.claude/.credentials.json`

Save the JSON object (it contains `claudeAiOauth`) as `credentials.json` in the project folder and change the value after `"expiresAt":` to `0`, so the board gets its own login right away. The result looks like `credentials.example.json`.

> [!IMPORTANT]
> These credentials give full access to your Claude account. Never commit or share them; `.gitignore` excludes `credentials.json`.

## Log in again on your computer

Once the display shows your usage, run `/login` once in Claude Code on your computer (not `/logout`, which may revoke the shared session).

## Sharing the login between board and computer

Both devices start with the same login; whoever refreshes the token first makes the other copy invalid. With `expiresAt` set to `0` the board refreshes first, and the `/login` on your computer gives it its own session. You only need fresh credentials again when the display shows `HTTP 401`, e.g. after the board was off for weeks or you changed your password.

## Configuration

Your own files live in the project folder and are never committed: `main.py`, `settings.py` and `credentials.json`.

- **`main.py`** starts the display. Each board guide has the code to paste (step 7).
- **`settings.py`** is required; it imports the defaults from [`display_usage/settings.py`](display_usage/settings.py) and changes what you need; each board guide shows it (step 6), and `display_usage/settings.py` has an example for each setting. Leave out what you don't change.

```python
from display_usage.settings import *  # noqa: F403

TIMEZONE_UTC_OFFSET = 1
TIMEZONE_DST = "eu"
```

The `DISPLAY_*` and `WIFI_*` settings are listed in the board guides; these apply to both boards:

| Setting | Default | Meaning |
|---|---|---|
| `TIMEZONE_UTC_OFFSET` | `None` | Standard (winter) offset from UTC in hours, e.g. `1`, `-5`, `5.5`; `None` uses the system timezone |
| `TIMEZONE_DST` | `None` | Summer time rule: `"eu"`, `"us"` or `None` |
| `API_CREDENTIALS_FILE` | `"credentials.json"` | Where the login is stored |
| `API_TIMEOUT` | `20` | Seconds to wait for an API response |
| `MONITOR_API_REQUEST_INTERVAL` | `120` | Seconds between API requests (don't go too low) |
| `MONITOR_DISPLAY_REFRESH_INTERVAL` | `30` | Seconds between redraws (updates the countdown) |

A misspelled `WIFI_`, `TIMEZONE_`, `DISPLAY_`, `API_` or `MONITOR_` setting, or a `DISPLAY_` setting of the other board, stops the start with a message in the log.

### Fixed values

Retry delays and a few other values can be changed in `settings.py` too, e.g. `STALE_AFTER = 900`:

| Value | Default | Meaning |
|---|---|---|
| `AUTH_RETRY_DELAYS` | `(10, 30, 120, 600)` | Seconds to wait after the 1st, 2nd, ... failed login in a row |
| `AUTH_FAILURES_BEFORE_MESSAGE` | `3` | Failed logins before the display shows `Check token` |
| `API_ERROR_RETRY_DELAY` | `60` | Seconds to wait after another API error |
| `RATE_LIMIT_BASE_DELAY` / `RATE_LIMIT_MAX_DELAY` | `120` / `900` | Wait after a rate limit: doubles from the base up to the maximum |
| `NO_CREDENTIALS_RETRY_DELAY` | `30` | Seconds to wait while `credentials.json` is missing |
| `NETWORK_ERROR_RETRY_DELAY` | `15` | Seconds to wait after a network error |
| `FRAME_DELAY` | `0.5` | Seconds per frame of the loading animation |
| `STALE_AFTER` | `600` | Seconds until the display says how old the usage is |

## Troubleshooting

See the board guides for wiring, network and startup problems.

| Display / log | Likely cause | Fix |
|---|---|---|
| `No credentials` | File missing | Put `credentials.json` on the board (see the board guide) |
| `HTTP 403` | `setup-token` used, or request blocked | Use the `claudeAiOauth` login credentials ([see above](#get-your-claude-login-credentials)) |
| `HTTP 401` | Token invalid or expired | Copy fresh credentials, set `expiresAt` to `0`, restart |
| `Token refresh at …: HTTP 404` in the log | Anthropic changed the refresh URL | Update `TOKEN_URLS` in `display_usage/api.py` |

## About the project

The display shows `Current 42%` / `Reset 00:30 (0h54)` for the 5-hour window and `Weekly 18%` / `Reset Thu 29.10. 09:00` for the 7-day window, fetched every 2 minutes. Both boards run the same code ([`display_usage/`](display_usage/)) with the same font, so they look identical. [`3Dprint/`](3Dprint/) has printable cases for both boards (see the board guides).

It reads the same numbers as `/usage` in Claude Code from the endpoint `https://api.anthropic.com/api/oauth/usage` and refreshes the login token itself.

> [!CAUTION]
> This endpoint is undocumented and this project is not affiliated with Anthropic: it may change or disappear at any time. It only works with Claude subscription plans (Pro/Max), not with API keys.

## Development

Not needed for the boards. With [uv](https://docs.astral.sh/uv/) installed:

```bash
make devinstall   # development tools into .venv
make check        # formatting, lint and types (as in CI)
make tests        # tests, no board needed (ARGS="-k monitor" passes options to pytest)
make coverage     # tests with coverage, fails below 100%
make esp32        # check that the code compiles for MicroPython
```

The code has to run on Python 3 and MicroPython alike. [`CLAUDE.md`](CLAUDE.md) describes the structure and the coding rules.
