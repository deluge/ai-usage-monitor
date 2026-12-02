"""SSD1306 driver from micropython-lib (installed with: mpremote mip install ssd1306)."""

from framebuf import FrameBuffer
from machine import SPI, Pin

class SSD1306(FrameBuffer):
    width: int
    height: int
    def init_display(self) -> None: ...
    def contrast(self, contrast: int) -> None: ...
    def rotate(self, rotate: bool) -> None: ...
    def show(self) -> None: ...
    def write_cmd(self, cmd: int) -> None: ...

class SSD1306_SPI(SSD1306):
    def __init__(
        self,
        width: int,
        height: int,
        spi: SPI,
        dc: Pin,
        res: Pin,
        cs: Pin,
        external_vcc: bool = False,
    ) -> None: ...
