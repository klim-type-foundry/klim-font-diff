import itertools
import json
import re
from pathlib import Path

import pytest
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables._k_e_r_n import KernTable_format_0

from klim_font_diff import (
    KerningLocation,
    diff_kerning,
    get_glyph_renames,
    get_kerning,
    get_kerning_locations,
    get_uncompared_kerning,
    kerning_summary,
    write_kerning_page,
)
from klim_font_diff.page import GLYPH_CODEPOINT_START

from .conftest import GLYPH_ORDER


def x(value: int) -> tuple[int, ...]:
    # A value that only changes the first glyph's advance
    return (0, 0, value, 0, 0, 0, 0, 0)


@pytest.fixture
def kerned_font(font_factory):
    """
    Returns a function that saves a test font with kerning, from feature file code,
    and returns its path.
    """

    def factory(fea: str, name: str = "Test-Regular.ttf", **kwargs) -> Path:
        path = font_factory(name, **kwargs)
        font = TTFont(path)
        addOpenTypeFeaturesFromString(font, fea)
        font.save(path)
        return path

    return factory


def kerning(path: Path) -> dict:
    with TTFont(path) as font:
        return get_kerning(font)[0]


def test_get_kerning_pairs(kerned_font):
    path = kerned_font(
        """
        lookup first {
            pos A B -50;
            pos A A -20;
            subtable;
            # The first subtable with the pair wins
            pos A B -99;
            pos B A -10;
        } first;
        lookup second {
            # Lookups add up
            pos A B -5;
            pos a a 0;
        } second;
        feature kern { lookup first; lookup second; } kern;
        """
    )
    assert kerning(path) == {
        ("A", "B"): x(-55),
        ("A", "A"): x(-20),
        ("B", "A"): x(-10),
    }


def test_get_kerning_classes(kerned_font):
    path = kerned_font(
        """
        @LEFT = [A B];
        @RIGHT = [a a.alt];
        lookup classes {
            pos @LEFT @RIGHT -30;
            subtable;
            # A class-based subtable covers every pair of its first glyphs, so
            # later class-based subtables don't kern them. (Pairs of glyphs, rather
            # than classes, are put in subtables before the classes' subtables.)
            pos [A] [space] -40;
            pos [a] [A] -15;
        } classes;
        feature kern { lookup classes; } kern;
        """
    )
    assert kerning(path) == {
        ("A", "a"): x(-30),
        ("A", "a.alt"): x(-30),
        ("B", "a"): x(-30),
        ("B", "a.alt"): x(-30),
        ("a", "A"): x(-15),
    }


def test_get_kerning_value_records(kerned_font):
    path = kerned_font(
        """
        feature kern {
            pos A <10 20 -30 0> B <5 0 0 0>;
        } kern;
        """
    )
    assert kerning(path) == {("A", "B"): (10, 20, -30, 0, 5, 0, 0, 0)}


def test_get_kerning_ignored_marks(kerned_font):
    path = kerned_font(
        """
        table GDEF {
            GlyphClassDef [A B a], , [acutecomb], ;
        } GDEF;
        lookup marks {
            lookupflag IgnoreMarks;
            pos A acutecomb -10;
            pos A B -20;
        } marks;
        lookup other {
            pos acutecomb B -30;
        } other;
        feature kern { lookup marks; lookup other; } kern;
        """
    )
    # A lookup that skips marks doesn't kern a pair with one
    assert kerning(path) == {("A", "B"): x(-20), ("acutecomb", "B"): x(-30)}


def test_get_kerning_only_kern_feature(kerned_font):
    path = kerned_font("feature dist { pos A B -50; } dist;")
    assert kerning(path) == {}


def test_get_kerning_kern_table(font_path):
    font = TTFont(font_path)
    subtable = KernTable_format_0()
    subtable.version = 0
    subtable.coverage = 1
    subtable.format = 0
    subtable.kernTable = {("A", "B"): -40, ("a", "a"): 0}
    font["kern"] = newTable("kern")
    font["kern"].version = 0
    font["kern"].kernTables = [subtable]
    font.save(font_path)
    # Without a kern feature, the kern table's pairs
    assert kerning(font_path) == {("A", "B"): x(-40)}


def test_get_kerning_variable(kerned_font):
    path = kerned_font(
        "feature kern { pos A B (wght=100:-50 wght=400:-60 wght=900:-80); } kern;",
        variable=True,
    )
    with TTFont(path) as font:
        locations = get_kerning_locations(font)
        assert locations == [
            KerningLocation("Thin", {"wght": 100}),
            KerningLocation("Black", {"wght": 900}),
        ]
        assert get_kerning(font, locations) == [
            {("A", "B"): x(-50)},
            {("A", "B"): x(-80)},
        ]
        # Between masters, and at the default location
        assert get_kerning(font, [KerningLocation("", {"wght": 650})]) == [
            {("A", "B"): x(-70)}
        ]
        assert get_kerning(font) == [{("A", "B"): x(-60)}]


def test_get_uncompared_kerning(kerned_font, font_path):
    path = kerned_font(
        """
        lookup pairs {
            pos A B -50;
        } pairs;
        feature kern {
            pos [A B] -5;
            lookup pairs;
            pos A a' 20 B;
        } kern;
        feature dist { pos a a -10; } dist;
        """,
        name="kerned.ttf",
    )
    with TTFont(path) as font:
        # The pair adjustments are compared, and the rest isn't
        assert get_uncompared_kerning(font) == [
            "single adjustments (GPOS lookup type 1) in the kern feature",
            "chained contextual kerning (GPOS lookup type 8) in the kern feature",
            "the dist feature",
        ]
    with TTFont(font_path) as font:
        assert get_uncompared_kerning(font) == []


def test_get_kerning_locations_static(font_path):
    with TTFont(font_path) as font:
        assert get_kerning_locations(font) == [KerningLocation("Default", {})]


def test_get_kerning_like_harfbuzz(kerned_font):
    # Every pair of encoded glyphs, kerned as HarfBuzz kerns them
    hb = pytest.importorskip("uharfbuzz")
    path = kerned_font(
        """
        table GDEF {
            GlyphClassDef [A B a space], , [acutecomb], ;
        } GDEF;
        @UPPER = [A B];
        lookup first {
            pos A B -50;
            pos B [A a] -25;
            subtable;
            pos @UPPER [a space] -30;
            subtable;
            pos A a -99;
            pos a @UPPER -12;
        } first;
        lookup second {
            lookupflag IgnoreMarks;
            pos A B -5;
            pos a acutecomb -7;
        } second;
        feature kern { lookup first; lookup second; } kern;
        """
    )
    with TTFont(path) as font:
        values = get_kerning(font)[0]
        cmap = font.getBestCmap()
    hb_font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    for (left_code, left), (right_code, right) in itertools.product(
        cmap.items(), repeat=2
    ):
        buffer = hb.Buffer()
        buffer.add_codepoints([left_code, right_code])
        buffer.guess_segment_properties()
        hb.shape(hb_font, buffer, {"kern": True, "mark": False, "mkmk": False})
        first = buffer.glyph_infos[0].codepoint
        if left == "acutecomb":
            # HarfBuzz zeroes marks' advances
            continue
        kerned = buffer.glyph_positions[0].x_advance - hb_font.get_glyph_h_advance(
            first
        )
        assert values.get((left, right), x(0))[2] == kerned, (left, right)


def test_get_glyph_renames(font_factory):
    before_path = font_factory(
        "old.ttf", glyph_order=[".notdef", "space", "A", "B", "Bee", "a", "a.alt"]
    )
    after_path = font_factory(
        "new.ttf", glyph_order=[".notdef", "space", "A", "B", "a", "aa", "a.alt"]
    )
    with TTFont(before_path) as before, TTFont(after_path) as after:
        # "Bee" became "B" (both U+0042: the test fonts' cmap is by glyph name, so
        # the old font's B isn't encoded): given by old_names
        assert get_glyph_renames(before, after) == {}
        assert get_glyph_renames(before, after, {"aa": "Bee"}) == {"Bee": "aa"}
        # A glyph that's still in the new font wasn't renamed, even if it was
        # copied
        assert get_glyph_renames(before, after, {"aa": "a"}) == {}


def test_diff_kerning(kerned_font):
    before_path = kerned_font(
        "feature kern { pos A B -50; pos A a -20; pos B A -10; } kern;",
        name="old.ttf",
    )
    after_path = kerned_font(
        "feature kern { pos A B -60; pos A a -20; pos a A -5; } kern;",
        name="new.ttf",
    )
    with TTFont(before_path) as before, TTFont(after_path) as after:
        diff = diff_kerning(before, after)
    assert diff.locations == (KerningLocation("Default", {}),)
    assert diff.renames == {}
    # In the new font's glyph order
    assert [(p.left, p.right, p.old, p.new) for p in diff.pairs] == [
        ("A", "B", (x(-50),), (x(-60),)),
        ("B", "A", (x(-10),), (None,)),
        ("a", "A", (None,), (x(-5),)),
    ]


def test_diff_kerning_renamed_glyphs(kerned_font):
    before_path = kerned_font(
        "feature kern { pos A Bee -50; pos A a.old -20; } kern;",
        name="old.ttf",
        glyph_order=[".notdef", "space", "A", "Bee", "a", "a.old"],
    )
    after_path = kerned_font(
        "feature kern { pos A B -50; pos A a.alt -30; } kern;",
        name="new.ttf",
    )
    with TTFont(before_path) as before, TTFont(after_path) as after:
        diff = diff_kerning(before, after, {"B": "Bee", "a.alt": "a.old"})
    # Compared under the new names
    assert diff.renames == {"Bee": "B", "a.old": "a.alt"}
    assert [(p.left, p.right, p.old, p.new) for p in diff.pairs] == [
        ("A", "a.alt", (x(-20),), (x(-30),))
    ]


def test_diff_kerning_variable(kerned_font):
    before_path = kerned_font(
        "feature kern { pos A B (wght=100:-50 wght=400:-60 wght=900:-80); } kern;",
        name="old.ttf",
        variable=True,
    )
    after_path = kerned_font(
        "feature kern { pos A B (wght=100:-50 wght=400:-60 wght=900:-90); } kern;",
        name="new.ttf",
        variable=True,
    )
    with TTFont(before_path) as before, TTFont(after_path) as after:
        diff = diff_kerning(before, after)
    assert [location.name for location in diff.locations] == ["Thin", "Black"]
    # Only at Black
    assert [(p.left, p.right, p.old, p.new) for p in diff.pairs] == [
        ("A", "B", (x(-50), x(-80)), (x(-50), x(-90)))
    ]


def page_data(page_path: Path) -> dict:
    page = page_path.read_text()
    match = re.search(r"^var DATA = (.*);$", page, re.MULTILINE)
    assert match
    return json.loads(match[1])


def test_write_kerning_page(kerned_font, tmp_path):
    before_path = kerned_font(
        "feature kern { pos A <0 0 -50 0> B; pos B A -10; } kern;",
        name="old.ttf",
    )
    after_path = kerned_font(
        "feature kern { pos A <5 0 -60 0> B; pos A a.alt -20; } kern;",
        name="Test-Regular.ttf",
    )
    output_path = tmp_path.joinpath("out")

    page_path = write_kerning_page(before_path, after_path, output_path)

    assert page_path == output_path.joinpath("Test-Regular-kerning.html")
    assert sorted(p.name for p in output_path.iterdir()) == [
        "Test-Regular-kerning.html",
        "hinting-AND-Regular.otf",
        "kerning-new-Test-Regular.ttf",
        "kerning-old-Test-Regular.ttf",
        "klim-font-diff-ui.css",
        "klim-font-diff-ui.js",
    ]
    data = page_data(page_path)
    assert data["locations"] == [{"name": "Default", "coords": {}}]
    assert data["variable"] is False
    assert data["names"]["new"]["family"] == "Test"
    # Values that only change the first glyph's advance are given on their own
    assert data["pairs"] == [
        {"l": "A", "r": "B", "o": [-50], "n": [[5, 0, -60, 0, 0, 0, 0, 0]]},
        {"l": "A", "r": "a.alt", "o": [None], "n": [-20]},
        {"l": "B", "r": "A", "o": [-10], "n": [None]},
    ]
    # Each glyph's codepoint in the fonts' copies, and the glyph to set it between,
    # by its case, or its base glyph's for an unencoded glyph
    a_alt = GLYPH_CODEPOINT_START + GLYPH_ORDER.index("a.alt")
    assert data["glyphs"]["a.alt"] == {"old": a_alt, "new": a_alt, "context": "n"}
    assert data["glyphs"]["A"]["context"] == "H"
    assert data["contexts"]["new"] == {"H": None, "n": None, "0": None}
    assert data["missingCodepoint"] == GLYPH_CODEPOINT_START
    assert data["renames"] == []
    assert data["uncompared"] == []
    # The copies kern unencoded glyphs too, with the codepoints added to them
    with TTFont(output_path / "kerning-new-Test-Regular.ttf") as copy:
        assert copy.getBestCmap()[a_alt] == "a.alt"
        assert get_kerning(copy)[0][("A", "a.alt")] == x(-20)


def test_write_kerning_page_renames(kerned_font, tmp_path):
    before_path = kerned_font(
        "feature kern { pos A Bee -50; } kern;",
        name="old.ttf",
        glyph_order=[".notdef", "space", "A", "Bee", "a"],
    )
    after_path = kerned_font("feature kern { pos A B -40; } kern;")
    page_path = write_kerning_page(
        before_path, after_path, tmp_path, page_name="page.html", old_names={"B": "Bee"}
    )
    assert page_path == tmp_path / "page.html"
    data = page_data(page_path)
    assert data["renames"] == [["Bee", "B"]]
    # The renamed glyph is shown with its old glyph in the old font
    assert data["glyphs"]["B"]["old"] == GLYPH_CODEPOINT_START + 3
    assert data["pairs"] == [{"l": "A", "r": "B", "o": [-50], "n": [-40]}]
    page = page_path.read_text()
    assert "<title>Kerning: Test-Regular.ttf</title>" in page
    assert 'src: url("kerning-old-Test-Regular.ttf")' in page


def test_write_kerning_page_variable(kerned_font, tmp_path):
    before_path = kerned_font(
        "feature kern { pos A B (wght=100:-50 wght=400:-60 wght=900:-80); } kern;",
        name="old.ttf",
        variable=True,
    )
    after_path = kerned_font(
        "feature kern { pos A B (wght=100:-50 wght=400:-60 wght=900:-90); } kern;",
        variable=True,
    )
    data = page_data(write_kerning_page(before_path, after_path, tmp_path))
    assert data["variable"] is True
    assert data["locations"] == [
        {"name": "Thin", "coords": {"wght": 100}},
        {"name": "Black", "coords": {"wght": 900}},
    ]
    assert data["pairs"] == [{"l": "A", "r": "B", "o": [-50, -80], "n": [-50, -90]}]


def test_write_kerning_page_uncompared(kerned_font, tmp_path):
    # The page says which kerning isn't compared, and in which fonts
    before_path = kerned_font(
        "feature kern { pos A B' -20 a; } kern; feature dist { pos A B -5; } dist;",
        name="old.ttf",
    )
    after_path = kerned_font(
        "feature kern { pos A B -50; } kern; feature dist { pos A B -5; } dist;"
    )
    page_path = write_kerning_page(before_path, after_path, tmp_path)
    assert page_data(page_path)["uncompared"] == [
        (
            "chained contextual kerning (GPOS lookup type 8) in the kern feature, "
            "in the old font"
        ),
        "the dist feature, in both fonts",
    ]
    assert '<p class="warning" id="uncompared" hidden></p>' in page_path.read_text()


def test_kerning_summary(kerned_font):
    before_path = kerned_font(
        "feature kern { pos A B -50; pos A a -20; pos B A -10; pos a a -5; } kern;",
        name="old.ttf",
    )
    after_path = kerned_font(
        "feature kern { pos A <0 0 -60 0> B <5 0 0 0>; pos A a -20; pos a A -5; "
        "pos a a -8; } kern; feature dist { pos A B -5; } dist;",
        name="new.ttf",
    )
    with TTFont(before_path) as before, TTFont(after_path) as after:
        diff = diff_kerning(before, after)
    expected = """## Kerning

| Font | Added | Removed | Modified | Renamed glyphs |
|---|--:|--:|--:|--:|
| Test\\|Regular | 1 | 1 | 2 | 0 |

The pairs that changed:

| Font | Left | Right | Old | New |
|---|---|---|--:|--:|
| Test\\|Regular | A | B | -50 | x advance -60, second x placement 5 |
| Test\\|Regular | B | A | -10 | – |
| Test\\|Regular | a | A | – | -5 |
| Test\\|Regular | a | a | -5 | -8 |

Not compared:

- Test\\|Regular: the dist feature, in the new font
"""
    assert kerning_summary([("Test|Regular", diff)]) == expected
    # Only the first pairs, across fonts
    summary = kerning_summary([("Old", diff), ("New", diff)], max_pairs=5)
    assert "The first 5 of 8 pairs that changed:" in summary
    assert "| New | A | B |" in summary
    assert "| New | B | A |" not in summary


def test_kerning_summary_variable(kerned_font):
    before_path = kerned_font(
        "feature kern { pos A B (wght=100:-50 wght=400:-60 wght=900:-80); } kern;",
        name="old.ttf",
        variable=True,
    )
    after_path = kerned_font(
        "feature kern { pos A B (wght=100:-50 wght=400:-60 wght=900:-90); } kern;",
        name="new.ttf",
        variable=True,
    )
    with TTFont(before_path) as before, TTFont(after_path) as after:
        diff = diff_kerning(before, after)
    summary = kerning_summary([("Test-VF", diff)])
    # At the first instance where the pair changed
    assert "| Font | Instance | Left | Right | Old | New |" in summary
    assert "| Test-VF | Black | A | B | -80 | -90 |" in summary
    assert "changed at any of its named instances" in summary


def test_kerning_summary_unchanged(font_path):
    with TTFont(font_path) as font:
        diff = diff_kerning(font, font)
    summary = kerning_summary([("Test-Regular", diff)])
    assert "| Test-Regular | 0 | 0 | 0 | 0 |" in summary
    assert "No kerning pairs changed." in summary
    assert "Not compared" not in summary
    assert "No fonts' kerning was compared." in kerning_summary([])
