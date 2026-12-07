"""Tests for the data manager, using a tiny made-up dataset."""

import pandas as pd
import pytest

from visatracking import data_manager

# Sep to Dec 2022. Things to notice:
#   SI is only used in Sep and SI1 only in Oct (like the real old/new codes)
#   PostA has no IR1 in Nov, but it is still open then, so that is a zero
#   PostB only shows up from Nov on
POST_ROWS = [
    (2022, 9, "PostA", "IR1", 5),
    (2022, 9, "PostA", "SI", 2),
    (2022, 10, "PostA", "IR1", 6),
    (2022, 10, "PostA", "SI1", 3),
    (2022, 11, "PostB", "IR1", 1),
    (2022, 12, "PostA", "IR1", 4),
    (2022, 12, "PostB", "IR1", 2),
]

# Egypt is listed twice for IR5 in Sep, like in a few real files
COUNTRY_ROWS = [
    (2022, 9, "Egypt", "IR5", 62),
    (2022, 9, "Egypt", "IR5", 1),
    (2022, 9, "Nepal", "IR1", 10),
    (2022, 10, "Nepal", "IR1", 12),
]


# code, reporting note, family. SI and SI1 are one family, IR1 has none.
LOOKUP_ROWS = [
    ("SI", "Compare by category across the change.", "SI"),
    ("SI1", "", "SI"),
    ("IR1", "", ""),
]


def write_files(folder, post_rows=POST_ROWS, lookup_rows=LOOKUP_ROWS):
    """Write small versions of the csv and lookup files into `folder`."""
    columns = ["year", "month", "post", "visa_class", "issuances"]
    posts = pd.DataFrame(post_rows, columns=columns)
    posts["source_file"] = "fake.xlsx"
    posts.to_csv(folder / "issuances_by_post.csv", index=False)

    columns = ["year", "month", "country", "visa_class", "issuances"]
    countries = pd.DataFrame(COUNTRY_ROWS, columns=columns)
    countries["source_file"] = "fake.xlsx"
    countries.to_csv(folder / "issuances_by_country.csv", index=False)

    lookup = pd.DataFrame(
        lookup_rows, columns=["code", "reporting_note", "class_family"]
    )
    lookup["visa_type"] = "IV"
    lookup.to_csv(folder / "visa_classes.csv", index=False)
    return folder


@pytest.fixture
def folders(tmp_path):
    """The usual fake data, returned as the folder it was written to."""
    return write_files(tmp_path)


def run(folders, dataset="post", places="all", classes="all", **kwargs):
    """Call query with the fake folders and some default dates."""
    kwargs.setdefault("start", "2022-09")
    kwargs.setdefault("end", "2022-12")
    return data_manager.query(
        dataset,
        places,
        classes,
        folder=folders,
        lookup_folder=folders,
        **kwargs,
    )


def values(table):
    """Turn a result table into {(period, name, class): issuances}."""
    return {
        (row.period, row.name, row.visa_class): row.issuances
        for row in table.itertuples()
    }


def test_monthly_sums_and_zero_inside_range(folders):
    table, _ = run(folders, places=["PostA"], classes=["IR1"])
    sep, octo, nov, dec = (pd.Timestamp(2022, m, 1) for m in (9, 10, 11, 12))
    got = values(table)
    assert got[(sep, "PostA", "IR1")] == 5
    assert got[(octo, "PostA", "IR1")] == 6
    assert got[(nov, "PostA", "IR1")] == 0  # PostA is open, just no IR1 that month
    assert got[(dec, "PostA", "IR1")] == 4


def test_post_that_has_not_opened_yet_is_a_gap(folders):
    table, _ = run(folders, places=["PostB"], classes=["IR1"])
    got = values(table)
    assert pd.isna(got[(pd.Timestamp(2022, 9, 1), "PostB", "IR1")])
    assert pd.isna(got[(pd.Timestamp(2022, 10, 1), "PostB", "IR1")])
    assert got[(pd.Timestamp(2022, 11, 1), "PostB", "IR1")] == 1


def test_retired_class_is_a_gap_not_zero(folders):
    table, _ = run(folders, places=["PostA"], classes=["SI"])
    got = values(table)
    assert got[(pd.Timestamp(2022, 9, 1), "PostA", "SI")] == 2
    for month in (10, 11, 12):
        assert pd.isna(got[(pd.Timestamp(2022, month, 1), "PostA", "SI")])


def test_month_with_no_file_is_a_gap(folders):
    table, _ = run(folders, places=["PostA"], classes=["IR1"], end="2023-02")
    got = values(table)
    assert pd.isna(got[(pd.Timestamp(2023, 1, 1), "PostA", "IR1")])
    assert pd.isna(got[(pd.Timestamp(2023, 2, 1), "PostA", "IR1")])


def test_fiscal_year_starts_in_october(folders):
    table, _ = run(
        folders, places=["PostA"], classes=["IR1"], granularity="fiscal_year"
    )
    got = values(table)
    assert got[(2022, "PostA", "IR1")] == 5  # September only
    assert got[(2023, "PostA", "IR1")] == 10  # 6 + 0 + 4


def test_calendar_year_adds_up_all_months(folders):
    table, _ = run(
        folders, places=["PostA"], classes=["IR1"], granularity="calendar_year"
    )
    assert values(table) == {(2022, "PostA", "IR1"): 15}


def test_partial_year_gets_a_note(folders):
    _, notes = run(
        folders, places=["PostA"], classes=["IR1"], granularity="fiscal_year"
    )
    assert any("Fiscal year 2023 only has 3 months" in note for note in notes)


def test_duplicate_rows_are_added_up(folders):
    table, _ = run(folders, dataset="country", places=["Egypt"], classes=["IR5"])
    got = values(table)
    assert got[(pd.Timestamp(2022, 9, 1), "Egypt", "IR5")] == 63


def test_country_without_rows_in_a_month_is_zero(folders):
    # IR1 is used in Sep and Oct, Egypt has no IR1 rows, so both months are 0
    table, _ = run(folders, dataset="country", places=["Egypt"], classes=["IR1"])
    got = values(table)
    assert got[(pd.Timestamp(2022, 9, 1), "Egypt", "IR1")] == 0
    assert got[(pd.Timestamp(2022, 10, 1), "Egypt", "IR1")] == 0


def test_single_name_as_a_string_works(folders):
    table, _ = run(folders, places="PostA", classes="IR1")
    assert set(table["name"]) == {"PostA"}
    assert set(table["visa_class"]) == {"IR1"}


def test_all_picks_every_place_and_class(folders):
    table, _ = run(folders)
    assert set(table["name"]) == {"PostA", "PostB"}
    assert set(table["visa_class"]) == {"IR1", "SI", "SI1"}


def test_unknown_place_is_mentioned(folders):
    table, notes = run(folders, places=["PostA", "Nowhere"], classes=["IR1"])
    assert set(table["name"]) == {"PostA"}
    assert any("Nowhere" in note for note in notes)


def test_nothing_found_gives_empty_table_and_reason(folders):
    table, notes = run(folders, places=["PostA"], classes=["ZZ"])
    assert table.empty
    assert any("no data for this selection" in note for note in notes)


def test_missing_filter_is_named(folders):
    with pytest.raises(ValueError, match="places"):
        run(folders, places=None)
    with pytest.raises(ValueError, match="visa_classes"):
        run(folders, classes=[])
    with pytest.raises(ValueError, match="start"):
        run(folders, start=None)


def test_bad_inputs_raise(folders):
    with pytest.raises(ValueError, match="after the end"):
        run(folders, start="2022-12", end="2022-09")
    with pytest.raises(ValueError, match="Unknown granularity"):
        run(folders, granularity="week")
    with pytest.raises(ValueError, match="Unknown dataset"):
        run(folders, dataset="city")


def test_no_non_immigrant_data_yet(folders):
    table, notes = run(folders, visa_type="NIV")
    assert table.empty
    assert any("no NIV data" in note for note in notes)


def test_reporting_note_comes_with_the_class(folders):
    _, notes = run(folders, places=["PostA"], classes=["SI"])
    assert any(note.startswith("SI: ") for note in notes)
    _, notes = run(folders, places=["PostA"], classes=["IR1"])
    assert not any(note.startswith("IR1: ") for note in notes)


def test_missing_lookup_file_is_fine(folders):
    (folders / "visa_classes.csv").unlink()
    table, _ = run(folders, places=["PostA"], classes=["SI"])
    assert not table.empty


def test_both_visa_types_adds_a_note(folders):
    _, notes = run(folders, visa_type="both")
    assert any("chargeability" in note for note in notes)


def test_family_joins_the_old_and_new_codes(folders):
    table, _ = run(folders, places=["PostA"], classes=["SI"], group_by="family")
    got = values(table)
    assert got[(pd.Timestamp(2022, 9, 1), "PostA", "SI")] == 2  # old code
    assert got[(pd.Timestamp(2022, 10, 1), "PostA", "SI")] == 3  # new code
    assert pd.isna(got[(pd.Timestamp(2022, 11, 1), "PostA", "SI")])
    assert set(table["visa_class"]) == {"SI"}


def test_family_mode_accepts_any_member_code(folders):
    table, _ = run(folders, places=["PostA"], classes=["SI1"], group_by="family")
    assert set(table["visa_class"]) == {"SI"}
    assert values(table)[(pd.Timestamp(2022, 10, 1), "PostA", "SI")] == 3


def test_family_adds_up_codes_in_the_same_month(tmp_path):
    rows = [
        (2022, 6, "PostA", "SI", 10),
        (2022, 6, "PostA", "SI1", 1),
        (2022, 7, "PostA", "SI1", 4),
        (2022, 7, "PostA", "SI", 3),
    ]
    folder = write_files(tmp_path, post_rows=rows)
    table, _ = run(
        folder,
        places=["PostA"],
        classes="all",
        group_by="family",
        start="2022-06",
        end="2022-07",
    )
    assert values(table) == {
        (pd.Timestamp(2022, 6, 1), "PostA", "SI"): 11,
        (pd.Timestamp(2022, 7, 1), "PostA", "SI"): 7,
    }


def test_codes_without_a_family_stay_as_they_are(folders):
    table, _ = run(folders, places=["PostA"], classes="all", group_by="family")
    assert set(table["visa_class"]) == {"IR1", "SI"}


def test_family_note_lists_the_members(folders):
    _, notes = run(folders, places=["PostA"], classes=["SI"], group_by="family")
    assert "SI adds up SI, SI1." in notes


def test_codes_stay_apart_by_default(folders):
    table, _ = run(folders, places=["PostA"], classes=["SI", "SI1"])
    assert set(table["visa_class"]) == {"SI", "SI1"}


def test_family_mode_without_lookup_file_changes_nothing(folders):
    (folders / "visa_classes.csv").unlink()
    table, _ = run(folders, places=["PostA"], classes=["SI", "SI1"], group_by="family")
    assert set(table["visa_class"]) == {"SI", "SI1"}


def test_lookup_without_family_column_is_fine(folders):
    pd.DataFrame({"visa_type": ["IV"], "code": ["SI"], "reporting_note": [""]}).to_csv(
        folders / "visa_classes.csv", index=False
    )
    table, _ = run(folders, places=["PostA"], classes=["SI", "SI1"], group_by="family")
    assert set(table["visa_class"]) == {"SI", "SI1"}


def test_unknown_group_by_raises(folders):
    with pytest.raises(ValueError, match="Unknown group_by"):
        run(folders, group_by="colour")


def test_single_code_as_a_string_in_family_mode(folders):
    table, _ = run(folders, places="PostA", classes="SI1", group_by="family")
    assert set(table["visa_class"]) == {"SI"}
