import pytest

from display_usage import dejavu_sans_10, dejavu_sans_11


def kerning_pairs(module):
    data = module.KERNING
    return [(chr(data[i]), chr(data[i + 1]), data[i + 2] - 48) for i in range(0, len(data), 3)]


class TestFontModules:
    @pytest.mark.parametrize("module", [dejavu_sans_10, dejavu_sans_11])
    def test_tables_are_compact_and_sorted(self, module):
        assert module.FIRST == 32
        assert len(module.GLYPHS) == (127 - 32) * 7
        assert isinstance(module.GLYPHS, bytes), "a tuple per character costs too much RAM"
        assert len(module.KERNING) % 3 == 0
        pairs = [(first, second) for first, second, _ in kerning_pairs(module)]
        assert pairs == sorted(pairs), "kern() needs KERNING sorted for its binary search"


class TestGlyph:
    def test_record_is_decoded(self, font):
        record = ord("A") - 32
        advance, x_offset, y_offset, width, height, start_high, start_low = (
            dejavu_sans_11.GLYPHS[record * 7 : record * 7 + 7]
        )

        assert font.glyph("A") == (
            advance,
            x_offset - 128,
            y_offset,
            width,
            height,
            start_high << 8 | start_low,
        )

    def test_negative_x_offsets_and_large_starts_are_decoded(self, font):
        glyphs = [font.glyph(chr(code)) for code in range(32, 127)]

        assert min(x_offset for _, x_offset, *_ in glyphs) < 0
        assert max(start for *_, start in glyphs) > 255
        starts = [start for *_, start in glyphs]
        assert starts == sorted(starts)

    @pytest.mark.parametrize("char", ["ä", "\n", "€"])
    def test_unknown_character_is_drawn_as_question_mark(self, font, char):
        assert font.glyph(char) == font.glyph("?")


class TestKern:
    def test_every_pair_is_found(self, font):
        pairs = kerning_pairs(dejavu_sans_11)

        assert all(font.kern(first, second) == shift for first, second, shift in pairs)

    def test_missing_pair_returns_zero(self, font):
        pairs = {(first, second) for first, second, _ in kerning_pairs(dejavu_sans_11)}
        missing = next(
            (first, second)
            for first in "AVTo"
            for second in "AVTo"
            if (first, second) not in pairs
        )

        assert font.kern(*missing) == 0
        assert font.kern(" ", " ") == 0  # before the first record
        assert font.kern("~", "~") == 0  # after the last record


class TestTextlength:
    def test_advance_includes_kerning(self, font):
        assert font.advance("A", 0) == font.glyph("A")[0]
        assert font.advance("AV", 0) == font.glyph("A")[0] + font.kern("A", "V")

    def test_textlength_sums_advances(self, font):
        text = "Reset 14:30"

        assert font.textlength(text) == sum(font.advance(text, i) for i in range(len(text)))
        assert font.textlength("") == 0


class TestDraw:
    def test_space_draws_nothing(self, font, framebuffer):
        font.draw(framebuffer, 0, 0, " ")

        assert framebuffer.pixels == set()

    def test_glyph_is_drawn_at_its_offset(self, font, framebuffer):
        _, x_offset, y_offset, width, height, _ = font.glyph("I")

        font.draw(framebuffer, 10, 20, "I")

        columns = {column for column, _ in framebuffer.pixels}
        rows = {row for _, row in framebuffer.pixels}
        assert min(columns) >= 10 + x_offset and max(columns) < 10 + x_offset + width
        assert min(rows) >= 20 + y_offset and max(rows) < 20 + y_offset + height
        assert len(rows) == height  # "I" is one solid stroke

    def test_characters_advance_like_textlength(self, font, framebuffer):
        font.draw(framebuffer, 0, 0, "II")
        columns = {column for column, _ in framebuffer.pixels}

        assert max(columns) - min(columns) == font.advance("II", 0)
