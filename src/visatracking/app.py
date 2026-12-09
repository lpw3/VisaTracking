"""The VisaTracking web app.

Run it from the repository root with:  python -m visatracking.app
Then open http://127.0.0.1:8050 in a browser.

The page has a big number for the selection, three filters (where from, visa
type, fiscal year) and three tabs: Over time, Compare and Table.
"""

import re
from functools import lru_cache

import pandas as pd
from dash import Dash, Input, Output, State, dash_table, dcc, html, no_update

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

MAX_FORMS = 5
DEFAULT_FORMS = ["I-130", "I-485", "I-140"]
# for each thing to show about a form: menu label, y axis title, how it shows on hover
FORM_MEASURE_INFO = {
    "backlog": ("Forms still waiting (backlog)", "Forms waiting", ",.0f"),
    "months": ("Median processing time (months)", "Median months", ",.1f"),
    "approval_rate": ("Approval rate (%)", "Approval rate (%)", ",.1f"),
    "received": ("Forms received", "Forms received", ",.0f"),
    "approved": ("Forms approved", "Forms approved", ",.0f"),
    "denied": ("Forms denied", "Forms denied", ",.0f"),
    "completed": ("Forms completed", "Forms completed", ",.0f"),
}

# the menu groups, and the start of the lookup category that goes in each one
GROUPS = [
    ("Immediate relatives", "Immediate"),
    ("Family preference", "Family"),
    ("Employment", "Employment"),
    ("Diversity lottery", "Diversity"),
    ("Special immigrants", "Special"),
]
# every code that is not in one of the groups above
OTHER = "Other"
GROUP_NAMES = [name for name, _ in GROUPS] + [OTHER]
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
    (
        OTHER,
        "A few small codes that are not in a group above, such as Vietnam "
        "Amerasian immigrants. Some are not in our lookup table yet, so they "
        "have no name. They are counted here so the groups add up to all visa types.",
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


def year_cuts(fy):
    """Are the first or the last months of a fiscal year missing from the data?

    Returns (starts_late, ends_early). The data starts in January 2021, so
    FY2021 starts late. The newest year ends early because it is still going.
    """
    start, end = year_months(fy)
    return start > pd.Timestamp(fy - 1, 10, 1), end < pd.Timestamp(fy, 9, 1)


@lru_cache
def read_lookup():
    """The immigrant visa classes from the lookup table."""
    path = data_manager.LOOKUP_FOLDER / "visa_classes.csv"
    lookup = pd.read_csv(path, keep_default_na=False)
    return lookup[lookup["visa_type"] == "IV"]


@lru_cache
def visa_class_codes():
    """{name: list of visa class codes}.

    The names are the groups (Employment), the categories inside them
    (Employment 1st Preference (Priority Workers)) and the single codes (IR1).
    """
    codes = {name: [] for name in GROUP_NAMES}
    for row in read_lookup().itertuples():
        codes.setdefault(row.category, []).append(row.code)
        codes[row.code] = [row.code]
        for name, start in GROUPS:
            if row.category.startswith(start):
                codes[name].append(row.code)

    # the codes in the data that no group has, so the groups add up to everything
    taken = {code for name, _ in GROUPS for code in codes[name]}
    codes[OTHER] = sorted(codes_in_data() - taken)
    for code in codes[OTHER]:
        codes[code] = [code]
    return codes


@lru_cache
def code_names():
    """{visa class code: its name}, made from the lookup table."""
    return read_lookup().set_index("code")["description"].to_dict()


def code_name(code):
    return code_names().get(code, "(no name available)")


@lru_cache
def codes_in_data():
    """The visa class codes that really show up in the data."""
    return set(data_manager.load_data("country")["visa_class"])


@lru_cache
def categories_in(group):
    """The categories inside a group, as the lookup table names them.

    Only categories that have some data are listed.
    """
    if group == OTHER:
        return []
    start = dict(GROUPS)[group]
    found = []
    for category in sorted(read_lookup()["category"].unique()):
        codes = visa_class_codes()[category]
        if category.startswith(start) and codes_in_data().intersection(codes):
            found.append(category)
    return found


@lru_cache
def top_codes(visa, how_many):
    """The codes in a group or category with the most visas issued, biggest first."""
    data = data_manager.load_data("country")
    data = data[data["visa_class"].isin(visa_class_codes()[visa])]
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


def get_table(places, visa, start, end):
    """Ask the data manager for monthly numbers. places is "all" or a list."""
    classes = "all" if visa == ALL_TYPES else visa_class_codes()[visa]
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


def hero_text(place, visa, fy):
    """The big number, a sentence about it, and the change from last year."""
    start, end = year_months(fy)
    table, _ = get_table(place_list(place), visa, start, end)
    total = table["issuances"].sum()

    who = "all countries" if place == ALL_COUNTRIES else place
    only = "" if visa == ALL_TYPES else f", {visa} only"
    months = count_months(start, end)
    starts_late, ends_early = year_cuts(fy)
    if ends_early:
        partial = f" ({months} of 12 months so far)"
    elif starts_late:
        first = find_months()[0]
        partial = f" ({months} of 12 months, our data starts in {first:%B %Y})"
    else:
        partial = ""
    sentence = (
        f"immigrant visas issued to people from {who} in fiscal year {fy}, "
        f"{start:%b %Y} to {end:%b %Y}{partial}{only}."
    )

    # compare with the same months a year earlier
    before_start = start - pd.DateOffset(years=1)
    if before_start < find_months()[0]:
        if fy - 1 in fiscal_years():
            text = (
                f"FY{fy - 1} is missing its first months in our data, "
                "so there is nothing fair to compare with."
            )
        else:
            text = "This is the first year in the data."
        return f"{total:,.0f}", sentence, text
    before_table, _ = get_table(
        place_list(place), visa, before_start, end - pd.DateOffset(years=1)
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


def time_chart(place, visa, fy):
    """One line for the whole selection. Returns (figure, numbers, notes)."""
    first, last = find_months()
    table, notes = get_table(place_list(place), visa, first, last)
    if table.empty:
        return message_figure("Nothing to plot for this selection."), None, notes
    line = table.groupby("period", as_index=False)["issuances"].sum(min_count=1)
    line["name"] = place
    line["visa_class"] = visa
    fig, numbers = make_chart(line, "line", color_by="name")
    return shade_year(fig, fy), numbers, notes


def keep_slots(slots, places):
    """Each country keeps its color slot. New countries take a free slot."""
    slots = [name if name in places else None for name in slots]
    for name in places:
        if name not in slots and None in slots:
            slots[slots.index(None)] = name
    return slots


def compare_chart(places, visa, fy, slots):
    """One line for each chosen country. Returns (figure, numbers)."""
    if not places:
        return message_figure("Choose a country above to see its line."), None
    first, last = find_months()
    table, _ = get_table(places, visa, first, last)
    colors = {name: COLORS[i] for i, name in enumerate(slots) if name}
    fig, numbers = make_chart(table, "line", color_by="name", color_map=colors)
    return shade_year(fig, fy), numbers


def country_table(visa, fy):
    """Every country for one fiscal year, with its share and the change."""
    start, end = year_months(fy)
    table, _ = get_table("all", visa, start, end)
    now = table.groupby("name")["issuances"].sum()
    now = now[~now.index.isin(NOT_COUNTRIES)]

    rows = pd.DataFrame({"Country": now.index, "Visas issued": now.values})
    rows["Share %"] = (rows["Visas issued"] / now.sum() * 100).round(1)

    before_start = start - pd.DateOffset(years=1)
    if before_start >= find_months()[0]:
        old_table, _ = get_table(
            "all", visa, before_start, end - pd.DateOffset(years=1)
        )
        old = old_table.groupby("name")["issuances"].sum()
        rows["Before"] = rows["Country"].map(old).fillna(0)
        rows["Change"] = rows["Visas issued"] - rows["Before"]
        # a percent change for a tiny country swings a lot (7 to 14 is +100%)
        big = rows["Before"] >= 100
        rows["Change %"] = (rows["Change"] / rows["Before"] * 100).round(0).where(big)
        rows = rows.drop(columns="Before")
    return rows[rows["Visas issued"] > 0]


@lru_cache
def forms_quarters():
    """The first and last quarter in the USCIS file, like "FY2021 Q2"."""
    forms = data_manager.load_forms().sort_values("date")
    return forms["quarter"].iloc[0], forms["quarter"].iloc[-1]


@lru_cache
def form_menu():
    """The menu for choosing forms, with the title of each form beside its number."""
    return [
        {"label": menu_label(name, title), "value": name, "search": f"{name} {title}"}
        for name, title in data_manager.form_choices()
    ]


def forms_chart(series, measure, slots):
    """One line for each chosen form. Returns (figure, numbers, notes)."""
    if not series:
        return message_figure("Choose a form above to see its line."), None, []
    table, notes = data_manager.query_forms(series, measure)
    if table.empty:
        return message_figure("Nothing to plot for this selection."), None, notes

    # make_chart wants the visa column names
    table = table.rename(columns={"value": "issuances"})
    table["visa_class"] = measure
    colors = {name: COLORS[i] for i, name in enumerate(slots) if name}
    _, y_title, number_format = FORM_MEASURE_INFO[measure]
    fig, numbers = make_chart(
        table,
        "line",
        color_by="name",
        color_map=colors,
        y_title=y_title,
        number_format=number_format,
    )
    return fig, numbers, notes


def forms_table(numbers, measure):
    """The numbers behind the forms chart for the table, newest quarter first."""
    numbers = numbers.sort_index(ascending=False).reset_index()
    numbers = numbers.rename(columns={"period": "Quarter"})
    specifier = FORM_MEASURE_INFO[measure][2]
    columns = [{"name": "Quarter", "id": "Quarter"}]
    columns += [number_column(name, specifier) for name in numbers.columns[1:]]
    return numbers.to_dict("records"), columns


def brand_text(tab):
    """The line at the top. It says what the page is showing."""
    first, last = find_months()
    if tab == "forms":
        start, end = forms_quarters()
        text = (
            "USCIS forms received, approved, denied and waiting, by fiscal "
            f"quarter, {start} to {end}"
        )
    else:
        text = (
            f"Immigrant visas issued by U.S. consulates, {first:%B %Y} to {last:%B %Y}"
        )
    return [html.B("VisaTracking "), text]


def uscis_source():
    start, end = forms_quarters()
    return (
        "Source: U.S. Citizenship and Immigration Services, the quarterly All "
        f"Forms reports, {start} to {end}. USCIS counts forms, not people. "
        "The numbers may be revised later."
    )


# ---------- the layout ----------


def number_column(name, specifier):
    return {
        "name": name,
        "id": name,
        "type": "numeric",
        "format": {"specifier": specifier},
    }


def codes_hint(visa, how_many=4):
    """The biggest codes of a group or category, to show beside its name."""
    hint = ", ".join(top_codes(visa, how_many))
    if len(visa_class_codes()[visa]) > how_many:
        hint += ", ..."
    return hint


def menu_label(name, hint):
    return html.Span([name, html.Span("  " + hint, className="codes")])


def group_options():
    """The visa type menu. Each group has its biggest codes beside its name."""
    options = [{"label": ALL_TYPES, "value": ALL_TYPES}]
    for name in GROUP_NAMES:
        label = menu_label(name, codes_hint(name))
        options.append({"label": label, "value": name, "search": name})
    return options


def category_options(group):
    """The menu for narrowing down a group.

    A group with several categories (Employment, Family) lists them. A group
    with only one (Immediate relatives) lists its visa codes instead.
    """
    options = [{"label": f"All {group.lower()}", "value": group}]
    categories = categories_in(group)
    if len(categories) > 1:
        first_word = categories[0].split(" ")[0]
        for category in categories:
            # "Employment 1st Preference" is shown as "1st Preference"
            name = category.removeprefix(first_word + " ")
            label = menu_label(name, codes_hint(category))
            options.append({"label": label, "value": category, "search": name})
        return options

    for code in visa_class_codes()[group]:
        if code in codes_in_data():
            label = menu_label(code, code_name(code))
            options.append(
                {"label": label, "value": code, "search": f"{code} {code_name(code)}"}
            )
    return options if len(options) > 2 else options[:1]


def code_list(group):
    """Every code in a group with its name, in a section that opens."""
    rows = [
        html.Tr([html.Td(code, className="code"), html.Td(code_name(code))])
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
        so_far = " so far" if year_cuts(fy)[1] else ""
        label = f"FY{fy}{so_far} ({start:%b %Y} to {end:%b %Y})"
        years.append({"label": label, "value": fy})

    return html.Div(
        className="wrap",
        children=[
            html.P(brand_text("time"), id="brand", className="brand"),
            html.Div(
                id="visa-top",
                className="visa-top",
                children=[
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
                                        countries,
                                        ALL_COUNTRIES,
                                        id="place",
                                        clearable=False,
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
                                    html.Label("Within this type", htmlFor="category"),
                                    dcc.Dropdown(
                                        [{"label": ALL_TYPES, "value": ALL_TYPES}],
                                        ALL_TYPES,
                                        id="category",
                                        clearable=False,
                                        disabled=True,
                                    ),
                                ],
                                className="field wide",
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
                    dcc.Tab(label="USCIS forms", value="forms"),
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
                        id="panel-forms",
                        children=[
                            html.H2(
                                "How is USCIS handling each form?",
                                className="chart-title",
                            ),
                            html.P(id="forms-note", className="chart-sub"),
                            html.Div(
                                className="filters",
                                children=[
                                    html.Div(
                                        [
                                            html.Label("Forms", htmlFor="forms"),
                                            dcc.Dropdown(
                                                form_menu(),
                                                [
                                                    name
                                                    for name in DEFAULT_FORMS
                                                    if name
                                                    in [o["value"] for o in form_menu()]
                                                ],
                                                id="forms",
                                                multi=True,
                                                placeholder="Add a form",
                                            ),
                                        ],
                                        className="field wide",
                                    ),
                                    html.Div(
                                        [
                                            html.Label(
                                                "What to show", htmlFor="measure"
                                            ),
                                            dcc.Dropdown(
                                                [
                                                    {"label": info[0], "value": key}
                                                    for key, info in FORM_MEASURE_INFO.items()
                                                ],
                                                "backlog",
                                                id="measure",
                                                clearable=False,
                                            ),
                                        ],
                                        className="field wide",
                                    ),
                                ],
                            ),
                            dcc.Graph(
                                id="forms-graph",
                                config={"displayModeBar": False},
                                style={"height": "420px"},
                            ),
                            html.Div(id="forms-notes", className="notes"),
                            html.H3("The numbers", className="table-title"),
                            dash_table.DataTable(
                                id="forms-table",
                                style_table={"height": "320px", "overflowY": "auto"},
                                style_cell={
                                    "fontFamily": FONT,
                                    "fontSize": "14px",
                                    "padding": "7px 8px",
                                    "textAlign": "left",
                                    "minWidth": "120px",
                                },
                                style_cell_conditional=[
                                    {
                                        "if": {"column_type": "numeric"},
                                        "textAlign": "right",
                                    }
                                ],
                                style_header={"fontWeight": "600", "color": "#52514e"},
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
                        id="visa-help",
                        children=[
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
                        ],
                    ),
                ],
            ),
            html.Footer(SOURCE, id="footer"),
            dcc.Store(id="slots", data=[None] * MAX_COMPARE),
            dcc.Store(id="form-slots", data=[None] * MAX_FORMS),
        ],
    )


app.layout = make_layout


# ---------- what happens when someone clicks ----------


@app.callback(
    Output("category", "options"),
    Output("category", "value"),
    Output("category", "disabled"),
    Input("group", "value"),
)
def update_categories(group):
    """When the visa type changes, fill the second menu to match."""
    if group == ALL_TYPES:
        return [{"label": ALL_TYPES, "value": ALL_TYPES}], ALL_TYPES, True
    options = category_options(group)
    return options, group, len(options) == 1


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
    Input("category", "value"),
    Input("fy", "value"),
)
def update_hero(place, visa, fy):
    return hero_text(place, visa, fy)


@app.callback(
    Output("panel-time", "style"),
    Output("panel-compare", "style"),
    Output("panel-table", "style"),
    Output("panel-forms", "style"),
    Output("visa-top", "style"),
    Output("notes", "style"),
    Output("visa-help", "style"),
    Output("brand", "children"),
    Output("footer", "children"),
    Input("tabs", "value"),
)
def show_tab(tab):
    """Show one panel. The USCIS tab hides what only belongs to the visas."""
    hidden = {"display": "none"}
    panels = [
        {} if tab == name else hidden for name in ("time", "compare", "table", "forms")
    ]
    visa_only = hidden if tab == "forms" else {}
    source = uscis_source() if tab == "forms" else SOURCE
    return panels + [visa_only, visa_only, visa_only, brand_text(tab), source]


@app.callback(
    Output("forms-graph", "figure"),
    Output("forms-note", "children"),
    Output("forms-notes", "children"),
    Output("forms-table", "data"),
    Output("forms-table", "columns"),
    Output("form-slots", "data"),
    Input("forms", "value"),
    Input("measure", "value"),
    State("form-slots", "data"),
)
def update_forms(chosen, measure, slots):
    chosen = chosen or []
    series = chosen[:MAX_FORMS]
    slots = keep_slots(slots, series)
    fig, numbers, notes = forms_chart(series, measure, slots)

    label = FORM_MEASURE_INFO[measure][0]
    note = f"{label}, by fiscal quarter. Choose up to {MAX_FORMS} forms, or one type of a form."
    if len(chosen) > MAX_FORMS:
        note += f" Only the first {MAX_FORMS} are shown."
    data, columns = ([], []) if numbers is None else forms_table(numbers, measure)
    return fig, note, html.Ul([html.Li(text) for text in notes]), data, columns, slots


@app.callback(
    Output("time-graph", "figure"),
    Output("time-note", "children"),
    Output("notes", "children"),
    Input("place", "value"),
    Input("category", "value"),
    Input("fy", "value"),
)
def update_time(place, visa, fy):
    fig, _, notes = time_chart(place, visa, fy)
    kind = "All visa types" if visa == ALL_TYPES else visa
    who = "all countries" if place == ALL_COUNTRIES else place
    note = f"{kind}, {who}. The shaded band is FY{fy}."
    return fig, note, show_notes(notes)


@app.callback(
    Output("compare-graph", "figure"),
    Output("compare-note", "children"),
    Output("slots", "data"),
    Input("compare", "value"),
    Input("category", "value"),
    Input("fy", "value"),
    State("slots", "data"),
)
def update_compare(chosen, visa, fy, slots):
    places = chosen[:MAX_COMPARE]
    slots = keep_slots(slots, places)
    fig, _ = compare_chart(places, visa, fy, slots)
    kind = "All visa types" if visa == ALL_TYPES else visa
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
    Input("category", "value"),
    Input("fy", "value"),
    Input("search", "value"),
)
def update_table(place, visa, fy, search):
    rows = country_table(visa, fy)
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
    elif fy - 1 in fiscal_years():
        note += f" There is no Change column because FY{fy - 1} is missing its first months in our data."
    return rows.to_dict("records"), columns, highlight, note


@app.callback(
    Output("download", "data"),
    Input("download-button", "n_clicks"),
    State("tabs", "value"),
    State("place", "value"),
    State("category", "value"),
    State("fy", "value"),
    State("compare", "value"),
    State("slots", "data"),
    State("forms", "value"),
    State("measure", "value"),
    State("form-slots", "data"),
    prevent_initial_call=True,
)
def download_csv(_, tab, place, visa, fy, chosen, slots, forms, measure, form_slots):
    """Send the numbers behind whatever tab is showing."""
    if tab == "table":
        numbers = country_table(visa, fy)
    elif tab == "forms":
        numbers = forms_chart((forms or [])[:MAX_FORMS], measure, form_slots)[1]
        numbers = None if numbers is None else numbers.reset_index()
        if measure == "approval_rate" and numbers is not None:
            numbers = numbers.round(1)  # not 85.96324790767791
    elif tab == "compare":
        numbers = compare_chart(chosen[:MAX_COMPARE], visa, fy, slots)[1]
        numbers = None if numbers is None else numbers.reset_index()
    else:
        numbers = time_chart(place, visa, fy)[1]
        numbers = None if numbers is None else numbers.reset_index()
    if numbers is None:
        return no_update
    # 39024.0 should be written as 39024
    numbers = numbers.convert_dtypes()
    return dcc.send_data_frame(numbers.to_csv, "visatracking.csv", index=False)


if __name__ == "__main__":
    app.run()
