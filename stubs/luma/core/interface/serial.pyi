"""luma.core.interface.serial: https://luma-core.readthedocs.io/en/latest/interface.html"""

class spi:
    def __init__(
        self,
        port: int = 0,
        device: int = 0,
        bus_speed_hz: int = 8000000,
        gpio_DC: int = 24,
        gpio_RST: int = 25,
    ) -> None: ...
