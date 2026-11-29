"""luma.core.device: https://luma-core.readthedocs.io/en/latest/api-documentation.html"""

from typing import Literal

from PIL import Image

class device:
    width: int
    height: int
    rotate: int
    mode: Literal["1", "RGB", "RGBA"]
    size: tuple[int, int]
    def display(self, image: Image.Image) -> None: ...
    def contrast(self, level: int) -> None: ...
    def show(self) -> None: ...
    def hide(self) -> None: ...
    def clear(self) -> None: ...

class dummy(device):
    """Keeps the last displayed image in memory (used by the tests)."""

    image: Image.Image
    def __init__(
        self, width: int = 128, height: int = 64, rotate: int = 0, mode: str = "RGB"
    ) -> None: ...
