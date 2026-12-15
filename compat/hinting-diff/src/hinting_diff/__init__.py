"""
hinting-diff is now klim-font-diff. This module imports `klim_font_diff`, for
projects that still import `hinting_diff`: import `klim_font_diff` instead.
"""

import sys
import warnings

import klim_font_diff
from klim_font_diff import *  # noqa: F403
from klim_font_diff import __all__, __version__  # noqa: F401
from klim_font_diff import cli, git, matching, page, screenshot

# So that e.g. `from hinting_diff.page import match_glyphs` still works
for _module in (cli, git, matching, page, screenshot):
    sys.modules[_module.__name__.replace("klim_font_diff", "hinting_diff", 1)] = _module
del _module

warnings.warn(
    "hinting-diff is now klim-font-diff: import klim_font_diff instead of "
    "hinting_diff",
    DeprecationWarning,
    stacklevel=2,
)
