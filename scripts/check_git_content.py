"""Fail closed on disallowed paths and unsafe-looking blobs in the Git index."""

import argparse
import json
import re
import subprocess
import sys

MAX_BYTES = 512 * 1024
# Exact on purpose: adding a project file requires an explicit allowlist review.
ALLOWED = frozenset(
    b".gitignore .githooks/pre-commit README.md pyproject.toml uv.lock "
    b"docs/provenance.md scripts/check_git_content.py "
    b"src/make_it/__init__.py src/make_it/__main__.py src/make_it/aggregate.py "
    b"src/make_it/demo.py tests/test_aggregate.py tests/test_cli.py "
    b"tests/test_git_content.py".split()
)
CONTROLS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f]")
SECRET = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY(?: BLOCK)?-----"
    r"|\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"
    r"|\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{20,}|xox[baprs]-[A-Za-z0-9-]{10,})\b"
    r"""|(?i:\b(?:[a-z0-9_]*(?:password|passwd|secret|token)|[a-z0-9_]*api[_-]?key)\b)["']?"""
    r"""[ \t]*[:=][ \t]*(?:["'][^"'\r\n]{8,}["']|[A-Za-z0-9+/_~.-]{8,}(?=[ \t]*(?:$|[#;])))""",
    re.MULTILINE,
)


class Rejection(Exception):
    """A fixed-message rejection, never containing an indexed path or blob text."""


def git(*args: str) -> bytes:
    try:
        return subprocess.run(
            ("git", "--no-replace-objects", *args),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
        ).stdout
    except OSError, subprocess.CalledProcessError:
        raise Rejection("could not inspect Git index or blob") from None


def check_blob(oid: str) -> None:
    if git("cat-file", "-t", oid).strip() != b"blob":
        raise Rejection("indexed object is not a blob")
    if int(git("cat-file", "-s", oid)) > MAX_BYTES:
        raise Rejection("blob exceeds the 512 KiB ceiling")
    check_content(git("cat-file", "blob", oid))


def check_content(blob: bytes) -> None:
    if len(blob) > MAX_BYTES:
        raise Rejection("blob exceeds the 512 KiB ceiling")
    try:
        text = blob.decode("utf-8-sig")
    except UnicodeError:
        raise Rejection("blob is not plain text") from None
    if CONTROLS.search(text):
        raise Rejection("blob is not plain text")

    stripped = text.lstrip()
    if stripped.startswith("%PDF-"):
        raise Rejection("document or notebook content detected")
    if stripped.startswith("{"):
        try:
            value = json.loads(stripped)
        except ValueError, RecursionError:
            pass
        else:
            if isinstance(value, dict) and {"cells", "nbformat"} <= value.keys():
                raise Rejection("document or notebook content detected")
    header = {field.strip(' "\t\r') for field in stripped.partition("\n")[0].split(",")}
    if {"ID", "CATEGORIA", "MONTANTE"} <= header:
        raise Rejection("transaction data header detected")
    if SECRET.search(text):
        raise Rejection("possible secret in staged blob")


def check_index() -> int:
    if git("rev-parse", "--is-inside-work-tree") != b"true\n" or git(
        "rev-parse", "--show-prefix"
    ).strip(b"\n"):
        raise Rejection("run from the repository root")

    count = 0
    for entry in git("ls-files", "--stage", "--full-name", "-z").split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, oid, stage = metadata.split()
        if stage != b"0":
            raise Rejection("unmerged index entry")
        if mode not in (b"100644", b"100755"):
            raise Rejection("non-regular index entry")
        if path not in ALLOWED:
            raise Rejection("path not allowed")
        check_blob(oid.decode("ascii"))
        count += 1
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--staged", action="store_true", required=True, help="inspect the index"
    )
    parser.parse_args()
    try:
        count = check_index()
    except Rejection as error:
        print(f"Git content guard: rejected: {error}", file=sys.stderr)
        return 1
    except ValueError:
        print(
            "Git content guard: rejected: invalid Git index or object metadata",
            file=sys.stderr,
        )
        return 1
    print(f"Git content guard: checked {count} index entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
