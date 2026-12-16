"""
Reads the kerning of two versions of a font, compares it, and writes a page of the
pairs that changed.

The kerning is read from the GPOS table's `kern` feature, as a browser applies it
to a pair of glyphs, or from the `kern` table if the font has no `kern` feature in
its GPOS table. Contextual kerning isn't read, but the page says if a font has it
(see get_uncompared_kerning()).
"""

import html
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Any

from fontTools.misc.roundTools import otRound
from fontTools.ttLib import TTFont
from fontTools.varLib.models import normalizeLocation, piecewiseLinearMap
from fontTools.varLib.varStore import VarStoreInstancer

from klim_font_diff.page import (
    GLYPH_CODEPOINT_START,
    _copy_font,
    _css_url,
    _script_json,
    add_glyph_codepoints,
    get_font_names,
    get_named_instances,
    match_glyphs,
    write_ui_assets,
)

# A pair's value: the first glyph's position and advance adjustments, then the
# second glyph's, as in a GPOS ValueRecord, e.g. (0, 0, -50, 0, 0, 0, 0, 0) for a
# pair whose first glyph's advance is 50 units shorter
KerningValue = tuple[int, int, int, int, int, int, int, int]
# Each pair's value, by (first glyph, second glyph), for the pairs that are kerned
Kerning = dict[tuple[str, str], KerningValue]

# A ValueRecord's fields, and their Device tables' fields
_VALUE_FIELDS = (
    ("XPlacement", "XPlaDevice"),
    ("YPlacement", "YPlaDevice"),
    ("XAdvance", "XAdvDevice"),
    ("YAdvance", "YAdvDevice"),
)
_NO_VALUE: KerningValue = (0, 0, 0, 0, 0, 0, 0, 0)

# GPOS lookup types and flags
_PAIR_ADJUSTMENT = 2
_EXTENSION = 9
# The GPOS lookup types that get_uncompared_kerning() describes, by their type
_LOOKUP_TYPE_NAMES = {
    1: "single adjustments",
    7: "contextual kerning",
    8: "chained contextual kerning",
}
_IGNORE_BASE_GLYPHS = 0x2
_IGNORE_LIGATURES = 0x4
_IGNORE_MARKS = 0x8
_USE_MARK_FILTERING_SET = 0x10
_MARK_ATTACHMENT_TYPE = 0xFF00
# GDEF glyph classes
_BASE_GLYPH = 1
_LIGATURE_GLYPH = 2
_MARK_GLYPH = 3


@dataclass(frozen=True)
class KerningLocation:
    """
    A location in a font's design space that its kerning is compared at: a
    variable font's named instance, by its name and coordinates, or a static
    font's only location, "Default", without coordinates.
    """

    name: str
    coords: Mapping[str, float]


@dataclass(frozen=True)
class KerningPair:
    """
    A pair whose kerning changed, by its glyphs' names in the new font, with its
    value at each location in the old and the new font, or None where the pair
    isn't kerned.
    """

    left: str
    right: str
    old: tuple[KerningValue | None, ...]
    new: tuple[KerningValue | None, ...]


@dataclass(frozen=True)
class KerningDiff:
    """
    The kerning pairs that changed between two versions of a font, at each of
    `locations`, and the glyphs that were renamed (old name: new name), whose pairs
    are compared under their new names. `uncompared` describes the kerning that
    either font has but isn't compared, and which fonts have it, e.g. "the dist
    feature, in the new font" (see `get_uncompared_kerning()`).
    """

    locations: tuple[KerningLocation, ...]
    pairs: tuple[KerningPair, ...]
    renames: Mapping[str, str]
    uncompared: tuple[str, ...] = ()


def get_kerning_locations(font: TTFont) -> list[KerningLocation]:
    """
    Returns the locations to compare a font's kerning at: a variable font's named
    instances, or else the font's default location.
    """
    instances = get_named_instances(font)
    if not instances:
        return [KerningLocation("Default", {})]
    return [KerningLocation(name, dict(coords)) for name, coords in instances]


def _ignored_glyphs(font: TTFont, lookup: Any) -> set[str]:
    """
    Returns the glyphs that a lookup skips, by its lookup flags and the GDEF
    table's glyph classes: kerning doesn't apply to a pair with one of them.
    """
    flags = lookup.LookupFlag
    if "GDEF" not in font:
        return set()
    gdef = font["GDEF"].table
    glyph_classes = gdef.GlyphClassDef.classDefs if gdef.GlyphClassDef else {}
    ignored_classes = set()
    if flags & _IGNORE_BASE_GLYPHS:
        ignored_classes.add(_BASE_GLYPH)
    if flags & _IGNORE_LIGATURES:
        ignored_classes.add(_LIGATURE_GLYPH)
    if flags & _IGNORE_MARKS:
        ignored_classes.add(_MARK_GLYPH)
    ignored = {name for name, cls in glyph_classes.items() if cls in ignored_classes}
    marks = {name for name, cls in glyph_classes.items() if cls == _MARK_GLYPH}
    if flags & _USE_MARK_FILTERING_SET and getattr(gdef, "MarkGlyphSetsDef", None):
        mark_set = set(gdef.MarkGlyphSetsDef.Coverage[lookup.MarkFilteringSet].glyphs)
        ignored |= marks - mark_set
    elif flags & _MARK_ATTACHMENT_TYPE and gdef.MarkAttachClassDef:
        attach_type = (flags & _MARK_ATTACHMENT_TYPE) >> 8
        attach_classes = gdef.MarkAttachClassDef.classDefs
        ignored |= {name for name in marks if attach_classes.get(name) != attach_type}
    return ignored


def _kern_lookups(font: TTFont, feature_tag: str = "kern") -> list[Any]:
    """
    Returns the lookups of the GPOS table's `kern` feature, or another feature, in
    every script and language, in the order they're applied.
    """
    if "GPOS" not in font:
        return []
    gpos = font["GPOS"].table
    if not gpos.FeatureList or not gpos.LookupList:
        return []
    indices: set[int] = set()
    for record in gpos.FeatureList.FeatureRecord:
        if record.FeatureTag == feature_tag:
            indices.update(record.Feature.LookupListIndex)
    return [gpos.LookupList.Lookup[index] for index in sorted(indices)]


def _lookup_type(lookup: Any) -> int:
    # The type of a lookup's subtables, through an extension lookup
    if lookup.LookupType == _EXTENSION and lookup.SubTable:
        return int(lookup.SubTable[0].ExtensionLookupType)
    return int(lookup.LookupType)


def get_uncompared_kerning(font: TTFont) -> list[str]:
    """
    Returns descriptions of the kerning in a `TTFont` that `get_kerning()` doesn't
    read, e.g. "chained contextual kerning (GPOS lookup type 8) in the kern
    feature": the `kern` feature's lookups that aren't pair adjustments, and the
    `dist` feature. Returns an empty list if all its kerning is read.
    """
    uncompared: list[str] = []
    for lookup_type in sorted(
        {_lookup_type(lookup) for lookup in _kern_lookups(font)} - {_PAIR_ADJUSTMENT}
    ):
        name = _LOOKUP_TYPE_NAMES.get(lookup_type, "positioning")
        uncompared.append(
            f"{name} (GPOS lookup type {lookup_type}) in the kern feature"
        )
    if _kern_lookups(font, "dist"):
        uncompared.append("the dist feature")
    return uncompared


# A pair's ValueRecords, from each lookup that kerns it: (Value1, Value2)
_PairRecords = dict[tuple[str, str], list[tuple[Any, Any]]]


def _has_value(record: Any) -> bool:
    return record is not None and any(
        getattr(record, field, 0) or getattr(record, device, None) is not None
        for field, device in _VALUE_FIELDS
    )


def _read_lookup(
    lookup: Any, glyph_order: Sequence[str], ignored: set[str], records: _PairRecords
) -> None:
    """
    Adds the ValueRecords of a pair adjustment lookup's pairs to `records`. As in
    a browser, a pair is kerned by the first of the lookup's subtables that covers
    it. A class-based subtable covers every pair whose first glyph it covers.
    """
    lookup_records: dict[tuple[str, str], tuple[Any, Any]] = {}
    # First glyphs that a class-based subtable covers, for every second glyph
    covered_firsts: set[str] = set()
    for subtable in lookup.SubTable:
        if lookup.LookupType == _EXTENSION:
            if subtable.ExtensionLookupType != _PAIR_ADJUSTMENT:
                continue
            subtable = subtable.ExtSubTable
        elif lookup.LookupType != _PAIR_ADJUSTMENT:
            continue
        firsts = [
            name
            for name in subtable.Coverage.glyphs
            if name not in covered_firsts and name not in ignored
        ]
        if subtable.Format == 1:
            coverage_index = {
                name: i for i, name in enumerate(subtable.Coverage.glyphs)
            }
            for first in firsts:
                pair_set = subtable.PairSet[coverage_index[first]]
                for pair_record in pair_set.PairValueRecord:
                    second = pair_record.SecondGlyph
                    if second in ignored:
                        continue
                    value1 = getattr(pair_record, "Value1", None)
                    value2 = getattr(pair_record, "Value2", None)
                    lookup_records.setdefault((first, second), (value1, value2))
        elif subtable.Format == 2:
            class1_defs = subtable.ClassDef1.classDefs
            class2_defs = subtable.ClassDef2.classDefs
            # Each class's second glyphs: class 0 is every glyph not in another
            seconds_by_class: dict[int, list[str]] = {}
            for name in glyph_order:
                if name not in ignored:
                    seconds_by_class.setdefault(class2_defs.get(name, 0), []).append(
                        name
                    )
            for first in firsts:
                class1_record = subtable.Class1Record[class1_defs.get(first, 0)]
                for class2, class2_record in enumerate(class1_record.Class2Record):
                    value1 = getattr(class2_record, "Value1", None)
                    value2 = getattr(class2_record, "Value2", None)
                    if not (_has_value(value1) or _has_value(value2)):
                        continue
                    for second in seconds_by_class.get(class2, []):
                        lookup_records.setdefault((first, second), (value1, value2))
            covered_firsts.update(firsts)
    for pair, values in lookup_records.items():
        records.setdefault(pair, []).append(values)


def _read_records(font: TTFont) -> _PairRecords:
    """
    Returns each kerned pair's ValueRecords, from each lookup of the GPOS table's
    `kern` feature that kerns it.
    """
    glyph_order = font.getGlyphOrder()
    records: _PairRecords = {}
    for lookup in _kern_lookups(font):
        _read_lookup(lookup, glyph_order, _ignored_glyphs(font, lookup), records)
    return records


def _normalized_location(font: TTFont, coords: Mapping[str, float]) -> dict[str, float]:
    """
    Returns a location in a variable font's design space, in user coordinates, as
    normalized coordinates, mapped by the avar table if it has one. Axes the font
    doesn't have are left out, and those not given are at their default.
    """
    axes = {
        axis.axisTag: (axis.minValue, axis.defaultValue, axis.maxValue)
        for axis in font["fvar"].axes
    }
    location = normalizeLocation(
        {tag: value for tag, value in coords.items() if tag in axes}, axes
    )
    if "avar" in font:
        for tag, mapping in font["avar"].segments.items():
            if tag in location and mapping:
                location[tag] = piecewiseLinearMap(location[tag], mapping)
    return location


def _value(records: list[tuple[Any, Any]], instancer: Any) -> KerningValue:
    """
    Returns a pair's value, from the ValueRecords of each lookup that kerns it, at
    a variable font's location (with `instancer`), or at its default location.
    """
    totals = [0.0] * 8
    for value1, value2 in records:
        for offset, record in ((0, value1), (4, value2)):
            if record is None:
                continue
            for index, (field, device_field) in enumerate(_VALUE_FIELDS):
                totals[offset + index] += getattr(record, field, 0) or 0
                device = getattr(record, device_field, None)
                if (
                    instancer is not None
                    and device is not None
                    and device.DeltaFormat == 0x8000
                ):
                    # A variation index: the delta set's outer and inner indices
                    totals[offset + index] += instancer[
                        (device.StartSize << 16) + device.EndSize
                    ]
    return tuple(otRound(total) for total in totals)


def _kern_table_kerning(font: TTFont) -> Kerning:
    """
    Returns the kerning of a font's `kern` table, from its format 0 subtables, for
    fonts without a `kern` feature in their GPOS table.
    """
    kerning: Kerning = {}
    if "kern" not in font:
        return kerning
    for subtable in font["kern"].kernTables:
        if getattr(subtable, "format", None) != 0:
            continue
        for pair, x_advance in subtable.kernTable.items():
            kerning.setdefault(pair, (0, 0, x_advance, 0, 0, 0, 0, 0))
    return {pair: value for pair, value in kerning.items() if value != _NO_VALUE}


def get_kerning(
    font: TTFont, locations: Sequence[KerningLocation] | None = None
) -> list[Kerning]:
    """
    Returns a font's kerning at each of `locations` (by default, its default
    location), as each kerned pair's value by its glyphs' names. A variable font's
    kerning is read at the locations' coordinates, and a static font's is the same
    at every location. Pairs whose value is 0 are left out.
    """
    if locations is None:
        locations = [KerningLocation("Default", {})]
    if not _kern_lookups(font):
        table_kerning = _kern_table_kerning(font)
        return [dict(table_kerning) for _ in locations]
    records = _read_records(font)
    instancers: list[Any] = []
    gdef = font["GDEF"].table if "GDEF" in font else None
    var_store = getattr(gdef, "VarStore", None) if gdef is not None else None
    for location in locations:
        if var_store is None or "fvar" not in font:
            instancers.append(None)
        else:
            instancers.append(
                VarStoreInstancer(
                    var_store,
                    font["fvar"].axes,
                    _normalized_location(font, location.coords),
                )
            )
    kernings: list[Kerning] = []
    for instancer in instancers:
        kerning: Kerning = {}
        for pair, pair_records in records.items():
            value = _value(pair_records, instancer)
            if value != _NO_VALUE:
                kerning[pair] = value
        kernings.append(kerning)
    return kernings


def get_glyph_renames(
    before_font: TTFont,
    after_font: TTFont,
    old_names: Mapping[str, str | Sequence[str]] | None = None,
) -> dict[str, str]:
    """
    Returns the old font's glyphs that were renamed in the new font, as {old name:
    new name}, matched like the hinting page's glyphs (see `match_glyphs()`): by
    `old_names` (a new glyph's name: its old glyph's name), then by Unicode value.
    A glyph that's still in the new font under its old name wasn't renamed, even if
    it was copied to a new glyph.
    """
    after_names = set(after_font.getGlyphOrder())
    renames: dict[str, str] = {}
    for old_name, new_name in match_glyphs(before_font, after_font, old_names):
        if (
            old_name is not None
            and new_name is not None
            and old_name != new_name
            and old_name not in after_names
        ):
            renames.setdefault(old_name, new_name)
    return renames


def diff_kerning(
    before_font: TTFont,
    after_font: TTFont,
    old_names: Mapping[str, str | Sequence[str]] | None = None,
) -> KerningDiff:
    """
    Compares the kerning of two versions of a font, at the new font's named
    instances if it's a variable font (or else the old font's), or at the default
    location. The old font's renamed glyphs (see `get_glyph_renames()`) are
    compared under their new names, so their pairs don't show as removed and added.
    """
    location_font = after_font if "fvar" in after_font else before_font
    locations = tuple(get_kerning_locations(location_font))
    renames = get_glyph_renames(before_font, after_font, old_names)
    before = [
        {
            (renames.get(left, left), renames.get(right, right)): value
            for (left, right), value in kerning.items()
        }
        for kerning in get_kerning(before_font, locations)
    ]
    after = get_kerning(after_font, locations)
    pair_names = set().union(*before, *after)
    after_order = {name: i for i, name in enumerate(after_font.getGlyphOrder())}
    before_order = {
        renames.get(name, name): i for i, name in enumerate(before_font.getGlyphOrder())
    }

    def sort_key(pair: tuple[str, str]) -> tuple[tuple[int, int, str], ...]:
        # In the new font's glyph order, then the old font's, then by name
        return tuple(
            (
                0 if name in after_order else 1,
                after_order.get(name, before_order.get(name, 0)),
                name,
            )
            for name in pair
        )

    pairs = []
    for pair in sorted(pair_names, key=sort_key):
        old = tuple(kerning.get(pair) for kerning in before)
        new = tuple(kerning.get(pair) for kerning in after)
        if old != new:
            pairs.append(KerningPair(pair[0], pair[1], old, new))
    uncompared = _describe_uncompared(
        get_uncompared_kerning(before_font), get_uncompared_kerning(after_font)
    )
    return KerningDiff(locations, tuple(pairs), renames, tuple(uncompared))


def _value_json(value: KerningValue | None) -> int | list[int] | None:
    # Most pairs only change the first glyph's advance, so it's given on its own
    if value is None:
        return None
    if value[:2] == (0, 0) and value[3:] == (0, 0, 0, 0, 0):
        return value[2]
    return list(value)


def _describe_uncompared(old: list[str], new: list[str]) -> list[str]:
    # Each kind of kerning that isn't compared, with the fonts that have it, e.g.
    # "the dist feature, in the new font"
    descriptions: list[str] = []
    for description in [*old, *new]:
        if any(text.startswith(f"{description},") for text in descriptions):
            continue
        in_old = description in old
        in_new = description in new
        fonts = (
            "both fonts"
            if in_old and in_new
            else ("the old font" if in_old else "the new font")
        )
        descriptions.append(f"{description}, in {fonts}")
    return descriptions


def _context(char: str | None) -> str:
    # The glyph to set a pair between, matching the pair's case: "n" for lowercase,
    # "0" for figures, and "H" for the rest
    category = unicodedata.category(char) if char else ""
    if category == "Ll":
        return "n"
    if category == "Nd":
        return "0"
    return "H"


def write_kerning_page(
    before_path: Path,
    after_path: Path,
    output_path: Path,
    page_name: str | None = None,
    old_names: Mapping[str, str | Sequence[str]] | None = None,
) -> Path:
    """
    Writes a page of the kerning pairs that were added, removed or modified between
    two versions of a font, at each of a variable font's named instances, with each
    pair set between other glyphs in the old or the new font, and the glyphs that
    were renamed. The page and copies of the fonts are saved in `output_path`, and
    the page is named `page_name` (by default, the new font's name with
    "-kerning.html"). Renamed glyphs are matched by `old_names`, as on the hinting
    page, then by Unicode value (see `diff_kerning()`). Returns the page's path.
    """
    return write_kerning_page_and_diff(
        before_path, after_path, output_path, page_name, old_names
    )[0]


def write_kerning_page_and_diff(
    before_path: Path,
    after_path: Path,
    output_path: Path,
    page_name: str | None = None,
    old_names: Mapping[str, str | Sequence[str]] | None = None,
) -> tuple[Path, KerningDiff]:
    """
    Writes a page of the kerning pairs that were added, removed or modified between
    two versions of a font, at each of a variable font's named instances, with each
    pair set between other glyphs in the old or the new font, and the glyphs that
    were renamed. The page and copies of the fonts are saved in `output_path`, and
    the page is named `page_name` (by default, the new font's name with
    "-kerning.html"). Renamed glyphs are matched by `old_names`, as on the hinting
    page, then by Unicode value (see `diff_kerning()`). Returns the page's path and
    the kerning's `KerningDiff`, e.g. for `kerning_summary()`.
    """
    output_path.mkdir(parents=True, exist_ok=True)
    page_path = output_path.joinpath(page_name or f"{after_path.stem}-kerning.html")
    before_font_name = f"kerning-old-{after_path.name}"
    after_font_name = f"kerning-new-{after_path.name}"
    # With a codepoint for each glyph, so unencoded glyphs' pairs can be shown too
    before_codepoints = add_glyph_codepoints(
        before_path, output_path.joinpath(before_font_name)
    )
    after_codepoints = add_glyph_codepoints(
        after_path, output_path.joinpath(after_font_name)
    )
    with (
        TTFont(before_path, lazy=True) as before_font,
        TTFont(after_path, lazy=True) as after_font,
    ):
        diff = diff_kerning(before_font, after_font, old_names)
        names = {"old": get_font_names(before_font), "new": get_font_names(after_font)}
        cmaps = {"old": before_font.getBestCmap(), "new": after_font.getBestCmap()}
    old_name_for = {new: old for old, new in diff.renames.items()}
    chars: dict[str, str] = {}
    for key, glyph_renames in (("old", diff.renames), ("new", {})):
        for codepoint, name in sorted(cmaps[key].items(), reverse=True):
            # The lowest codepoint wins, and the new font's
            chars[glyph_renames.get(name, name)] = chr(codepoint)

    def glyph_char(name: str) -> str | None:
        # A glyph's character, or its base glyph's, e.g. "a" for "a.sc"
        return chars.get(name) or chars.get(name.split(".")[0])

    glyphs: dict[str, dict[str, Any]] = {}
    for pair in diff.pairs:
        for name in (pair.left, pair.right):
            if name not in glyphs:
                glyphs[name] = {
                    "old": before_codepoints.get(old_name_for.get(name, name)),
                    "new": after_codepoints.get(name),
                    "context": _context(glyph_char(name)),
                }
    data = {
        "locations": [
            {"name": location.name, "coords": dict(location.coords)}
            for location in diff.locations
        ],
        "variable": any(location.coords for location in diff.locations),
        "names": names,
        "pairs": [
            {
                "l": pair.left,
                "r": pair.right,
                "o": [_value_json(value) for value in pair.old],
                "n": [_value_json(value) for value in pair.new],
            }
            for pair in diff.pairs
        ],
        "glyphs": glyphs,
        # The glyphs that pairs are set between, in each font, if it has them
        "contexts": {
            key: {
                char: ord(char) if ord(char) in cmaps[key] else None
                for char in ("H", "n", "0")
            }
            for key in ("old", "new")
        },
        # .notdef's codepoint, which neither font's copy maps (see
        # add_glyph_codepoints()), for glyphs that are only in one of the fonts
        "missingCodepoint": GLYPH_CODEPOINT_START,
        "renames": sorted(diff.renames.items()),
        # The kerning that isn't compared, in either font, and which fonts have it
        "uncompared": list(diff.uncompared),
    }
    template = (
        resources.files("klim_font_diff").joinpath("kerning.html").read_text("utf-8")
    )
    ui_css_path, ui_js_path = write_ui_assets(output_path)
    page_path.write_text(
        template.replace("{{title}}", html.escape(after_path.name))
        .replace("{{ui_css}}", _css_url(ui_css_path.name))
        .replace("{{ui_js}}", _css_url(ui_js_path.name))
        .replace("{{before_font}}", _css_url(before_font_name))
        .replace("{{after_font}}", _css_url(after_font_name))
        .replace("{{notdef_font}}", _copy_font("AND-Regular.otf", output_path))
        .replace("{{kerning_json}}", _script_json(data)),
        encoding="utf-8",
    )
    return page_path, diff


def _format_value(value: KerningValue | None) -> str:
    # As on the page: the first glyph's x advance, e.g. "-50", or each field that
    # isn't 0, e.g. "x advance -50, second y placement 10", or "–" if not kerned
    if value is None:
        return "–"
    if not any(value[:2] + value[3:]):
        return str(value[2])
    fields = ("x placement", "y placement", "x advance", "y advance")
    parts = [
        f"{'second ' if index >= 4 else ''}{fields[index % 4]} {field}"
        for index, field in enumerate(value)
        if field
    ]
    return ", ".join(parts)


def _markdown(text: str) -> str:
    # Text in a Markdown table cell, without its own formatting
    return "".join(f"\\{char}" if char in "\\`*_[]<>|#" else char for char in text)


def kerning_summary(
    diffs: Sequence[tuple[str, KerningDiff]], max_pairs: int = 20
) -> str:
    """
    Returns a Markdown summary of fonts' kerning diffs, e.g. for a pull request or
    a GitHub Actions job summary: how many pairs were added, removed and modified
    in each font (at any of a variable font's instances), how many glyphs were
    renamed, the first `max_pairs` pairs that changed, and the kerning that isn't
    compared. Each diff is given with the font's name, e.g. "Family-Regular".
    """
    lines = ["## Kerning", ""]
    if not diffs:
        return "\n".join([*lines, "No fonts' kerning was compared.", ""])
    lines += [
        "| Font | Added | Removed | Modified | Renamed glyphs |",
        "|---|--:|--:|--:|--:|",
    ]
    changed: list[tuple[str, str, KerningPair, int]] = []
    variable = any(len(diff.locations) > 1 for _, diff in diffs)
    total = 0
    for name, diff in diffs:
        counts = {"added": 0, "removed": 0, "modified": 0}
        for pair in diff.pairs:
            if all(value is None for value in pair.old):
                counts["added"] += 1
            elif all(value is None for value in pair.new):
                counts["removed"] += 1
            else:
                counts["modified"] += 1
            # Its first location where it changed
            index = next(
                i
                for i, (old, new) in enumerate(zip(pair.old, pair.new, strict=True))
                if old != new
            )
            changed.append((name, diff.locations[index].name, pair, index))
        total += len(diff.pairs)
        lines.append(
            f"| {_markdown(name)} | {counts['added']} | {counts['removed']} | "
            f"{counts['modified']} | {len(diff.renames)} |"
        )
    lines.append("")
    if variable:
        lines.append(
            "A variable font's pairs are counted if they changed at any of its named "
            "instances."
        )
        lines.append("")
    if total:
        shown = changed[:max_pairs]
        lines.append(
            f"The first {len(shown)} of {total} pairs that changed:"
            if len(shown) < total
            else "The pairs that changed:"
        )
        lines.append("")
        instance = "Instance | " if variable else ""
        lines += [
            f"| Font | {instance}Left | Right | Old | New |",
            f"|---|{'---|' if variable else ''}---|---|--:|--:|",
        ]
        for name, location, pair, index in shown:
            instance = f"{_markdown(location)} | " if variable else ""
            lines.append(
                f"| {_markdown(name)} | {instance}{_markdown(pair.left)} | "
                f"{_markdown(pair.right)} | {_format_value(pair.old[index])} | "
                f"{_format_value(pair.new[index])} |"
            )
        lines.append("")
    else:
        lines += ["No kerning pairs changed.", ""]
    uncompared = [
        f"- {_markdown(name)}: {_markdown(description)}"
        for name, diff in diffs
        for description in diff.uncompared
    ]
    if uncompared:
        lines += ["Not compared:", "", *uncompared, ""]
    return "\n".join(lines)
