import re
from pathlib import Path

import pytest

from klim_font_diff.cli import main

ROOT = Path(__file__).parent.parent
DOCS = ROOT.joinpath("docs")


def _short_metavars(help_text: str) -> str:
    """
    Gives an option's value once, as Python 3.13 and later do, e.g.
    "-o, --out OUT" rather than "-o OUT, --out OUT", for lines with only options.
    """
    lines = []
    for line in help_text.splitlines(keepends=True):
        options = line.rstrip("\n").lstrip(" ")
        indent = line[: len(line) - len(line.lstrip(" "))]
        parts = options.split(", ")
        metavar = parts[0].partition(" ")[2]
        if (
            options.startswith("-")
            and "  " not in options
            and len(parts) > 1
            and metavar
            and all(part.endswith(f" {metavar}") for part in parts)
        ):
            short = [part.removesuffix(f" {metavar}") for part in parts[:-1]]
            line = f"{indent}{', '.join([*short, parts[-1]])}\n"
        lines.append(line)
    return "".join(lines)


@pytest.mark.parametrize(
    ("command", "doc"),
    [
        ("all", "comparing-fonts.md"),
        ("hinting", "hinting.md"),
        ("kerning", "kerning.md"),
    ],
)
def test_docs_help(command, doc, capsys, monkeypatch):
    # Each command's -h output, as the docs give it, at 80 columns
    monkeypatch.setenv("COLUMNS", "80")
    with pytest.raises(SystemExit):
        main([command, "-h"])
    help_text = _short_metavars(capsys.readouterr().out)
    assert f"```text\n{help_text}```" in DOCS.joinpath(doc).read_text()


@pytest.mark.parametrize(
    "path", [ROOT / "README.md", *sorted(DOCS.glob("*.md"))], ids=lambda p: p.name
)
def test_docs_links(path):
    # Links between the docs go to files and headings that exist
    text = path.read_text()
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if target.startswith(
            "https://github.com/klim-type-foundry/klim-font-diff/blob/main/"
        ):
            target = target.removeprefix(
                "https://github.com/klim-type-foundry/klim-font-diff/blob/main/"
            )
            base = ROOT
        elif re.match(r"\w+:", target):
            continue
        else:
            base = path.parent
        file_name, _, anchor = target.partition("#")
        linked = base.joinpath(file_name) if file_name else path
        assert linked.exists(), target
        if anchor and linked.suffix == ".md":
            headings = re.findall(r"^#+ (.+)$", linked.read_text(), re.MULTILINE)
            anchors = {
                re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")
                for heading in headings
            }
            assert anchor in anchors, target


def test_kerning_url_settings_documented():
    page = ROOT.joinpath("src", "klim_font_diff", "kerning.html").read_text()
    params = re.findall(r'hashParam\("(\w+)"\)', page)
    assert params == ["style", "font", "filter"]
    docs = DOCS.joinpath("kerning.md").read_text()
    for param in params:
        assert f"| `{param}` |" in docs
