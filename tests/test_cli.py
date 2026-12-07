import csv
import subprocess
import sys

import pytest

from make_it.demo import demo, macro_f1, stratified_split, synthetic_data


def cli(*args, cwd):
    return subprocess.run(
        [sys.executable, "-m", "make_it", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )


def test_demo_is_seeded_and_uses_disjoint_stratified_ids():
    first = demo()
    assert first == demo()
    categories, features, labels = synthetic_data()
    train, holdout = stratified_split(labels)
    assert set(train).isdisjoint(holdout)
    assert set(train) | set(holdout) == features.keys() == labels.keys()
    assert len(categories) == 3
    assert [sum(labels[key] == label for key in train) for label in (0, 1)] == [40, 40]
    assert [sum(labels[key] == label for key in holdout) for label in (0, 1)] == [
        20,
        20,
    ]
    assert (first.train_count, first.holdout_count) == (80, 40)
    assert 0.5 < first.score < 1


def test_macro_f1_weights_classes_equally():
    assert macro_f1([0, 0, 0, 1], [0, 0, 0, 0]) == pytest.approx(3 / 7)


def test_demo_command_works_without_archive(tmp_path):
    result = cli("demo", cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    assert "Synthetic only" in result.stdout
    assert f"macro-F1={demo().score:.6f}" in result.stdout
    assert result.stdout == cli("demo", cwd=tmp_path).stdout
    assert not list(tmp_path.iterdir())


def test_aggregate_command_writes_one_row_per_id(tmp_path):
    source = tmp_path / "synthetic.csv"
    output = tmp_path / "result.csv"
    source.write_text(
        "ID,MONTANTE,CATEGORIA,DESCRICAO CATEGORIA,DATA\n"
        "20,-10,A,ignored,ignored\n"
        "002,2,Y,ignored,ignored\n"
        "20,3,A,ignored,ignored\n",
        encoding="utf-8-sig",
    )
    result = cli("aggregate", "--input", source, "--output", output, cwd=tmp_path)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    with output.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        rows = list(reader)
    assert reader.fieldnames == ["ID", "A", "Y"]
    assert len(rows) == 2
    assert {row["ID"]: (float(row["A"]), float(row["Y"])) for row in rows} == {
        "002": (0.0, 2.0),
        "20": (-7.0, 0.0),
    }


def test_cli_errors_do_not_echo_inputs_or_replace_files(tmp_path):
    source = tmp_path / "private-canary.csv"
    output = tmp_path / "output.csv"
    source.write_bytes(b"ID,CATEGORIA,MONTANTE\ncanary,A,\xff\n")
    invalid = cli("aggregate", "--input", source, "--output", output, cwd=tmp_path)
    assert invalid.returncode != 0
    assert invalid.stdout == ""
    assert "canary" not in invalid.stderr
    assert not output.exists()
    source.write_text("ID,CATEGORIA,MONTANTE\ncanary,A,1\n", encoding="utf-8")
    output.write_text("do not replace", encoding="utf-8")
    existing = cli("aggregate", "--input", source, "--output", output, cwd=tmp_path)
    assert existing.returncode != 0
    assert existing.stdout == ""
    assert "canary" not in existing.stderr
    assert output.read_text(encoding="utf-8") == "do not replace"
    malformed = cli("canary-option", cwd=tmp_path)
    assert malformed.returncode != 0
    assert "canary" not in malformed.stderr
