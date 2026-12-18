"""Tests for pdf_transcription_uscisforms, which reads the USCIS PDF reports."""

from pathlib import Path

import pdfplumber
import pytest

from visatracking.pdf_transcription_uscisforms import (
    column_edges,
    extract_all,
    extract_pdf,
    group_into_lines,
    page_rows,
)

DATA = Path("data/uscis_form_data_pdf")
FY2021_Q2 = DATA / "Quarterly_All_Forms_FY2021Q2.pdf"


def word(text, top, x0):
    """Make up a word in the format pdfplumber's extract_words returns.

    Parameters
    ----------
    text : str
        The word's text.
    top : float
        Its distance from the top of the page.
    x0 : float
        Its distance from the left of the page.

    Returns
    -------
    dict
        A word with the keys ``text``, ``top`` and ``x0``.
    """
    return {"text": text, "top": top, "x0": x0}


class PageWithoutTable:
    """A stand-in for a pdfplumber page with no data table, like a footnote page."""

    def find_tables(self):
        """Return no tables.

        Parameters
        ----------
        None

        Returns
        -------
        list
            An empty list.
        """
        return []


def test_smoke_extract_pdf_runs():
    """
    author: harwaa801
    category: smoke test, extract_pdf runs on a real report and returns a
    non-empty table that starts with the TOTAL row
    """
    if not FY2021_Q2.exists():
        pytest.skip("data file not present")
    table = extract_pdf(FY2021_Q2)
    assert len(table) > 0
    assert table["form_number"].iloc[0] == "TOTAL"


def test_one_shot_fy2021_q2_i130():
    """
    author: harwaa801
    category: one-shot test, the I-130 row of the FY2021 Q2 report matches the
    numbers printed in the PDF (checked by reading the original PDF)
    """
    if not FY2021_Q2.exists():
        pytest.skip("data file not present")
    table = extract_pdf(FY2021_Q2)
    row = table[table["form_number"] == "I-130"].iloc[0]
    assert row["form_category"] == "Family Based"
    assert row["received"] == 148039
    assert row["approved"] == 195158
    assert row["denied"] == 24121
    assert row["completed"] == 219279
    assert row["pending"] == 1431907
    assert row["time"] == 13.1
    assert row["fiscal_year"] == 2021
    assert row["fiscal_quarter"] == 2


def test_edge_page_without_table():
    """
    author: harwaa801
    category: edge test, a page with no data table (a footnote page) has no
    column edges and gives no rows
    """
    page = PageWithoutTable()
    assert column_edges(page) == (None, None)
    assert page_rows(page, description_x=100) == []


def test_edge_extract_all_empty_folder(tmp_path):
    """
    author: harwaa801
    category: edge test, extract_all raises FileNotFoundError when the folder
    has no PDFs, and does not write an output file
    """
    output = tmp_path / "out.csv"
    with pytest.raises(FileNotFoundError):
        extract_all(tmp_path, output)
    assert not output.exists()


def test_edge_real_page_has_seven_column_edges():
    """
    author: harwaa801
    category: edge test, the first page of a real report has the six quarter
    number columns (seven edges, left to right)
    """
    if not FY2021_Q2.exists():
        pytest.skip("data file not present")
    with pdfplumber.open(FY2021_Q2) as pdf:
        edges, data_top = column_edges(pdf.pages[0])
    assert len(edges) == 7
    assert edges == sorted(edges)
    assert data_top > 0


@pytest.mark.parametrize(
    "words, expected",
    [
        # one word is one line
        ([word("I-130", 100, 10)], [["I-130"]]),
        # words less than 3 points apart in height are on the same line
        (
            [word("09", 100.5, 60), word("I-130", 100, 10), word("3", 101, 50)],
            [["09", "3", "I-130"]],
        ),
        # words 3 or more points apart in height are on different lines
        (
            [word("I-129F", 90, 10), word("I-130", 100, 10)],
            [["I-129F"], ["I-130"]],
        ),
        # no words, no lines
        ([], []),
    ],
)
def test_pattern_group_into_lines(words, expected):
    """
    author: harwaa801
    category: pattern test, group_into_lines puts words at about the same height
    on one line, and lines go from the top of the page down
    """
    lines = group_into_lines(words)
    assert [sorted(w["text"] for w in line) for line in lines] == expected
