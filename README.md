# klim-font-diff

[![PyPI](https://img.shields.io/pypi/v/klim-font-diff)](https://pypi.org/project/klim-font-diff/)
[![Python versions](https://img.shields.io/pypi/pyversions/klim-font-diff)](https://pypi.org/project/klim-font-diff/)
[![Checks](https://github.com/klim-type-foundry/klim-font-diff/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/klim-type-foundry/klim-font-diff/actions/workflows/check.yml)
[![Licence](https://img.shields.io/pypi/l/klim-font-diff)](https://github.com/klim-type-foundry/klim-font-diff/blob/main/LICENSE.txt)

Compare two versions of a font, or a family of fonts, in a browser: their
TrueType hinting and their kerning.

> [!NOTE]
> klim-font-diff was called hinting-diff until version 0.6.0. See
> [Renamed from hinting-diff](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/renamed-from-hinting-diff.md).

- **The hinting page** shows every glyph of a font, encoded or not, rendered with
  its hinting at a size in pixels per em (ppem), for the old and the new version
  of the font. Click **old**/**new** to switch between them and see what
  changed.
- **The kerning page** lists the kerning pairs that were added, removed or
  modified, with a sample of each, at each of a variable font's named instances.

For a family, it writes the pages of each font, and an index page that links to
them.

![A waterfall of the letter "a" from 8 to 19 ppem, switching between the old, unhinted font, whose small sizes are blurry and uneven, and the new, hinted font, whose small sizes are sharper and more even](https://raw.githubusercontent.com/klim-type-foundry/klim-font-diff/main/docs/klim-font-diff.webp)

<sub>The hinting page: Source Sans Pro without hinting (old) and hinted with
ttfautohint (new), in Firefox on Windows 11, enlarged 3×.</sub>

## Install

```shell
pip install klim-font-diff
```

It needs Python 3.11 or later, and installs
[fontTools](https://github.com/fonttools/fonttools) too.

To take screenshots of the hinting pages, install the `screenshot` extra, which
adds [Playwright](https://playwright.dev/python/) and
[Pillow](https://python-pillow.org):

```shell
pip install "klim-font-diff[screenshot]"
```

## Usage

Give the old and the new font, or folders of them, to write every page:

```shell
klim-font-diff old/Family-Regular.ttf new/Family-Regular.ttf
klim-font-diff old/ new/
```

Or one comparison's pages, with its command:

```shell
klim-font-diff hinting old/ new/
klim-font-diff kerning old/ new/
```

The main options:

- `-o`/`--output`: the folder for the pages (`klim-font-diff` by default).
- `-fb`/`--fonts-before` and `-fa`/`--fonts-after`: several old and new fonts,
  e.g. `-fb old/*.ttf -fa new/*.ttf`, matched by their file names.
- `--commit`: compare the fonts in a git repository with the same fonts in a
  commit, e.g. `klim-font-diff fonts/ttf/ --commit HEAD~1`.
- `--release`: compare the fonts with the same fonts in a GitHub release, e.g.
  `klim-font-diff fonts/ttf/ --release owner/repo@v1.2.0`.
- `--old-names`: a file of renamed glyphs' old and new names, to match them.
- `--summary`: also write a Markdown summary of the kerning pairs that changed,
  e.g. for a pull request.
- `--screenshot`: take screenshots of the hinting pages.

Browsers only apply TrueType hinting on Windows, so open the hinting pages on a
Windows computer. Without one, `--screenshot` can take screenshots of them on
Windows in GitHub Actions, e.g. for a pull request, with the
[reusable workflow](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/screenshots.md#screenshots-in-github-actions).
The kerning pages can be opened anywhere.

## Documentation

- [Comparing fonts](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/comparing-fonts.md):
  the commands, families, comparing with a commit, renamed glyphs, and all the
  options.
- [The hinting page](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/hinting.md)
- [The kerning page](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/kerning.md)
- [Screenshots](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/screenshots.md)
  of the hinting as Windows renders it, also in GitHub Actions on a Windows
  runner, so you can review hinting without a Windows computer.
- [Python API](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/python-api.md),
  including reusing the pages' design.
- [Renamed from hinting-diff](https://github.com/klim-type-foundry/klim-font-diff/blob/main/docs/renamed-from-hinting-diff.md)

## Contributing

Bug reports, ideas and pull requests are welcome: see the
[contributing guide](https://github.com/klim-type-foundry/klim-font-diff/blob/main/CONTRIBUTING.md)
for how to set up the project and make a change. Please report security
problems privately, as the
[security policy](https://github.com/klim-type-foundry/klim-font-diff/blob/main/SECURITY.md)
explains.

## Acknowledgements

The pages' look and their **old**/**new** toggle follow the HTML pages of
[diffenator2](https://github.com/googlefonts/diffenator2) (Copyright Google LLC,
Apache License 2.0), so they fit in with them in a report. Their styles are
adapted from diffenator2's.

## Licence

[Apache License 2.0](https://github.com/klim-type-foundry/klim-font-diff/blob/main/LICENSE.txt),
except the fonts in
[`src/klim_font_diff/fonts`](https://github.com/klim-type-foundry/klim-font-diff/tree/main/src/klim_font_diff/fonts):
[Adobe NotDef](https://github.com/adobe-fonts/adobe-notdef) and
[Adobe Blank](https://github.com/adobe-fonts/adobe-blank), Copyright Adobe,
licensed under the [SIL Open Font License 1.1](https://openfontlicense.org), with
their licences next to them.
