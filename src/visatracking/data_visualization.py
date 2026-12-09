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
    """An empty figure with a message in the middle, instead of a blank chart."""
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
    """Fonts, colors and spacing that every chart shares.

    There is extra room under the chart only if it has a source note.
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
    """Put the source under the chart. style_figure leaves room for it."""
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


def pick_colors(names):
    """Give each name a color, in order. "Other" always gets the gray."""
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
    """One line per value of `color_by`, over time.

    Everything else in the table is added up, so a line for a visa class adds
    its places together. Months with no value are left empty, so the line
    has a gap there instead of dropping to zero.

    color_map is an optional {name: color}. The app can use it to keep a
    country the same color when the user adds or removes other countries.

    y_title names what the numbers are, and number_format is how they are
    shown when you hover (",.0f" for whole numbers, ",.1f" for one decimal).
    The period can be dates (months), numbers (years) or text like "FY2024 Q1".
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
    """One bar for each value of `by`, adding up the whole table.

    The bars go sideways with the biggest on top, and the number is written
    at the end of each bar. If there are more than MAX_BARS, only the biggest
    are shown and the note under the chart says so. (An "Other" bar would be
    bigger than all the others put together.) The table version has every row.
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
    table,
    chart_type="line",
    color_by="visa_class",
    title="",
    source_note="",
    color_map=None,
    y_title="Visas issued",
    number_format=",.0f",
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
    color_map : optional {name: color} for a line chart, see line_chart
    y_title, number_format : what the numbers are called and how many decimals
        they show on hover (line chart only), see line_chart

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
        fig = line_chart(
            table, color_by, title, source_note, color_map, y_title, number_format
        )
    else:
        fig = bar_chart(table, color_by, title, source_note)
    return fig, table_version(table, chart_type, color_by)


def save_html(fig, path):
    """Save the chart as a web page. It loads Plotly from the internet."""
    fig.write_html(path, include_plotlyjs="cdn")
