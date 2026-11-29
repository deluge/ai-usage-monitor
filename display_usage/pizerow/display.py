import os

from luma.core.interface.serial import spi
from luma.oled.device import ssd1306, ssd1309
from PIL import Image, ImageDraw, ImageFont

from display_usage.display import BaseDisplay
from display_usage.utils import Timezone


CONTROLLERS = {"ssd1306": ssd1306, "ssd1309": ssd1309}
FONT_DIRECTORY = "/usr/share/fonts/truetype/dejavu/"


Font = ImageFont.FreeTypeFont | ImageFont.ImageFont


def load_font(
    size: int, names: tuple[str, ...] = ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")
) -> Font:
    for name in names:
        path = FONT_DIRECTORY + name
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


class Oled_m154_7p(BaseDisplay):
    def __init__(
        self,
        timezone: Timezone | None = None,
        controller: str = "ssd1309",
        contrast: int = 200,
        rotate: int = 0,
        gpio_data_command: int = 24,
        gpio_reset: int = 25,
        spi_port: int = 0,
        spi_device: int = 0,
        bus_speed_hz: int = 8_000_000,
    ) -> None:
        super().__init__(timezone)
        serial = spi(
            port=spi_port,
            device=spi_device,
            gpio_DC=gpio_data_command,
            gpio_RST=gpio_reset,
            bus_speed_hz=bus_speed_hz,
        )
        self.device = CONTROLLERS[controller](
            serial, width=self.WIDTH, height=self.HEIGHT, rotate=rotate
        )
        self.device.contrast(contrast)
        self.font = load_font(self.FONT_SIZE)
        self.font_small = load_font(self.SMALL_FONT_SIZE)
        self.clear()

    def clear(self) -> None:
        self.image = Image.new(self.device.mode, self.device.size)
        self.draw = ImageDraw.Draw(self.image)

    def show(self) -> None:
        self.device.display(self.image)

    def text(self, x: float, y: float, text: str, font: Font) -> None:
        self.draw.text((x, y), text, font=font, fill="white")

    def textlength(self, text: str, font: Font) -> float:
        return self.draw.textlength(text, font=font)

    def rectangle(
        self, left: float, top: float, right: float, bottom: float, fill: bool = False
    ) -> None:
        self.draw.rectangle(
            (left, top, right, bottom), outline="white", fill="white" if fill else None
        )
