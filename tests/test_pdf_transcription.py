"""Tests for pdf_transcription utility functions."""

from pathlib import Path

import pytest

from visatracking.pdf_transcription import (
    _parse_filename,
    _parse_line,
    _should_skip,
)

# SMOKE TEST


def test_parse_line_smoke():
    """
    author: lpw3
    reviewer: harwaa801
    category: smoke test, loads _parse_line and extracts visa class, location, and count from a basic row
    """
    assert _parse_line("Abidjan IR1 9") == ("Abidjan", "IR1", 9)


# ONE SHOT TEST


def test_parse_filename_post():
    """
    author: lpw3
    reviewer: harwaa801
    category: one shot, loads _parse_filename and extracts month, year, and report type
    """
    path = Path("JANUARY 2022 - IV Issuances by Post and Visa Class.pdf")
    assert _parse_filename(path) == (1, 2022, "post")


# EDGE TEST


def test_parse_line_multiword_location_with_comma():
    """
    author: lpw3
    reviewer: harwaa801
    category: edge test, _parse_line can handle commas and multi-word locations
    """
    result = _parse_line("Antigua and Barbuda IR1 1,234")
    assert result == ("Antigua and Barbuda", "IR1", 1234)


# PATTERN TEST


@pytest.mark.parametrize(
    "line,expected",
    [
        ("", True),  # blank line
        ("Immigrant Visa Issuances by Post", True),  # report title
        ("by Foreign State of Chargeability", True),  # FSC title continuation
        ("or Place of Birth", True),  # FSC title continuation
        ("Post  Visa Class  Issuances", True),  # column header
        ("Foreign State of Chargeability", True),  # FSC column header
        ("Page 1 of 31", True),  # page footer
        ("GRAND TOTAL 33,039", True),  # grand total row
        ("January 2022 (FY 2022)", True),  # month/year header
        ("Peru IR1 4567", False),  # data row that should be kept
    ],
)
def test_should_skip_header_and_footer_lines(line, expected):
    """
    author: lpw3
    reviewer: harwaa801
    category: pattern_test, the _should_skip logic works as expected for a variety of lines that should and should not be skipped
    """
    assert _should_skip(line) is expected
