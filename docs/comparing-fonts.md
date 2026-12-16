# Comparing fonts

klim-font-diff has a command for each comparison:

- `klim-font-diff hinting` writes [the hinting page](hinting.md), to compare
  the fonts' TrueType hinting.
- `klim-font-diff kerning` writes [the kerning page](kerning.md), with the
  kerning pairs that were added, removed or modified.
- `klim-font-diff all` writes both, and is what runs without a command, so
  these are the same:

```shell
klim-font-diff old/ new/
klim-font-diff all old/ new/
```

The commands take the same fonts and options, except `--screenshot`, which is
for the hinting pages (see [Screenshots](screenshots.md)). A folder with a
command's name has to be given as e.g. `./hinting`.

## One font

Give the old and the new font:

```shell
klim-font-diff old/Family-Regular.ttf new/Family-Regular.ttf -o klim-font-diff/
```

This writes `klim-font-diff/Family-Regular-hinting.html` and
`klim-font-diff/Family-Regular-kerning.html`, with copies of both fonts and of
the fonts they use for missing glyphs and characters next to them, and an
`index.html` page that links to both, and prints their paths, with the index
page last. The output folder is optional, and is `klim-font-diff` by default.

## A family

To compare a family, give the folders of the old and the new fonts, or the fonts
with `-fb`/`--fonts-before` and `-fa`/`--fonts-after`, as in
[diffenator2](https://github.com/googlefonts/diffenator2):

```shell
klim-font-diff old/ new/
klim-font-diff -fb old/*.ttf -fa new/*.ttf
```

Fonts are matched by their file names, and folders' subfolders are searched too.
A font that's only in the old or only in the new fonts is skipped, with a
warning. This writes the pages of each font, and an `index.html` page that
links to them, and prints their paths, with the index page last. A single old
font and a single new font, given on their own, are compared whatever their
names.

If a page can't be written, e.g. because a font can't be read, the other pages
are still written, and the command exits with an error.

## Comparing with a commit

In a git repository, give only the new fonts, or folders of them, with
`--commit` to compare them with the fonts at the same paths in a commit:

```shell
klim-font-diff fonts/ttf/ --commit
klim-font-diff fonts/ttf/*.ttf --commit HEAD~1
klim-font-diff fonts/ttf/Family-Regular.ttf --commit v1.2.0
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

## Comparing with a release

Give the new fonts, or folders of them, with `--release` to compare them with the
fonts of the same names in a GitHub release's assets, e.g. the fonts you last
released:

```shell
klim-font-diff fonts/ttf/ --release klim-type-foundry/family@v1.2.0
klim-font-diff fonts/ttf/ --release klim-type-foundry/family
```

Give the release as `owner/repo@tag`, or `owner/repo` for the repository's latest
release (not a draft or a pre-release). Its assets are downloaded, and zip files
are unzipped, and the fonts in them are matched with the new fonts by their file
names, wherever they are in the zip files. A font that's only in the new fonts
is skipped, with a warning, as is a font in the release that isn't in the new
fonts.

By default, every zip file and TrueType font in the release is downloaded. To
download only some, e.g. if the release has several versions of each font, give
each with `--release-asset`, by its file name or its label (the name GitHub shows
for it), with `*` and `?` as wildcards:

```shell
klim-font-diff fonts/ttf/ fonts/VF/ --release klim-type-foundry/family@v1.2.0 --release-asset TTF --release-asset "VF TTF"
klim-font-diff fonts/ttf/ --release klim-type-foundry/family --release-asset "*-ttf.zip"
```

For a private repository, set `$GH_TOKEN` (or `$GITHUB_TOKEN`) to a token that
can read it, or sign in to the [GitHub CLI](https://cli.github.com) with
`gh auth login`. For GitHub Enterprise Server, set `$GITHUB_API_URL` to its API's
URL, as GitHub Actions does.

The downloaded assets are kept, so comparing with the same release again doesn't
download them again, until an asset is replaced in the release. They're kept in
`$KLIM_FONT_DIFF_CACHE` if it's set, or else in `klim-font-diff` in your cache
folder: `~/Library/Caches` on macOS, `$XDG_CACHE_HOME` or `~/.cache` on Linux,
and `%LOCALAPPDATA%\klim-font-diff\Cache` on Windows. The folder can be deleted at
any time. Give `--no-release-cache` to download them again, without keeping them.

## Renamed glyphs

Glyphs that were renamed are matched by their old names, if you give them with
`--old-names` (or `old_names` in the [Python API](python-api.md)), e.g. from the
tool that renamed them. The hinting page shows a renamed glyph in the same place
in both fonts, and the kerning page compares its kerning under its new name, so
renaming a glyph doesn't show all its pairs as removed and added.

Give a text file with each renamed glyph on a line, with its old and new name
separated by spaces or tabs; lines starting with `#` are skipped:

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

Otherwise, a glyph that was renamed is matched by its Unicode value, e.g. `Ahoi`
in the old font and `Ahookabove` in the new one, if both are U+1EA2. Either way,
a renamed glyph's variants named with a suffix are matched too, e.g. `Ahoi.sc`
and `Ahookabove.sc`, so they needn't be in the old names.

## All the options

```text
usage: 
  klim-font-diff all [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--screenshot ...] [--version] BEFORE AFTER
  klim-font-diff all [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--screenshot ...] [--version] -fb FONT [FONT ...] -fa FONT [FONT ...]
  klim-font-diff all [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--screenshot ...] [--version] AFTER [AFTER ...] --commit [REF]
  klim-font-diff all [-h] [-o OUT] [--old-names FILE] [--summary FILE] [--screenshot ...] [--version] AFTER [AFTER ...] --release OWNER/REPO[@TAG] [--release-asset NAME ...] [--no-release-cache]

Write pages for every comparison of two versions of fonts: the hinting and the
kerning, with an index page. Give the old and new font, or folders of them, or
several fonts with -fb and -fa: fonts are matched by their file names. Or give
the new fonts, or folders of them, in a git repository, with --commit to
compare them with the fonts at the same paths in a commit, or with --release
to compare them with the fonts in a GitHub release's assets. Browsers only
apply TrueType hinting on Windows, so open the hinting pages on Windows, or
take screenshots of them there with --screenshot.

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

`klim-font-diff hinting` takes the same options but `--summary`, and
`klim-font-diff kerning` takes them without the screenshots' options.
