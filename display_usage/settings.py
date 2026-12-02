"""
Default settings of the monitor.

Your own settings.py next to main.py imports them and changes what you need:

    from display_usage.settings import *  # noqa: F403

    WIFI_SSID = "my-wifi-name"
    WIFI_PASSWORD = "my-wifi-password"
    TIMEZONE_UTC_OFFSET = 1
    TIMEZONE_DST = "eu"
    STALE_AFTER = 900

A misspelled WIFI_, TIMEZONE_, DISPLAY_, API_ or MONITOR_ name stops the start with an error.
"""

# Required on the ESP32: your Wi-Fi (2.4 GHz).
WIFI_SSID = ""
WIFI_PASSWORD = ""
WIFI_HOSTNAME = "usage-monitor"
WIFI_TX_POWER: "float | None" = None  # dBm; try 8.5 if the ESP32 doesn't connect

# Standard (winter) offset in hours, e.g. 1 for Central Europe; None uses the system timezone,
# which the ESP32 doesn't have. Summer time rule: "eu", "us" or None.
TIMEZONE_UTC_OFFSET: "float | None" = None
TIMEZONE_DST: "str | None" = None

# None keeps the board's default (see the board guides).
DISPLAY_CONTRAST: "int | None" = None
DISPLAY_GPIO_DATA_COMMAND: "int | None" = None
DISPLAY_GPIO_RESET: "int | None" = None
DISPLAY_BUS_SPEED_HZ: "int | None" = None
# Raspberry Pi only; DISPLAY_ROTATE = 2 turns the picture upside down.
DISPLAY_CONTROLLER: "str | None" = None
DISPLAY_ROTATE: "int | None" = None
DISPLAY_SPI_PORT: "int | None" = None
DISPLAY_SPI_DEVICE: "int | None" = None
# ESP32 only; DISPLAY_FLIP = True turns the picture upside down.
DISPLAY_FLIP: "bool | None" = None
DISPLAY_GPIO_CLOCK: "int | None" = None
DISPLAY_GPIO_DATA: "int | None" = None
DISPLAY_GPIO_CHIP_SELECT: "int | None" = None
DISPLAY_SPI_BUS: "int | None" = None

# luma.oled's init sequence: MicroPython's ssd1306 driver also sends 0xAD 0x30 (SSD1306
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

# Raspberry Pi: the controllers DISPLAY_CONTROLLER can name, and the TrueType font folder.
PI_CONTROLLERS = ("ssd1306", "ssd1309")
FONT_DIRECTORY = "/usr/share/fonts/truetype/dejavu/"

API_CREDENTIALS_FILE = "credentials.json"
API_TIMEOUT = 20  # seconds

MONITOR_API_REQUEST_INTERVAL = 120
MONITOR_DISPLAY_REFRESH_INTERVAL = 30

# Seconds after the 1st, 2nd, ... auth failure in a row (the last one repeats); a retry
# can cost three requests (usage, token refresh, usage), so stay clear of rate limits.
AUTH_RETRY_DELAYS = (10, 30, 120, 600)
# Show "Check token" on the display from this many consecutive auth failures on.
AUTH_FAILURES_BEFORE_MESSAGE = 3
API_ERROR_RETRY_DELAY = 60
RATE_LIMIT_BASE_DELAY = 120
RATE_LIMIT_MAX_DELAY = 900
NO_CREDENTIALS_RETRY_DELAY = 30
NETWORK_ERROR_RETRY_DELAY = 15
WIFI_ERROR_RETRY_DELAY = 15
WIFI_WAIT_DELAY = 1
FRAME_DELAY = 0.5  # speed of the loading animation
STALE_AFTER = 600
