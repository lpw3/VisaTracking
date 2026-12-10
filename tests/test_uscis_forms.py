from pathlib import Path

import pytest

from visatracking.combine_uscisforms_to_csv import (
    clean_form_number,
    finish_table,
    read_file,
    table_from_rows,
)

DATA = Path("data/uscis_form_data_csv_excel")


def test_smoke_read_file_runs():  # smoke test: checks that read_file function runs and returns a table that is not empty
    """
    author: harwaa801
    reviewer: lpw3
    category: smoke test
    """
    path = DATA / "Quarterly_All_Forms_FY2025_Q1.xlsx"
    if not path.exists():
        pytest.skip("data file not present")
    table = read_file(path)
    assert len(table) > 0


def test_one_shot_fy2022_q1_i130():  # one-shot test: checks that functions for producing combined data columns match the expected (double-checked by downloading original file and calculating) values for a specific form (I-130) in a specific quarter (FY2022 Q1)
    """
    author: harwaa801
    reviewer: lpw3
    category: one-shot test
    """
    table = finish_table(read_file(DATA / "Quarterly_All_Forms_FY2022_Q1.csv"))
    row = table[table["form_number"] == "I-130"].iloc[0]
    assert (
        row["total_forms_received"] == 206247
    )  # double-checked total forms received sum for I-130 in FY2022 Q1
    assert row["forms_approved"] == 135300
    assert row["percent_forms_approved"] == 85.8
    assert row["calendar_year"] == 2021


def test_edge_zero_completed_gives_blank_percent():  # edge test: checks that finish_table and table_from_rows handle a case with zero completed forms, resulting in percent_forms_approved being blank/NaN
    """
    author: harwaa801
    reviewer: lpw3
    category: edge test
    """
    rows = [  # example rows from hypothetical file
        ["TOTAL", "", "5", "0", "0", "0", "5", "N/A"],
        [
            "Other",
            "",
            "",
            "",
            "",
            "",
            "",
            "",
        ],  # format matches expected values for a category row in the USCIS forms data
        ["N-300", "Application", "5", "0", "0", "0", "5", "N/A"],
    ]
    table = finish_table(table_from_rows(rows, Path("test_FY2022_Q1.csv")))
    assert table["percent_forms_approved"].isna().all()


@pytest.mark.parametrize(  # pattern test: set possible inputs and expected outputs for clean_form_number function
    "raw, expected",
    [
        ("I-600 7", "I-600"),  # removes footnote number (and extra space if applicable)
        ("I-6007", "I-600"),
        ("I-58912", "I-589"),
        ("Waivers23", "Waivers"),
        ("I-90", "I-90"),  # does not remove anything if no footnote number is present
        ("I-129F", "I-129F"),
    ],
)
def test_pattern_clean_form_number(raw, expected):
    """
    author: harwaa801
    reviewer: lpw3
    category: pattern test
    """
    assert clean_form_number(raw) == expected
