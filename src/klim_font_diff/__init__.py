from importlib.metadata import PackageNotFoundError, version

from klim_font_diff.git import save_fonts_at_commit
from klim_font_diff.kerning import (
    Kerning,
    KerningDiff,
    KerningLocation,
    KerningPair,
    KerningValue,
    diff_kerning,
    get_glyph_renames,
    get_kerning,
    get_kerning_locations,
    get_uncompared_kerning,
    kerning_summary,
    write_kerning_page,
    write_kerning_page_and_diff,
)
from klim_font_diff.matching import FontMatch, find_fonts, match_fonts
from klim_font_diff.page import (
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
    write_ui_assets,
)
from klim_font_diff.release import (
    ReleaseRef,
    default_cache_path,
    parse_release,
    save_fonts_from_release,
)
from klim_font_diff.screenshot import (
    Screenshot,
    open_browser,
    take_screenshots,
    write_screenshot_list,
)

try:
    # The version is set by the VERSION file, see pyproject.toml
    __version__ = version("klim-font-diff")
except PackageNotFoundError:  # pragma: no cover
    __version__ = "unknown"
finally:
    del version, PackageNotFoundError

__all__ = [
    "GLYPH_CODEPOINT_START",
    "UI_CSS_FILENAME",
    "UI_JS_FILENAME",
    "FontMatch",
    "Kerning",
    "KerningDiff",
    "KerningLocation",
    "KerningPair",
    "KerningValue",
    "ReleaseRef",
    "Screenshot",
    "__version__",
    "add_glyph_codepoints",
    "default_cache_path",
    "diff_kerning",
    "find_fonts",
    "get_font_names",
    "get_glyph_renames",
    "get_kerning",
    "get_kerning_locations",
    "get_named_instances",
    "get_sample_text",
    "get_uncompared_kerning",
    "kerning_summary",
    "match_fonts",
    "match_glyphs",
    "open_browser",
    "parse_release",
    "save_fonts_at_commit",
    "save_fonts_from_release",
    "take_screenshots",
    "write_hinting_page",
    "write_index_page",
    "write_kerning_page",
    "write_kerning_page_and_diff",
    "write_screenshot_list",
    "write_ui_assets",
]
