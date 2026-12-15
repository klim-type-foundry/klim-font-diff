# klim-font-diff

[![PyPI](https://img.shields.io/pypi/v/klim-font-diff)](https://pypi.org/project/klim-font-diff/)
[![Python versions](https://img.shields.io/pypi/pyversions/klim-font-diff)](https://pypi.org/project/klim-font-diff/)
[![Checks](https://github.com/klim-type-foundry/klim-font-diff/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/klim-type-foundry/klim-font-diff/actions/workflows/check.yml)
[![Licence](https://img.shields.io/pypi/l/klim-font-diff)](https://github.com/klim-type-foundry/klim-font-diff/blob/main/LICENSE.txt)

Compare two versions of a font, or a family of fonts, in a browser. For now, it
compares their TrueType hinting.

> [!NOTE]
> klim-font-diff was called hinting-diff until version 0.6.0. See
> [Renamed from hinting-diff](#renamed-from-hinting-diff).

`klim-font-diff hinting` writes an HTML page that shows every glyph of a font, encoded or
not, rendered with its hinting at a size in pixels per em (ppem), for the old
and the new version of the font. Click **old**/**new** to switch between them
and see what changed. For a family, it writes a page for each font, and an index
page that links to them.

![A waterfall of the letter "a" from 8 to 19 ppem, switching between the old, unhinted font, whose small sizes are blurry and uneven, and the new, hinted font, whose small sizes are sharper and more even](https://raw.githubusercontent.com/klim-type-foundry/klim-font-diff/main/docs/klim-font-diff.webp)

<sub>Source Sans Pro without hinting (old) and hinted with ttfautohint (new), in
Firefox on Windows 11, enlarged 3×.</sub>

Browsers only apply TrueType hinting on Windows, so open the page on Windows. It
works in old browsers too, as far back as Internet Explorer 11, Chrome 49 and
Firefox 52, for checking hinting on old versions of Windows.

## Install

```shell
pip install klim-font-diff
```

It needs Python 3.11 or later, and installs
[fontTools](https://github.com/fonttools/fonttools) too.

To take screenshots of the pages (see [Screenshots](#screenshots)), install the
`screenshot` extra, which adds [Playwright](https://playwright.dev/python/) and
[Pillow](https://python-pillow.org):

```shell
pip install "klim-font-diff[screenshot]"
```

## Usage

klim-font-diff has a command for each comparison: for now, `hinting`. The `all`
command runs every comparison, and it's what runs without a command, so these
are the same:

```shell
klim-font-diff old/ new/
klim-font-diff all old/ new/
```

The commands take the same arguments. A folder with a command's name has to be
given as e.g. `./hinting`. For now, `all` only writes the hinting pages, so the
rest of this README uses `klim-font-diff hinting`.

### Comparing hinting

```shell
klim-font-diff hinting old/Family-Regular.ttf new/Family-Regular.ttf -o klim-font-diff/
```

This writes `klim-font-diff/Family-Regular-hinting.html`, with copies of both
fonts and of the two fonts it uses for missing glyphs and characters next to it
(see [How it works](#how-it-works)), and prints the page's path. Open it in a browser on Windows.

To compare a family, give the folders of the old and the new fonts, or the fonts
with `-fb`/`--fonts-before` and `-fa`/`--fonts-after`, as in
[diffenator2](https://github.com/googlefonts/diffenator2):

```shell
klim-font-diff hinting old/ new/
klim-font-diff hinting -fb old/*.ttf -fa new/*.ttf
```

Fonts are matched by their file names, and folders' subfolders are searched too.
A font that's only in the old or only in the new fonts is skipped, with a
warning. This writes a page for each font, and an `index.html` page that links
to them, and prints their paths, with the index page last. A single old font and
a single new font, given on their own, are compared whatever their names.

If a font can't be read, the other fonts' pages are still written, and the
command exits with an error.

The output folder is optional, and is `klim-font-diff` by default. All the
options:

```text
usage: 
  klim-font-diff hinting [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] BEFORE AFTER
  klim-font-diff hinting [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] -fb FONT [FONT ...] -fa FONT [FONT ...]
  klim-font-diff hinting [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] AFTER [AFTER ...] --commit [REF]

Write pages to compare the TrueType hinting of two versions of fonts. Give the
old and new font, or folders of them, or several fonts with -fb and -fa: fonts
are matched by their file names. Or give the new fonts, or folders of them, in
a git repository, with --commit to compare them with the fonts at the same
paths in a commit. Browsers only apply TrueType hinting on Windows, so open
the pages on Windows, or take screenshots of them there with --screenshot.

positional arguments:
  BEFORE AFTER          the old and the new font (TTF), or folders of fonts.
                        With --commit, the new fonts or folders

options:
  -h, --help            show this help message and exit
  -fb FONT [FONT ...], --fonts-before FONT [FONT ...]
                        the old fonts (TTF), or folders of fonts
  -fa FONT [FONT ...], --fonts-after FONT [FONT ...]
                        the new fonts (TTF), or folders of fonts
  --commit [REF]        compare the new fonts with the fonts at the same paths
                        in this commit, e.g. HEAD~1 or a tag (default: HEAD,
                        the last commit)
  -o OUT, --out OUT, --output OUT
                        folder for the pages and copies of the fonts (default:
                        klim-font-diff)
  --old-names FILE      a text file of renamed glyphs, each on a line with its
                        old and new name, e.g. "Ahoi Ahookabove", to show them
                        in the same place in the old and the new font. If
                        several old glyphs became one, give each on a line:
                        the first is shown with it. Lines starting with # are
                        skipped. Glyphs are matched by name, and by Unicode
                        value, too
  --version             show program's version number and exit

screenshots:
  Take screenshots of each page in the old and the new font, in
  OUT/screenshots, with a screenshots.json file that lists them and whether
  they changed. Needs the "screenshot" extra, and only shows the hinting on
  Windows.

  --screenshot          take screenshots of the pages
  --screenshot-sizes MIN-MAX
                        sizes of the sample text's waterfall, in ppem
                        (default: 9-24)
  --screenshot-ppem PPEM [PPEM ...]
                        sizes of the glyphs, in ppem (default: 16)
  --screenshot-text TEXT
                        the sample text: "all" (every character both fonts
                        encode), "basic" (Basic Latin) or your own text
                        (default: basic)
```

The page has:

- **Sample text**, which starts as every character the fonts encode (without
  combining marks or spaces), for a quick look over the whole character set. So
  that switching fonts doesn't move the text, the characters that are in both
  fonts with the same width come first, then those whose width changed, then
  those only in the new font, then those only in the old one (a character a font
  doesn't have isn't shown in it). Choose **Basic Latin** in the **Text** menu
  for its letters, figures and punctuation, or edit the text to use your own
  (**Custom**). Click **Show waterfall** under it to unroll the text at each of
  its waterfall's sizes, wrapped, with the size above it: editing the text at
  one size changes it at the others. Set the text's **Line spacing** in the
  **Text** menu, from 0 to 3 times the font size (1.4 to start with).
- **Every glyph**, at the default font size. Hover over a glyph, tab to it or tap
  it to see its name and Unicode values (Escape hides them), or filter the glyphs
  by name. A glyph that's only in one of
  the fonts is shown as a .notdef in the other.
- **A waterfall** of a glyph: click a glyph to show it.
- The **Font Sizes**, in ppem: **Default**, the size of the text and the glyphs
  (48 ppem to start with), and the sizes of the **Text Waterfall**
  (`10-14,16,18,21,36,48` to start with) and the **Glyph Waterfall** (`8-56`).
  Give a waterfall's sizes as when printing pages: a range, sizes, or both,
  separated by commas, e.g. `9-24`, `12, 18, 48` or `8-12, 16, 24-32` (from 1 to
  200 ppem).
- For variable fonts, an **Instance** menu with the font's named instances.

The size, font, text, line spacing, waterfall sizes and filter are kept for the
browser tab's session, so they stay the same when you open another font's page
in the same tab. They can be given in the page's URL too (see
[Settings in the URL](#settings-in-the-url)). No glyph is selected when a page is
opened or refreshed.

Sizes are in device pixels, so they stay the same with browser zoom or display
scaling (e.g. 150% in Windows), which change how many device pixels a CSS pixel
is.

### Comparing with a commit

In a git repository, give only the new fonts, or folders of them, with
`--commit` to compare them with the fonts at the same paths in a commit:

```shell
klim-font-diff hinting fonts/ttf/ --commit
klim-font-diff hinting fonts/ttf/*.ttf --commit HEAD~1
klim-font-diff hinting fonts/ttf/Family-Regular.ttf --commit v1.2.0
```

By default, the fonts are compared with the last commit (`HEAD`), e.g. to check
fonts you've just built before committing them. Give another commit, e.g.
`HEAD~1`, a branch, a tag or a commit hash, to compare with that. Put `--commit`
after the fonts, or give its commit, as in `--commit HEAD fonts/ttf/`: otherwise
the fonts' path is taken as the commit.

A font that wasn't in the commit, or one in a folder that was in the commit but
isn't now, is skipped, with a warning. The old fonts are read from the local
repository, so `git` needs to be installed, and the commit needs to be there,
e.g. `git fetch` first for `origin/main`. Fonts in
[Git LFS](https://git-lfs.com) work too, if `git lfs` is installed.

### Screenshots

Add `--screenshot` to also take screenshots of each page, in the old and the new
font, e.g. to review hinting in CI, or to see it on a Windows computer without
opening each page:

```shell
klim-font-diff hinting old/ new/ --screenshot
```

Browsers only apply TrueType hinting on Windows, so take them on Windows: on
other platforms, the command warns that the screenshots don't show the hinting.
They're taken in Microsoft Edge on Windows, where it's always installed, or in
[Playwright's Chromium](https://playwright.dev/python/docs/browsers) elsewhere,
installed with `playwright install chromium`. On Windows, they render with
ClearType, as Windows does by default, and they're taken at 100% display
scaling, so a pixel in a screenshot is a pixel of the font.

For each font, the screenshots are, in the old and the new font:

- The sample text as a waterfall from 9 to 24 ppem, e.g.
  `Family-Regular-text-new.png`. Change the sizes with `--screenshot-sizes`,
  e.g. `--screenshot-sizes 8-32`, and the text with `--screenshot-text`: `all`
  (every character both fonts encode), `basic` (Basic Latin, the default) or
  your own text. A character that's only in one of the fonts is left out of
  `all` and `basic`, so adding or removing one doesn't change the text's
  screenshot: the glyphs' screenshots show it.
- The glyphs at 16 ppem, e.g. `Family-Regular-glyphs-16ppem-new.png`. Give other
  sizes, or several, with `--screenshot-ppem`, e.g. `--screenshot-ppem 12 16`.

For a variable font, they're taken at each named instance, e.g.
`Family-VF-Bold-text-new.png`. They're saved in a `screenshots` folder in the
output folder, with a `screenshots.json` file that lists them and whether the old
and new screenshots differ (`changed`), e.g. for a CI workflow to show the ones
that changed:

```json
[
  {
    "page": "Family-Regular-hinting.html",
    "style": null,
    "part": "text",
    "old": "Family-Regular-text-old.png",
    "new": "Family-Regular-text-new.png",
    "changed": true
  }
]
```

The command prints the paths of the new font's screenshots that changed, then the
list's path.

### Screenshots in GitHub Actions

klim-font-diff hinting has a [reusable workflow](https://docs.github.com/en/actions/sharing-automations/reusing-workflows)
that takes the screenshots on a Windows runner, so you can review hinting from
any computer, e.g. on a pull request:

```yaml
on:
  pull_request:

jobs:
  hinting:
    uses: klim-type-foundry/klim-font-diff/.github/workflows/screenshots.yml@v0.6.0
    with:
      fonts: fonts/ttf
```

It compares the fonts with the same fonts in the pull request's base commit, as
`--commit` does, uploads the pages and screenshots as an artifact named
`hinting-screenshots`, and lists the screenshots that changed in the job's
summary, with a link to the artifact. It installs the release of klim-font-diff
that matches the tag you give, e.g. `v0.6.0`. GitHub's Windows runners render
with ClearType at 100% display scaling, in Microsoft Edge, which is already
installed there.

Its inputs, all optional but `fonts`:

| Input | Value |
|---|---|
| `fonts` | The new fonts, or folders of them, separated by spaces, e.g. `fonts/ttf fonts/VF` |
| `fonts-before` | The old fonts, or folders of them, separated by spaces, to compare with rather than the fonts in a commit, e.g. fonts you've downloaded from your last release |
| `commit` | The commit to compare with, e.g. a tag. By default, the pull request's base commit: outside of a pull request, give `commit` or `fonts-before`. |
| `sizes` | Sizes of the sample text's waterfall, as `--screenshot-sizes` (default: `9-24`) |
| `ppem` | Sizes of the glyphs, separated by spaces, as `--screenshot-ppem` (default: `16`) |
| `text` | The sample text, as `--screenshot-text` (default: `basic`) |
| `lfs` | `true` to download [Git LFS](https://git-lfs.com) files, for fonts stored in Git LFS (default: `false`) |
| `artifact-name` | The artifact's name (default: `hinting-screenshots`) |
| `retention-days` | Days to keep the artifact for, e.g. `10` (default: `0`, the repository's setting, which is 90 days unless it's changed) |
| `package` | The klim-font-diff package to install, as a pip requirement (default: the release the workflow is from) |

Its outputs are `artifact-url`, the artifact's URL, and `changed`, the number of
screenshots that changed, e.g. for a later job to comment on the pull request.
The paths can't contain spaces. It only needs to read the repository
(`contents: read`), and Windows runners use twice as many of a private
repository's Actions minutes as Linux runners, so you may prefer to run it on
demand, e.g. when a label is added to a pull request:

```yaml
on:
  pull_request:
    types: [labeled]

jobs:
  hinting:
    if: github.event.label.name == 'hinting screenshots'
    uses: klim-type-foundry/klim-font-diff/.github/workflows/screenshots.yml@v0.6.0
    with:
      fonts: fonts/ttf
```

### Settings in the URL

The page's settings can be given in its URL, after a `#`, e.g.
`Family-Regular-hinting.html#font=new&ppem=12&glyph=a`, to link to what you're
looking at. They win over the settings kept for the browser tab's session, and
only the settings given change: the others stay as they were.

| Setting | Value |
|---|---|
| `style` | A variable font's instance, by its name, e.g. `Bold`. This hides the page's own **Instance** menu, so a page that shows the hinting page in a frame (e.g. a report) can pick the instance. |
| `font` | `old` or `new` |
| `ppem` | The **Default** font size, in ppem, e.g. `12` (8–64, 72 or 96) |
| `text` | The sample text: `all` (every character), `basic` (Basic Latin) or `custom` |
| `custom` | Your own sample text, e.g. `Hamburgefonstiv`, which makes it the sample text |
| `waterfall` | `1` to show the sample text's waterfall under it, `0` to hide it |
| `linespacing` | The sample text's **Line spacing**, from `0` to `3`, e.g. `1.6` (`1.4` by default) |
| `sizes` | The **Text Waterfall**'s sizes, e.g. `9-24` or `12,18,48` (`10-14,16,18,21,36,48` by default) |
| `glyphsizes` | The **Glyph Waterfall**'s sizes, e.g. `9-24` or `12,18,48` (`8-56` by default) |
| `glyph` | The glyph shown in a waterfall, by its name, e.g. `a`, or nothing for none |
| `filter` | The glyphs' filter, e.g. `.sc` |
| `capture` | `1` to show only the samples, without the menus or the heading, for screenshots |

Encode characters that have a meaning in URLs, e.g. `%20` for a space, `%2B`
for `+` (a `+` is read as a space), `%26` for `&` and `%23` for `#`. Unlike the
other settings, `capture` isn't kept for the session.

Tools that take screenshots of the page can wait for the `data-ready` attribute
on the `<html>` element, which is set once both fonts have loaded. The sample
text (with its waterfall), the text's waterfall, the glyph's waterfall and the
glyphs are in elements with the IDs `text-box`, `text-waterfall`, `waterfall` and
`glyphs-box`.

## Python API

Everything the command does is available from Python too, e.g. to make hinting
pages as part of a bigger report.

### Writing a page

`write_hinting_page()` writes the page for one font:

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
  [How it works](#how-it-works)). A glyph that several old glyphs became has a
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

### Writing pages for a family

`match_fonts()` matches old and new fonts by their file names, as the command
does, and `write_index_page()` writes a page that links to hinting pages:

```python
from pathlib import Path

from klim_font_diff import match_fonts, write_hinting_page, write_index_page

font_match = match_fonts([Path("old")], [Path("new")])
for after_path in font_match.only_after:
    print(f"{after_path.name} is new")
page_paths = [
    write_hinting_page(before_path, after_path, Path("klim-font-diff"))
    for before_path, after_path in font_match.pairs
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
  index page in `output_path` and returns its path. Its links are relative, so the
  pages can be in other folders too.

### Reading fonts from a commit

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

### Lower-level functions

The functions the page is made with can be used on their own:

- `add_glyph_codepoints(font_path, output_path)` saves a copy of a font with each
  glyph mapped to a Private Use Area codepoint (see
  [How it works](#how-it-works)), and returns a `dict` of each glyph's name and
  codepoint. `.notdef` isn't mapped.
- `match_glyphs(before_font, after_font, old_names=None)` matches the glyphs of
  an old and a new `TTFont`, by their old names in `old_names`, by name, or by
  Unicode value if they were renamed (see
  [How it works](#how-it-works)), and returns them in the page's order as a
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

### Reusing the page's design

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

### Taking screenshots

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
  writes the list of screenshots (see [Screenshots](#screenshots)) and returns
  its path. Its paths are relative to `output_path`.

`klim_font_diff.__version__` is the package's version.

## How it works

Browsers can only show characters, not glyphs, so the fonts on the page are
copies with each glyph mapped to a Private Use Area codepoint, from U+F0000.
Only their `cmap` table changes: the other tables, including `glyf`, `fpgm`,
`prep` and `cvt `, are saved as they are, so the hinting is kept. Glyphs that a
variable font swaps with feature variations (`rvrn`) at the selected instance
show the swapped glyph, as they would in use.

The glyphs are shown in the new font's glyph order, each in the same place in
both fonts. Glyphs that were renamed are matched by their old names, if you give
them with `--old-names` (or `old_names`), e.g. from the tool that renamed them.
For `--old-names`, give a text file with each renamed glyph on a line, with its
old and new name separated by spaces or tabs; lines starting with `#` are
skipped:

```text
# Old name  New name
Ahoi        Ahookabove
ahoi        ahookabove
```

If several old glyphs became one, give each on a line. The glyph is shown with
the first, and the others aren't shown, as they were replaced by it:

```text
brevetilde    brevecmb_tildecmb
brevetildecmb brevecmb_tildecmb
```

`old_names` is a dictionary of old names by new name instead, e.g.
`{"Ahookabove": "Ahoi"}`, or `{"brevecmb_tildecmb": ["brevetilde",
"brevetildecmb"]}` for several.
A glyph can be matched with an old glyph it was copied from too, even if that
old glyph is still in the new font. An old glyph replaced by a glyph of the same
name, e.g. `dotbelowcmb` when `dotbelow` was renamed `dotbelowcmb`, isn't shown on
its own. Otherwise, a glyph that was renamed is
matched by its Unicode value, e.g.
`Ahoi` in the old font and `Ahookabove` in the new one, if both are U+1EA2.
Either way, a renamed glyph's variants named with a suffix are matched too, e.g.
`Ahoi.sc` and `Ahookabove.sc`, so they needn't be in the old names; hover over a
glyph for both names. A glyph that's only in the old font comes after
the glyph it came after in the old font. A glyph that's only in one of the fonts
is shown in the other as a .notdef, with
[Adobe NotDef](https://github.com/adobe-fonts/adobe-notdef), as on
diffenator2's pages. In the sample text, a character that a font doesn't have is
left out instead, with [Adobe Blank](https://github.com/adobe-fonts/adobe-blank).
Both fonts are saved next to the page, as `hinting-AND-Regular.otf` and
`hinting-AdobeBlank.otf`, so it works without an internet connection; keep them
with the page if you move it. They're
licensed under the SIL Open Font License 1.1, and their licences are in the
package's `fonts` folder.

## Renamed from hinting-diff

hinting-diff was renamed to klim-font-diff in version 0.6.0, so it can compare
more than hinting. To move to it:

- Install `klim-font-diff` instead of `hinting-diff`.
- Run `klim-font-diff hinting` instead of `hinting-diff`, with the same
  arguments. The `hinting-diff` command still works for now, with a warning.
- Import `klim_font_diff` instead of `hinting_diff`, with the same functions.
- The page's UI files are now `klim-font-diff-ui.css` and `klim-font-diff-ui.js`,
  and the script's functions are on `window.KlimFontDiffUI`. They're still on
  `window.HintingDiffUI` too, for now.
- The default output folder is now `klim-font-diff`.
- Call the reusable workflow at `klim-type-foundry/klim-font-diff` instead of
  `klim-type-foundry/hinting-diff`.

The last release of `hinting-diff` only installs `klim-font-diff`, and its
`hinting_diff` module imports `klim_font_diff`, so projects that haven't moved
yet keep working.

## Contributing

Bug reports, ideas and pull requests are welcome: see the
[contributing guide](https://github.com/klim-type-foundry/klim-font-diff/blob/main/CONTRIBUTING.md)
for how to set up the project and make a change. Please report security
problems privately, as the
[security policy](https://github.com/klim-type-foundry/klim-font-diff/blob/main/SECURITY.md)
explains.

## Acknowledgements

The page's look and its **old**/**new** toggle follow the HTML pages of
[diffenator2](https://github.com/googlefonts/diffenator2) (Copyright Google LLC,
Apache License 2.0), so a hinting page fits in with them in a report. Its styles
are adapted from diffenator2's.

## Licence

[Apache License 2.0](https://github.com/klim-type-foundry/klim-font-diff/blob/main/LICENSE.txt),
except the fonts in
[`src/klim_font_diff/fonts`](https://github.com/klim-type-foundry/klim-font-diff/tree/main/src/klim_font_diff/fonts):
[Adobe NotDef](https://github.com/adobe-fonts/adobe-notdef) and
[Adobe Blank](https://github.com/adobe-fonts/adobe-blank), Copyright Adobe,
licensed under the [SIL Open Font License 1.1](https://openfontlicense.org), with
their licences next to them.
