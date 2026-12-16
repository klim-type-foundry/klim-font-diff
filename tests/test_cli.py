import pytest

from klim_font_diff import __version__
from klim_font_diff.cli import hinting_diff_main, main


def test_main(font_path, tmp_path, capsys):
    output_path = tmp_path.joinpath("out")
    assert (
        main(["hinting", str(font_path), str(font_path), "-o", str(output_path)]) == 0
    )
    page_path = output_path.joinpath("Test-Regular-hinting.html")
    assert page_path.is_file()
    assert capsys.readouterr().out == f"{page_path}\n"


def test_main_old_names(font_factory, tmp_path, capsys):
    before_path = font_factory(
        "before/Test-Regular.ttf", glyph_order=[".notdef", "x", "w"]
    )
    after_path = font_factory("after/Test-Regular.ttf", glyph_order=[".notdef", "y"])
    names_path = tmp_path.joinpath("old-names.txt")
    # Comments, empty lines, and tabs or several spaces between the names are fine.
    # "x" and "w" both became "y", which is shown with "x".
    names_path.write_text("# Renamed glyphs\n\nx\t y\nw y\n")
    output_path = tmp_path.joinpath("out")

    assert (
        main(
            [
                "hinting",
                str(before_path),
                str(after_path),
                "-o",
                str(output_path),
                "--old-names",
                str(names_path),
            ]
        )
        == 0
    )

    page = output_path.joinpath("Test-Regular-hinting.html").read_text()
    assert '"name": "y", "oldName": "x"' in page
    assert '"name": "w"' not in page


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ("x\n", "line 1 of"),
        ("# Renamed glyphs\nx y z\n", "line 2 of"),
        ("x y\nx y\n", "line 2 of"),
        (b"\xff", "can't read"),
    ],
)
def test_main_old_names_errors(font_path, tmp_path, capsys, content, message):
    names_path = tmp_path.joinpath("old-names.txt")
    if isinstance(content, bytes):
        names_path.write_bytes(content)
    else:
        names_path.write_text(content)
    with pytest.raises(SystemExit) as exit_info:
        main(
            ["hinting", str(font_path), str(font_path), "--old-names", str(names_path)]
        )
    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err


def test_main_default_output(font_path, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["hinting", str(font_path), str(font_path)]) == 0
    assert tmp_path.joinpath("klim-font-diff", "Test-Regular-hinting.html").is_file()


def test_main_missing_font(font_path, tmp_path, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["hinting", str(font_path), str(tmp_path.joinpath("missing.ttf"))])
    assert exit_info.value.code == 2
    assert "missing.ttf not found" in capsys.readouterr().err


def test_main_bad_font(font_path, tmp_path, capsys):
    bad_path = tmp_path.joinpath("bad.ttf")
    bad_path.write_bytes(b"not a font")
    assert main(["hinting", str(bad_path), str(font_path), "-o", str(tmp_path)]) == 1
    assert capsys.readouterr().err.startswith("klim-font-diff hinting: error: ")


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out == f"{__version__}\n"


@pytest.fixture
def families(font_factory, tmp_path):
    """Old and new folders of fonts, with a font removed and one added."""
    for name in ("Test-Regular.ttf", "Test-Bold.ttf", "Test-Removed.ttf"):
        font_factory(f"old/{name}")
    for name in ("Test-Regular.ttf", "Test-Bold.ttf", "Test-Added.ttf"):
        font_factory(f"new/{name}")
    return tmp_path.joinpath("fonts", "old"), tmp_path.joinpath("fonts", "new")


def check_family_output(output_path, capsys):
    pages = [
        output_path.joinpath("Test-Bold-hinting.html"),
        output_path.joinpath("Test-Regular-hinting.html"),
    ]
    index_path = output_path.joinpath("index.html")
    for path in (*pages, index_path):
        assert path.is_file()
    assert not output_path.joinpath("Test-Added-hinting.html").exists()
    out, err = capsys.readouterr()
    assert out == "".join(f"{path}\n" for path in (*pages, index_path))
    assert "Test-Removed.ttf has no new font with the same name" in err
    assert "Test-Added.ttf has no old font with the same name" in err


def test_main_folders(families, tmp_path, capsys):
    output_path = tmp_path.joinpath("out")
    before_path, after_path = families
    assert (
        main(["hinting", str(before_path), str(after_path), "--out", str(output_path)])
        == 0
    )
    check_family_output(output_path, capsys)


def test_main_fonts_before_after(families, tmp_path, capsys):
    output_path = tmp_path.joinpath("out")
    before_path, after_path = families
    # As a shell would expand `old/*.ttf new/*.ttf`
    assert (
        main(
            [
                "hinting",
                "-fb",
                *map(str, sorted(before_path.glob("*.ttf"))),
                "-fa",
                *map(str, sorted(after_path.glob("*.ttf"))),
                "-o",
                str(output_path),
            ]
        )
        == 0
    )
    check_family_output(output_path, capsys)


def test_main_bad_font_in_family(families, tmp_path, capsys):
    # The other fonts' pages are still written
    before_path, after_path = families
    after_path.joinpath("Test-Bold.ttf").write_bytes(b"not a font")
    output_path = tmp_path.joinpath("out")
    assert (
        main(
            [
                "hinting",
                "-fb",
                str(before_path),
                "-fa",
                str(after_path),
                "-o",
                str(output_path),
            ]
        )
        == 1
    )
    out, err = capsys.readouterr()
    assert out == f"{output_path.joinpath('Test-Regular-hinting.html')}\n"
    assert "klim-font-diff hinting: error: Test-Bold.ttf: " in err
    assert not output_path.joinpath("index.html").exists()


@pytest.mark.parametrize(
    ("args", "message"),
    [
        ([], "the old and the new fonts are needed"),
        (["a.ttf"], "give one old and one new font or folder"),
        # The command in issue #4
        (["a.ttf", "b.ttf", "c.ttf", "d.ttf"], "-fb old/*.ttf -fa new/*.ttf"),
        (["-fb", "a.ttf"], "the old and the new fonts are needed"),
        (["a.ttf", "b.ttf", "-fb", "c.ttf"], "not both"),
    ],
)
def test_main_argument_errors(args, message, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main(["hinting", *args])
    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err


def test_main_no_matches(font_factory, tmp_path, capsys):
    font_factory("old/Test-Regular.ttf")
    font_factory("new/Test-Bold.ttf")
    fonts_path = tmp_path.joinpath("fonts")
    with pytest.raises(SystemExit) as exit_info:
        main(["hinting", str(fonts_path / "old"), str(fonts_path / "new")])
    assert exit_info.value.code == 2
    assert "none of the old and new fonts have the same file names" in (
        capsys.readouterr().err
    )


def test_main_empty_folder(font_path, tmp_path, capsys):
    empty_path = tmp_path.joinpath("empty")
    empty_path.mkdir()
    with pytest.raises(SystemExit):
        main(["hinting", str(empty_path), str(font_path)])
    assert f"no TrueType fonts (.ttf) in {empty_path}" in capsys.readouterr().err


def test_main_no_arguments(capsys):
    assert main([]) == 2
    assert "usage:" in capsys.readouterr().err


@pytest.mark.parametrize("command", [[], ["all"]])
def test_main_all(font_path, tmp_path, capsys, command):
    # Without a command, `all` runs every comparison: the hinting and the kerning,
    # with an index page
    output_path = tmp_path.joinpath("out")
    assert main([*command, "-o", str(output_path), str(font_path), str(font_path)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        str(output_path.joinpath("Test-Regular-hinting.html")),
        str(output_path.joinpath("Test-Regular-kerning.html")),
        str(output_path.joinpath("index.html")),
    ]


def test_main_kerning(font_path, tmp_path, capsys):
    output_path = tmp_path.joinpath("out")
    assert (
        main(["kerning", "-o", str(output_path), str(font_path), str(font_path)]) == 0
    )
    assert capsys.readouterr().out == (
        f"{output_path.joinpath('Test-Regular-kerning.html')}\n"
    )
    # The screenshots are of the hinting pages
    with pytest.raises(SystemExit):
        main(["kerning", "--screenshot", str(font_path), str(font_path)])


@pytest.mark.parametrize("command", [["kerning"], ["all"], []])
def test_main_summary(font_path, tmp_path, capsys, command):
    # A Markdown summary of the kerning, e.g. for a pull request
    output_path = tmp_path.joinpath("out")
    summary_path = tmp_path.joinpath("summary", "kerning.md")
    args = [*command, "-o", str(output_path), "--summary", str(summary_path)]
    assert main([*args, str(font_path), str(font_path)]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == str(summary_path)
    summary = summary_path.read_text()
    assert summary.startswith("## Kerning\n")
    assert "| Test-Regular | 0 | 0 | 0 | 0 |" in summary


def test_main_summary_hinting(font_path, tmp_path):
    # The hinting pages have no summary
    with pytest.raises(SystemExit):
        main(
            [
                "hinting",
                "--summary",
                str(tmp_path / "s.md"),
                str(font_path),
                str(font_path),
            ]
        )


def test_main_all_error(font_path, capsys):
    with pytest.raises(SystemExit) as exit_info:
        main([str(font_path)])
    assert exit_info.value.code == 2
    assert "klim-font-diff all: error: give one old" in capsys.readouterr().err


def test_hinting_diff_main(font_path, tmp_path, capsys):
    # The old name of `klim-font-diff hinting`
    output_path = tmp_path.joinpath("out")
    assert (
        hinting_diff_main([str(font_path), str(font_path), "-o", str(output_path)]) == 0
    )
    assert output_path.joinpath("Test-Regular-hinting.html").is_file()
    assert "hinting-diff is now `klim-font-diff hinting`" in capsys.readouterr().err

    with pytest.raises(SystemExit):
        hinting_diff_main(["--version"])
    assert capsys.readouterr().out == f"{__version__}\n"
