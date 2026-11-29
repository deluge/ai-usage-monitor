"""luma.oled.device: https://luma-oled.readthedocs.io/en/latest/api-documentation.html"""

from luma.core.device import device
from luma.core.interface.serial import spi

class ssd1306(device):
    def __init__(
        self,
        serial_interface: spi | None = None,
        width: int = 128,
        height: int = 64,
        rotate: int = 0,
    ) -> None: ...

class ssd1309(ssd1306): ...
