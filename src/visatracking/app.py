"""The VisaTracking web app.

Run it from the repository root with:  python -m visatracking.app
Then open http://127.0.0.1:8050 in a browser.

The page has a big number for the selection, three filters (where from, visa
type, fiscal year) and three tabs: Over time, Compare and Table.
"""

import re
from functools import lru_cache

import pandas as pd
from dash import Dash, Input, Output, State, ctx, dash_table, dcc, html, no_update

from visatracking import data_manager
from visatracking.data_visualization import COLORS, make_chart, message_figure

ALL_COUNTRIES = "All countries"
ALL_TYPES = "All visa types"
MAX_COMPARE = 5
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
# these are in the reports but they are not countries
NOT_COUNTRIES = ["No Nationality", "Other"]
SOURCE = (
    "Source: U.S. Department of State, Monthly Immigrant Visa Issuances by "
    "Foreign State of Chargeability or Place of Birth and Visa Class. "
    "Countries are shown as the State Department reports them. "
    "The numbers may be revised later."
)

# the menu groups, and the start of the lookup category that goes in each one
GROUPS = [
    ("Immediate relatives", "Immediate"),
    ("Family preference", "Family"),
    ("Employment", "Employment"),
    ("Diversity lottery", "Diversity"),
    ("Special immigrants", "Special"),
]
GROUP_HELP = [
    (
        "Immediate relatives",
        "Spouses, young children and parents of U.S. citizens. There is no yearly cap.",
    ),
    (
        "Family preference",
        "Other relatives: adult children and siblings of citizens, and spouses "
        "and children of permanent residents.",
    ),
    ("Employment", "Workers and investors, together with their families."),
    ("Diversity lottery", "People who won the yearly diversity visa lottery."),
    (
        "Special immigrants",
        "Several small groups, including Afghan and Iraqi interpreters and "
        "others who worked for the U.S. government, returning residents and "
        "religious workers.",
    ),
]

app = Dash(__name__, title="VisaTracking")


# ---------- helpers that read the data ----------


@lru_cache
def find_months():
    """The first and last month in the data."""
    dates = data_manager.load_data("country")["date"]
    return dates.min(), dates.max()


def fiscal_year_of(date):
    """The fiscal year starts in October, so Oct-Dec belong to the next year."""
    return date.year + (date.month >= 10)


def fiscal_years():
    first, last = find_months()
    return list(range(fiscal_year_of(first), fiscal_year_of(last) + 1))


def default_year():
    """The newest fiscal year that has all twelve months."""
    last = find_months()[1]
    if last.month == 9:
        return fiscal_year_of(last)
    return fiscal_year_of(last) - 1


def year_months(fy):
    """First and last month of a fiscal year, cut off where the data ends."""
    first, last = find_months()
    start = max(pd.Timestamp(fy - 1, 10, 1), first)
    end = min(pd.Timestamp(fy, 9, 1), last)
    return start, end


def count_months(start, end):
    return (end.year - start.year) * 12 + end.month - start.month + 1


@lru_cache
def visa_class_codes():
    """{group name: list of visa class codes}, made from the lookup table."""
    path = data_manager.LOOKUP_FOLDER / "visa_classes.csv"
    lookup = pd.read_csv(path, keep_default_na=False)
    lookup = lookup[lookup["visa_type"] == "IV"]
    codes = {name: [] for name, _ in GROUPS}
    for row in lookup.itertuples():
        for name, start in GROUPS:
            if row.category.startswith(start):
                codes[name].append(row.code)
    return codes


@lru_cache
def code_names():
    """{visa class code: its name}, made from the lookup table."""
    path = data_manager.LOOKUP_FOLDER / "visa_classes.csv"
    lookup = pd.read_csv(path, keep_default_na=False)
    lookup = lookup[lookup["visa_type"] == "IV"]
    return lookup.set_index("code")["description"].to_dict()


@lru_cache
def top_codes(group, how_many):
    """The codes in a group with the most visas issued, biggest first."""
    data = data_manager.load_data("country")
    data = data[data["visa_class"].isin(visa_class_codes()[group])]
    totals = data.groupby("visa_class")["issuances"].sum()
    return list(totals.sort_values(ascending=False).index[:how_many])


@lru_cache
def country_names():
    names = data_manager.load_data("country")["name"].unique()
    return sorted(name for name in names if name not in NOT_COUNTRIES)


def biggest_countries(how_many):
    data = data_manager.load_data("country")
    data = data[~data["name"].isin(NOT_COUNTRIES)]
    totals = data.groupby("name")["issuances"].sum().sort_values(ascending=False)
    return list(totals.index[:how_many])


def get_table(places, group, start, end):
    """Ask the data manager for monthly numbers. places is "all" or a list."""
    classes = "all" if group == ALL_TYPES else visa_class_codes()[group]
    return data_manager.query("country", places, classes, start, end)


def place_list(place):
    return "all" if place == ALL_COUNTRIES else [place]


def show_notes(notes):
    """The general notes are always shown. Notes about single visa codes (they
    start like "SQ: ...") go in a section that is closed until someone opens it.
    """
    code_notes = [text for text in notes if re.match(r"[A-Z0-9]+: ", text)]
    general = [text for text in notes if text not in code_notes]
    shown = [html.Ul([html.Li(text) for text in general])]
    if code_notes:
        shown.append(
            html.Details(
                [
                    html.Summary(f"Notes about {len(code_notes)} specific visa codes"),
                    html.Ul([html.Li(text) for text in code_notes]),
                ]
            )
        )
    return shown


# ---------- the numbers and charts for each part of the page ----------


def hero_text(place, group, fy):
    """The big number, a sentence about it, and the change from last year."""
    start, end = year_months(fy)
    table, _ = get_table(place_list(place), group, start, end)
    total = table["issuances"].sum()

    who = "all countries" if place == ALL_COUNTRIES else place
    only = "" if group == ALL_TYPES else f", {group.lower()} only"
    months = count_months(start, end)
    partial = f" ({months} of 12 months so far)" if months < 12 else ""
    sentence = (
        f"immigrant visas issued to people from {who} in fiscal year {fy}, "
        f"{start:%b %Y} to {end:%b %Y}{partial}{only}."
    )

    # compare with the same months a year earlier
    before_start = start - pd.DateOffset(years=1)
    if before_start < find_months()[0]:
        return f"{total:,.0f}", sentence, "This is the first year in the data."
    before_table, _ = get_table(
        place_list(place), group, before_start, end - pd.DateOffset(years=1)
    )
    before = before_table["issuances"].sum()
    against = (
        f"FY{fy - 1}" if months == 12 else f"the same {months} months of FY{fy - 1}"
    )
    if before == 0:
        return f"{total:,.0f}", sentence, f"No visas were issued in {against}."
    change = (total - before) / before * 100
    arrow = "▲" if change >= 0 else "▼"
    more = "more" if change >= 0 else "fewer"
    delta = f"{arrow} {abs(change):.0f}% {more} than {against} ({before:,.0f})"
    return f"{total:,.0f}", sentence, delta


def shade_year(fig, fy):
    """Light band behind the selected fiscal year."""
    if len(fig.data) == 0:
        return fig
    start, end = year_months(fy)
    fig.add_vrect(
        x0=start,
        x1=end,
        fillcolor=COLORS[0],
        opacity=0.08,
        line_width=0,
        layer="below",
    )
    return fig


def time_chart(place, group, fy):
    """One line for the whole selection. Returns (figure, numbers, notes)."""
    first, last = find_months()
    table, notes = get_table(place_list(place), group, first, last)
    if table.empty:
        return message_figure("Nothing to plot for this selection."), None, notes
    line = table.groupby("period", as_index=False)["issuances"].sum(min_count=1)
    line["name"] = place
    line["visa_class"] = group
    fig, numbers = make_chart(line, "line", color_by="name")
    return shade_year(fig, fy), numbers, notes


def keep_slots(slots, places):
    """Each country keeps its color slot. New countries take a free slot."""
    slots = [name if name in places else None for name in slots]
    for name in places:
        if name not in slots and None in slots:
            slots[slots.index(None)] = name
    return slots


def compare_chart(places, group, fy, slots):
    """One line for each chosen country. Returns (figure, numbers)."""
    if not places:
        return message_figure("Choose a country above to see its line."), None
    first, last = find_months()
    table, _ = get_table(places, group, first, last)
    colors = {name: COLORS[i] for i, name in enumerate(slots) if name}
    fig, numbers = make_chart(table, "line", color_by="name", color_map=colors)
    return shade_year(fig, fy), numbers


def country_table(group, fy):
    """Every country for one fiscal year, with its share and the change."""
    start, end = year_months(fy)
    table, _ = get_table("all", group, start, end)
    now = table.groupby("name")["issuances"].sum()
    now = now[~now.index.isin(NOT_COUNTRIES)]

    rows = pd.DataFrame({"Country": now.index, "Visas issued": now.values})
    rows["Share %"] = (rows["Visas issued"] / now.sum() * 100).round(1)

    before_start = start - pd.DateOffset(years=1)
    if before_start >= find_months()[0]:
        old_table, _ = get_table(
            "all", group, before_start, end - pd.DateOffset(years=1)
        )
        old = old_table.groupby("name")["issuances"].sum()
        rows["Before"] = rows["Country"].map(old).fillna(0)
        rows["Change"] = rows["Visas issued"] - rows["Before"]
        # a percent change for a tiny country swings a lot (7 to 14 is +100%)
        big = rows["Before"] >= 100
        rows["Change %"] = (rows["Change"] / rows["Before"] * 100).round(0).where(big)
        rows = rows.drop(columns="Before")
    return rows[rows["Visas issued"] > 0]


# ---------- the layout ----------


def number_column(name, specifier):
    return {
        "name": name,
        "id": name,
        "type": "numeric",
        "format": {"specifier": specifier},
    }


def group_options():
    """The visa type menu. Each group has its biggest codes beside its name."""
    options = [{"label": ALL_TYPES, "value": ALL_TYPES}]
    for name, _ in GROUPS:
        codes = ", ".join(top_codes(name, 4))
        label = html.Span([name, html.Span(f"  {codes}, ...", className="codes")])
        options.append({"label": label, "value": name, "search": name})
    return options


def code_list(group):
    """Every code in a group with its name, in a section that opens."""
    names = code_names()
    rows = [
        html.Tr([html.Td(code, className="code"), html.Td(names[code])])
        for code in visa_class_codes()[group]
    ]
    return html.Details(
        [
            html.Summary(f"Show the {len(rows)} codes"),
            html.Table(html.Tbody(rows), className="codes-table"),
        ]
    )


def make_layout():
    first, last = find_months()
    countries = [ALL_COUNTRIES] + country_names()
    years = []
    for fy in fiscal_years():
        start, end = year_months(fy)
        so_far = " so far" if count_months(start, end) < 12 else ""
        label = f"FY{fy}{so_far} ({start:%b %Y} to {end:%b %Y})"
        years.append({"label": label, "value": fy})

    return html.Div(
        className="wrap",
        children=[
            html.P(
                [
                    html.B("VisaTracking "),
                    f"Immigrant visas issued by U.S. consulates, "
                    f"{first:%B %Y} to {last:%B %Y}",
                ],
                className="brand",
            ),
            html.Div(
                className="hero",
                children=[
                    html.P(id="hero-number", className="hero-number"),
                    html.P(id="hero-text", className="hero-text"),
                    html.P(id="hero-delta", className="hero-delta"),
                ],
            ),
            html.Div(
                className="filters",
                children=[
                    html.Div(
                        [
                            html.Label("Where from", htmlFor="place"),
                            dcc.Dropdown(
                                countries, ALL_COUNTRIES, id="place", clearable=False
                            ),
                        ],
                        className="field",
                    ),
                    html.Div(
                        [
                            html.Label("Visa type", htmlFor="group"),
                            dcc.Dropdown(
                                group_options(),
                                ALL_TYPES,
                                id="group",
                                clearable=False,
                            ),
                        ],
                        className="field",
                    ),
                    html.Div(
                        [
                            html.Label("Fiscal year", htmlFor="fy"),
                            dcc.Dropdown(
                                years, default_year(), id="fy", clearable=False
                            ),
                        ],
                        className="field wide",
                    ),
                ],
            ),
            html.Div(
                className="examples",
                children=[
                    html.Span("Try:"),
                    html.Button("Nepal in FY2024", id="ex-nepal", className="chip"),
                    html.Button(
                        "Afghan special immigrants", id="ex-afghan", className="chip"
                    ),
                    html.Button(
                        "Mexico, family preference", id="ex-mexico", className="chip"
                    ),
                ],
            ),
            dcc.Tabs(
                id="tabs",
                value="time",
                mobile_breakpoint=0,  # keep the tabs in one row on phones
                children=[
                    dcc.Tab(label="Over time", value="time"),
                    dcc.Tab(label="Compare", value="compare"),
                    dcc.Tab(label="Table", value="table"),
                ],
            ),
            html.Div(
                className="panel",
                children=[
                    html.Div(
                        id="panel-time",
                        children=[
                            html.H2("Visas issued each month", className="chart-title"),
                            html.P(id="time-note", className="chart-sub"),
                            dcc.Graph(
                                id="time-graph",
                                config={"displayModeBar": False},
                                style={"height": "420px"},
                            ),
                        ],
                    ),
                    html.Div(
                        id="panel-compare",
                        children=[
                            html.H2(
                                "How do countries compare over time?",
                                className="chart-title",
                            ),
                            html.P(id="compare-note", className="chart-sub"),
                            dcc.Dropdown(
                                country_names(),
                                biggest_countries(3),
                                id="compare",
                                multi=True,
                                placeholder="Add a country",
                            ),
                            dcc.Graph(
                                id="compare-graph",
                                config={"displayModeBar": False},
                                style={"height": "420px"},
                            ),
                        ],
                    ),
                    html.Div(
                        id="panel-table",
                        children=[
                            html.H2("Every country", className="chart-title"),
                            html.P(id="table-note", className="chart-sub"),
                            dcc.Input(
                                id="search",
                                type="search",
                                placeholder="Search countries",
                                className="search",
                            ),
                            dash_table.DataTable(
                                id="table",
                                sort_action="native",
                                sort_by=[
                                    {"column_id": "Visas issued", "direction": "desc"}
                                ],
                                style_table={"height": "420px", "overflowY": "auto"},
                                style_cell={
                                    "fontFamily": FONT,
                                    "fontSize": "14px",
                                    "padding": "7px 8px",
                                    "textAlign": "left",
                                    "minWidth": "110px",
                                    "width": "110px",
                                    "maxWidth": "110px",
                                },
                                style_cell_conditional=[
                                    {
                                        "if": {"column_id": "Country"},
                                        "minWidth": "260px",
                                        "width": "260px",
                                        "maxWidth": "260px",
                                    },
                                    {
                                        "if": {"column_type": "numeric"},
                                        "textAlign": "right",
                                    },
                                ],
                                style_header={"fontWeight": "600", "color": "#52514e"},
                            ),
                        ],
                    ),
                ],
            ),
            html.Div(
                className="after",
                children=[
                    html.Div(id="notes", className="notes"),
                    html.Div(
                        [
                            html.Button(
                                "Download CSV", id="download-button", className="btn"
                            ),
                            dcc.Download(id="download"),
                        ]
                    ),
                    html.Details(
                        [
                            html.Summary("What do the visa types mean?"),
                            html.Dl(
                                [
                                    item
                                    for name, text in GROUP_HELP
                                    for item in (
                                        html.Dt(name),
                                        html.Dd([text, code_list(name)]),
                                    )
                                ]
                            ),
                        ]
                    ),
                ],
            ),
            html.Footer(SOURCE),
            dcc.Store(id="slots", data=[None] * MAX_COMPARE),
        ],
    )


app.layout = make_layout


# ---------- what happens when someone clicks ----------


@app.callback(
    Output("place", "value"),
    Output("group", "value"),
    Output("fy", "value"),
    Input("ex-nepal", "n_clicks"),
    Input("ex-afghan", "n_clicks"),
    Input("ex-mexico", "n_clicks"),
    prevent_initial_call=True,
)
def use_example(*_):
    if ctx.triggered_id == "ex-nepal":
        return "Nepal", ALL_TYPES, 2024
    if ctx.triggered_id == "ex-afghan":
        return "Afghanistan", "Special immigrants", 2024
    return "Mexico", "Family preference", 2025


@app.callback(
    Output("compare", "value"),
    Input("place", "value"),
    State("compare", "value"),
    prevent_initial_call=True,
)
def add_place_to_compare(place, chosen):
    """Picking a country in Where from also adds it to the Compare tab."""
    if place == ALL_COUNTRIES or place in chosen:
        return no_update
    return chosen[: MAX_COMPARE - 1] + [place]


@app.callback(
    Output("hero-number", "children"),
    Output("hero-text", "children"),
    Output("hero-delta", "children"),
    Input("place", "value"),
    Input("group", "value"),
    Input("fy", "value"),
)
def update_hero(place, group, fy):
    return hero_text(place, group, fy)


@app.callback(
    Output("panel-time", "style"),
    Output("panel-compare", "style"),
    Output("panel-table", "style"),
    Input("tabs", "value"),
)
def show_tab(tab):
    hidden = {"display": "none"}
    return [{} if tab == name else hidden for name in ("time", "compare", "table")]


@app.callback(
    Output("time-graph", "figure"),
    Output("time-note", "children"),
    Output("notes", "children"),
    Input("place", "value"),
    Input("group", "value"),
    Input("fy", "value"),
)
def update_time(place, group, fy):
    fig, _, notes = time_chart(place, group, fy)
    kind = "All visa types" if group == ALL_TYPES else group
    who = "all countries" if place == ALL_COUNTRIES else place
    note = f"{kind}, {who}. The shaded band is FY{fy}."
    return fig, note, show_notes(notes)


@app.callback(
    Output("compare-graph", "figure"),
    Output("compare-note", "children"),
    Output("slots", "data"),
    Input("compare", "value"),
    Input("group", "value"),
    Input("fy", "value"),
    State("slots", "data"),
)
def update_compare(chosen, group, fy, slots):
    places = chosen[:MAX_COMPARE]
    slots = keep_slots(slots, places)
    fig, _ = compare_chart(places, group, fy, slots)
    kind = "All visa types" if group == ALL_TYPES else group
    note = f"{kind}. The shaded band is FY{fy}. Choose up to {MAX_COMPARE} countries."
    if len(chosen) > MAX_COMPARE:
        note += f" Only the first {MAX_COMPARE} are shown."
    return fig, note, slots


@app.callback(
    Output("table", "data"),
    Output("table", "columns"),
    Output("table", "style_data_conditional"),
    Output("table-note", "children"),
    Input("place", "value"),
    Input("group", "value"),
    Input("fy", "value"),
    Input("search", "value"),
)
def update_table(place, group, fy, search):
    rows = country_table(group, fy)
    if search:
        rows = rows[rows["Country"].str.contains(search, case=False, regex=False)]
    formats = {
        "Visas issued": ",",
        "Share %": ".1f",
        "Change": "+,",
        "Change %": "+.0f",
    }
    columns = [{"name": "Country", "id": "Country"}]
    columns += [number_column(name, formats[name]) for name in rows.columns[1:]]
    highlight = [
        {
            "if": {"filter_query": '{Country} = "' + place + '"'},
            "fontWeight": "600",
            "borderLeft": "3px solid " + COLORS[0],
        }
    ]
    note = f"FY{fy}. Click a column title to sort."
    if "Change" in rows.columns:
        note += " Change is against the same months a year earlier."
        note += " A percent is only shown when that year had 100 or more visas."
    return rows.to_dict("records"), columns, highlight, note


@app.callback(
    Output("download", "data"),
    Input("download-button", "n_clicks"),
    State("tabs", "value"),
    State("place", "value"),
    State("group", "value"),
    State("fy", "value"),
    State("compare", "value"),
    State("slots", "data"),
    prevent_initial_call=True,
)
def download_csv(_, tab, place, group, fy, chosen, slots):
    """Send the numbers behind whatever tab is showing."""
    if tab == "table":
        numbers = country_table(group, fy)
    elif tab == "compare":
        numbers = compare_chart(chosen[:MAX_COMPARE], group, fy, slots)[1]
        numbers = None if numbers is None else numbers.reset_index()
    else:
        numbers = time_chart(place, group, fy)[1]
        numbers = None if numbers is None else numbers.reset_index()
    if numbers is None:
        return no_update
    # 39024.0 should be written as 39024
    numbers = numbers.convert_dtypes()
    return dcc.send_data_frame(numbers.to_csv, "visatracking.csv", index=False)


if __name__ == "__main__":
    app.run()
