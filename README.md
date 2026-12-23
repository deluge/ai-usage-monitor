# AI Usage Monitor

[![CI](https://github.com/deluge/ai-usage-monitor/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/deluge/ai-usage-monitor/actions/workflows/ci.yml)
[![codecov](https://codecov.io/github/deluge/ai-usage-monitor/branch/main/graph/badge.svg)](https://codecov.io/github/deluge/ai-usage-monitor)

A small desk display for your Claude usage limits: a 1.54" OLED shows your **current** (5-hour) and **weekly** usage with a progress bar and the reset time. It runs on an **ESP32-C3 Super Mini** over Wi-Fi and needs no keyboard, monitor or browser.

![Display preview: loading screen and usage screen](docs/preview.png)

## Setup

1. **Follow the ESP32-C3 guide** [README_ESP32_C3.md](README_ESP32_C3.md) for wiring and installation.
2. **Get the display** (below) and wire it as the guide shows.
3. **Save your Claude login** as `credentials.json` ([how](#get-your-claude-login-credentials)).
4. **Configure** the board in `main.py` ([Configuration](#configuration)).
5. **Log in again on your computer** once the display shows your usage ([why](#log-in-again-on-your-computer)).

## The display

The display is a 1.54" OLED, 128×64, 7-pin SPI (SSD1309 controller; SSD1306 variants work too), plus 7 female-to-female jumper wires.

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

Both devices start with the same login; whoever refreshes the token first makes the other copy invalid. With `expiresAt` set to `0` the board refreshes first, and the `/login` on your computer gives it its own session. You only need fresh credentials again when the display shows `Login expired` or `HTTP 401`, e.g. after the board was off for weeks or you changed your password.

## Configuration

Your own files live in the project folder and are never committed: `main.py` and `credentials.json`.

`main.py` creates the display, the Wi-Fi and the monitor and starts them ([README_ESP32_C3.md](README_ESP32_C3.md), step 6). Every value has a default in its class; pass an argument to change it, e.g. your Wi-Fi, the timezone, `flip=True` or a retry delay like `UsageMonitor(display, wifi, stale_after=900)`. All arguments are listed under [Configuration](README_ESP32_C3.md#configuration) in the guide.

## Troubleshooting

See [README_ESP32_C3.md](README_ESP32_C3.md#troubleshooting) for wiring, network and startup problems.

| Display / log | Likely cause | Fix |
|---|---|---|
| `No credentials` | File missing | Put `credentials.json` on the board ([README_ESP32_C3.md](README_ESP32_C3.md)) |
| `HTTP 403` | `setup-token` used, or request blocked | Use the `claudeAiOauth` login credentials ([see above](#get-your-claude-login-credentials)) |
| `Login expired` / `New credentials`, or `HTTP 401` | Refresh token rejected (log: `Token refresh at …: HTTP 400 … invalid_grant`), or token invalid | Copy fresh credentials: `make esp32-new-credentials` on macOS ([New credentials](README_ESP32_C3.md#new-credentials)) |
| `Token refresh at …: HTTP 404` in the log for every token URL | Anthropic changed the refresh URL | Update `TOKEN_URLS` in `display_usage/api.py` |

## About the project

The display shows `Current 42%` / `Reset 00:30 (0h54)` for the 5-hour window and `Weekly 18%` / `Reset Thu 29.10. 09:00` for the 7-day window, fetched every 2 minutes. The code is in [`display_usage/`](display_usage/); [`3Dprint/`](3Dprint/) has a printable case (see [README_ESP32_C3.md](README_ESP32_C3.md)).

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

The code has to run on MicroPython (the board) and Python 3 (the tests) alike. [`CLAUDE.md`](CLAUDE.md) describes the structure and the coding rules.
