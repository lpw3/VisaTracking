"""Tests for combine_to_csv, which combines the monthly visa Excel reports."""

from pathlib import Path

import pandas as pd
import pytest

from visatracking import combine_to_csv
from visatracking.combine_to_csv import read_one_file

DATA = Path("data/monthly_visa_excel")


def write_report(path, rows, grand_total):
    """Write a small Excel file laid out like a State Department monthly report, to use in tests.

    Parameters
    ----------
    path : pathlib.Path
        The Excel file to write. Its name should start with the month.
    rows : list of list
        Data rows as ``[place, visa class, issuances]``.
    grand_total : int
        The value to put in the GRAND TOTAL row.

    Returns
    -------
    pathlib.Path
        The path that was written.
    """
    title = [["Immigrant Visa Issuances by Post and Visa Class", None, None]]
    header = [["Post", "Visa Class", "Issuances"]]
    total = [["GRAND TOTAL", None, grand_total]]
    sheet = pd.DataFrame(title + header + rows + total)
    sheet.to_excel(path, header=False, index=False)
    return path


def test_smoke_read_one_file_real_report():
    """
    author: harwaa801
    category: smoke test, read_one_file runs on a real report and returns rows
    with the expected columns
    """
    path = DATA / "JANUARY 2023 - IV Issuances by Post and Visa Class.xlsx"
    if not path.exists():
        pytest.skip("data file not present")
    table = read_one_file(path)
    assert len(table) > 0
    assert list(table.columns) == [
        "name",
        "visa_class",
        "issuances",
        "year",
        "month",
        "source_file",
    ]


def test_one_shot_read_one_file_small_report(tmp_path):
    """
    author: harwaa801
    category: one-shot test, read_one_file returns exactly the rows of a small
    report, with names stripped and the month taken from the file name
    """
    path = write_report(
        tmp_path / "MARCH 2024 - IV Issuances by Post and Visa Class.xlsx",
        [["  Abidjan ", "IR1", 9], ["Ciudad Juarez", "CR1", 120]],
        grand_total=129,
    )
    table = read_one_file(path)
    assert table["name"].tolist() == ["Abidjan", "Ciudad Juarez"]
    assert table["visa_class"].tolist() == ["IR1", "CR1"]
    assert table["issuances"].tolist() == [9, 120]
    assert set(table["year"]) == {2024}
    assert set(table["month"]) == {3}
    assert set(table["source_file"]) == {path.name}


def test_edge_grand_total_mismatch_raises(tmp_path):
    """
    author: harwaa801
    category: edge test, read_one_file raises a ValueError when the rows do not
    add up to the report's GRAND TOTAL
    """
    path = write_report(
        tmp_path / "MARCH 2024 - IV Issuances by Post and Visa Class.xlsx",
        [["Abidjan", "IR1", 9], ["Accra", "IR2", 5]],
        grand_total=100,
    )
    with pytest.raises(ValueError, match="GRAND TOTAL"):
        read_one_file(path)


def test_edge_repeated_header_and_blank_rows_dropped(tmp_path):
    """
    author: harwaa801
    category: edge test, header rows repeated on later pages and blank rows are
    left out of the table
    """
    path = write_report(
        tmp_path / "MARCH 2024 - IV Issuances by Post and Visa Class.xlsx",
        [
            ["Abidjan", "IR1", 9],
            [None, None, None],
            ["Post", "Visa Class", "Issuances"],
            ["Accra", "IR2", 5],
        ],
        grand_total=14,
    )
    table = read_one_file(path)
    assert table["name"].tolist() == ["Abidjan", "Accra"]


def test_edge_combine_writes_sorted_csv(tmp_path, monkeypatch):
    """
    author: harwaa801
    category: edge test, combine stacks reports from different months, renames
    the place column and writes rows sorted by date, place and visa class
    """
    monkeypatch.setattr(combine_to_csv, "INPUT_FOLDER", tmp_path)
    monkeypatch.setattr(combine_to_csv, "OUTPUT_FOLDER", tmp_path)
    write_report(
        tmp_path / "MAY 2024 - IV Issuances by Post and Visa Class.xlsx",
        [["Accra", "IR1", 3]],
        grand_total=3,
    )
    write_report(
        tmp_path / "APRIL 2024 - IV Issuances by Post and Visa Class.xlsx",
        [["Accra", "IR2", 2], ["Abidjan", "IR1", 4]],
        grand_total=6,
    )
    combine_to_csv.combine("*by Post*.xlsx", "post", "out.csv")

    result = pd.read_csv(tmp_path / "out.csv")
    assert list(result.columns) == [
        "year",
        "month",
        "post",
        "visa_class",
        "issuances",
        "source_file",
    ]
    assert result[["month", "post", "visa_class"]].values.tolist() == [
        [4, "Abidjan", "IR1"],
        [4, "Accra", "IR2"],
        [5, "Accra", "IR1"],
    ]


@pytest.mark.parametrize(
    "file_name, year, month",
    [
        ("JANUARY 2023 - IV Issuances by Post and Visa Class.xlsx", 2023, 1),
        ("OCTOBER 2024 - IV Issuances by Post and Visa Class.xlsx", 2024, 10),
        (
            "DECEMBER 2022 - IV Issuances by FSC or Place of Birth and Visa "
            "Class_v1.xlsx",
            2022,
            12,
        ),
    ],
)
def test_pattern_month_from_file_name(tmp_path, file_name, year, month):
    """
    author: harwaa801
    category: pattern test, the year and month are read from the start of each
    file name, including a file with a version suffix
    """
    path = write_report(tmp_path / file_name, [["Abidjan", "IR1", 1]], grand_total=1)
    table = read_one_file(path)
    assert table["year"].iloc[0] == year
    assert table["month"].iloc[0] == month
    