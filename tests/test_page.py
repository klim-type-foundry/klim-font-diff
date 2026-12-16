import json
import re
from importlib import resources
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from klim_font_diff import (
    GLYPH_CODEPOINT_START,
    UI_CSS_FILENAME,
    UI_JS_FILENAME,
    add_glyph_codepoints,
    get_font_names,
    get_named_instances,
    get_sample_text,
    match_glyphs,
    write_hinting_page,
    write_index_page,
    write_kerning_page,
    write_ui_assets,
)
from tests.conftest import GLYPH_ORDER


def page_data(page_path: Path) -> dict:
    data_json = re.search(r"var DATA = (.*);\n", page_path.read_text())
    assert data_json is not None
    return json.loads(data_json[1])


@pytest.mark.parametrize("variable", [False, True])
def test_add_glyph_codepoints(font_factory, tmp_path, variable):
    font_path = font_factory(variable=variable)
    output_path = tmp_path.joinpath("output.ttf")
    codepoints = add_glyph_codepoints(font_path, output_path)

    font = TTFont(font_path)
    output_font = TTFont(output_path)
    assert codepoints == {
        name: GLYPH_CODEPOINT_START + glyph_id
        for glyph_id, name in enumerate(font.getGlyphOrder())
        # Except .notdef
        if glyph_id != 0
    }
    # Every glyph can be reached, and the font's own codepoints still work
    output_cmap = output_font.getBestCmap()
    for name, codepoint in codepoints.items():
        assert output_cmap[codepoint] == name
    for codepoint, name in font.getBestCmap().items():
        assert output_cmap[codepoint] == name
    # Only the cmap (and the head's checksum and date) change, so the hinting is
    # kept
    assert sorted(
        tag
        for tag in font.reader.keys()  # noqa: SIM118 (has no `__iter__`)
        if font.reader[tag] != output_font.reader[tag]
    ) == ["cmap", "head"]
    assert {"fpgm", "prep", "cvt "} <= set(output_font.keys())

    # A (3, 10) subtable that's already there is extended
    again_path = tmp_path.joinpath("again.ttf")
    add_glyph_codepoints(output_path, again_path)
    again_cmap = TTFont(again_path)["cmap"]
    assert [(t.platformID, t.platEncID) for t in again_cmap.tables].count((3, 10)) == 1
    assert again_cmap.getBestCmap() == output_cmap


def rename_glyphs(font_path: Path, names: dict[str, str]) -> Path:
    """Renames glyphs in a font, keeping their Unicode values."""
    font = TTFont(font_path)
    font.setGlyphOrder([names.get(n, n) for n in font.getGlyphOrder()])
    for table in font["cmap"].tables:
        table.cmap = {c: names.get(n, n) for c, n in table.cmap.items()}
    for tag in ("glyf", "hmtx"):
        table = font[tag]
        items = table.glyphs if tag == "glyf" else table.metrics
        for old_name, new_name in names.items():
            if old_name in items:
                items[new_name] = items.pop(old_name)
    font["glyf"].glyphOrder = font.getGlyphOrder()
    font.save(font_path)
    return font_path


def test_match_glyphs(font_factory):
    # The old font has "B", which was removed, and "a.alt.ss01"
    before_path = font_factory(
        "before/Test-Regular.ttf", glyph_order=[*GLYPH_ORDER, "a.alt.ss01", "x"]
    )
    # The new font renames "a" (U+0061) and its variants, and "x", which isn't
    # encoded, so it can't be matched
    after_path = rename_glyphs(
        font_factory(
            "after/Test-Regular.ttf",
            glyph_order=[n for n in GLYPH_ORDER if n != "B"] + ["a.alt.ss01", "y"],
        ),
        {"a": "a.new", "a.alt": "a.new.alt", "a.alt.ss01": "a.new.alt.ss01"},
    )

    assert match_glyphs(TTFont(before_path), TTFont(after_path)) == [
        ("space", "space"),
        ("A", "A"),
        ("B", None),
        ("a", "a.new"),
        ("acutecomb", "acutecomb"),
        ("a.alt", "a.new.alt"),
        ("a.alt.ss01", "a.new.alt.ss01"),
        # After the glyph before it in the old font, as it was removed
        ("x", None),
        (None, "y"),
    ]


def test_match_glyphs_old_names(font_factory):
    # "x" was renamed "y", and "a.alt" was copied to "b.alt", and is still there
    before_path = font_factory(
        "before/Test-Regular.ttf", glyph_order=[*GLYPH_ORDER, "x"]
    )
    after_path = font_factory(
        "after/Test-Regular.ttf", glyph_order=[*GLYPH_ORDER, "b.alt", "y"]
    )
    old_names = {
        "y": "x",
        "b.alt": "a.alt",
        # Names that aren't in the fonts are left out
        "z": "x",
        "A": "missing",
    }

    glyphs = match_glyphs(TTFont(before_path), TTFont(after_path), old_names)

    assert glyphs[-3:] == [("a.alt", "a.alt"), ("a.alt", "b.alt"), ("x", "y")]
    assert ("A", "A") in glyphs


def test_match_glyphs_old_names_variants(font_factory):
    # "x" was renamed "y", with its unencoded variants, which aren't in old_names.
    # "a.alt" was copied to "b.alt", so its variant isn't renamed.
    before_path = font_factory(
        "before/Test-Regular.ttf",
        glyph_order=[*GLYPH_ORDER, "a.alt.ss01", "x", "x.sc", "x.sc.ss01"],
    )
    after_path = font_factory(
        "after/Test-Regular.ttf",
        glyph_order=[
            *GLYPH_ORDER,
            "a.alt.ss01",
            "b.alt",
            "b.alt.ss01",
            "y",
            "y.sc",
            "y.sc.ss01",
        ],
    )

    glyphs = match_glyphs(
        TTFont(before_path), TTFont(after_path), {"y": "x", "b.alt": "a.alt"}
    )

    assert glyphs[-6:] == [
        ("a.alt.ss01", "a.alt.ss01"),
        ("a.alt", "b.alt"),
        (None, "b.alt.ss01"),
        ("x", "y"),
        ("x.sc", "y.sc"),
        ("x.sc.ss01", "y.sc.ss01"),
    ]


def test_write_hinting_page_closes_fonts(font_path, tmp_path, monkeypatch):
    # The fonts are closed even if reading them fails: each font that's opened is
    # closed
    opened: list[TTFont] = []
    closed: list[TTFont] = []
    init, close = TTFont.__init__, TTFont.close

    def record_init(font: TTFont, *args: object, **kwargs: object) -> None:
        opened.append(font)
        init(font, *args, **kwargs)

    def record_close(font: TTFont) -> None:
        closed.append(font)
        close(font)

    def fail(*args: object) -> None:
        raise ValueError("can't match the glyphs")

    monkeypatch.setattr(TTFont, "__init__", record_init)
    monkeypatch.setattr(TTFont, "close", record_close)
    monkeypatch.setattr("klim_font_diff.page.match_glyphs", fail)
    with pytest.raises(ValueError, match="can't match the glyphs"):
        write_hinting_page(font_path, font_path, tmp_path)
    assert opened
    assert all(font in closed for font in opened)


def test_match_glyphs_replaced(font_factory):
    # "a.alt" was renamed "acutecomb", replacing the old "acutecomb", which isn't
    # shown as removed
    before_path = font_factory("before/Test-Regular.ttf")
    after_path = font_factory("after/Test-Regular.ttf")

    glyphs = match_glyphs(
        TTFont(before_path), TTFont(after_path), {"acutecomb": "a.alt"}
    )

    assert ("a.alt", "acutecomb") in glyphs
    assert ("acutecomb", None) not in glyphs
    assert [new_name for _, new_name in glyphs] == GLYPH_ORDER[1:]


def test_match_glyphs_several_old_names(font_factory):
    # "a" and "a.alt" both became "acutecomb": it's shown with "a", and "a.alt"
    # isn't shown as removed
    before_path = font_factory("before/Test-Regular.ttf")
    after_path = font_factory(
        "after/Test-Regular.ttf", glyph_order=[n for n in GLYPH_ORDER if n != "a.alt"]
    )

    glyphs = match_glyphs(
        TTFont(before_path), TTFont(after_path), {"acutecomb": ["a", "a.alt"]}
    )

    assert ("a", "acutecomb") in glyphs
    assert ("a.alt", None) not in glyphs


def test_write_hinting_page_renamed(font_factory, tmp_path):
    before_path = font_factory("before/Test-Regular.ttf")
    after_path = rename_glyphs(font_factory("after/Test-Regular.ttf"), {"A": "A.new"})

    page_path = write_hinting_page(before_path, after_path, tmp_path)

    glyphs = {glyph["name"]: glyph for glyph in page_data(page_path)["glyphs"]}
    assert glyphs["A.new"] == {
        "name": "A.new",
        "oldName": "A",
        "old": GLYPH_CODEPOINT_START + GLYPH_ORDER.index("A"),
        "new": GLYPH_CODEPOINT_START + GLYPH_ORDER.index("A"),
        "unicodes": [0x41],
    }
    assert "A" not in glyphs


def test_get_sample_text(font_path):
    font = TTFont(font_path)
    # Format, control and space characters are left out too
    for table in font["cmap"].tables:
        if table.isUnicode():
            for codepoint in (0x00AD, 0x0009, 0x00A0):
                table.cmap[codepoint] = "A"
    # In codepoint order, without the space and the combining acute
    assert get_sample_text(font) == "ABa"


def test_get_font_names(font_path):
    font = TTFont(font_path)
    assert get_font_names(font) == {
        "family": "Test",
        "style": "Regular",
        "version": "1.000",
    }
    # Only the number, without "Version" and what comes after a ";", and the head
    # table's revision without a version string
    font["name"].setName("Version 2.001;hotconv 1.0", 5, 3, 1, 0x409)
    assert get_font_names(font)["version"] == "2.001"
    font["name"].removeNames(nameID=5)
    font["head"].fontRevision = 1.5
    assert get_font_names(font)["version"] == "1.500"


def test_get_named_instances(font_factory):
    assert get_named_instances(TTFont(font_factory())) == []
    assert get_named_instances(TTFont(font_factory(variable=True))) == [
        ("Thin", {"wght": 100.0}),
        ("Black", {"wght": 900.0}),
    ]


def test_write_hinting_page(font_factory, tmp_path):
    # The new font has a glyph removed, and one added
    before_path = font_factory("before/Test-Regular.ttf", variable=True)
    after_path = font_factory(
        "after/Test-Regular.ttf",
        glyph_order=[n for n in GLYPH_ORDER if n != "B"] + ["b.alt"],
        variable=True,
    )
    output_path = tmp_path.joinpath("output", "nested")

    page_path = write_hinting_page(before_path, after_path, output_path)

    assert page_path == output_path.joinpath("Test-Regular-hinting.html")
    for name in ("hinting-old-Test-Regular.ttf", "hinting-new-Test-Regular.ttf"):
        assert output_path.joinpath(name).is_file()
    page = page_path.read_text()
    assert "<title>Hinting: Test-Regular.ttf</title>" in page
    assert 'src: url("hinting-old-Test-Regular.ttf")' in page
    data = page_data(page_path)
    glyphs = {glyph["name"]: glyph for glyph in data["glyphs"]}
    assert glyphs["A"] == {
        "name": "A",
        "oldName": None,
        "old": GLYPH_CODEPOINT_START + GLYPH_ORDER.index("A"),
        "new": GLYPH_CODEPOINT_START + GLYPH_ORDER.index("A"),
        "unicodes": [0x41],
    }
    # Unencoded glyphs have no Unicode values, and removed ones have the old
    # font's
    assert glyphs["a.alt"]["unicodes"] == []
    assert glyphs["b.alt"]["old"] is None
    # A glyph that was removed comes after the glyph it came after in the old font
    assert [glyph["name"] for glyph in data["glyphs"]] == [
        "space",
        "A",
        "B",
        "a",
        "acutecomb",
        "a.alt",
        "b.alt",
    ]
    assert glyphs["B"] == {
        "name": "B",
        "oldName": None,
        "old": GLYPH_CODEPOINT_START + GLYPH_ORDER.index("B"),
        "new": None,
        "unicodes": [0x42],
    }
    assert ".notdef" not in glyphs
    # Glyphs that are only in one font are shown with a codepoint neither font's
    # copy maps
    assert data["missingCodepoint"] == GLYPH_CODEPOINT_START
    for name in ("hinting-old-Test-Regular.ttf", "hinting-new-Test-Regular.ttf"):
        cmap = TTFont(output_path.joinpath(name)).getBestCmap()
        assert GLYPH_CODEPOINT_START not in cmap
    # The fonts' names, for the titles
    assert data["names"] == {
        "old": {"family": "Test", "style": "Regular", "version": "1.000"},
        "new": {"family": "Test", "style": "Regular", "version": "1.000"},
    }
    assert data["instances"] == [
        {"name": "Thin", "coords": {"wght": 100.0}},
        {"name": "Black", "coords": {"wght": 900.0}},
    ]
    # The fonts' characters, rather than their copies', which encode every glyph:
    # those in both fonts, then the one only in the old font ("B")
    assert data["sampleText"] == "AaB"
    # Only those in both fonts, for screenshots
    assert data["sharedText"] == "Aa"


def test_write_hinting_page_sample_text_order(font_factory, tmp_path):
    # "A" is wider in the new font, which doesn't have "B"
    before_path = font_factory("before/Test-Regular.ttf")
    after_path = font_factory(
        "after/Test-Regular.ttf", glyph_order=[n for n in GLYPH_ORDER if n != "B"]
    )
    after_font = TTFont(after_path)
    after_font["hmtx"]["A"] = (600, 50)
    after_font.save(after_path)

    page_path = write_hinting_page(before_path, after_path, tmp_path)

    # The characters in both fonts with the same width first, then the one whose
    # width changed, then the one that's only in the old font, so switching fonts
    # only changes the end of the text
    data = page_data(page_path)
    assert data["sampleText"] == "aAB"
    # Screenshots leave out the character that's only in the old font
    assert data["sharedText"] == "aA"


def test_write_hinting_page_name(font_path, tmp_path):
    page_path = write_hinting_page(font_path, font_path, tmp_path, "page.html")
    assert page_path == tmp_path.joinpath("page.html")
    assert page_data(page_path)["instances"] == []


def test_write_hinting_page_escapes(font_factory, tmp_path):
    # A name that would break the page's HTML or CSS
    font_path = font_factory('A<b>&" #1.ttf')
    page = write_hinting_page(font_path, font_path, tmp_path).read_text()
    assert "<title>Hinting: A&lt;b&gt;&amp;&quot; #1.ttf</title>" in page
    assert 'src: url("hinting-new-A%3Cb%3E%26%22%20%231.ttf")' in page
    # The titles are built from the fonts' names, in the page's data
    assert "var TITLE" not in page


@pytest.mark.parametrize(
    ("family", "filename", "licence"),
    [
        ("Adobe NotDef", "AND-Regular.otf", "AND-LICENSE.md"),
        ("Adobe Blank", "AdobeBlank.otf", "AdobeBlank-LICENSE.txt"),
    ],
)
def test_write_hinting_page_fallback_fonts(
    font_path, tmp_path, family, filename, licence
):
    # The fonts for missing glyphs and characters are saved next to the page, so it
    # works without an internet connection, with their licences in the package
    page = write_hinting_page(font_path, font_path, tmp_path).read_text()
    assert f'font-family: "{family}"; src: url("hinting-{filename}")' in page
    fonts = resources.files("klim_font_diff").joinpath("fonts")
    copy = tmp_path.joinpath(f"hinting-{filename}")
    assert copy.read_bytes() == fonts.joinpath(filename).read_bytes()
    assert TTFont(copy)["name"].getDebugName(1) == family
    assert "https://" not in re.sub(r"/\*.*?\*/", "", page, flags=re.DOTALL)
    assert "SIL Open Font License" in fonts.joinpath(licence).read_text("utf-8")


# Syntax and methods that old browsers don't support, e.g. Internet Explorer 11,
# Chrome 49 and Firefox 52, which hinting is still checked in on old versions of
# Windows. Not a full check, but it catches the usual ones.
UNSUPPORTED_SCRIPT = {
    "const": r"\bconst\s",
    "let": r"\blet\s",
    "arrow function": r"=>",
    "template string": r"`",
    "spread or rest": r"\.\.\.",
    "class": r"\bclass\s+\w+\s*\{",
    "async or await": r"\b(async|await)\b",
    "optional chaining": r"\?\.",
    "nullish coalescing": r"\?\?",
    "for of": r"\bfor\s*\([^)]*\bof\b",
    "replaceChildren()": r"\.replaceChildren\(",
    "append() or prepend()": r"\.(append|prepend)\(",
    "includes()": r"\.includes\(",
    "find() or findIndex()": r"\.find(Index|Last)?\(",
    "Array.from()": r"\bArray\.from\(",
    "Object.entries() or values()": r"\bObject\.(entries|values|assign)\(",
    "String.fromCodePoint()": r"\bfromCodePoint\(",
    "URLSearchParams": r"\bURLSearchParams\b",
    "classList": r"\bclassList\b",
    "fetch()": r"\bfetch\(",
    "Promise": r"\bPromise\b",
}


@pytest.mark.parametrize("script_name", ["page", "kerning", "ui"])
def test_page_script_works_in_old_browsers(font_path, tmp_path, script_name):
    write_page = write_kerning_page if script_name == "kerning" else write_hinting_page
    page = write_page(font_path, font_path, tmp_path).read_text()
    if script_name != "ui":
        script = re.search(r"<script>(.*)</script>", page, re.DOTALL)
        assert script is not None
        code = script[1]
    else:
        # The UI's script, which other pages use too
        code = tmp_path.joinpath(UI_JS_FILENAME).read_text()
    # Without comments, the page's data and strings, which can contain anything
    code = re.sub(r"^var DATA = .*$", "", code, flags=re.MULTILINE)
    code = re.sub(r"//[^\n]*", "", code)
    code = re.sub(r'"(\\.|[^"\\])*"' + r"|'(\\.|[^'\\])*'", '""', code)
    found = [
        name for name, pattern in UNSUPPORTED_SCRIPT.items() if re.search(pattern, code)
    ]
    assert found == []


def test_write_ui_assets(tmp_path):
    output_path = tmp_path.joinpath("output", "nested")
    paths = write_ui_assets(output_path)
    assert paths == [
        output_path.joinpath("klim-font-diff-ui.css"),
        output_path.joinpath("klim-font-diff-ui.js"),
    ]
    package = resources.files("klim_font_diff")
    for path in paths:
        assert path.read_bytes() == package.joinpath(path.name).read_bytes()
    # The script's functions are on one global, for other pages to use
    assert "window.KlimFontDiffUI = ui;" in paths[1].read_text()


def test_write_hinting_page_ui_assets(font_path, tmp_path):
    # The page uses the UI's stylesheet and script, before its own, so it can
    # change what it needs to
    page = write_hinting_page(font_path, font_path, tmp_path).read_text()
    assert page.index(f'<link rel="stylesheet" href="{UI_CSS_FILENAME}">') < (
        page.index("<style>")
    )
    assert page.index(f'<script src="{UI_JS_FILENAME}"></script>') < (
        page.index("<script>")
    )
    for filename in (UI_CSS_FILENAME, UI_JS_FILENAME):
        assert tmp_path.joinpath(filename).is_file()


def test_ui_script_api_documented():
    # The functions on window.KlimFontDiffUI, which the Python API docs list
    script = resources.files("klim_font_diff").joinpath(UI_JS_FILENAME).read_text()
    names = re.findall(r"^  ui\.(\w+) = ", script, flags=re.MULTILINE)
    assert "parseSizes" in names
    docs = Path(__file__).parent.parent.joinpath("docs", "python-api.md").read_text()
    for name in names:
        assert f"`{name}" in docs, name


def test_write_index_page(font_factory, tmp_path):
    output_path = tmp_path.joinpath("output")
    page_paths = [
        write_hinting_page(font_path, font_path, output_path)
        for font_path in (
            font_factory("Test-Regular.ttf"),
            font_factory('A<b>&" #1.ttf'),
        )
    ]
    # Pages can be in other folders too
    other_path = font_factory("Test-Other.ttf")
    page_paths.append(write_hinting_page(other_path, other_path, tmp_path / "other"))

    index_path = write_index_page(page_paths, output_path)

    assert index_path == output_path.joinpath("index.html")
    index = index_path.read_text()
    assert '<div class="box-title">3 fonts</div>' in index
    assert '<li><a href="Test-Regular-hinting.html">Test-Regular</a></li>' in index
    assert (
        '<li><a href="A%3Cb%3E%26%22%20%231-hinting.html">A&lt;b&gt;&amp;&quot; #1</a>'
        in index
    )
    assert '<a href="../other/Test-Other-hinting.html">' in index
    one_path = write_index_page(page_paths[:1], output_path, "one.html")
    assert '<div class="box-title">1 font</div>' in one_path.read_text()
    assert "<title>Hinting</title>" in index
    assert "only apply TrueType hinting on Windows" in index


def test_write_index_page_kinds(font_path, tmp_path):
    # Each font's hinting and kerning pages
    page_paths = [
        write_hinting_page(font_path, font_path, tmp_path),
        write_kerning_page(font_path, font_path, tmp_path),
    ]
    index = write_index_page(page_paths, tmp_path).read_text()
    assert "<title>Hinting and kerning</title>" in index
    assert '<div class="box-title">1 font</div>' in index
    assert (
        '<li>Test-Regular: <a href="Test-Regular-hinting.html">Hinting</a>, '
        '<a href="Test-Regular-kerning.html">Kerning</a></li>'
    ) in index
    kerning_index = write_index_page(page_paths[1:], tmp_path, "k.html").read_text()
    assert "<title>Kerning</title>" in kerning_index
    assert "TrueType hinting" not in kerning_index
    assert '<li><a href="Test-Regular-kerning.html">Test-Regular</a></li>' in (
        kerning_index
    )


def test_page_text_controls(font_path, tmp_path):
    page = write_hinting_page(font_path, font_path, tmp_path).read_text()
    # The sample text can be every character, Basic Latin or custom text, at the
    # font size, with its waterfall unrolled under it by a toggle
    choices = re.findall(r'<option value="(\w+)">', page)
    assert choices == ["all", "basic", "custom"]
    assert 'var TEXT_CHOICES = ["all", "basic", "custom"];' in page
    assert 'id="text-waterfall-toggle"\n  aria-controls="text-waterfall"' in page
    assert '<div id="text-waterfall" hidden></div>' in page


def test_page_url_settings(font_path, tmp_path):
    page = write_hinting_page(font_path, font_path, tmp_path).read_text()
    # The settings that can be given in the URL, which the hinting docs list
    params = re.findall(r'hashParam\("(\w+)"\)', page)
    assert params == [
        "style",
        "font",
        "ppem",
        "custom",
        "text",
        "waterfall",
        "linespacing",
        "sizes",
        "glyphsizes",
        "glyph",
        "filter",
        "capture",
    ]
    docs = Path(__file__).parent.parent.joinpath("docs", "hinting.md").read_text()
    for param in params:
        assert f"`{param}`" in docs
    # Each part of the page can be screenshotted on its own, once the fonts load
    for box_id in ("text-box", "waterfall", "glyphs-box"):
        assert f'<div class="box" id="{box_id}"' in page
    assert 'document.documentElement.setAttribute("data-ready", "true");' in page
