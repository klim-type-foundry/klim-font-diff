import argparse
import re
import sys
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from klim_font_diff import __version__
from klim_font_diff.git import save_fonts_at_commit
from klim_font_diff.kerning import (
    KerningDiff,
    kerning_summary,
    write_kerning_page_and_diff,
)
from klim_font_diff.matching import match_fonts
from klim_font_diff.page import write_hinting_page, write_index_page
from klim_font_diff.release import (
    default_cache_path,
    parse_release,
    save_fonts_from_release,
)
from klim_font_diff.screenshot import (
    DEFAULT_PPEMS,
    DEFAULT_SIZES,
    DEFAULT_TEXT,
    open_browser,
    take_screenshots,
    write_screenshot_list,
)

_USAGE = """
  %(prog)s [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] BEFORE AFTER
  %(prog)s [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] -fb FONT [FONT ...] -fa FONT [FONT ...]
  %(prog)s [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] AFTER [AFTER ...] --commit [REF]
  %(prog)s [-h] [-o OUT] [--old-names FILE] [--screenshot ...] [--version] AFTER [AFTER ...] --release OWNER/REPO[@TAG] [--release-asset NAME ...] [--no-release-cache]"""
_ALL_USAGE = _USAGE.replace("[--old-names FILE]", "[--old-names FILE] [--summary FILE]")
_KERNING_USAGE = _ALL_USAGE.replace(" [--screenshot ...]", "")

# A command's pages: each page's type, e.g. "hinting", and the function that writes
# it, with the old and the new font, the output folder and `old_names`. It returns
# the page's path, or for a kerning page, its path and the kerning's diff
_PageWriter = tuple[str, Callable[..., Path | tuple[Path, KerningDiff]]]
_HINTING_PAGES: list[_PageWriter] = [("hinting", write_hinting_page)]
_KERNING_PAGES: list[_PageWriter] = [("kerning", write_kerning_page_and_diff)]


@dataclass(frozen=True)
class _ScreenshotOptions:
    sizes: tuple[int, int]
    ppems: list[int]
    text: str


def _size_range(value: str) -> tuple[int, int]:
    # e.g. "9-24"
    match = re.fullmatch(r"(\d+)-(\d+)", value)
    if not match or not 1 <= int(match[1]) <= int(match[2]) <= 200:
        raise argparse.ArgumentTypeError(
            f"{value!r} isn't a range of sizes from 1 to 200 ppem, e.g. 9-24"
        )
    return int(match[1]), int(match[2])


def _ppem(value: str) -> int:
    # The page's font sizes
    if not value.isdigit() or not (8 <= int(value) <= 64 or int(value) in (72, 96)):
        raise argparse.ArgumentTypeError(f"{value!r} isn't 8-64, 72 or 96 ppem")
    return int(value)


# How to give the fonts, for every command
_FONTS_DESCRIPTION = (
    "Give the old and new font, or folders of them, or several fonts with "
    "-fb and -fa: fonts are matched by their file names. Or give the new "
    "fonts, or folders of them, in a git repository, with --commit to compare "
    "them with the fonts at the same paths in a commit, or with --release to "
    "compare them with the fonts in a GitHub release's assets."
)
_WINDOWS_DESCRIPTION = (
    "Browsers only apply TrueType hinting on Windows, so open the hinting pages on "
    "Windows, or take screenshots of them there with --screenshot."
)
_HINTING_DESCRIPTION = (
    "Write pages to compare the TrueType hinting of two versions of fonts. "
    f"{_FONTS_DESCRIPTION} {_WINDOWS_DESCRIPTION}"
)
_KERNING_DESCRIPTION = (
    "Write pages of the kerning pairs that were added, removed or modified between "
    "two versions of fonts, at each of a variable font's named instances. "
    f"{_FONTS_DESCRIPTION}"
)
_ALL_DESCRIPTION = (
    "Write pages for every comparison of two versions of fonts: the hinting and "
    f"the kerning, with an index page. {_FONTS_DESCRIPTION} {_WINDOWS_DESCRIPTION}"
)


def _warn(parser: argparse.ArgumentParser, message: str) -> None:
    print(f"{parser.prog}: warning: {message}", file=sys.stderr)


def _error(parser: argparse.ArgumentParser, message: str) -> None:
    # Unlike parser.error(), doesn't exit, so the other fonts' pages are still written
    print(f"{parser.prog}: error: {message}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    """
    The `klim-font-diff` command. Without a command, it runs `all`, e.g.
    `klim-font-diff old/ new/` is `klim-font-diff all old/ new/`. Returns its exit
    code.
    """
    if argv is None:
        argv = sys.argv[1:]
    parser = argparse.ArgumentParser(
        prog="klim-font-diff",
        usage=(
            "\n  %(prog)s [-h] [--version] COMMAND ..."
            "\n  %(prog)s ... (the same as `%(prog)s all ...`)"
        ),
        description=(
            "Write pages to compare two versions of fonts in a browser. Without a "
            "command, it runs `all`, so `klim-font-diff old/ new/` is "
            "`klim-font-diff all old/ new/`. For a command's options, give it with "
            "-h, e.g. `klim-font-diff all -h`."
        ),
    )
    parser.add_argument("--version", action="version", version=__version__)
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)
    all_parser = subparsers.add_parser(
        "all",
        # Otherwise the parent's usage is put in front of the command's name
        prog="klim-font-diff all",
        usage=_ALL_USAGE,
        help="every comparison: the hinting and the kerning (the default)",
        description=_ALL_DESCRIPTION,
    )
    _add_arguments(all_parser, summary=True)
    hinting_parser = subparsers.add_parser(
        "hinting",
        prog="klim-font-diff hinting",
        usage=_USAGE,
        help="compare the TrueType hinting of fonts",
        description=_HINTING_DESCRIPTION,
    )
    _add_arguments(hinting_parser)
    kerning_parser = subparsers.add_parser(
        "kerning",
        prog="klim-font-diff kerning",
        usage=_KERNING_USAGE,
        help="compare the kerning of fonts",
        description=_KERNING_DESCRIPTION,
    )
    _add_arguments(kerning_parser, screenshots=False, summary=True)

    if not argv:
        parser.print_help(sys.stderr)
        return 2
    # Without a command, e.g. `klim-font-diff old/ new/` or `klim-font-diff -o out
    # old/ new/`, run `all`. A folder with a command's name has to be given as e.g.
    # `./hinting`
    if argv[0] not in ("-h", "--help", "--version", *subparsers.choices):
        argv = ["all", *argv]
    args = parser.parse_args(argv)
    if args.command == "all":
        return _run(all_parser, args, [*_HINTING_PAGES, *_KERNING_PAGES])
    if args.command == "kerning":
        return _run(kerning_parser, args, _KERNING_PAGES)
    return _run(hinting_parser, args, _HINTING_PAGES)


def hinting_diff_main(argv: list[str] | None = None) -> int:
    """
    The `hinting-diff` command, the old name of `klim-font-diff hinting`, from before
    the package was renamed. Returns its exit code.
    """
    parser = argparse.ArgumentParser(
        prog="hinting-diff",
        usage=_USAGE,
        description=f"{_HINTING_DESCRIPTION} This is the old name of "
        "`klim-font-diff hinting`, which works the same way.",
    )
    _add_arguments(parser)
    args = parser.parse_args(argv)
    _warn(parser, "hinting-diff is now `klim-font-diff hinting`")
    return _run(parser, args, _HINTING_PAGES)


def _add_arguments(
    parser: argparse.ArgumentParser, screenshots: bool = True, summary: bool = False
) -> None:
    """
    Adds a command's arguments to `parser`: the fonts, the options, the kerning
    summary's option if `summary`, and, for the hinting pages, the screenshots'
    options if `screenshots`.
    """
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        metavar="BEFORE AFTER",
        help="the old and the new font (TTF), or folders of fonts. With --commit, "
        "the new fonts or folders",
    )
    parser.add_argument(
        "-fb",
        "--fonts-before",
        nargs="+",
        type=Path,
        default=[],
        metavar="FONT",
        help="the old fonts (TTF), or folders of fonts",
    )
    parser.add_argument(
        "-fa",
        "--fonts-after",
        nargs="+",
        type=Path,
        default=[],
        metavar="FONT",
        help="the new fonts (TTF), or folders of fonts",
    )
    parser.add_argument(
        "--commit",
        nargs="?",
        const="HEAD",
        metavar="REF",
        help="compare the new fonts with the fonts at the same paths in this commit, "
        "e.g. HEAD~1 or a tag (default: HEAD, the last commit)",
    )
    parser.add_argument(
        "--release",
        metavar="OWNER/REPO[@TAG]",
        help="compare the new fonts with the fonts of the same names in a GitHub "
        "release's assets (zip files or fonts), e.g. "
        "klim-type-foundry/family@v1.2.0, or the latest release without @TAG. For "
        "a private repository, set $GH_TOKEN, or sign in to the GitHub CLI",
    )
    parser.add_argument(
        "--release-asset",
        action="append",
        metavar="NAME",
        help="with --release, an asset to download, by its file name or label, with "
        'wildcards, e.g. "VF TTF" or "*-ttf.zip". Give it again for each asset '
        "(default: every zip file and TrueType font)",
    )
    parser.add_argument(
        "--no-release-cache",
        action="store_true",
        help="with --release, download the assets again rather than use the ones "
        "kept from earlier runs, and don't keep them (they're kept in "
        "$KLIM_FONT_DIFF_CACHE, or klim-font-diff in your cache folder)",
    )
    parser.add_argument(
        "-o",
        "--out",
        "--output",
        dest="output",
        metavar="OUT",
        type=Path,
        default=Path("klim-font-diff"),
        help="folder for the pages and copies of the fonts (default: klim-font-diff)",
    )
    parser.add_argument(
        "--old-names",
        type=Path,
        metavar="FILE",
        help="a text file of renamed glyphs, each on a line with its old and new "
        'name, e.g. "Ahoi Ahookabove", to show them in the same place in the old and '
        "the new font, and compare their kerning under their new names. If several "
        "old glyphs became one, give each on a line: the first is shown with it. "
        "Lines starting with # are skipped. Glyphs are matched by name, and by "
        "Unicode value, too",
    )
    if summary:
        parser.add_argument(
            "--summary",
            type=Path,
            metavar="FILE",
            help="also write a Markdown summary of the kerning pairs that changed in "
            "each font to FILE, e.g. for a pull request or a GitHub Actions job "
            "summary",
        )
    if screenshots:
        _add_screenshot_arguments(parser)
    parser.add_argument("--version", action="version", version=__version__)


def _add_screenshot_arguments(parser: argparse.ArgumentParser) -> None:
    """
    Adds the options for taking screenshots of the hinting pages to `parser`.
    """
    screenshot_group = parser.add_argument_group(
        "screenshots",
        "Take screenshots of each hinting page in the old and the new font, in "
        "OUT/screenshots, "
        "with a screenshots.json file that lists them and whether they changed. Needs "
        'the "screenshot" extra, and only shows the hinting on Windows.',
    )
    screenshot_group.add_argument(
        "--screenshot",
        action="store_true",
        help="take screenshots of the hinting pages",
    )
    screenshot_group.add_argument(
        "--screenshot-sizes",
        type=_size_range,
        default=DEFAULT_SIZES,
        metavar="MIN-MAX",
        help="sizes of the sample text's waterfall, in ppem "
        f"(default: {DEFAULT_SIZES[0]}-{DEFAULT_SIZES[1]})",
    )
    screenshot_group.add_argument(
        "--screenshot-ppem",
        nargs="+",
        type=_ppem,
        default=list(DEFAULT_PPEMS),
        metavar="PPEM",
        help="sizes of the glyphs, in ppem "
        f"(default: {' '.join(map(str, DEFAULT_PPEMS))})",
    )
    screenshot_group.add_argument(
        "--screenshot-text",
        default=DEFAULT_TEXT,
        metavar="TEXT",
        help='the sample text: "all" (every character both fonts encode), "basic" '
        f"(Basic Latin) or your own text (default: {DEFAULT_TEXT})",
    )


def _run(
    parser: argparse.ArgumentParser,
    args: argparse.Namespace,
    page_writers: Sequence[_PageWriter],
) -> int:
    """
    Runs a command with the arguments `parser` parsed, writing each font's pages
    with `page_writers`. Returns its exit code.
    """
    old_names = _read_old_names(parser, args.old_names) if args.old_names else None
    screenshot_options = (
        _ScreenshotOptions(
            args.screenshot_sizes, args.screenshot_ppem, args.screenshot_text
        )
        if getattr(args, "screenshot", False)
        else None
    )

    if (args.release_asset or args.no_release_cache) and args.release is None:
        parser.error("--release-asset and --no-release-cache need --release")
    if args.release is not None:
        if args.commit is not None:
            parser.error("give --commit or --release, not both")
        if args.fonts_before:
            parser.error("give the new fonts with --release, not -fb")
        after_paths = [*args.paths, *args.fonts_after]
        if not after_paths:
            parser.error("the new fonts are needed")
        try:
            release = parse_release(args.release)
        except ValueError as error:
            parser.error(str(error))
        with tempfile.TemporaryDirectory() as temp_folder:
            try:
                before_paths = save_fonts_from_release(
                    release,
                    Path(temp_folder),
                    args.release_asset,
                    cache_path=None if args.no_release_cache else default_cache_path(),
                )
            except (OSError, ValueError) as error:
                parser.error(str(error))
            return _write_pages(
                parser,
                before_paths,
                after_paths,
                args.output,
                page_writers,
                str(release),
                screenshot_options,
                old_names,
                getattr(args, "summary", None),
            )
    if args.commit is not None:
        if args.fonts_before:
            parser.error("give the new fonts with --commit, not -fb")
        after_paths = [*args.paths, *args.fonts_after]
        if not after_paths:
            # e.g. `--commit fonts/`, where the folder is taken as the commit
            if Path(args.commit).exists():
                parser.error(
                    f"{args.commit} was taken as the commit: give the fonts before "
                    f"--commit, e.g. {args.commit} --commit"
                )
            parser.error("the new fonts are needed")
        with tempfile.TemporaryDirectory() as temp_folder:
            try:
                before_paths = save_fonts_at_commit(
                    after_paths, args.commit, Path(temp_folder)
                )
            except (FileNotFoundError, ValueError) as error:
                parser.error(str(error))
            return _write_pages(
                parser,
                before_paths,
                after_paths,
                args.output,
                page_writers,
                args.commit,
                screenshot_options,
                old_names,
                getattr(args, "summary", None),
            )
    if args.paths:
        if args.fonts_before or args.fonts_after:
            parser.error("give BEFORE AFTER or -fb and -fa, not both")
        if len(args.paths) != 2:
            parser.error(
                "give one old and one new font or folder, or several fonts with "
                "-fb and -fa, e.g. -fb old/*.ttf -fa new/*.ttf"
            )
        before_paths, after_paths = [args.paths[0]], [args.paths[1]]
    elif args.fonts_before and args.fonts_after:
        before_paths, after_paths = args.fonts_before, args.fonts_after
    else:
        parser.error("the old and the new fonts are needed")
    return _write_pages(
        parser,
        before_paths,
        after_paths,
        args.output,
        page_writers,
        None,
        screenshot_options,
        old_names,
        getattr(args, "summary", None),
    )


def _read_old_names(
    parser: argparse.ArgumentParser, path: Path
) -> dict[str, list[str]]:
    """
    Reads a text file of renamed glyphs, each on a line with its old and new name,
    separated by spaces or tabs, and returns their old names by their new name, in
    the file's order: a new glyph that several old glyphs became is on a line for
    each. Empty lines and lines starting with "#" are skipped.
    """
    try:
        lines = path.read_text("utf-8").splitlines()
    except (OSError, ValueError) as error:
        parser.error(f"can't read {path}: {error}")
    old_names: dict[str, list[str]] = {}
    for line_number, line in enumerate(lines, start=1):
        names = line.split()
        if not names or names[0].startswith("#"):
            continue
        if len(names) != 2:
            parser.error(
                f"line {line_number} of {path} should have a glyph's old and new name, "
                f'e.g. "Ahoi Ahookabove": {line.strip()}'
            )
        old_name, new_name = names
        new_old_names = old_names.setdefault(new_name, [])
        if old_name in new_old_names:
            parser.error(
                f"line {line_number} of {path} repeats an earlier line: {line.strip()}"
            )
        new_old_names.append(old_name)
    return old_names


def _write_pages(
    parser: argparse.ArgumentParser,
    before_paths: list[Path],
    after_paths: list[Path],
    output_path: Path,
    page_writers: Sequence[_PageWriter],
    source: str | None = None,
    screenshot_options: _ScreenshotOptions | None = None,
    old_names: dict[str, list[str]] | None = None,
    summary_path: Path | None = None,
) -> int:
    """
    Writes the pages of each old and new font with the same name, with
    `page_writers`, and an index page if there are several, takes screenshots of
    the hinting pages with `screenshot_options`, and writes a summary of the
    kerning to `summary_path`. `source` is the commit or release the old fonts
    are from, if they're from one. Returns the command's exit code.
    """
    try:
        font_match = match_fonts(before_paths, after_paths)
    except (FileNotFoundError, ValueError) as error:
        parser.error(str(error))
    if source is None:
        for before_path in font_match.only_before:
            _warn(
                parser,
                f"{before_path} has no new font with the same name, so it's skipped",
            )
        for after_path in font_match.only_after:
            _warn(
                parser,
                f"{after_path} has no old font with the same name, so it's skipped",
            )
        if not font_match.pairs:
            parser.error("none of the old and new fonts have the same file names")
    else:
        for before_path in font_match.only_before:
            _warn(
                parser,
                f"{before_path.name} was in {source} but isn't now, so it's skipped",
            )
        for after_path in font_match.only_after:
            _warn(parser, f"{after_path} wasn't in {source}, so it's skipped")
        if not font_match.pairs:
            parser.error(f"none of the fonts were in {source}")

    # A page that can't be written, e.g. of a font that can't be read, doesn't stop
    # the other pages
    page_paths: list[Path] = []
    hinting_paths: list[Path] = []
    kerning_diffs: list[tuple[str, KerningDiff]] = []
    ok = True
    for before_path, after_path in font_match.pairs:
        for page_type, write_page in page_writers:
            try:
                result = write_page(
                    before_path, after_path, output_path, old_names=old_names
                )
            except Exception as error:  # noqa: BLE001
                _error(parser, f"{after_path.name}: {page_type}: {error}")
                ok = False
            else:
                if isinstance(result, tuple):
                    page_path, diff = result
                    kerning_diffs.append((after_path.stem, diff))
                else:
                    page_path = result
                print(page_path)
                page_paths.append(page_path)
                if page_type == "hinting":
                    hinting_paths.append(page_path)
    if len(page_paths) > 1:
        print(write_index_page(page_paths, output_path))
    if summary_path is not None:
        try:
            summary_path.parent.mkdir(parents=True, exist_ok=True)
            summary_path.write_text(kerning_summary(kerning_diffs), encoding="utf-8")
        except OSError as error:
            _error(parser, f"can't write {summary_path}: {error}")
            ok = False
        else:
            print(summary_path)
    if screenshot_options is not None and hinting_paths:
        ok = (
            _take_screenshots(parser, hinting_paths, output_path, screenshot_options)
            and ok
        )
    return 0 if ok else 1


def _take_screenshots(
    parser: argparse.ArgumentParser,
    page_paths: list[Path],
    output_path: Path,
    options: _ScreenshotOptions,
) -> bool:
    """
    Takes screenshots of the pages, prints the paths of the new font's ones that
    changed, and the list of screenshots. Returns whether it worked.
    """
    if sys.platform != "win32":
        _warn(
            parser,
            "browsers only apply TrueType hinting on Windows, so the screenshots "
            "don't show it",
        )
    screenshots_path = output_path / "screenshots"
    screenshots = []
    try:
        with open_browser() as browser:
            for page_path in page_paths:
                screenshots += take_screenshots(
                    page_path,
                    screenshots_path,
                    browser,
                    sizes=options.sizes,
                    ppems=options.ppems,
                    text=options.text,
                )
    except (ImportError, RuntimeError) as error:
        _error(parser, str(error))
        return False
    changed = [screenshot for screenshot in screenshots if screenshot.changed]
    for screenshot in changed:
        print(screenshot.new)
    print(write_screenshot_list(screenshots, screenshots_path))
    print(
        f"{len(changed)} of {len(screenshots)} screenshots changed",
        file=sys.stderr,
    )
    return True


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
