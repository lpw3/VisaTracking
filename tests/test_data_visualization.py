"""Tests for back-end Plotly data visualization, using sample dataset."""

import textwrap

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from visatracking import data_visualization
import pytest

# Sample post data for tests
SAMPLE_TABLE = pd.DataFrame({
    "period": ["2022-09", "2022-09", "2022-10", "2022-10", "2022-11", "2022-12", "2022-12"],
    "post": ["PostA", "PostA", "PostA", "PostA", "PostB", "PostA", "PostB"],
    "visa_class": ["IR1", "SI", "IR1", "SI1", "IR1", "IR1", "IR1"],
    "issuances": [5, 2, 6, 3, 1, 4, 2]
})

def test_smoke_line_plot():
    """
    author: jmudong
    reviewer: Rithikesh-M
    category: smoke test, make sure that a line plot with valid data can be created.
    """
    fig, _ = data_visualization.make_chart(SAMPLE_TABLE, chart_type="line")
    assert isinstance(fig, go.Figure)
    return

def test_correct_colors():
    """
    author: jmudong
    reviewer: Rithikesh-M
    category: one shot test, make sure that colors are being assigned correctly.
    """
    names = ["IR1", "IR2", "F1"]
    ret = data_visualization.pick_colors(names)
    assert ret["IR1"] == data_visualization.COLORS[0]
    assert ret["IR2"] == data_visualization.COLORS[1]
    assert ret["F1"] == data_visualization.COLORS[2]
    return

def test_empty_dataframe():
    """
    author: jmudong
    reviewer: Rithikesh-M
    category: edge test, make sure that an empty DataFrame is handled correctly.
        Figure should still be able to be created as an empty plot.
    """
    data = pd.DataFrame(columns=["period", "post", "visa_class", "issuances"])
    fig, table_version = data_visualization.make_chart(data)
    assert isinstance(fig, go.Figure)
    assert table_version.empty
    return

def test_consistent_colors():
    """
    author: jmudong
    reviewer: Rithikesh-M
    category: pattern test, check that colors are consistently assigned in the same order
        regardless of the number of categories.
    """
    num_categories = [1, 2, 3, 4, 5]
    names = [f"Class {i}" for i in num_categories]
    ret = data_visualization.pick_colors(names)

    # run the test for each number of categories
    for cat, name in enumerate(names):
        assert ret[name] == data_visualization.COLORS[cat]
    return