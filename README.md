# MAKE IT — Causal Godfathers

A small Python CLI for summing signed transactions by ID and category, with a synthetic classification demo. It reconstructs one preprocessing step from the team's 2023 Make IT datathon project in Coimbra. See [provenance and scope](docs/provenance.md).

## Setup and synthetic demo

Use an installed Python 3.14 and `uv`. The package has no third-party runtime dependencies. From the repository root:

```sh
export UV_PYTHON_DOWNLOADS=never
export UV_CACHE_DIR="$PWD/.uv-cache"
uv sync --locked
uv run --locked python -m make_it demo
uv run --locked pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
```

The demo generates invented transactions and labels in memory. A fixed-seed, stratified split holds out entire synthetic IDs; a nearest-centroid baseline fits only the training IDs and reports macro-F1 on the holdout. The demo needs no archive, writes no files, and its metric is **not a historic challenge result**.

## Local CSV aggregation

```sh
uv run --locked python -m make_it aggregate --input PATH --output PATH
```

Supply a UTF-8 CSV with a header containing `ID`, `MONTANTE`, and `CATEGORIA`. Extra columns, including `target`, description, and date, are ignored. IDs and categories are treated as text. Amounts must be finite numbers. The output has `ID` first, then the observed category identifiers. It contains one row per ID, with absent combinations filled with zero. Amounts are summed **with their signs intact**, not converted to absolute spend. Rows and category columns are ordered lexicographically; compare totals by ID and category, not by position.

Choose a new output file in a directory you control, for example under ignored `outputs/`. The command will not overwrite an existing file. If an I/O error leaves a partial output, discard it locally. Use only inputs you have permission to process and keep real inputs and outputs out of Git.

## Data and Git boundary

No original records, notebooks, or results are included. Examples and tests use synthetic data only. Do not commit any original or derived data. This repository does not include a license file.

From the root, run the standard-library guard after staging only reviewed project files:

```sh
python3 scripts/check_git_content.py --staged
```

It checks the entire index, not just changed files or the working copies. Only exact, reviewed project paths are allowed; it also checks regular-file modes, a 512 KiB per-blob ceiling, UTF-8 text, several recognizable private formats, and common secret patterns. Update its explicit allowlist only after reviewing a new path. This catches common mistakes, not all private text or credentials; review every candidate file and the staged diff. Never force-add real archive material to test the guard.

To opt in to the pre-commit hook in this checkout only:

```sh
git config --local core.hooksPath .githooks
```

To remove that setting, run `git config --local --unset core.hooksPath`. Run the guard directly before publishing changes, even if the hook is enabled.
