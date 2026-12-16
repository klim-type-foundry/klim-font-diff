# The kerning page

`klim-font-diff kerning` writes an HTML page with the kerning pairs that were
added, removed or modified between the old and the new version of a font, each
with a sample of the pair set between other glyphs. Click **old**/**new** to
switch the samples between the fonts and see what changed. `klim-font-diff` and
`klim-font-diff all` write it too, with the [hinting page](hinting.md).

Unlike the hinting page, it can be opened on any platform.

## Writing the page

```shell
klim-font-diff kerning old/Family-Regular.ttf new/Family-Regular.ttf -o klim-font-diff/
```

This writes `klim-font-diff/Family-Regular-kerning.html`, with copies of both
fonts and of the font it uses for missing glyphs next to it (see
[How it works](#how-it-works)), and prints the page's path.

See [Comparing fonts](comparing-fonts.md) for comparing a family, or with a
commit, and for glyphs that were renamed. All the options:

```text
usage: 
  klim-font-diff kerning [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--version] BEFORE AFTER
  klim-font-diff kerning [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--version] -fb FONT [FONT ...] -fa FONT [FONT ...]
  klim-font-diff kerning [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--version] AFTER [AFTER ...] --commit [REF]
  klim-font-diff kerning [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--version] AFTER [AFTER ...] --release OWNER/REPO[@TAG] [--release-asset NAME ...] [--no-release-cache]

Write pages of the kerning pairs that were added, removed or modified between
two versions of fonts, at each of a variable font's named instances. Give the
old and new font, or folders of them, or several fonts with -fb and -fa: fonts
are matched by their file names. Or give the new fonts, or folders of them, in
a git repository, with --commit to compare them with the fonts at the same
paths in a commit, or with --release to compare them with the fonts in a
GitHub release's assets.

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
  --summary FILE        also write a Markdown summary of the kerning pairs
                        that changed in each font to FILE, e.g. for a pull
                        request or a GitHub Actions job summary
  --version             show program's version number and exit
```

## The page

The page has:

- A summary of how many pairs were added, removed and modified, and how many
  glyphs were renamed, with a warning if either font has kerning that isn't
  compared (see [How it works](#how-it-works)).
- **Added pairs**, **Removed pairs** and **Modified pairs**, each with the pair's
  left and right glyph, its old and new value, and a sample. A value that only
  changes the left glyph's advance, as most kerning does, is given as a number,
  e.g. `-50`; otherwise, each field of the value that isn't 0 is given, e.g.
  `x advance -50, second y placement 10`. A pair that isn't kerned in a font has
  `–`. The first 500 pairs of each are shown: click **Show all** for the rest.
- The sample sets the pair between an `H`, `n` or `0` on each side, matching
  the glyph next to it: `n` for lowercase, `0` for figures, and `H` for the
  rest, by the glyph's character, or its base glyph's for a glyph like `a.sc`.
  A glyph that's only in one of the fonts is shown in the other as a .notdef.
- **Renamed glyphs**, the glyphs that were matched by their old names (see
  [Renamed glyphs](comparing-fonts.md#renamed-glyphs)).
- **Font Sizes**, in points, for the samples (36 to start with).
- A **Pairs** filter: give part of a glyph's name, e.g. `.sc`, to show only the
  pairs with it on either side.
- For variable fonts, an **Instance** menu with the font's named instances: the
  pairs are compared at each of them, so the parts show what changed at the one
  that's shown.

The font, size, instance and filter are kept for the browser tab's session, so
they stay the same when you open another font's page in the same tab.

## The summary

Give `--summary FILE` to `klim-font-diff` (or `all` or `kerning`) to also write a
Markdown summary of the kerning, e.g. for a pull request, or for a GitHub Actions
job's summary (`--summary "$GITHUB_STEP_SUMMARY"`), as the
[reusable workflow](screenshots.md#screenshots-in-github-actions) does:

```shell
klim-font-diff old/ new/ --summary kerning-summary.md
```

It has a table of how many pairs were added, removed and modified in each font
(a variable font's pairs if they changed at any of its named instances), and how
many glyphs were renamed, then the first 20 pairs that changed, with their old
and new values (at a variable font's first instance where they changed), and the
kerning that isn't compared, if any. For example:

```markdown
## Kerning

| Font | Added | Removed | Modified | Renamed glyphs |
|---|--:|--:|--:|--:|
| Family-Regular | 2 | 1 | 1 | 0 |

The pairs that changed:

| Font | Left | Right | Old | New |
|---|---|---|--:|--:|
| Family-Regular | A | V | -80 | -90 |
| Family-Regular | A | okina | – | -150 |
| Family-Regular | B | okina | – | -20 |
| Family-Regular | T | franc | -40 | – |
```

## Settings in the URL

The page's settings can be given in its URL, after a `#`, e.g.
`Family-Regular-kerning.html#font=new&filter=.sc`, as on the hinting page.

| Setting | Value |
|---|---|
| `style` | A variable font's instance, by its name, e.g. `Bold`. This hides the page's own **Instance** menu, so a page that shows the kerning page in a frame (e.g. a report) can pick the instance. |
| `font` | `old` or `new` |
| `filter` | The pairs' filter, e.g. `.sc` |

## How it works

The kerning is read with [fontTools](https://github.com/fonttools/fonttools),
as a shaper like HarfBuzz applies it:

- The pair positioning lookups (GPOS lookup type 2, both formats, also in
  extension lookups) of the `kern` feature, of every script and language
  system, in the order of the font's lookup list. Within a lookup, the first
  subtable that has a pair wins; the values of several lookups add up.
- A lookup's flags that skip glyphs, e.g. `IgnoreMarks`, from the `GDEF`
  table's glyph classes and mark sets: a pair with a glyph the lookup skips
  isn't kerned by it.
- For a variable font, each value's variations, at each named instance.
- If the font has no `kern` feature, the `kern` table (format 0).

A pair whose value is 0 in a font isn't kerned in it. Pairs are compared under
the new font's glyph names: the old font's renamed glyphs are given their new
names first (see [Renamed glyphs](comparing-fonts.md#renamed-glyphs)), so a
renamed glyph's pairs aren't shown as removed and added. The pairs are in the
new font's glyph order, then the old font's for pairs that are only in it.

Not compared: contextual kerning (GPOS lookup types 7 and 8) in the `kern`
feature, which kerns a pair only between certain glyphs, single adjustments
(type 1), and the `dist` feature. If either font has any of them, the page says
so under its summary, e.g. "Not compared: chained contextual kerning (GPOS lookup
type 8) in the kern feature, in the new font", so that a page without changes
isn't taken to mean the kerning is the same.

As on the hinting page, the fonts on the page are copies with each glyph mapped
to a Private Use Area codepoint, from U+F0000, so the samples can show glyphs
that aren't encoded, and a glyph that's missing is shown with
[Adobe NotDef](https://github.com/adobe-fonts/adobe-notdef), saved next to the
page as `hinting-AND-Regular.otf`.
