"""
Downloads the old versions of fonts from a GitHub release's assets, to compare them
with the fonts as they are now.
"""

import fnmatch
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# GitHub's API, or GitHub Enterprise Server's, as GitHub Actions gives it
_DEFAULT_API_URL = "https://api.github.com"
_REPO_PATTERN = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")


@dataclass(frozen=True)
class ReleaseRef:
    """A GitHub release: its repository, e.g. "owner/repo", and its tag, or `None`
    for the repository's latest release."""

    repo: str
    tag: str | None = None

    def __str__(self) -> str:
        return f"{self.repo}@{self.tag}" if self.tag else self.repo


def parse_release(text: str) -> ReleaseRef:
    """
    Reads a release given as "owner/repo@tag", e.g. "klim-type-foundry/family@v1.2.0",
    or "owner/repo" for the repository's latest release. Raises `ValueError` if it
    isn't one.
    """
    repo, _, tag = text.partition("@")
    if not _REPO_PATTERN.fullmatch(repo) or ("@" in text and not tag):
        raise ValueError(
            f"{text!r} isn't a release: give it as owner/repo@tag, e.g. "
            "klim-type-foundry/family@v1.2.0, or owner/repo for the latest release"
        )
    return ReleaseRef(repo, tag or None)


def _token() -> str | None:
    """
    Returns a GitHub token for private repositories: $GH_TOKEN or $GITHUB_TOKEN, or
    the GitHub CLI's, if it's installed and signed in.
    """
    for name in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(name):
            return os.environ[name]
    if shutil.which("gh") is None:
        return None
    try:
        result = subprocess.run(
            ["gh", "auth", "token"], capture_output=True, check=True, text=True
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    # An asset's download redirects to a signed URL, which doesn't take the token
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


def _open(url: str, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    """
    Requests a URL, without following redirects, and returns the response's status,
    headers and body. Errors' statuses are returned too.
    """
    opener = urllib.request.build_opener(_NoRedirects)
    request = urllib.request.Request(url, headers=headers)
    try:
        with opener.open(request, timeout=60) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers or {}), error.read()


# How many times to try a request whose connection fails or drops
_ATTEMPTS = 3


def _open_with_retries(
    url: str, headers: dict[str, str]
) -> tuple[int, dict[str, str], bytes]:
    # A connection that fails or drops, e.g. on a busy network, is tried again
    for attempt in range(_ATTEMPTS):
        try:
            return _open(url, headers)
        except (OSError, http.client.HTTPException):
            if attempt == _ATTEMPTS - 1:
                raise
            time.sleep(attempt + 1)
    raise AssertionError("unreachable")


def _get(url: str, token: str | None, accept: str, ref: ReleaseRef) -> bytes:
    """
    Gets a URL of GitHub's API, with the token, following a redirect (without the
    token). Raises `ValueError` with what went wrong.
    """
    headers = {
        "Accept": accept,
        "User-Agent": "klim-font-diff",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        status, response_headers, body = _open_with_retries(url, headers)
        if status in (301, 302, 303, 307, 308):
            location = response_headers.get("Location") or response_headers.get(
                "location"
            )
            if not location:
                raise ValueError(f"GitHub redirected {url} nowhere")
            headers.pop("Authorization", None)
            status, _, body = _open_with_retries(location, headers)
    except (OSError, http.client.HTTPException) as error:
        # e.g. no connection, or one that dropped
        raise ValueError(f"couldn't download {ref} from GitHub: {error!r}") from error
    if status == 404:
        hint = (
            ""
            if token
            else ", or it's private: set $GH_TOKEN to a token that can read it"
        )
        raise ValueError(f"{ref} wasn't found{hint}")
    if status in (401, 403):
        raise ValueError(
            f"GitHub refused access to {ref} ({status}): check that $GH_TOKEN can "
            "read its repository"
        )
    if status >= 400:
        raise ValueError(f"GitHub's API failed for {ref} ({status})")
    return body


def default_cache_path() -> Path:
    """
    Returns the folder that downloaded release assets are kept in, to use them
    again: $KLIM_FONT_DIFF_CACHE, or klim-font-diff in the user's cache folder,
    e.g. ~/Library/Caches/klim-font-diff on macOS, ~/.cache/klim-font-diff on
    Linux, or %LOCALAPPDATA%\\klim-font-diff\\Cache on Windows.
    """
    if os.environ.get("KLIM_FONT_DIFF_CACHE"):
        return Path(os.environ["KLIM_FONT_DIFF_CACHE"])
    if sys.platform == "win32" and os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"], "klim-font-diff", "Cache")
    if sys.platform == "darwin":
        return Path.home().joinpath("Library", "Caches", "klim-font-diff")
    cache_home = os.environ.get("XDG_CACHE_HOME") or Path.home().joinpath(".cache")
    return Path(cache_home, "klim-font-diff")


def _download(
    asset: dict[str, Any],
    file_path: Path,
    token: str | None,
    ref: ReleaseRef,
    cache_path: Path | None,
) -> None:
    """
    Saves an asset to `file_path`, from the cache if it's there. An asset is kept by
    its ID and when it was last updated, so a replaced asset is downloaded again.
    """
    cached_path = None
    if cache_path is not None:
        updated = re.sub(r"[^0-9A-Za-z]", "", str(asset.get("updated_at") or ""))
        cached_path = cache_path.joinpath(
            "release-assets", f"{asset['id']}-{updated}", file_path.name
        )
        if cached_path.is_file():
            shutil.copyfile(cached_path, file_path)
            return
    data = _get(str(asset["url"]), token, "application/octet-stream", ref)
    file_path.write_bytes(data)
    if cached_path is not None:
        try:
            cached_path.parent.mkdir(parents=True, exist_ok=True)
            # Written whole, then renamed, so an interrupted run leaves no part file
            temp_path = cached_path.with_name(f".{cached_path.name}.{os.getpid()}")
            temp_path.write_bytes(data)
            temp_path.replace(cached_path)
        except OSError:
            # A cache that can't be written to doesn't stop the comparison
            pass


def _matches(asset: dict[str, Any], patterns: Sequence[str]) -> bool:
    # An asset matches a pattern by its file name or its label, e.g. "*.zip" or
    # "VF TTF"
    names = [asset.get("name") or "", asset.get("label") or ""]
    return any(
        fnmatch.fnmatchcase(name, pattern)
        for pattern in patterns
        for name in names
        if name
    )


def _describe(asset: dict[str, Any]) -> str:
    label = asset.get("label")
    return f"{asset['name']} ({label})" if label else str(asset["name"])


def _extract(zip_path: Path, folder_path: Path) -> None:
    # Only the zip's files inside the folder, e.g. not "../file"
    with zipfile.ZipFile(zip_path) as zip_file:
        for member in zip_file.infolist():
            target = folder_path.joinpath(member.filename).resolve()
            if not target.is_relative_to(folder_path.resolve()):
                raise ValueError(f"{zip_path.name} has a file outside its folder")
        zip_file.extractall(folder_path)


def _has_fonts(path: Path) -> bool:
    return any(
        font_path.suffix.lower() == ".ttf" and font_path.is_file()
        for font_path in path.rglob("*")
    )


def save_fonts_from_release(
    release: ReleaseRef | str,
    output_path: Path,
    assets: Sequence[str] | None = None,
    token: str | None = None,
    cache_path: Path | None = None,
) -> list[Path]:
    """
    Downloads a GitHub release's assets to `output_path`, unzipping zip files, and
    returns the folders with TrueType fonts (.ttf) in them, to compare with the new
    fonts (see `match_fonts()`). `release` is a `ReleaseRef` or "owner/repo@tag"
    ("owner/repo" for the latest release). `assets` picks the assets by their file
    names or labels, with wildcards, e.g. `["TTF", "VF TTF"]` or `["*-ttf.zip"]`;
    by default, every zip file and TrueType font. For a private repository, give a
    `token`, or set $GH_TOKEN or $GITHUB_TOKEN, or sign in to the GitHub CLI.
    Downloaded assets are kept in `cache_path` (e.g. `default_cache_path()`), if
    it's given, and used again until they're replaced in the release. Raises
    `ValueError` if the release or its fonts aren't found.
    """
    ref = parse_release(release) if isinstance(release, str) else release
    token = token or _token()
    api_url = os.environ.get("GITHUB_API_URL", _DEFAULT_API_URL).rstrip("/")
    release_path = (
        f"tags/{urllib.parse.quote(ref.tag, safe='')}" if ref.tag else "latest"
    )
    release_data = json.loads(
        _get(
            f"{api_url}/repos/{ref.repo}/releases/{release_path}",
            token,
            "application/vnd.github+json",
            ref,
        )
    )
    all_assets: list[dict[str, Any]] = release_data.get("assets") or []
    patterns = list(assets) if assets else ["*.zip", "*.ttf", "*.ZIP", "*.TTF"]
    chosen = [asset for asset in all_assets if _matches(asset, patterns)]
    if not chosen:
        available = ", ".join(_describe(asset) for asset in all_assets) or "none"
        raise ValueError(
            f"no assets of {ref} match {', '.join(patterns)} (its assets: {available})"
        )
    folders: list[Path] = []
    for index, asset in enumerate(chosen):
        folder_path = output_path.joinpath(str(index))
        folder_path.mkdir(parents=True, exist_ok=True)
        # A file name from GitHub, without folders
        file_path = folder_path.joinpath(Path(str(asset["name"])).name)
        _download(asset, file_path, token, ref, cache_path)
        if file_path.suffix.lower() == ".zip":
            _extract(file_path, folder_path)
            file_path.unlink()
        if _has_fonts(folder_path):
            folders.append(folder_path)
    if not folders:
        raise ValueError(
            f"no TrueType fonts (.ttf) in {ref}'s assets: "
            + ", ".join(_describe(asset) for asset in chosen)
        )
    return folders
