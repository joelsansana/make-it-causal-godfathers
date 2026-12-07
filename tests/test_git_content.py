import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts/check_git_content.py"
LIMIT = 512 * 1024


def test_candidate_files_pass_blob_checks_without_staging():
    guard_module = runpy.run_path(str(GUARD))
    for candidate in sorted(guard_module["ALLOWED"]):
        path = ROOT / os.fsdecode(candidate)
        assert path.is_file() and not path.is_symlink()
        guard_module["check_content"](path.read_bytes())
    assert os.access(ROOT / ".githooks/pre-commit", os.X_OK)


def git(repo, *args, input=None):
    return subprocess.run(
        ["git", "-C", repo, *args], input=input, capture_output=True, check=True
    ).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    for key in (
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_OBJECT_DIRECTORY",
        "GIT_COMMON_DIR",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_PARAMETERS",
    ):
        monkeypatch.delenv(key, raising=False)
    git(tmp_path, "init", "--quiet", "-b", "main", "--template=")
    assert (
        Path(os.fsdecode(git(tmp_path, "rev-parse", "--show-toplevel").strip()))
        == tmp_path
    )
    shutil.copyfile(ROOT / ".gitignore", tmp_path / ".gitignore")
    (tmp_path / "README.md").write_text("# Sentinel\n", encoding="utf-8")
    git(tmp_path, "add", "--", ".gitignore", "README.md")
    return tmp_path


def guard(cwd):
    return subprocess.run(
        [sys.executable, GUARD, "--staged"], cwd=cwd, capture_output=True, check=False
    )


def assert_rejected(cwd, reason):
    result = guard(cwd)
    assert result.returncode == 1, (result.stdout, result.stderr)
    assert reason in result.stderr
    assert b"dummy-canary" not in result.stderr + result.stdout


def test_force_staged_dummy_archive_fails_then_positive_passes(repo):
    path = repo / "archive/dummy-canary.txt"
    path.parent.mkdir()
    path.write_text("harmless text", encoding="utf-8")
    git(repo, "check-ignore", "--", "archive/")
    git(repo, "add", "-f", "--", path)
    assert_rejected(repo, b"path not allowed")
    git(repo, "rm", "--cached", "--", path)
    assert path.is_file()
    result = guard(repo)
    assert result.returncode == 0, result.stderr
    assert b"2 index entries" in result.stdout


@pytest.mark.parametrize(
    "relative_path",
    [
        "docs/dummy-canary.csv",
        "docs/dummy-canary.ipynb",
        "docs/dummy-canary.JPG",
        "docs/dummy-canary.pdf",
        "docs/dummy-canary.pptx",
        "src/make_it/dummy-canary.joblib",
        ".env",
        "docs/dummy-canary.md",
    ],
)
def test_paths_outside_exact_allowlist_fail(repo, relative_path):
    path = repo / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("harmless text", encoding="utf-8")
    git(repo, "add", "-f", "--", path)
    assert_rejected(repo, b"path not allowed")


@pytest.mark.parametrize(
    ("content", "reason"),
    [
        (b"\x00dummy-canary", b"not plain text"),
        (b"%PDF-1.6\ndummy-canary", b"document or notebook"),
        (b"ID,MONTANTE,CATEGORIA\ndummy-canary,1,A", b"transaction data"),
        (
            b'{"nbformat": 4, "cells": [], "canary": "dummy-canary"}',
            b"document or notebook",
        ),
        (b"-----BEGIN " + b"PRIVATE KEY-----\ndummy-canary", b"possible secret"),
        (b"pass" + b'word = "dummy-canary"', b"possible secret"),
        (b"gh" + b"p_" + b"a" * 36 + b"\ndummy-canary", b"possible secret"),
        (b"x" * (LIMIT + 1), b"512 KiB ceiling"),
    ],
)
def test_guard_checks_staged_blob_not_working_copy(repo, content, reason):
    path = repo / "README.md"
    path.write_bytes(content)
    git(repo, "add", "--", path)
    path.write_text("Safe working copy", encoding="utf-8")
    assert_rejected(repo, reason)


def test_exact_ceiling_is_allowed(repo):
    path = repo / "README.md"
    path.write_bytes(b"x" * LIMIT)
    git(repo, "add", "--", path)
    assert guard(repo).returncode == 0


@pytest.mark.parametrize("mode", ["symlink", "submodule"])
def test_guard_rejects_nonregular_git_entries(repo, mode):
    path = repo / "README.md"
    if mode == "symlink":
        path.unlink()
        path.symlink_to(".gitignore")
        git(repo, "add", "--", path)
    else:
        oid = git(repo, "rev-parse", ":README.md").strip().decode()
        git(repo, "update-index", "--cacheinfo", f"160000,{oid},README.md")
    assert_rejected(repo, b"non-regular index entry")


def test_running_below_root_fails_closed(repo):
    subdirectory = repo / "child"
    subdirectory.mkdir()
    assert_rejected(subdirectory, b"run from the repository root")
