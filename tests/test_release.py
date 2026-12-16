import http.client
import io
import json
import zipfile

import pytest

from klim_font_diff import release as release_module
from klim_font_diff.cli import main
from klim_font_diff.release import (
    ReleaseRef,
    default_cache_path,
    parse_release,
    save_fonts_from_release,
)

API = "https://api.github.com"


def zip_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zip_file:
        for name, data in files.items():
            zip_file.writestr(name, data)
    return buffer.getvalue()


class FakeGitHub:
    """
    Serves a release's API response and assets, as GitHub does: an asset's download
    redirects to a signed URL, which mustn't get the token.
    """

    def __init__(self, font: bytes) -> None:
        self.assets = {
            "Family-TTF.zip": ("TTF", zip_bytes({"Family/ttf/Test-Regular.ttf": font})),
            "Family-WOFF2.zip": ("WOFF2", zip_bytes({"Family/woff2/x.woff2": b"w"})),
            "Test-Bold.ttf": ("", font),
        }
        self.updated = "2026-12-01T10:00:00Z"
        self.requests: list[tuple[str, dict[str, str]]] = []
        self.status = 200

    def release_json(self) -> bytes:
        return json.dumps(
            {
                "tag_name": "v1.0",
                "assets": [
                    {
                        "id": index,
                        "name": name,
                        "label": label,
                        "updated_at": self.updated,
                        "url": f"{API}/repos/owner/family/releases/assets/{index}",
                    }
                    for index, (name, (label, _)) in enumerate(self.assets.items())
                ],
            }
        ).encode()

    def open(self, url: str, headers: dict[str, str]):
        self.requests.append((url, dict(headers)))
        if self.status != 200:
            return self.status, {}, b"{}"
        if url in (
            f"{API}/repos/owner/family/releases/tags/v1.0",
            f"{API}/repos/owner/family/releases/latest",
        ):
            return 200, {}, self.release_json()
        names = list(self.assets)
        if url.startswith(f"{API}/repos/owner/family/releases/assets/"):
            index = int(url.rsplit("/", 1)[1])
            return 302, {"Location": f"https://signed.example/{names[index]}"}, b""
        if url.startswith("https://signed.example/"):
            assert "Authorization" not in headers
            return 200, {}, self.assets[url.rsplit("/", 1)[1]][1]
        return 404, {}, b"{}"

    def downloads(self) -> list[str]:
        return [
            url.rsplit("/", 1)[1]
            for url, _ in self.requests
            if url.startswith("https://signed.example/")
        ]


@pytest.fixture
def github(monkeypatch, font_path):
    fake = FakeGitHub(font_path.read_bytes())
    monkeypatch.setattr(release_module, "_open", fake.open)
    monkeypatch.setenv("GH_TOKEN", "test-token")
    monkeypatch.delenv("GITHUB_API_URL", raising=False)
    return fake


def test_parse_release():
    assert parse_release("owner/family@v1.0") == ReleaseRef("owner/family", "v1.0")
    assert parse_release("owner/family") == ReleaseRef("owner/family")
    assert str(parse_release("owner/family@v1.0")) == "owner/family@v1.0"
    for text in ("family", "owner/family@", "owner/fam ily@v1", "a/b/c@v1"):
        with pytest.raises(ValueError, match="isn't a release"):
            parse_release(text)


def test_save_fonts_from_release(github, tmp_path):
    folders = save_fonts_from_release("owner/family@v1.0", tmp_path / "out")
    # The zip files and fonts, without the folder that has no TrueType fonts
    assert folders == [tmp_path / "out" / "0", tmp_path / "out" / "2"]
    assert (tmp_path / "out/0/Family/ttf/Test-Regular.ttf").is_file()
    assert not (tmp_path / "out/0/Family-TTF.zip").exists()
    assert (tmp_path / "out/2/Test-Bold.ttf").is_file()
    # With the token, except for the signed URLs
    url, headers = github.requests[0]
    assert url == f"{API}/repos/owner/family/releases/tags/v1.0"
    assert headers["Authorization"] == "Bearer test-token"


def test_save_fonts_from_release_assets(github, tmp_path):
    # By label or file name, with wildcards
    folders = save_fonts_from_release(
        ReleaseRef("owner/family"), tmp_path, assets=["TTF", "*.woff2.zip"]
    )
    assert folders == [tmp_path / "0"]
    assert github.requests[0][0] == f"{API}/repos/owner/family/releases/latest"
    assert github.downloads() == ["Family-TTF.zip"]
    with pytest.raises(
        ValueError, match=r"no assets of owner/family match OTF"
    ) as error:
        save_fonts_from_release("owner/family", tmp_path, assets=["OTF"])
    assert "Family-TTF.zip (TTF)" in str(error.value)
    with pytest.raises(ValueError, match="no TrueType fonts"):
        save_fonts_from_release("owner/family", tmp_path / "w", assets=["WOFF2"])


def test_save_fonts_from_release_cache(github, tmp_path):
    cache_path = tmp_path / "cache"
    save_fonts_from_release(
        "owner/family", tmp_path / "1", ["TTF"], cache_path=cache_path
    )
    save_fonts_from_release(
        "owner/family", tmp_path / "2", ["TTF"], cache_path=cache_path
    )
    # Downloaded once, then kept
    assert github.downloads() == ["Family-TTF.zip"]
    assert (tmp_path / "2/0/Family/ttf/Test-Regular.ttf").is_file()
    # A replaced asset is downloaded again
    github.updated = "2026-12-02T10:00:00Z"
    save_fonts_from_release(
        "owner/family", tmp_path / "3", ["TTF"], cache_path=cache_path
    )
    assert github.downloads() == ["Family-TTF.zip", "Family-TTF.zip"]
    # Without a cache, always downloaded
    save_fonts_from_release("owner/family", tmp_path / "4", ["TTF"])
    assert len(github.downloads()) == 3


def test_save_fonts_from_release_errors(github, tmp_path, monkeypatch):
    github.status = 404
    with pytest.raises(ValueError, match=r"^owner/family@v2 wasn't found$"):
        save_fonts_from_release("owner/family@v2", tmp_path)
    # Without a token, it may be private
    monkeypatch.delenv("GH_TOKEN")
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(release_module.shutil, "which", lambda name: None)
    with pytest.raises(ValueError, match=r"or it's private: set \$GH_TOKEN"):
        save_fonts_from_release("owner/family@v2", tmp_path)
    assert "Authorization" not in github.requests[-1][1]
    github.status = 403
    with pytest.raises(ValueError, match="GitHub refused access"):
        save_fonts_from_release("owner/family@v2", tmp_path)


def test_save_fonts_from_release_connection(github, tmp_path, monkeypatch):
    def fail(url, headers):
        raise http.client.IncompleteRead(b"", 10)

    monkeypatch.setattr(release_module, "_open", fail)
    monkeypatch.setattr(release_module.time, "sleep", lambda seconds: None)
    with pytest.raises(ValueError, match="couldn't download owner/family from GitHub"):
        save_fonts_from_release("owner/family", tmp_path)

    # A connection that drops is tried again
    attempts = []

    def flaky(url, headers):
        attempts.append(url)
        if len(attempts) == 1:
            raise http.client.IncompleteRead(b"", 10)
        return github.open(url, headers)

    monkeypatch.setattr(release_module, "_open", flaky)
    assert save_fonts_from_release("owner/family", tmp_path / "out", ["TTF"])
    assert attempts[0] == attempts[1]


def test_save_fonts_from_release_unsafe_zip(github, tmp_path):
    github.assets["Family-TTF.zip"] = ("TTF", zip_bytes({"../outside.ttf": b"x"}))
    with pytest.raises(ValueError, match="outside its folder"):
        save_fonts_from_release("owner/family", tmp_path / "out", ["TTF"])
    assert not (tmp_path / "outside.ttf").exists()


def test_default_cache_path(monkeypatch, tmp_path):
    monkeypatch.setenv("KLIM_FONT_DIFF_CACHE", str(tmp_path))
    assert default_cache_path() == tmp_path
    monkeypatch.delenv("KLIM_FONT_DIFF_CACHE")
    monkeypatch.setattr(release_module.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    assert default_cache_path() == tmp_path / "xdg" / "klim-font-diff"


def test_main_release(github, font_path, tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("KLIM_FONT_DIFF_CACHE", str(tmp_path / "cache"))
    output_path = tmp_path / "out"
    args = ["kerning", str(font_path), "-o", str(output_path)]
    assert (
        main([*args, "--release", "owner/family@v1.0", "--release-asset", "TTF"]) == 0
    )
    assert capsys.readouterr().out.splitlines() == [
        str(output_path / "Test-Regular-kerning.html")
    ]
    assert (tmp_path / "cache" / "release-assets").is_dir()
    # A new font that isn't in the release is skipped
    other_path = font_path.with_name("Test-Italic.ttf")
    other_path.write_bytes(font_path.read_bytes())
    assert (
        main(
            [
                "kerning",
                str(font_path.parent),
                "-o",
                str(output_path),
                "--release",
                "owner/family@v1.0",
                "--no-release-cache",
            ]
        )
        == 0
    )
    err = capsys.readouterr().err
    assert f"{other_path} wasn't in owner/family@v1.0, so it's skipped" in err


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--release-asset", "TTF"], "--release-asset and --no-release-cache need"),
        (["--release", "family"], "isn't a release"),
        (["--release", "o/f", "--commit"], "give --commit or --release, not both"),
    ],
)
def test_main_release_errors(font_path, capsys, args, message):
    with pytest.raises(SystemExit):
        main(["kerning", str(font_path), *args])
    assert message in capsys.readouterr().err


def test_main_release_not_found(github, font_path, capsys):
    github.status = 404
    with pytest.raises(SystemExit):
        main(["kerning", str(font_path), "--release", "owner/family@v9"])
    assert "owner/family@v9 wasn't found" in capsys.readouterr().err
