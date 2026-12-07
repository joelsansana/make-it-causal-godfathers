from io import StringIO

import pytest

from make_it.aggregate import InputError, aggregate, read_transactions


def test_signed_totals_and_category_zero_fill():
    csv_text = (
        "ID,target,MONTANTE,CATEGORIA,DESCRICAO CATEGORIA,DATA\n"
        "20,0,-12.5,B,unused,ignored\n"
        "002,1,+3,A,unused,ignored\n"
        "20,0,2.25,B,unused,ignored\n"
        "20,0,-4,C,unused,ignored\n"
        "002,1,6,B,unused,ignored\n"
    )
    categories, totals = aggregate(read_transactions(StringIO(csv_text)))
    assert categories == ("A", "B", "C")
    assert totals == {
        "002": {"A": 3.0, "B": 6.0, "C": 0.0},
        "20": {"A": 0.0, "B": -10.25, "C": -4.0},
    }


@pytest.mark.parametrize(
    "csv_text",
    [
        "",
        "ID,CATEGORIA,OTHER\ncanary,A,1\n",
        "ID,ID,CATEGORIA,MONTANTE\ncanary,canary,A,1\n",
        "ID,CATEGORIA,MONTANTE\n",
        "ID,CATEGORIA,MONTANTE\ncanary,A\n",
        "ID,CATEGORIA,MONTANTE\ncanary,A,1,extra\n",
        "ID,CATEGORIA,MONTANTE\n ,A,1\n",
        "ID,CATEGORIA,MONTANTE\ncanary, ,1\n",
        "ID,CATEGORIA,MONTANTE\ncanary,ID,1\n",
        "ID,CATEGORIA,MONTANTE\ncanary,A,not-a-number\n",
        "ID,CATEGORIA,MONTANTE\ncanary,A,nan\n",
        "ID,CATEGORIA,MONTANTE\ncanary,A,-inf\n",
        "ID,CATEGORIA,MONTANTE\ncanary,A,1e308\ncanary,A,1e308\n",
        'ID,CATEGORIA,MONTANTE\ncanary,A,"1\n',
    ],
)
def test_invalid_input_never_includes_field_values(csv_text):
    with pytest.raises(InputError) as error:
        aggregate(read_transactions(StringIO(csv_text)))
    assert "canary" not in str(error.value)
    assert "not-a-number" not in str(error.value)
