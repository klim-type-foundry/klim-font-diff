# Python API

Everything the command does is available from Python too, e.g. to make hinting
and kerning pages as part of a bigger report.

## Writing a hinting page

`write_hinting_page()` writes the [hinting page](hinting.md) for one font:

```python
from pathlib import Path

from klim_font_diff import write_hinting_page

page_path = write_hinting_page(
    Path("old/Family-Regular.ttf"),
    Path("new/Family-Regular.ttf"),
    Path("klim-font-diff"),
)
print(page_path)  # klim-font-diff/Family-Regular-hinting.html
```

Its arguments are:

- `before_path`: the old font (TTF).
- `after_path`: the new font (TTF).
- `output_path`: the folder for the page and the copies of the fonts. It's made if
  it doesn't exist yet.
- `page_name` (optional): the page's file name. By default, it's the new font's
  name with `-hinting.html`, e.g. `Family-Regular-hinting.html`.
- `old_names` (optional): renamed glyphs' old names, by their new name, e.g.
  `{"Ahookabove": "Ahoi"}`, from the tool that renamed them, to match them (see
  [Renamed glyphs](comparing-fonts.md#renamed-glyphs)). A glyph that several old glyphs became has a
  list of them, e.g. `{"brevecmb_tildecmb": ["brevetilde", "brevetildecmb"]}`.

It returns the page's path. The copies of the fonts are saved next to the page as
`hinting-old-<new font's file name>` and `hinting-new-<new font's file name>`, so
pages for several fonts can share a folder. The fonts for missing glyphs and
characters are saved next to it too, as `hinting-AND-Regular.otf` and
`hinting-AdobeBlank.otf`, and so is the page's UI, as `klim-font-diff-ui.css` and
`klim-font-diff-ui.js` (see [Reusing the page's design](#reusing-the-pages-design)).

It doesn't check that the fonts exist first: a missing or broken font raises
fontTools' or Python's own error (e.g. `FileNotFoundError`), and a font with too
many glyphs to map to Private Use Area codepoints raises a `ValueError`.

## Writing a kerning page

`write_kerning_page()` writes the [kerning page](kerning.md) for one font, with
the same arguments as `write_hinting_page()`:

```python
from pathlib import Path

from klim_font_diff import write_kerning_page

page_path = write_kerning_page(
    Path("old/Family-Regular.ttf"),
    Path("new/Family-Regular.ttf"),
    Path("klim-font-diff"),
    old_names={"Ahookabove": "Ahoi"},
)
print(page_path)  # klim-font-diff/Family-Regular-kerning.html
```

`write_kerning_page_and_diff()` is the same, but returns the page's path and the
kerning's `KerningDiff` (see [Reading kerning](#reading-kerning)), e.g. to give to
`kerning_summary()`.

By default, the page is named after the new font with `-kerning.html`. The copies
of the fonts are saved next to it as `kerning-old-<new font's file name>` and
`kerning-new-<new font's file name>`, with `hinting-AND-Regular.otf` and the
page's UI.

## Reading kerning

The functions the kerning page is made with can be used on their own, e.g. to
check kerning in tests:

- `diff_kerning(before_font, after_font, old_names=None)` compares the kerning
  of an old and a new `TTFont`, and returns a `KerningDiff`:
  - `locations`: the `KerningLocation`s the kerning is compared at, each with a
    `name` and `coords`, e.g. `KerningLocation("Bold", {"wght": 700.0})`: a
    variable font's named instances (the new font's), or `Default` for a static
    font.
  - `pairs`: the `KerningPair`s that changed at any location, each with its
    `left` and `right` glyph, by the new font's names, and its `old` and `new`
    value at each location, or `None` where the pair isn't kerned.
  - `renames`: the glyphs that were renamed, by their old name, e.g.
    `{"Ahoi": "Ahookabove"}`.
  - `uncompared`: the kerning that either font has but isn't compared, and which
    fonts have it, e.g. `("the dist feature, in the new font",)`.
- `kerning_summary(diffs, max_pairs=20)` returns a Markdown summary of fonts'
  kerning, as `--summary` writes it (see [The summary](kerning.md#the-summary)),
  from a list of `(font name, KerningDiff)`, e.g.
  `[("Family-Regular", diff)]`.
- `get_kerning(font, locations=None)` returns a `TTFont`'s kerning, as a `dict`
  of each kerned pair's value by `(left, right)`, for each location (by default,
  only the default location). A value is a `KerningValue`, a tuple of the left
  glyph's x and y placement and x and y advance, then the right glyph's, e.g.
  `(0, 0, -50, 0, 0, 0, 0, 0)`. See [How it works](kerning.md#how-it-works) for
  what's read.
- `get_kerning_locations(font)` returns the locations `diff_kerning()` compares a
  `TTFont` at.
- `get_uncompared_kerning(font)` returns descriptions of a `TTFont`'s kerning
  that `get_kerning()` doesn't read, e.g. `"chained contextual kerning (GPOS
  lookup type 8) in the kern feature"`, or an empty list.
- `get_glyph_renames(before_font, after_font, old_names=None)` returns the old
  font's glyphs that were renamed, by their old name, as `diff_kerning()` finds
  them.

```python
from fontTools.ttLib import TTFont

from klim_font_diff import diff_kerning

with (
    TTFont("old/Family-Regular.ttf", lazy=True) as before_font,
    TTFont("new/Family-Regular.ttf", lazy=True) as after_font,
):
    diff = diff_kerning(before_font, after_font)
for pair in diff.pairs:
    print(pair.left, pair.right, pair.old[0], pair.new[0])
```

## Writing pages for a family

`match_fonts()` matches old and new fonts by their file names, as the command
does, and `write_index_page()` writes a page that links to the fonts' pages:

```python
from pathlib import Path

from klim_font_diff import (
    match_fonts,
    write_hinting_page,
    write_index_page,
    write_kerning_page,
)

font_match = match_fonts([Path("old")], [Path("new")])
for after_path in font_match.only_after:
    print(f"{after_path.name} is new")
page_paths = [
    write_page(before_path, after_path, Path("klim-font-diff"))
    for before_path, after_path in font_match.pairs
    for write_page in (write_hinting_page, write_kerning_page)
]
index_path = write_index_page(page_paths, Path("klim-font-diff"))
print(index_path)  # klim-font-diff/index.html
```

- `match_fonts(before_paths, after_paths)` takes the old and the new fonts, each
  as fonts or folders of fonts, and returns a `FontMatch` named tuple:
  - `pairs`: a list of `(old font, new font)` with the same file name, in file
    name order.
  - `only_before`: old fonts without a new font with the same file name.
  - `only_after`: new fonts without an old font with the same file name.

  A single old font and a single new font, given on their own, are paired
  whatever their names. It raises a `FileNotFoundError` for a path that doesn't
  exist, and a `ValueError` for a folder without TrueType fonts or for two old or
  two new fonts with the same file name.
- `find_fonts(paths)` returns the fonts in a list of paths, as `match_fonts()`
  finds them: fonts as they are, and every TrueType font (`.ttf`, in any case) in
  folders and their subfolders, in file name order.
- `write_index_page(page_paths, output_path, page_name="index.html")` writes the
  index page in `output_path` and returns its path. It lists each font once, with
  links to its pages, found by their names, e.g. `Family-Regular-hinting.html`
  and `Family-Regular-kerning.html`. Its links are relative, so the pages can be
  in other folders too.

## Reading fonts from a commit

`save_fonts_at_commit(paths, commit, output_path)` saves the fonts in `paths`, as
they were at `commit`, in `output_path`, and returns their paths there, to give
to `match_fonts()` as the old fonts:

```python
import tempfile
from pathlib import Path

from klim_font_diff import match_fonts, save_fonts_at_commit

fonts_path = Path("fonts/ttf")
with tempfile.TemporaryDirectory() as temp_folder:
    before_paths = save_fonts_at_commit([fonts_path], "HEAD~1", Path(temp_folder))
    font_match = match_fonts(before_paths, [fonts_path])
    ...  # Write the pages before the temporary folder is deleted
```

Each path is a font or a folder of fonts in a git repository. For a folder, every
TrueType font that was in it, or its subfolders, at the commit is saved. A font
that wasn't in the commit isn't saved. It raises a `ValueError` if a path isn't in
a git repository or the commit doesn't exist, and a `FileNotFoundError` for a path
that doesn't exist.

## Downloading fonts from a release

`save_fonts_from_release(release, output_path, assets=None, token=None,
cache_path=None)` downloads a GitHub release's assets to `output_path`, as
`--release` does (see
[Comparing with a release](comparing-fonts.md#comparing-with-a-release)), and
returns the folders with TrueType fonts in them, to give to `match_fonts()` as the
old fonts:

```python
import tempfile
from pathlib import Path

from klim_font_diff import default_cache_path, match_fonts, save_fonts_from_release

with tempfile.TemporaryDirectory() as temp_folder:
    before_paths = save_fonts_from_release(
        "klim-type-foundry/family@v1.2.0",
        Path(temp_folder),
        assets=["TTF", "VF TTF"],
        cache_path=default_cache_path(),
    )
    font_match = match_fonts(before_paths, [Path("fonts/ttf"), Path("fonts/VF")])
    ...  # Write the pages before the temporary folder is deleted
```

- `release` is `"owner/repo@tag"`, `"owner/repo"` for the latest release, or a
  `ReleaseRef`, as `parse_release()` returns it, e.g.
  `ReleaseRef("klim-type-foundry/family", "v1.2.0")`. `parse_release()` raises a
  `ValueError` for text that isn't a release.
- `assets` picks the assets by their file names or labels, with wildcards (by
  default, every zip file and TrueType font).
- `token` is a GitHub token for a private repository. By default, it's
  `$GH_TOKEN`, `$GITHUB_TOKEN` or the GitHub CLI's.
- `cache_path` is the folder to keep the downloaded assets in, to use them again
  until they're replaced in the release, e.g. `default_cache_path()`, the folder
  the command uses. By default, they aren't kept.

It raises a `ValueError` if the release isn't found, no assets match, or they
have no TrueType fonts.

## Lower-level functions

The functions the hinting page is made with can be used on their own:

- `add_glyph_codepoints(font_path, output_path)` saves a copy of a font with each
  glyph mapped to a Private Use Area codepoint (see
  [How it works](hinting.md#how-it-works)), and returns a `dict` of each glyph's name and
  codepoint. `.notdef` isn't mapped.
- `match_glyphs(before_font, after_font, old_names=None)` matches the glyphs of
  an old and a new `TTFont`, by their old names in `old_names`, by name, or by
  Unicode value if they were renamed (see
  [Renamed glyphs](comparing-fonts.md#renamed-glyphs)), and returns them in the page's order as a
  `list` of `(old name, new name)`, with `None` for a glyph that's only in one of
  the fonts.
- `get_sample_text(font)` returns every character a `TTFont` encodes, in
  codepoint order, without combining marks or characters that show nothing.
- `get_font_names(font)` returns a `TTFont`'s family and style names and its
  version number (e.g. `2.001`), which the page's titles show.
- `get_named_instances(font)` returns a variable `TTFont`'s named instances as a
  list of `(name, coordinates)`, e.g. `("Bold", {"wght": 700.0})`. It returns an
  empty list for a static font.
- `GLYPH_CODEPOINT_START` is the codepoint the first glyph is mapped to
  (`0xF0000`). A glyph's codepoint is this plus its glyph ID.

```python
from pathlib import Path

from fontTools.ttLib import TTFont

from klim_font_diff import add_glyph_codepoints, get_named_instances

codepoints = add_glyph_codepoints(
    Path("new/Family-Regular.ttf"), Path("Family-Regular-pua.ttf")
)
print(f"U+{codepoints['a']:X}")  # e.g. U+F0024

with TTFont("new/Family-Regular.ttf", lazy=True) as font:
    for name, coordinates in get_named_instances(font):
        print(name, coordinates)
```

## Reusing the page's design

The page's menus, titles, strip and sample text are in a stylesheet and a script
of their own, so other pages can look and work like it, e.g. the other pages of a
report that the hinting page is part of. `write_ui_assets(output_path)` copies
them into a folder, as `klim-font-diff-ui.css` (`UI_CSS_FILENAME`) and
`klim-font-diff-ui.js` (`UI_JS_FILENAME`), and returns their paths:

```python
from pathlib import Path

from klim_font_diff import write_ui_assets

css_path, js_path = write_ui_assets(Path("report"))
```

Then add them to a page, the stylesheet before the page's own styles and the
script before its own script:

```html
<link rel="stylesheet" href="klim-font-diff-ui.css">
...
<script src="klim-font-diff-ui.js"></script>
<script>
var ui = window.KlimFontDiffUI;
var strip = ui.createStrip("old");
document.getElementById("font-toggle").addEventListener("click", function () {
  font = ui.otherFont(font);
  ui.setStrip(strip, font);
});
</script>
```

The stylesheet gives pages the look of diffenator2's pages, as the hinting page
has, and styles these classes and ids:

- `#nav` and `.nav-item`: the menus, in black on the right, with `#font-toggle`
  (the old/new button) centred.
- `.nav-table`: a menu's labels on the left and its fields in a column on the
  right, and `.sizes-input` (with `.invalid`) for a waterfall's sizes.
- `.box` and `.box-title`: the page's parts and their titles, with
  `.title-details` for the size in a lighter weight.
- `#font-strip` (with `.old` or `.new`): the strip down the page's left edge,
  blue for old, yellow for new.
- `.text-stack`, `.box-text` and `.text-ghost`: text that's as tall in both fonts.
- `.waterfall-toggle`, `.text-line` and `.size-label`: a waterfall under the text.

The script puts these on `window.KlimFontDiffUI`. Like the hinting page, it only
uses ES5, so it works in old browsers, e.g. Internet Explorer 11:

- `parseSizes(text, maxSize)`: sizes typed like print page ranges, e.g. `8-64`
  or `12, 18, 48`, as a sorted list without repeats, or `null` if they can't be
  read or go past `maxSize` (`MAX_SIZE`, 200, by default).
- `formatSizes(sizes, unit)`: the sizes, with runs as ranges, e.g.
  `8–12, 18 ppem`.
- `sizesField(input, text, options)`: a waterfall's sizes, typed in an `<input>`,
  starting as `text`. It has `text`, `sizes`, `set(text)` (for sizes given
  another way, which returns whether they could be read) and `show()`.
  `options.change(field)` is called once typed sizes can be read, and
  `options.render(field)` after a pause in the typing (`SIZES_DELAY`, 400 ms), or
  at once on Enter or when the field is left.
- `menu(heading, rows)` and `menuRow(label, field, title)`: a menu, as a
  `.nav-item`, and its rows.
- `createStrip(font)` and `setStrip(strip, font)`: the strip, which
  `createStrip()` adds to the page if it doesn't have an element with the
  `font-strip` id, and shows in a font's colour (`"old"` or `"new"`).
- `otherFont(font)`: `"new"` for `"old"`, and `"old"` for `"new"`.
- `fontTitle(names, style)`: a font's family and style names and version number,
  as `get_font_names()` gives them, e.g. `Family Bold 2.001`, with `style` (e.g.
  a variable font's instance) instead of its style name, if given.
- `setBoxTitle(element, name, details)` and `titleDetails(text)`: a title, with
  the details (e.g. the size) on the next line in a lighter weight.
- `textStack(sample, ghost)`: the text in the font that's shown (`sample`), over
  the same text in the other font (`ghost`), which is hidden but takes up as
  much room, so switching fonts doesn't move what's below it.
- `setWaterfallToggle(button, expanded, details)`: a waterfall's
  `.waterfall-toggle` button, "Show waterfall" or "Hide waterfall", then the
  sizes.
- `listenForEdits(element, changed)`: calls `changed(element)` after an editable
  element's text changes, in Internet Explorer too.
- `loadSettings(key)` and `saveSettings(key, settings)`: settings kept for the
  browser tab's session as JSON, so they stay when another page is opened in
  the same tab. `loadSettings()` returns `null` when there are none, or storage
  isn't available.
- `setChildren(element, children)`, `removeChildren(element)` and
  `setHidden(element, hidden)`: DOM helpers that work in old browsers.

The stylesheet's classes and the script's functions are part of klim-font-diff's
API: a change that would break a page that uses them is a breaking change, and
comes in a new minor version while klim-font-diff's version is 0.x.

## Taking screenshots

With the `screenshot` extra, `open_browser()` starts a browser, and
`take_screenshots()` takes screenshots of a page in it, as `--screenshot` does:

```python
from pathlib import Path

from klim_font_diff import open_browser, take_screenshots, write_screenshot_list

output_path = Path("klim-font-diff/screenshots")
with open_browser() as browser:
    screenshots = take_screenshots(
        Path("klim-font-diff/Family-Regular-hinting.html"), output_path, browser
    )
for screenshot in screenshots:
    if screenshot.changed:
        print(screenshot.new)  # e.g. klim-font-diff/screenshots/Family-Regular-text-new.png
write_screenshot_list(screenshots, output_path)
```

- `open_browser()` is a context manager that starts a headless browser, Microsoft
  Edge on Windows or Playwright's Chromium, and closes it afterwards. Playwright's
  Chromium is started without font hinting, which browsers only apply to TrueType
  fonts on Windows anyway, as on Linux it can draw the same text a pixel apart
  from one page load to the next. It raises an `ImportError` without the
  `screenshot` extra, and a `RuntimeError` if no browser can be started.
- `take_screenshots(page_path, output_path, browser, sizes=(9, 24), ppems=(16,),
  text="basic")` saves the screenshots of a page in `output_path`, which is made
  if it doesn't exist yet, and returns them as a list of `Screenshot`s, with:
  - `page`: the page's path.
  - `style`: the variable font's named instance, or `None` for a static font.
  - `part`: `text`, or `glyphs-<size>ppem`, e.g. `glyphs-16ppem`.
  - `old` and `new`: the paths of the old and new font's screenshots.
  - `changed`: whether they differ.

  `sizes` is the smallest and largest size of the text's waterfall, `ppems` the
  sizes of the glyphs, and `text` the sample text, as with the command's options.
- `write_screenshot_list(screenshots, output_path, file_name="screenshots.json")`
  writes the list of screenshots (see [Screenshots](screenshots.md)) and returns
  its path. Its paths are relative to `output_path`.

`klim_font_diff.__version__` is the package's version.
