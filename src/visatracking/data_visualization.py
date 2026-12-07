"""Make interactive Plotly charts from the tables the data manager returns.

The tables have the columns period, name, visa_class and issuances. There are
two chart types: a line chart over time and a bar chart that compares
countries, posts or visa classes. make_chart also gives back a plain table
with the same numbers, for people who use a screen reader.

Example:
    table, notes = data_manager.query("post", "all", ["IR1"], "2023-01", "2023-12")
    fig, table_version = make_chart(table, "bar", color_by="name", title="IR1")
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

MAX_SERIES = 10  # show this many lines or bars, add the rest up as "Other"
CHART_TYPES = ["line", "bar"]
GROUP_COLUMNS = ["name", "visa_class"]


def message_figure(text):
    """An empty figure with a message in the middle, instead of a blank chart."""
    fig = go.Figure()
    fig.add_annotation(
        text=text,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"size": 16},
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return fig


def add_source_note(fig, source_note):
    """Put the source under the chart, and leave room for it."""
    if not source_note:
        return fig
    fig.add_annotation(
        text=source_note,
        xref="paper",
        yref="paper",
        x=0,
        y=-0.32,
        showarrow=False,
        xanchor="left",
        font={"size": 11},
    )
    fig.update_layout(margin={"b": 140})
    return fig


def group_small_series(lines, color_by, max_series=MAX_SERIES):
    """Keep the biggest series and add the rest up as "Other".

    `lines` has one row per period and series, with the columns period,
    <color_by> and issuances.
    """
    totals = lines.groupby(color_by)["issuances"].sum().sort_values(ascending=False)
    if len(totals) <= max_series:
        return lines

    keep = list(totals.index[:max_series])
    lines = lines.copy()
    lines[color_by] = lines[color_by].where(lines[color_by].isin(keep), "Other")
    # min_count=1 so a month stays empty if all of its series were empty
    return lines.groupby(["period", color_by], as_index=False)["issuances"].sum(
        min_count=1
    )


def line_chart(table, color_by="visa_class", title="", source_note=""):
    """One line per value of `color_by`, over time.

    Everything else in the table is added up, so a line for a visa class adds
    its places together. Months with no value are left empty, so the line
    has a gap there instead of dropping to zero.
    """
    lines = table.groupby(["period", color_by], as_index=False)["issuances"].sum(
        min_count=1
    )
    lines = group_small_series(lines, color_by)
    lines = lines.sort_values("period")

    fig = px.line(
        lines,
        x="period",
        y="issuances",
        color=color_by,
        markers=True,
        title=title,
        labels={"period": "", "issuances": "Issuances", color_by: ""},
    )
    if not pd.api.types.is_datetime64_any_dtype(lines["period"]):
        # years: show 2022, 2023 and not 2,022
        fig.update_xaxes(dtick=1, tickformat="d")
    return add_source_note(fig, source_note)


def bar_chart(table, by="name", title="", source_note=""):
    """One bar for each value of `by`, adding up the whole table.

    The biggest bars come first. If there are more than MAX_SERIES, the rest
    are added up in one bar called "Other".
    """
    totals = table.groupby(by)["issuances"].sum().sort_values(ascending=False)
    top = totals.head(MAX_SERIES)
    if len(totals) > MAX_SERIES:
        top["Other"] = totals.iloc[MAX_SERIES:].sum()

    bars = top.reset_index()
    fig = px.bar(
        bars,
        x=by,
        y="issuances",
        title=title,
        labels={by: "", "issuances": "Issuances"},
    )
    return add_source_note(fig, source_note)


def table_version(table, chart_type="line", color_by="visa_class"):
    """The numbers behind a chart as a plain table (for screen readers).

    For a line chart there is one row per period and one column per series.
    For a bar chart there is one row per bar. Empty months stay empty.
    """
    if table.empty:
        return pd.DataFrame()
    if chart_type == "line":
        return (
            table.groupby(["period", color_by])["issuances"]
            .sum(min_count=1)
            .unstack(color_by)
        )
    totals = table.groupby(color_by)["issuances"].sum().sort_values(ascending=False)
    return totals.to_frame()


def make_chart(
    table, chart_type="line", color_by="visa_class", title="", source_note=""
):
    """Make a chart from a data manager table.

    Parameters
    ----------
    table : DataFrame with the columns period, name, visa_class, issuances
    chart_type : "line" or "bar"
    color_by : "name" or "visa_class". For a line chart this is what the
        lines are split by, for a bar chart it is what gets compared.
    title : text above the chart
    source_note : text under the chart, for the citation

    Returns
    -------
    (figure, table_version). If the table is empty the figure just says there
    is nothing to plot.
    """
    if chart_type not in CHART_TYPES:
        raise ValueError(f"Unknown chart type '{chart_type}', use 'line' or 'bar'")
    if color_by not in GROUP_COLUMNS:
        raise ValueError(f"Unknown color_by '{color_by}', use 'name' or 'visa_class'")
    if table.empty:
        return message_figure("Nothing to plot for this selection."), pd.DataFrame()

    if chart_type == "line":
        fig = line_chart(table, color_by, title, source_note)
    else:
        fig = bar_chart(table, color_by, title, source_note)
    return fig, table_version(table, chart_type, color_by)


def save_html(fig, path):
    """Save the chart as a web page. It loads Plotly from the internet."""
    fig.write_html(path, include_plotlyjs="cdn")
