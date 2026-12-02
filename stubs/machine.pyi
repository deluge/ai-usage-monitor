"""MicroPython machine: https://docs.micropython.org/en/latest/library/machine.html"""

class Pin:
    def __init__(self, id: int, /) -> None: ...

class SPI:
    def __init__(
        self,
        id: int,
        /,
        baudrate: int = ...,
        *,
        sck: Pin | None = ...,
        mosi: Pin | None = ...,
    ) -> None: ...
