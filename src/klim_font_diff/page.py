"""
Writes a page to compare the TrueType hinting of two versions of a font in a
browser.
"""

import html
import json
import os
import re
import unicodedata
import urllib.parse
from collections.abc import Mapping, Sequence
from importlib import resources
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

# Each glyph is mapped to a codepoint from here, in Supplementary Private Use
# Area-A, so unencoded glyphs can be shown in a browser too
GLYPH_CODEPOINT_START = 0xF0000
_GLYPH_CODEPOINT_END = 0xFFFFD

# Characters left out of the sample text: combining marks, which would stack on
# the character before them, and characters that show nothing
_SAMPLE_SKIPPED_CATEGORIES = frozenset({"Mn", "Me", "Cc", "Cf", "Cs", "Zs", "Zl", "Zp"})


def add_glyph_codepoints(font_path: Path, output_path: Path) -> dict[str, int]:
    """
    Saves a copy of a font with a Private Use Area codepoint for each glyph, so
    unencoded glyphs can be shown in a browser too. Only the cmap table changes, so
    the hinting is kept. Returns the codepoint of each glyph.
    """
    # Tables that aren't loaded are saved as they are, e.g. glyf, fpgm, prep and cvt.
    # The glyph order is read from another copy, as reading it loads the post table,
    # which would then be recompiled.
    glyph_order_font = TTFont(font_path, lazy=True)
    glyph_order = glyph_order_font.getGlyphOrder()
    glyph_order_font.close()
    font = TTFont(font_path, lazy=True)
    font.setGlyphOrder(glyph_order)
    if len(glyph_order) > _GLYPH_CODEPOINT_END - GLYPH_CODEPOINT_START:
        raise ValueError(f"{font_path.name} has too many glyphs")
    # Except .notdef: a character mapped to it isn't saved, and browsers show it in
    # another font
    codepoints = {
        glyph_name: GLYPH_CODEPOINT_START + glyph_id
        for glyph_id, glyph_name in enumerate(glyph_order)
        if glyph_id != 0
    }
    cmap_table = font["cmap"]
    # A (3, 10) subtable is needed for codepoints above U+FFFF. Windows prefers it
    # to the (3, 1) subtable, so it needs the font's own mappings too.
    subtable = cmap_table.getcmap(3, 10)
    if subtable is None:
        subtable = CmapSubtable.newSubtable(12)
        subtable.platformID = 3
        subtable.platEncID = 10
        subtable.language = 0
        subtable.cmap = dict(font.getBestCmap())
        cmap_table.tables.append(subtable)
    subtable.cmap.update({codepoint: name for name, codepoint in codepoints.items()})
    font.save(output_path)
    font.close()
    return codepoints


def match_glyphs(
    before_font: TTFont,
    after_font: TTFont,
    old_names: Mapping[str, str | Sequence[str]] | None = None,
) -> list[tuple[str | None, str | None]]:
    """
    Matches the glyphs of the old and the new version of a font, without .notdef,
    and returns them in the order to show them, as (old name, new name), with None
    for a glyph that's only in one of the fonts.

    A glyph is matched by:

    - its old name in `old_names` (a new glyph's name: its old glyph's name), e.g.
      from the tool that renamed the glyphs. The old glyph can be matched with
      more than one new glyph, e.g. a glyph and the copy made from it. A new glyph
      can have several old names, if several old glyphs became one: it's matched
      with the first, and the others aren't shown, as they were replaced by it.
    - its name.
    - if it was renamed, its Unicode value, e.g. "Ahoi" in the old font and
      "Ahookabove" in the new one, if both are U+1EA2.

    The variants of a glyph that was renamed, by its old name in `old_names` or
    by its Unicode value, are matched too, if they're named with a suffix, e.g.
    "Ahoi.sc" and "Ahookabove.sc".

    The glyphs are in the new font's glyph order. A glyph that's only in the old
    font comes after the glyph it came after in the old font's glyph order. An old
    glyph that isn't matched but whose name is in the new font isn't shown: it was
    replaced by the glyph of that name, which `old_names` matches with another old
    glyph, e.g. "dotbelowcmb" when "dotbelow" was renamed "dotbelowcmb".
    """
    before_order = before_font.getGlyphOrder()[1:]
    after_order = after_font.getGlyphOrder()[1:]
    before_names = set(before_order)
    after_names = set(after_order)

    # Each new glyph's old glyph, and the other old glyphs it replaced, by their
    # new glyph
    old_for_new: dict[str, str] = {}
    replaced: dict[str, str] = {}
    for new_name, names in (old_names or {}).items():
        found = [
            name
            for name in ([names] if isinstance(names, str) else names)
            if name in before_names
        ]
        if new_name in after_names and found:
            old_for_new[new_name] = found[0]
            for name in found[1:]:
                replaced.setdefault(name, new_name)
    for name in after_order:
        if name in before_names and name not in old_for_new:
            old_for_new[name] = name

    # Renamed glyphs, among the glyphs that aren't matched yet
    unmatched_old = before_names - set(old_for_new.values()) - set(replaced)
    unmatched_new = {name for name in after_order if name not in old_for_new}
    renamed: dict[str, str] = {}

    def rename(old_name: str, new_name: str | None) -> None:
        if (
            new_name is not None
            and new_name in unmatched_new
            and old_name in unmatched_old
            and old_name not in renamed
            and new_name not in old_for_new
        ):
            renamed[old_name] = new_name
            old_for_new[new_name] = old_name

    after_cmap = after_font.getBestCmap()
    for codepoint, old_name in sorted(before_font.getBestCmap().items()):
        rename(old_name, after_cmap.get(codepoint))

    # The variants of renamed glyphs: those renamed by `old_names` (but not copied,
    # so the old glyph isn't in the new font), then by Unicode value
    renamed_bases: dict[str, str] = {}
    for new_name in after_order:
        old_name = old_for_new.get(new_name)
        if old_name is not None and old_name not in after_names:
            renamed_bases.setdefault(old_name, new_name)
    renamed_bases.update(renamed)
    for old_name in before_order:
        base, dot, suffix = old_name.partition(".")
        if dot and base in renamed_bases:
            rename(old_name, f"{renamed_bases[base]}.{suffix}")

    # Each matched old glyph's (first) new glyph
    new_for_old: dict[str, str] = {}
    for new_name in after_order:
        if new_name in old_for_new:
            new_for_old.setdefault(old_for_new[new_name], new_name)

    # The old font's glyphs that aren't in the new one, after the glyph before them
    # in the old font (by its new name), or None for the ones at the start. Old
    # glyphs replaced by a new glyph, of the same name or by `old_names`, are left
    # out.
    removed_after: dict[str | None, list[str]] = {}
    previous: str | None = None
    for name in before_order:
        if name in new_for_old:
            previous = new_for_old[name]
        elif name in replaced:
            previous = replaced[name]
        elif name in after_names:
            previous = name
        else:
            removed_after.setdefault(previous, []).append(name)

    glyphs: list[tuple[str | None, str | None]] = [
        (name, None) for name in removed_after.get(None, [])
    ]
    for name in after_order:
        glyphs.append((old_for_new.get(name), name))
        glyphs.extend((removed, None) for removed in removed_after.get(name, []))
    return glyphs


def _advance_widths(
    font: TTFont, locations: list[dict[str, float]]
) -> dict[int, tuple[float, ...]]:
    """
    Returns each character's advance width at the font's default location and at
    each of `locations` (a variable font's named instances), by its codepoint.
    """
    glyph_sets = [font.getGlyphSet()] + [
        font.getGlyphSet(location=location) for location in locations
    ]
    return {
        codepoint: tuple(glyph_set[name].width for glyph_set in glyph_sets)
        for codepoint, name in font.getBestCmap().items()
    }


def get_sample_text(font: TTFont) -> str:
    """
    Returns every character a font encodes, in codepoint order, for an overview of
    its glyph set, without combining marks or characters that show nothing.
    """
    return "".join(
        char
        for char in map(chr, sorted(font.getBestCmap()))
        if unicodedata.category(char) not in _SAMPLE_SKIPPED_CATEGORIES
    )


def get_font_names(font: TTFont) -> dict[str, str]:
    """
    Returns a font's family and style names, and its version number (from the name
    table, e.g. "2.001" from "Version 2.001;hotconv 1.0"), for the page's titles.
    """
    name_table = font["name"]
    version = name_table.getDebugName(5)
    if version is None:
        version_number = f"{font['head'].fontRevision:.3f}"
    else:
        version_number = re.sub(
            r"^version\s*", "", version.split(";")[0].strip(), flags=re.IGNORECASE
        )
    return {
        "family": name_table.getBestFamilyName() or "",
        "style": name_table.getBestSubFamilyName() or "",
        "version": version_number,
    }


def get_named_instances(font: TTFont) -> list[tuple[str, dict[str, float]]]:
    """
    Returns a variable font's named instances as (name, coordinates). Instances
    without a Windows English name are left out.
    """
    if "fvar" not in font:
        return []
    instances: list[tuple[str, dict[str, float]]] = []
    for instance in font["fvar"].instances:
        name = font["name"].getName(instance.subfamilyNameID, 3, 1, 0x409)
        if name is not None:
            instances.append((name.toUnicode(), instance.coordinates))
    return instances


def _css_url(filename: str) -> str:
    """
    Returns a file's name for a CSS url() in a page's <style>, where HTML entities
    aren't decoded, so it's URL-encoded instead (e.g. "#" would start a fragment).
    """
    return urllib.parse.quote(filename)


def _copy_font(filename: str, output_path: Path) -> str:
    """
    Copies a font from the package's fonts folder next to the page, as
    "hinting-<file name>", and returns its name for a CSS url(), so the page needs
    no internet connection. The fonts are Adobe NotDef
    (https://github.com/adobe-fonts/adobe-notdef, at commit 1f1f863) and Adobe
    Blank (https://github.com/adobe-fonts/adobe-blank, at commit 19279e6), under the
    SIL Open Font License 1.1, with their licences next to them. They're files
    rather than data URLs because Chromium on Linux sometimes renders the page's
    LCD-antialiased text differently from run to run when they're data URLs, which
    makes its screenshots differ by a pixel.
    """
    font_name = f"hinting-{filename}"
    font_data = (
        resources.files("klim_font_diff").joinpath("fonts", filename).read_bytes()
    )
    output_path.joinpath(font_name).write_bytes(font_data)
    return _css_url(font_name)


# klim-font-diff's UI, which write_ui_assets() copies next to a page
UI_CSS_FILENAME = "klim-font-diff-ui.css"
UI_JS_FILENAME = "klim-font-diff-ui.js"


def write_ui_assets(output_path: Path) -> list[Path]:
    """
    Copies klim-font-diff's UI into `output_path`: its stylesheet (`UI_CSS_FILENAME`)
    and script (`UI_JS_FILENAME`), which the hinting and kerning pages use, and
    other pages can use to look and work like them, e.g. the other pages of a diff
    report. The script puts its functions on `window.KlimFontDiffUI` (see "Reusing
    the page's design" in docs/python-api.md). Returns the files' paths.
    """
    output_path.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for filename in (UI_CSS_FILENAME, UI_JS_FILENAME):
        path = output_path.joinpath(filename)
        path.write_bytes(
            resources.files("klim_font_diff").joinpath(filename).read_bytes()
        )
        paths.append(path)
    return paths


def _script_json(value: object) -> str:
    # Escape "</" so the data can't close the script element
    return json.dumps(value).replace("</", "<\\/")


def write_hinting_page(
    before_path: Path,
    after_path: Path,
    output_path: Path,
    page_name: str | None = None,
    old_names: Mapping[str, str | Sequence[str]] | None = None,
) -> Path:
    """
    Writes a page to inspect the TrueType hinting of two versions of a font on
    Windows: every glyph, encoded or not, in both fonts at a chosen size in pixels
    per em, and a waterfall of a glyph's sizes. The page and copies of the fonts are
    saved in `output_path`, and the page is named `page_name` (by default, the new
    font's name with "-hinting.html"). Glyphs are matched by `old_names` (a new
    glyph's name: its old glyph's name, or a list of them, the first matched and
    the others replaced), if given, then by name, then by Unicode value (see
    `match_glyphs()`). Returns the page's path.
    """
    output_path.mkdir(parents=True, exist_ok=True)
    page_path = output_path.joinpath(page_name or f"{after_path.stem}-hinting.html")
    before_font_name = f"hinting-old-{after_path.name}"
    after_font_name = f"hinting-new-{after_path.name}"
    before_codepoints = add_glyph_codepoints(
        before_path, output_path.joinpath(before_font_name)
    )
    after_codepoints = add_glyph_codepoints(
        after_path, output_path.joinpath(after_font_name)
    )
    # Closed even if reading them fails, e.g. so the files aren't kept open (and
    # locked on Windows) while the CLI goes on to the next font
    with (
        TTFont(before_path, lazy=True) as before_font,
        TTFont(after_path, lazy=True) as after_font,
    ):
        # Each glyph's Unicode values, in the new font, or in the old one if it isn't
        # in the new one
        unicodes: dict[str, dict[str, list[int]]] = {"old": {}, "new": {}}
        for key, font in (("old", before_font), ("new", after_font)):
            for codepoint, name in sorted(font.getBestCmap().items()):
                unicodes[key].setdefault(name, []).append(codepoint)
        # Each glyph by its new name, and by its old name too if it was renamed
        glyphs = [
            {
                "name": new_name or old_name,
                "oldName": old_name if new_name and old_name != new_name else None,
                "old": before_codepoints[old_name] if old_name else None,
                "new": after_codepoints[new_name] if new_name else None,
                "unicodes": (
                    unicodes["new"].get(new_name, [])
                    if new_name
                    else unicodes["old"].get(old_name or "", [])
                ),
            }
            for old_name, new_name in match_glyphs(before_font, after_font, old_names)
        ]
        names = {"old": get_font_names(before_font), "new": get_font_names(after_font)}
        instances = [
            {"name": name, "coords": coords}
            for name, coords in get_named_instances(after_font)
        ]
        # Every character of both fonts, ordered so that switching between the
        # fonts doesn't move the text, only its end: the characters they both have
        # with the same width (at every named instance) first, then those whose
        # width changed, then those only in the new font, then those only in the
        # old one, which aren't shown in the other font.
        new_text = get_sample_text(after_font)
        old_text = get_sample_text(before_font)
        locations = [coords for _, coords in get_named_instances(after_font)]
        new_widths = _advance_widths(after_font, locations)
        old_widths = _advance_widths(before_font, locations)
        in_both = [char for char in new_text if char in old_text]
        shared_text = "".join(
            c for c in in_both if new_widths[ord(c)] == old_widths[ord(c)]
        ) + "".join(c for c in in_both if new_widths[ord(c)] != old_widths[ord(c)])
        sample_text = (
            shared_text
            + "".join(char for char in new_text if char not in old_text)
            + "".join(char for char in old_text if char not in new_text)
        )
    data = {
        "glyphs": glyphs,
        # .notdef's codepoint, which neither font's copy maps (see
        # add_glyph_codepoints()), for glyphs that are only in one of the fonts
        "missingCodepoint": GLYPH_CODEPOINT_START,
        "names": names,
        "instances": instances,
        "sampleText": sample_text,
        # Only the characters in both fonts, for screenshots, so a character that
        # was added or removed doesn't change the text's screenshot: the glyphs'
        # screenshots show it
        "sharedText": shared_text,
    }
    template = (
        resources.files("klim_font_diff").joinpath("page.html").read_text("utf-8")
    )
    ui_css_path, ui_js_path = write_ui_assets(output_path)
    page_path.write_text(
        template.replace("{{title}}", html.escape(after_path.name))
        .replace("{{ui_css}}", _css_url(ui_css_path.name))
        .replace("{{ui_js}}", _css_url(ui_js_path.name))
        .replace("{{before_font}}", _css_url(before_font_name))
        .replace("{{after_font}}", _css_url(after_font_name))
        .replace("{{notdef_font}}", _copy_font("AND-Regular.otf", output_path))
        .replace("{{blank_font}}", _copy_font("AdobeBlank.otf", output_path))
        .replace("{{hinting_json}}", _script_json(data)),
        encoding="utf-8",
    )
    return page_path


_INDEX_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
/* The look of the hinting pages (see page.html) */
html {{ font-family: sans-serif; }}
body {{ font-family: Helvetica; }}
.box-title {{ width: 100%; font-size: 8pt; font-weight: 700;
  border-top: 1px solid black; padding-top: 5px; margin-bottom: 10pt;
  display: block; }}
.warning {{ font-size: 9pt; }}
ul {{ padding: 0; list-style: none; }}
li {{ margin-bottom: 4pt; }}
a {{ color: black; }}
</style>
</head>
<body>
<h2><b>{title}</b></h2>
{warning}<div class="box-title">{count}</div>
<ul>
{links}
</ul>
</body>
</html>
"""
_HINTING_WARNING = """<p class="warning">Browsers only apply TrueType hinting on Windows, so open the
hinting pages on Windows to inspect it. Open them in the same tab to keep the same
settings on each page.</p>
"""
# The pages' types, by the end of their names, in the order they're linked
_PAGE_TYPES = {"-hinting": "Hinting", "-kerning": "Kerning"}


def _page_link(page_path: Path, output_path: Path, text: str) -> str:
    href = urllib.parse.quote(Path(os.path.relpath(page_path, output_path)).as_posix())
    return f'<a href="{html.escape(href)}">{html.escape(text)}</a>'


def write_index_page(
    page_paths: list[Path], output_path: Path, page_name: str = "index.html"
) -> Path:
    """
    Writes a page that links to the hinting and kerning pages of fonts, e.g. of
    each font of a family, in `output_path`, named `page_name`. A font's pages are
    found by their names, e.g. "Family-Bold-hinting.html" and
    "Family-Bold-kerning.html". Returns the page's path.
    """
    output_path.mkdir(parents=True, exist_ok=True)
    index_path = output_path.joinpath(page_name)
    # Each font's pages, by its name, and their types, in the pages' order
    fonts: dict[str, dict[str, Path]] = {}
    for page_path in page_paths:
        stem, page_type = page_path.stem, ""
        for suffix, name in _PAGE_TYPES.items():
            if stem.endswith(suffix):
                stem, page_type = stem.removesuffix(suffix), name
                break
        fonts.setdefault(stem, {})[page_type] = page_path
    types = [
        name for name in _PAGE_TYPES.values() if any(name in p for p in fonts.values())
    ]
    if any("" in pages for pages in fonts.values()):
        types.append("")
    if len(types) == 1:
        # One page for each font, linked by the font's name
        links = [
            f"<li>{_page_link(pages[types[0]], output_path, stem)}</li>"
            for stem, pages in fonts.items()
        ]
    else:
        links = [
            f"<li>{html.escape(stem)}: "
            + ", ".join(
                _page_link(pages[name], output_path, name or "Page")
                for name in types
                if name in pages
            )
            + "</li>"
            for stem, pages in fonts.items()
        ]
    title = " and ".join(name for name in types if name) or "Pages"
    index_path.write_text(
        _INDEX_TEMPLATE.format(
            title=html.escape(title[:1] + title[1:].lower()),
            warning=_HINTING_WARNING if "Hinting" in types else "",
            count=f"{len(fonts)} font{'' if len(fonts) == 1 else 's'}",
            links="\n".join(links),
        ),
        encoding="utf-8",
    )
    return index_path
