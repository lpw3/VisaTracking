"""Tests for the charts in data_visualization."""

import pandas as pd
import pytest

from visatracking.data_visualization import make_chart

JAN = pd.Timestamp(2023, 1, 1)
FEB = pd.Timestamp(2023, 2, 1)


def small_table(rows):
    """A table like the data manager gives back, made from (month, name, class, number) rows."""
    return pd.DataFrame(rows, columns=["period", "name", "visa_class", "issuances"])


# SMOKE TEST


def test_smoke_make_chart_runs():
    """
    author: Rithikesh-M
    reviewer: jmudong
    category: smoke test, make_chart runs on a small table and gives back a figure and a table of the numbers
    """
    table = small_table(
        [
            (JAN, "Nepal", "IR1", 5),
            (FEB, "Nepal", "IR1", 6),
            (JAN, "India", "IR1", 7),
            (FEB, "India", "IR1", 8),
        ]
    )
    fig, numbers = make_chart(table, "line", color_by="name")
    assert len(fig.data) == 2  # one line for Nepal and one for India
    assert not numbers.empty


# ONE SHOT TEST


def test_one_shot_bar_chart_adds_up_and_sorts():
    """
    author: Rithikesh-M
    reviewer: jmudong
    category: one-shot test, a bar chart of three countries matches the hand-calculated totals, biggest first
    """
    table = small_table(
        [
            (JAN, "Nepal", "IR1", 4),
            (FEB, "Nepal", "IR1", 6),  # Nepal: 4 + 6 = 10
            (JAN, "India", "IR1", 30),  # India: 30
            (JAN, "Ghana", "IR1", 12),
            (FEB, "Ghana", "IR1", 8),  # Ghana: 12 + 8 = 20
        ]
    )
    fig, _ = make_chart(table, "bar", color_by="name")
    bars = fig.data[0]
    assert list(bars.y) == ["India", "Ghana", "Nepal"]  # the biggest is on top
    assert list(bars.x) == [30, 20, 10]


# EDGE TEST


def test_edge_empty_table_gives_a_message():
    """
    author: Rithikesh-M
    reviewer: jmudong
    category: edge test, an empty table gives a message instead of a blank chart
    """
    empty = small_table([])
    fig, numbers = make_chart(empty, "line")
    assert len(fig.data) == 0  # nothing is drawn
    assert fig.layout.annotations[0].text == "Nothing to plot for this selection."
    assert numbers.empty


# PATTERN TEST


@pytest.mark.parametrize(
    "countries, lines_drawn",
    [
        (1, 1),
        (2, 2),
        (5, 5),  # five is the most that get a line of their own
        (6, 6),  # the sixth and later are added up in one "Other" line
        (9, 6),
    ],
)
def test_pattern_at_most_five_lines_then_other(countries, lines_drawn):
    """
    author: Rithikesh-M
    reviewer: jmudong
    category: pattern test, up to 5 countries get a line each and any more are added up in one Other line, so never more than 6 lines
    """
    rows = [
        (JAN, f"Country{number}", "IR1", number) for number in range(1, countries + 1)
    ]
    fig, _ = make_chart(small_table(rows), "line", color_by="name")
    names = [line.name for line in fig.data]
    assert len(names) == lines_drawn
    assert ("Other" in names) == (countries > 5)
    assert fig.layout.showlegend == (lines_drawn > 1)  # one line is named by the title
