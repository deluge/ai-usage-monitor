"""
Fakes for the MicroPython modules the ESP32 code imports (machine, network, framebuf, ...).

Importing this module puts them into sys.modules, so the ESP32 code can be imported and
tested with CPython. conftest.py imports it before any code; reset() clears their state.
"""

import sys
import time
import types
from typing import Any


MONO_HLSB = "MONO_HLSB"
MONO_VLSB = "MONO_VLSB"
STA_IF = 0
STAT_IDLE = 1000
STAT_CONNECTING = 1001
STAT_WRONG_PASSWORD = 202
STAT_NO_AP_FOUND = 201


def install():
    sys.modules.update(MODULES)
    time.ticks_ms = CLOCK.ticks_ms  # type: ignore[attr-defined]
    time.ticks_diff = CLOCK.ticks_diff  # type: ignore[attr-defined]


def reset():
    CLOCK.ms = 0
    CLOCK.synced = 0
    NETWORK.hostnames.clear()


class FrameBuffer:
    """Monochrome framebuffer storing its pixels in a set of lit (column, row) positions."""

    def __init__(self, buffer, width, height, format=None):
        self.width = width
        self.height = height
        self.pixels = set()
        if format == MONO_HLSB:
            row_bytes = (width + 7) // 8
            for row in range(height):
                for column in range(width):
                    if buffer[row * row_bytes + column // 8] & (0x80 >> (column % 8)):
                        self.pixels.add((column, row))

    def fill(self, color):
        self.pixels = (
            {(column, row) for column in range(self.width) for row in range(self.height)}
            if color
            else set()
        )

    def fill_rect(self, left, top, width, height, color):
        for column in range(left, left + width):
            for row in range(top, top + height):
                self.pixel(column, row, color)

    def rect(self, left, top, width, height, color):
        for column in range(left, left + width):
            self.pixel(column, top, color)
            self.pixel(column, top + height - 1, color)
        for row in range(top, top + height):
            self.pixel(left, row, color)
            self.pixel(left + width - 1, row, color)

    def pixel(self, column, row, color):
        if 0 <= column < self.width and 0 <= row < self.height:
            if color:
                self.pixels.add((column, row))
            else:
                self.pixels.discard((column, row))

    def blit(self, source, left, top, key=-1):
        for source_column, source_row in source.pixels:
            self.pixel(left + source_column, top + source_row, 1)


class SSD1306_SPI(FrameBuffer):
    def __init__(self, width, height, spi, dc, res, cs):
        super().__init__(bytearray(), width, height)
        self.spi, self.dc, self.res, self.cs = spi, dc, res, cs
        self.settings = {}
        self.shown = 0
        self.commands = []
        self.init_display()

    def init_display(self):
        self.commands.append("default init")

    def write_cmd(self, command):
        self.commands.append(command)

    def contrast(self, level):
        self.settings["contrast"] = level

    def rotate(self, flip):
        self.settings["rotate"] = flip

    def show(self):
        self.shown += 1


class Pin:
    def __init__(self, number):
        self.number = number

    def __eq__(self, other):
        return isinstance(other, Pin) and other.number == self.number

    def __repr__(self):
        return f"Pin({self.number})"


class SPI:
    def __init__(self, bus, baudrate, sck, mosi):
        self.bus, self.baudrate, self.sck, self.mosi = bus, baudrate, sck, mosi


class WLAN:
    def __init__(self, interface):
        self.interface = interface
        self.is_active = False
        self.settings = {}
        self.connected = False
        self.state = STAT_IDLE
        self.connect_calls = []
        self.connect_error = None

    def active(self, is_active):
        self.is_active = is_active

    def config(self, **settings):
        self.settings.update(settings)

    def isconnected(self):
        return self.connected

    def status(self):
        return self.state

    def connect(self, ssid, password):
        self.connect_calls.append((ssid, password))
        if self.connect_error:
            raise self.connect_error


class Clock:
    """Stands in for time.ticks_ms() and ntptime.settime()."""

    def __init__(self):
        self.ms = 0
        self.synced = 0

    def ticks_ms(self):
        return self.ms

    def ticks_diff(self, new, old):
        return new - old

    def settime(self):
        self.synced += 1


# Instances of the classes above, so they can't move to the top.
CLOCK = Clock()
NETWORK = types.SimpleNamespace(
    WLAN=WLAN,
    STA_IF=STA_IF,
    STAT_IDLE=STAT_IDLE,
    STAT_CONNECTING=STAT_CONNECTING,
    STAT_WRONG_PASSWORD=STAT_WRONG_PASSWORD,
    STAT_NO_AP_FOUND=STAT_NO_AP_FOUND,
    hostnames=[],
)
NETWORK.hostname = NETWORK.hostnames.append
MODULES: dict[str, Any] = {
    "framebuf": types.SimpleNamespace(
        FrameBuffer=FrameBuffer, MONO_HLSB=MONO_HLSB, MONO_VLSB=MONO_VLSB
    ),
    "machine": types.SimpleNamespace(Pin=Pin, SPI=SPI),
    "ssd1306": types.SimpleNamespace(SSD1306_SPI=SSD1306_SPI),
    "network": NETWORK,
    "ntptime": types.SimpleNamespace(settime=CLOCK.settime),
}


install()
