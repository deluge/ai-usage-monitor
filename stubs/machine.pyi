"""MicroPython machine: https://docs.micropython.org/en/latest/library/machine.html"""

class Pin:
    def __init__(self, id: int, /) -> None: ...
    def value(self, x: int = ..., /) -> int | None: ...

class SPI:
    def __init__(
        self,
        id: int,
        /,
        baudrate: int = ...,
        *,
        sck: Pin | None = ...,
        mosi: Pin | None = ...,
        miso: Pin | None = ...,
    ) -> None: ...
    def write(self, buf: bytes | bytearray, /) -> None: ...
