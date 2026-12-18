"""Make interactive Plotly charts from the tables the data manager returns.

The tables have the columns period, name, visa_class and issuances. There are
two chart types: a line chart over time and a bar chart that compares
countries, posts or visa classes. make_chart also gives back a plain table
with the same numbers, for people who use a screen reader.

Example:
    table, notes = data_manager.query("post", "all", ["IR1"], "2023-01", "2023-12")
    fig, table_version = make_chart(table, "bar", color_by="name", title="IR1")
"""

import textwrap

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

MAX_SERIES = 5  # show this many lines, add the rest up as "Other"
MAX_BARS = 10  # show this many bars, leave the rest out
CHART_TYPES = ["line", "bar"]
GROUP_COLUMNS = ["name", "visa_class"]

# Line colors, always used in this order. We checked that they can be told
# apart by people with color blindness. "Other" is always gray.
COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
OTHER_COLOR = "#898781"
BAR_COLOR = COLORS[0]

INK = "#0b0b0b"
INK_2 = "#52514e"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"
SURFACE = "#fcfcfb"
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"


def message_figure(text):
    """Make an empty figure with a message in the middle, instead of a blank chart.
 
    Parameters
    ----------
    text : str
        The message, for example ``"Nothing to plot for this selection."``.
 
    Returns
    -------
    plotly.graph_objects.Figure
        A figure with hidden axes and the message centered.
    """
    fig = go.Figure()
    fig.add_annotation(
        text=text,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font={"size": 16, "color": INK_2},
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.update_layout(
        font={"family": FONT}, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE
    )
    return fig


def style_figure(fig, title, source_note=""):
    """Apply the fonts, colors and margins every chart shares, in place.
 
    Parameters
    ----------
    fig : plotly.graph_objects.Figure
        The chart to style.
    title : str
        The chart title. A chart with a title gets more room at the top.
    source_note : str, optional
        The note under the chart. A chart with a note gets more room at the
        bottom. The default is ``""``.
 
    Returns
    -------
    plotly.graph_objects.Figure
        The same figure.
    """
    fig.update_layout(
        font={"family": FONT, "size": 13, "color": INK_2},
        title={"font": {"size": 16, "color": INK}, "x": 0},
        paper_bgcolor=SURFACE,
        plot_bgcolor=SURFACE,
        margin={
            "l": 60,
            "r": 24,
            "t": 80 if title else 40,
            "b": 96 if source_note else 50,
        },
        hoverlabel={"bgcolor": SURFACE, "bordercolor": AXIS, "font": {"color": INK}},
    )
    return fig


def add_source_note(fig, source_note):
    """Add a source note under a chart, in place, wrapping long text.
 
    Parameters
    ----------
    fig : plotly.graph_objects.Figure
        The chart. ``style_figure`` should have been called with the same note
        so there is room for it.
    source_note : str
        The note, for example a citation. Nothing is added if it is empty.
 
    Returns
    -------
    plotly.graph_objects.Figure
        The same figure.
    """
    if not source_note:
        return fig
    # break a long note into lines, so it does not run off the edge
    source_note = "<br>".join(textwrap.wrap(source_note, 100))
    fig.add_annotation(
        text=source_note,
        xref="paper",
        yref="paper",
        x=0,
        y=0,
        yshift=-56,
        showarrow=False,
        xanchor="left",
        yanchor="top",
        align="left",
        font={"size": 11, "color": INK_2},
    )
    return fig


def group_small_series(lines, color_by, max_series=MAX_SERIES):
    """Keep the biggest series and add the rest up into one "Other" series.
 
    Parameters
    ----------
    lines : pandas.DataFrame
        One row per period and series, with the columns ``period``,
        ``color_by`` and ``issuances``.
    color_by : str
        The column that names the series: ``"name"`` or ``"visa_class"``.
    max_series : int, optional
        How many series to keep. The default is ``MAX_SERIES``.
 
    Returns
    -------
    pandas.DataFrame
        The same columns, with at most ``max_series`` series plus ``"Other"``.
        Unchanged if there are already ``max_series`` or fewer.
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


def pick_colors(names):
    """Give each series name a color from ``COLORS`` in order, with "Other" always gray.
 
    Parameters
    ----------
    names : list of str
        The series names, in the order they should get colors.
 
    Returns
    -------
    dict of str to str
        ``{name: hex color}``. Colors repeat after the fifth series.
    """
    colors = {}
    next_color = 0
    for name in names:
        if name == "Other":
            colors[name] = OTHER_COLOR
        else:
            colors[name] = COLORS[next_color % len(COLORS)]
            next_color += 1
    return colors


def line_chart(
    table,
    color_by="visa_class",
    title="",
    source_note="",
    color_map=None,
    y_title="Visas issued",
    number_format=",.0f",
):
    """Make a line chart with one line per value of ``color_by`` over time.
 
    Parameters
    ----------
    table : pandas.DataFrame
        The columns ``period``, ``name``, ``visa_class`` and ``issuances``. The
        period can be dates, years or text like ``"FY2024 Q1"``.
    color_by : str, optional
        The column to split the lines by: ``"visa_class"`` (the default) or
        ``"name"``. Everything else is added up.
    title : str, optional
        The text above the chart. The default is ``""``.
    source_note : str, optional
        The text under the chart. The default is ``""``.
    color_map : dict of str to str, optional
        ``{name: color}`` to override the default colors, so a series can keep
        its color. The default None uses ``pick_colors``.
    y_title : str, optional
        The y axis title. The default is ``"Visas issued"``.
    number_format : str, optional
        The d3 format for numbers on hover, for example ``",.1f"``. The default
        is ``",.0f"``.
 
    Returns
    -------
    plotly.graph_objects.Figure
        The line chart. Missing months show as gaps, and more than
        ``MAX_SERIES`` lines are grouped into "Other".
    """
    lines = table.groupby(["period", color_by], as_index=False)["issuances"].sum(
        min_count=1
    )
    lines = group_small_series(lines, color_by)
    lines = lines.sort_values("period")

    # biggest first, with "Other" at the end
    totals = lines.groupby(color_by)["issuances"].sum().sort_values(ascending=False)
    names = [name for name in totals.index if name != "Other"]
    if "Other" in totals.index:
        names.append("Other")

    colors = pick_colors(names)
    if color_map:
        colors.update({name: c for name, c in color_map.items() if name in colors})

    # with only a few points (years) the dots make the chart easier to read
    few_points = lines["period"].nunique() <= 12
    fig = px.line(
        lines,
        x="period",
        y="issuances",
        color=color_by,
        markers=few_points,
        title=title,
        color_discrete_map=colors,
        category_orders={color_by: names},
        labels={"period": "", "issuances": y_title, color_by: ""},
    )
    fig.update_traces(line_width=2, hovertemplate="%{y:" + number_format + "}")
    style_figure(fig, title, source_note)
    fig.update_layout(
        hovermode="x unified",
        showlegend=len(names) > 1,  # one line is named by the title
        legend={"orientation": "h", "x": 0, "y": 1.02, "yanchor": "bottom"},
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, ticks="outside", tickcolor=AXIS)
    fig.update_yaxes(rangemode="tozero", tickformat=",", gridcolor=GRID, zeroline=False)
    if pd.api.types.is_datetime64_any_dtype(lines["period"]):
        fig.update_xaxes(hoverformat="%B %Y")
    elif pd.api.types.is_numeric_dtype(lines["period"]):
        # years: show 2022, 2023 and not 2,022
        fig.update_xaxes(dtick=1, tickformat="d")
    else:
        # text like "FY2024 Q1": label every fourth one so they do not crowd
        fig.update_xaxes(dtick=4)
    return add_source_note(fig, source_note)


def bar_chart(table, by="name", title="", source_note=""):
    """Make a horizontal bar chart with one bar per value of ``by``, biggest on top.
 
    Parameters
    ----------
    table : pandas.DataFrame
        The columns ``period``, ``name``, ``visa_class`` and ``issuances``.
        Everything is added up across periods.
    by : str, optional
        The column to compare: ``"name"`` (the default) or ``"visa_class"``.
    title : str, optional
        The text above the chart. The default is ``""``.
    source_note : str, optional
        The text under the chart. The default is ``""``.
 
    Returns
    -------
    plotly.graph_objects.Figure
        The bar chart with numbers written on the bars. Only the biggest
        ``MAX_BARS`` are shown, and the note says so.
    """
    totals = table.groupby(by)["issuances"].sum().sort_values(ascending=False)
    if len(totals) > MAX_BARS:
        shown = f"Showing the biggest {MAX_BARS} of {len(totals)}."
        source_note = f"{shown} {source_note}".strip()

    bars = totals.head(MAX_BARS).reset_index()
    fig = go.Figure(
        go.Bar(
            x=bars["issuances"],
            y=bars[by],
            orientation="h",
            marker_color=BAR_COLOR,
            text=bars["issuances"],
            texttemplate="%{text:,.0f}",
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{x:,.0f}<extra></extra>",
        )
    )
    fig.update_layout(title={"text": title}, bargap=0.4)
    style_figure(fig, title, source_note)
    # the numbers are written on the bars, so the x axis is not needed
    fig.update_xaxes(visible=False, range=[0, bars["issuances"].max() * 1.15])
    fig.update_yaxes(autorange="reversed", automargin=True, ticks="")
    return add_source_note(fig, source_note)


def table_version(table, chart_type="line", color_by="visa_class"):
    """Return the numbers behind a chart as a plain table, for screen readers.
 
    Parameters
    ----------
    table : pandas.DataFrame
        The columns ``period``, ``name``, ``visa_class`` and ``issuances``.
    chart_type : str, optional
        ``"line"`` (the default) or ``"bar"``.
    color_by : str, optional
        The column that names the series or bars: ``"visa_class"`` (the
        default) or ``"name"``.
 
    Returns
    -------
    pandas.DataFrame
        For a line chart, one row per period and one column per series. For a
        bar chart, one row per bar, biggest first. Empty if ``table`` is empty.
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
    table,
    chart_type="line",
    color_by="visa_class",
    title="",
    source_note="",
    color_map=None,
    y_title="Visas issued",
    number_format=",.0f",
):
    """Make a line or bar chart from a data manager table, plus its numbers as a table.
 
    Parameters
    ----------
    table : pandas.DataFrame
        The columns ``period``, ``name``, ``visa_class`` and ``issuances``.
    chart_type : str, optional
        ``"line"`` (the default) or ``"bar"``.
    color_by : str, optional
        ``"visa_class"`` (the default) or ``"name"``: what the lines are split
        by, or what the bars compare.
    title : str, optional
        The text above the chart. The default is ``""``.
    source_note : str, optional
        The text under the chart, for the citation. The default is ``""``.
    color_map : dict of str to str, optional
        ``{name: color}`` for a line chart. The default None uses the standard
        colors.
    y_title : str, optional
        The y axis title for a line chart. The default is ``"Visas issued"``.
    number_format : str, optional
        The d3 format for numbers on hover in a line chart. The default is
        ``",.0f"``.
 
    Returns
    -------
    fig : plotly.graph_objects.Figure
        The chart, or a message figure if ``table`` is empty.
    table_version : pandas.DataFrame
        The numbers behind the chart from ``table_version``.
 
    Raises
    ------
    ValueError
        If ``chart_type`` is not ``"line"`` or ``"bar"``, or ``color_by`` is not
        ``"name"`` or ``"visa_class"``.
    """
    if chart_type not in CHART_TYPES:
        raise ValueError(f"Unknown chart type '{chart_type}', use 'line' or 'bar'")
    if color_by not in GROUP_COLUMNS:
        raise ValueError(f"Unknown color_by '{color_by}', use 'name' or 'visa_class'")
    if table.empty:
        return message_figure("Nothing to plot for this selection."), pd.DataFrame()

    if chart_type == "line":
        fig = line_chart(
            table, color_by, title, source_note, color_map, y_title, number_format
        )
    else:
        fig = bar_chart(table, color_by, title, source_note)
    return fig, table_version(table, chart_type, color_by)


def save_html(fig, path):
    """Save a chart as a standalone web page that loads Plotly from the internet.
 
    Parameters
    ----------
    fig : plotly.graph_objects.Figure
        The chart to save.
    path : str or pathlib.Path
        The HTML file to write.
 
    Returns
    -------
    None
        The chart is written to ``path``.
    """
    fig.write_html(path, include_plotlyjs="cdn")
