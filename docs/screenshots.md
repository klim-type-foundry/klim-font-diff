# Screenshots

Add `--screenshot` to also take screenshots of each [hinting page](hinting.md),
in the old and the new font, e.g. to review hinting in CI, or to see it on a
Windows computer without opening each page:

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

## Screenshots in GitHub Actions

klim-font-diff has a [reusable workflow](https://docs.github.com/en/actions/sharing-automations/reusing-workflows)
that takes the screenshots on a Windows runner, so you can review hinting from
any computer, and compares the kerning, e.g. on a pull request:

```yaml
on:
  pull_request:

jobs:
  hinting:
    uses: klim-type-foundry/klim-font-diff/.github/workflows/screenshots.yml@v0.9.1
    with:
      fonts: fonts/ttf
```

It compares the fonts with the same fonts in the pull request's base commit, as
`--commit` does, uploads the pages and screenshots as an artifact named
`hinting-screenshots`, and lists the screenshots that changed in the job's
summary, with a link to the artifact. It writes the [kerning pages](kerning.md)
too, and adds the kerning pairs that changed to the job's summary (see
[The summary](kerning.md#the-summary)), unless you give `kerning: false`. It installs the release of klim-font-diff
that matches the tag you give, e.g. `v0.9.1`. GitHub's Windows runners render
with ClearType at 100% display scaling, in Microsoft Edge, which is already
installed there.

Its inputs, all optional but `fonts`:

| Input | Value |
|---|---|
| `fonts` | The new fonts, or folders of them, separated by spaces, e.g. `fonts/ttf fonts/VF` |
| `fonts-before` | The old fonts, or folders of them, separated by spaces, to compare with rather than the fonts in a commit, e.g. fonts you've downloaded from your last release |
| `release` | A GitHub release to compare with, as `--release` takes it, e.g. `klim-type-foundry/family@v1.2.0`, or `klim-type-foundry/family` for the latest release, rather than a commit (see [Comparing with a release](comparing-fonts.md#comparing-with-a-release)) |
| `release-assets` | With `release`, the assets to download, as `--release-asset` takes them, one on each line, e.g. `TTF` and `VF TTF` (default: every zip file and TrueType font) |
| `commit` | The commit to compare with, e.g. a tag. By default, the pull request's base commit: outside of a pull request, give `commit`, `release` or `fonts-before`. |
| `sizes` | Sizes of the sample text's waterfall, as `--screenshot-sizes` (default: `9-24`) |
| `ppem` | Sizes of the glyphs, separated by spaces, as `--screenshot-ppem` (default: `16`) |
| `text` | The sample text, as `--screenshot-text` (default: `basic`) |
| `kerning` | `false` to only compare the hinting, without the kerning pages and summary (default: `true`) |
| `lfs` | `true` to download [Git LFS](https://git-lfs.com) files, for fonts stored in Git LFS (default: `false`) |
| `artifact-name` | The artifact's name (default: `hinting-screenshots`) |
| `retention-days` | Days to keep the artifact for, e.g. `10` (default: `0`, the repository's setting, which is 90 days unless it's changed) |
| `package` | The klim-font-diff package to install, as a pip requirement (default: the release the workflow is from) |

For a release in another private repository, give a token that can read it as
the `release-token` secret, as the workflow's own `GITHUB_TOKEN` can only read
the repository it runs in:

```yaml
jobs:
  hinting:
    uses: klim-type-foundry/klim-font-diff/.github/workflows/screenshots.yml@v0.9.1
    with:
      fonts: fonts/ttf fonts/VF
      release: klim-type-foundry/family
      release-assets: |
        TTF
        VF TTF
    secrets:
      release-token: ${{ secrets.RELEASES_TOKEN }}
```

Its outputs, e.g. for a later job to comment on the pull request, are
`artifact-url`, the artifact's URL, `changed`, the number of screenshots that
changed, and `kerning-summary`, the kerning pairs that changed, as Markdown
starting with a `## Kerning` heading (see [The summary](kerning.md#the-summary)),
or empty with `kerning: false`.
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
    uses: klim-type-foundry/klim-font-diff/.github/workflows/screenshots.yml@v0.9.1
    with:
      fonts: fonts/ttf
```
