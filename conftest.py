import json
import time

import pytest
from luma.core.device import dummy
from luma.core.interface import serial
from luma.oled import device as luma_device

import testing.fakes.micropython  # first: puts the fake MicroPython modules in place
import testing.fakes.project  # first: the default settings, not your settings.py
from desktop.emulator import OledM1547pEmulator
from display_usage import api as api_module
from display_usage import dejavu_sans_11
from display_usage import monitor as monitor_module
from display_usage.api import ClaudeApi
from display_usage.display import OledM1547pEsp32, OledM1547pPizeroW
from display_usage.font import BitmapFont
from display_usage.wifi import Wifi
from testing.fakes.api import FakeServer
from testing.fakes.data import NOW
from testing.fakes.display import FakeDisplay, PrimitivesDisplay
from testing.fakes.micropython import MONO_VLSB, FrameBuffer


@pytest.fixture(autouse=True)
def utc_timezone(monkeypatch):
    # Run every test in UTC, like the CI, whatever the local timezone is.
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def credentials_file(tmp_path):
    path = tmp_path / "credentials.json"
    path.write_text(
        json.dumps(
            {
                "claudeAiOauth": {
                    "accessToken": "old-access",
                    "refreshToken": "old-refresh",
                    "expiresAt": (NOW + 3600) * 1000,
                }
            }
        )
    )
    return path


@pytest.fixture
def read_credentials(credentials_file):
    def read():
        return json.loads(credentials_file.read_text())["claudeAiOauth"]

    return read


@pytest.fixture
def server(monkeypatch):
    server = FakeServer()
    monkeypatch.setattr(api_module.requests, "request", server)
    return server


@pytest.fixture
def api(credentials_file, server):
    return ClaudeApi(credentials_file=str(credentials_file))


@pytest.fixture
def display():
    return FakeDisplay()


@pytest.fixture
def screen():
    return PrimitivesDisplay()


@pytest.fixture
def on_micropython(monkeypatch):
    monkeypatch.setattr(monitor_module, "MICROPYTHON", True)


@pytest.fixture
def micropython_clock():
    testing.fakes.micropython.reset()
    return testing.fakes.micropython.CLOCK


@pytest.fixture
def micropython_network():
    testing.fakes.micropython.reset()
    return testing.fakes.micropython.NETWORK


@pytest.fixture
def wifi(micropython_network):
    return Wifi("Home", "secret")


@pytest.fixture
def tuned_wifi(micropython_network):
    return Wifi("Home", "secret", hostname="claude", tx_power=8.5)


@pytest.fixture
def font():
    return BitmapFont(dejavu_sans_11)


@pytest.fixture
def framebuffer():
    return FrameBuffer(bytearray(128 * 64 // 8), 128, 64, MONO_VLSB)


@pytest.fixture
def esp32_oled():
    oled = OledM1547pEsp32()
    oled.device.shown = 0  # ignore the clear screen of the init sequence
    return oled


@pytest.fixture
def pizerow_hardware(monkeypatch):
    # luma's in-memory dummy device instead of SPI and the controller.
    created: dict = {}

    def fake_spi(**kwargs):
        created["spi"] = kwargs
        return "serial"

    def fake_controller(spi, width, height, rotate):
        created["controller"] = (spi, width, height, rotate)
        device = dummy(width=width, height=height, rotate=rotate, mode="1")
        monkeypatch.setattr(
            device, "contrast", lambda level: created.setdefault("contrast", level)
        )
        return device

    monkeypatch.setattr(serial, "spi", fake_spi)
    monkeypatch.setattr(luma_device, "ssd1309", fake_controller)
    return created


@pytest.fixture
def pizerow_oled(pizerow_hardware):
    return OledM1547pPizeroW()


@pytest.fixture
def shown_frames():
    return []


@pytest.fixture
def emulator(shown_frames):
    return OledM1547pEmulator(on_show=shown_frames.append)
