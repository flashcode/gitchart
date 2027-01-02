# SPDX-FileCopyrightText: 2026 latent-cartographer
#
# SPDX-License-Identifier: GPL-3.0-or-later

"""File-extension chart labels for non-ASCII and escaped paths."""

import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from gitchart.gitchart import GitChart


@pytest.fixture(autouse=True)
def _clean_git_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove inherited git variables (eg: GIT_DIR), which would redirect git to another repository."""
    for key in list(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)


def _git(repo: Path, *args: str, data: bytes | None = None) -> bytes:
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
    return subprocess.run(  # noqa: S603
        ["git", "-c", "core.hooksPath=" + os.devnull, *args],  # noqa: S607
        cwd=repo,
        env=env,
        check=True,
        capture_output=True,
        input=data,
    ).stdout


def test_extension_chart_for_quoted_paths(tmp_path: Path) -> None:
    """Quoted and ordinary names share the same extension."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "core.quotePath", "true")
    names = ["plain.txt", "café.txt", "no_extension"]
    if os.name != "nt":
        names.append("line\nbreak.txt")
    for name in names:
        (repo / name).touch()
    _git(repo, "add", ".")
    _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
    output = tmp_path / "chart.svg"
    assert GitChart("files_type", repository=str(repo), output=str(output)).generate()
    text = " ".join(ET.parse(output).getroot().itertext())  # noqa: S314
    assert f".txt ({len(names) - 1})" in text
    assert "(no extension) (1)" in text


def test_extension_chart_for_non_utf8_tree_paths(tmp_path: Path) -> None:
    """Git tree byte paths need not be representable by the host filesystem."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    blob = _git(repo, "hash-object", "-w", "--stdin", data=b"").strip()
    names = [b"a.\xeb\xee\xe3", b"b.\xe4\xee\xea", rb"c.\xeb\xee\xe3"]
    tree = _git(repo, "mktree", "-z", data=b"".join(b"100644 blob " + blob + b"\t" + n + b"\0" for n in names))
    commit = _git(
        repo,
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.org",
        "commit-tree",
        tree.decode().strip(),
        "-m",
        "fixture",
    )
    _git(repo, "update-ref", "HEAD", commit.decode().strip())
    output = tmp_path / "chart.svg"
    assert GitChart("files_type", repository=str(repo), output=str(output)).generate()
    text = " ".join(ET.parse(output).getroot().itertext())  # noqa: S314
    assert r".\xeb\xee\xe3 (1)" in text
    assert r".\xe4\xee\xea (1)" in text
    assert r".\\xeb\\xee\\xe3 (1)" in text
