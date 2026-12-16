import re
from pathlib import Path

import pytest

from klim_font_diff.cli import main

ROOT = Path(__file__).parent.parent
DOCS = ROOT.joinpath("docs")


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
    help_text = capsys.readouterr().out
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
