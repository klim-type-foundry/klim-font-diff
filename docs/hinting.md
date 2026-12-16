# The hinting page

`klim-font-diff hinting` writes an HTML page that shows every glyph of a font,
encoded or not, rendered with its hinting at a size in pixels per em (ppem), for
the old and the new version of the font. Click **old**/**new** to switch between
them and see what changed. `klim-font-diff` and `klim-font-diff all` write it
too, with the kerning page.

Browsers only apply TrueType hinting on Windows, so open the page on Windows. It
works in old browsers too, as far back as Internet Explorer 11, Chrome 49 and
Firefox 52, for checking hinting on old versions of Windows. To check the
hinting on another computer, take [screenshots](screenshots.md) of it on Windows.

## Writing the page

```shell
klim-font-diff hinting old/Family-Regular.ttf new/Family-Regular.ttf -o klim-font-diff/
```

This writes `klim-font-diff/Family-Regular-hinting.html`, with copies of both
fonts and of the two fonts it uses for missing glyphs and characters next to it
(see [How it works](#how-it-works)), and prints the page's path. Open it in a
browser on Windows.

See [Comparing fonts](comparing-fonts.md) for comparing a family, or with a
commit, and for glyphs that were renamed. All the options:

```text
usage: 
  klim-font-diff hinting [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] BEFORE AFTER
  klim-font-diff hinting [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] -fb FONT [FONT ...] -fa FONT [FONT ...]
  klim-font-diff hinting [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] AFTER [AFTER ...] --commit [REF]
  klim-font-diff hinting [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] AFTER [AFTER ...] --release OWNER/REPO[@TAG] [--release-asset NAME ...] [--no-release-cache]

Write pages to compare the TrueType hinting of two versions of fonts. Give the
old and new font, or folders of them, or several fonts with -fb and -fa: fonts
are matched by their file names. Or give the new fonts, or folders of them, in
a git repository, with --commit to compare them with the fonts at the same
paths in a commit, or with --release to compare them with the fonts in a
GitHub release's assets. Browsers only apply TrueType hinting on Windows, so
open the hinting pages on Windows, or take screenshots of them there with
--screenshot.

positional arguments:
  BEFORE AFTER          the old and the new font (TTF), or folders of fonts.
                        With --commit, the new fonts or folders

options:
  -h, --help            show this help message and exit
  -fb, --fonts-before FONT [FONT ...]
                        the old fonts (TTF), or folders of fonts
  -fa, --fonts-after FONT [FONT ...]
                        the new fonts (TTF), or folders of fonts
  --commit [REF]        compare the new fonts with the fonts at the same paths
                        in this commit, e.g. HEAD~1 or a tag (default: HEAD,
                        the last commit)
  --release OWNER/REPO[@TAG]
                        compare the new fonts with the fonts of the same names
                        in a GitHub release's assets (zip files or fonts),
                        e.g. klim-type-foundry/family@v1.2.0, or the latest
                        release without @TAG. For a private repository, set
                        $GH_TOKEN, or sign in to the GitHub CLI
  --release-asset NAME  with --release, an asset to download, by its file name
                        or label, with wildcards, e.g. "VF TTF" or
                        "*-ttf.zip". Give it again for each asset (default:
                        every zip file and TrueType font)
  --no-release-cache    with --release, download the assets again rather than
                        use the ones kept from earlier runs, and don't keep
                        them (they're kept in $KLIM_FONT_DIFF_CACHE, or klim-
                        font-diff in your cache folder)
  -o, --out, --output OUT
                        folder for the pages and copies of the fonts (default:
                        klim-font-diff)
  --old-names FILE      a text file of renamed glyphs, each on a line with its
                        old and new name, e.g. "Ahoi Ahookabove", to show them
                        in the same place in the old and the new font, and
                        compare their kerning under their new names. If
                        several old glyphs became one, give each on a line:
                        the first is shown with it. Lines starting with # are
                        skipped. Glyphs are matched by name, and by Unicode
                        value, too
  --version             show program's version number and exit

screenshots:
  Take screenshots of each hinting page in the old and the new font, in
  OUT/screenshots, with a screenshots.json file that lists them and whether
  they changed. Needs the "screenshot" extra, and only shows the hinting on
  Windows.

  --screenshot          take screenshots of the hinting pages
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

## The page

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

## Settings in the URL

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

## How it works

Browsers can only show characters, not glyphs, so the fonts on the page are
copies with each glyph mapped to a Private Use Area codepoint, from U+F0000.
Only their `cmap` table changes: the other tables, including `glyf`, `fpgm`,
`prep` and `cvt `, are saved as they are, so the hinting is kept. Glyphs that a
variable font swaps with feature variations (`rvrn`) at the selected instance
show the swapped glyph, as they would in use.

The glyphs are shown in the new font's glyph order, each in the same place in
both fonts, with renamed glyphs matched by their old names or Unicode values (see
[Renamed glyphs](comparing-fonts.md#renamed-glyphs)). A glyph can be matched with
an old glyph it was copied from too, even if that old glyph is still in the new
font. An old glyph replaced by a glyph of the same name, e.g. `dotbelowcmb` when
`dotbelow` was renamed `dotbelowcmb`, isn't shown on its own. Hover over a glyph
for both names. A glyph that's only in the old font comes after the glyph it
came after in the old font. A glyph that's only in one of the fonts
is shown in the other as a .notdef, with
[Adobe NotDef](https://github.com/adobe-fonts/adobe-notdef), as on
diffenator2's pages. In the sample text, a character that a font doesn't have is
left out instead, with [Adobe Blank](https://github.com/adobe-fonts/adobe-blank).
Both fonts are saved next to the page, as `hinting-AND-Regular.otf` and
`hinting-AdobeBlank.otf`, so it works without an internet connection; keep them
with the page if you move it. They're
licensed under the SIL Open Font License 1.1, and their licences are in the
package's `fonts` folder.
