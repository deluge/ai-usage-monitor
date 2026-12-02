"""
Convert DejaVu Sans into bitmap font modules for the ESP32.

MicroPython can't read TTF files, so this renders every printable ASCII character
on your computer and stores the pixels in Python modules (display_usage/dejavu_sans_*.py).
It uses the same font and sizes as the Raspberry Pi, so both displays show the same pixels.

Run it from the project folder (needs Pillow and DejaVuSans.ttf):

    uv run --no-project --with pillow python -B -m tools.make_esp32_fonts DejaVuSans.ttf
"""

import os
import sys

from PIL import Image, ImageDraw, ImageFont

from display_usage.display import BaseDisplay


SIZES = (BaseDisplay.FONT_SIZE, BaseDisplay.SMALL_FONT_SIZE)
FIRST, LAST = 32, 126
OUTPUT_DIRECTORY = "display_usage"
BYTES_PER_LINE = 20
KERNING_PAIRS_PER_LINE = 25
KERNING_SHIFTS = (0, -1, -2, 1, -3, 2)
PADDING = 4  # room for glyphs that reach left of or above the drawing position
X_OFFSET_BIAS = 128  # GLYPHS stores x offset + 128, as the offset can be negative


def glyph_line(
    char: str, advance: int, x_offset: int, y_offset: int, width: int, height: int, start: int
) -> str:
    """
    One GLYPHS record as a source line: 7 bytes, the start in DATA as 2 bytes big-endian.

    A bytes object takes far less RAM on the ESP32 than a tuple per character.
    """
    record = bytes(
        (advance, x_offset + X_OFFSET_BIAS, y_offset, width, height, start >> 8, start & 0xFF)
    )
    return '    b"' + "".join(f"\\x{byte:02x}" for byte in record) + f'"  # {char!r}'


def render_glyph(
    font: ImageFont.FreeTypeFont, char: str
) -> tuple[int, int, int, int, int, bytes]:
    """Return (advance, x offset, y offset, width, height, MONO_HLSB bytes) of one character."""
    advance = round(font.getlength(char))
    size = (advance + 2 * PADDING + 8, int(font.size) * 2 + 2 * PADDING)
    image = Image.new("1", size)
    ImageDraw.Draw(image).text((PADDING, PADDING), char, font=font, fill=1)
    box = image.getbbox()
    if box is None:  # space
        return advance, 0, 0, 0, 0, b""
    glyph = image.crop(box)
    width, height = glyph.size
    data = bytearray()
    for row in range(height):
        for byte_start in range(0, width, 8):
            byte = 0
            for bit in range(8):
                column = byte_start + bit
                if column < width and glyph.getpixel((column, row)):
                    byte |= 0x80 >> bit
            data.append(byte)
    return advance, box[0] - PADDING, box[1] - PADDING, width, height, bytes(data)


def render_pixels(font: ImageFont.FreeTypeFont, text: str, left: int = 0) -> set[int]:
    font_size = int(font.size)
    image = Image.new("1", (font_size * 4, font_size * 2 + 2 * PADDING))
    ImageDraw.Draw(image).text((left + PADDING, PADDING), text, font=font, fill=1)
    return {i for i, pixel in enumerate(image.get_flattened_data()) if pixel}


def find_kerning(font: ImageFont.FreeTypeFont, chars: list[str]) -> dict[str, int]:
    """
    Return {pair: shift} for character pairs that PIL draws closer or wider apart.

    PIL adjusts some pairs when it draws a whole string (kerning and hinting), but
    not when it measures single characters. Each pair is drawn as a whole and compared
    with the two characters drawn separately at a few shifts.
    """
    singles = {char: render_pixels(font, char) for char in chars}
    kerning: dict[str, int] = {}
    for first in chars:
        advance = round(font.getlength(first))
        for second in chars:
            whole = render_pixels(font, first + second)
            for shift in KERNING_SHIFTS:
                if singles[first] | render_pixels(font, second, advance + shift) == whole:
                    if shift:
                        kerning[first + second] = shift
                    break
    return kerning


def write_module(font_path: str, size: int) -> None:
    font = ImageFont.truetype(font_path, size)
    chars = [chr(code) for code in range(FIRST, LAST + 1)]
    glyph_lines: list[str] = []
    data = b""
    for char in chars:
        advance, x_offset, y_offset, width, height, glyph_data = render_glyph(font, char)
        glyph_lines.append(
            glyph_line(char, advance, x_offset, y_offset, width, height, len(data))
        )
        data += glyph_data

    data_lines = [
        '    b"' + "".join(f"\\x{byte:02x}" for byte in data[i : i + BYTES_PER_LINE]) + '"'
        for i in range(0, len(data), BYTES_PER_LINE)
    ]
    # Sorted 3-byte records: first char, second char, shift + 48 (so all bytes are printable).
    kerning = b"".join(
        pair.encode() + bytes([48 + shift])
        for pair, shift in sorted(find_kerning(font, chars).items())
    )
    record_size = 3 * KERNING_PAIRS_PER_LINE
    kerning_lines = [
        f"    {kerning[i : i + record_size]!r}" for i in range(0, len(kerning), record_size)
    ]
    path = os.path.join(OUTPUT_DIRECTORY, f"dejavu_sans_{size}.py")
    with open(path, "w") as handle:
        handle.write(
            f"# DejaVu Sans {size} px, generated by tools/make_esp32_fonts.py. Do not edit.\n"
            "# DejaVu fonts license: https://dejavu-fonts.github.io/License.html\n"
            "\n"
            f"FIRST = {FIRST}\n"
            "# 7 bytes per character: advance, x offset + 128, y offset, width, height,\n"
            "# start in DATA (2 bytes, big-endian)\n"
            "GLYPHS = (\n" + "\n".join(glyph_lines) + "\n)\n"
            "DATA = (\n" + "\n".join(data_lines) + "\n)\n"
            "# (first char, second char, shift + 48) per pair, sorted\n"
            "KERNING = (\n" + "\n".join(kerning_lines) + "\n)\n"
        )
    print(f"{path}: {len(data)} bytes glyphs, {len(kerning) // 3} kerning pairs")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    for size in SIZES:
        write_module(sys.argv[1], size)
