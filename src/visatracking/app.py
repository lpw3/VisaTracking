"""The VisaTracking web app.

A Dash app for exploring U.S. immigrant visa issuances (from State Department monthly reports) and USCIS form processing data (quarterly All Forms reports).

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
    """Find the first and last month in the visa issuance data.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    tuple of pandas.Timestamp
        ``(first, last)``, the first day of the earliest and latest month in
        the country-level issuance data.
    """
    dates = data_manager.load_data("country")["date"]
    return dates.min(), dates.max()


def fiscal_year_of(date):
    """Finds the U.S. fiscal year of a date (the fiscal year starts in October, so Oct-Dec belong to the next year).
 
    Parameters
    ----------
    date : pandas.Timestamp or datetime.date
        The date to classify.
 
    Returns
    -------
    int
        The fiscal year, for example 2024 for 2023-10-01 or 2024-09-30.
    """
    return date.year + (date.month >= 10)


def fiscal_years():
    """List every fiscal year that has at least one month of data.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    list of int
        Fiscal years in order, from the year of the first month in the data
        to the year of the last month.
    """
    first, last = find_months()
    return list(range(fiscal_year_of(first), fiscal_year_of(last) + 1))


def default_year():
    """Chooses the fiscal year the app shows first (the newest year with all twelve months).
 
    Parameters
    ----------
    None
 
    Returns
    -------
    int
        The newest fiscal year that has all twelve months in the data. If the
        data ends in September, that is the year of the last month; otherwise
        it is the year before.
    """
    last = find_months()[1]
    if last.month == 9:
        return fiscal_year_of(last)
    return fiscal_year_of(last) - 1


def year_months(fy):
    """Return the first and last month of a fiscal year that are in the data, cutting off where the data ends.
 
    Parameters
    ----------
    fy : int
        The fiscal year, for example 2024 (October 2023 to September 2024).
 
    Returns
    -------
    tuple of pandas.Timestamp
        ``(start, end)``, the first days of the first and last months. They are
        cut off where the data starts or ends, so a partial year returns fewer
        than twelve months.
    """
    first, last = find_months()
    start = max(pd.Timestamp(fy - 1, 10, 1), first)
    end = min(pd.Timestamp(fy, 9, 1), last)
    return start, end


def count_months(start, end):
    """Count the months from ``start`` to ``end``, both included.
 
    Parameters
    ----------
    start : pandas.Timestamp
        The first month.
    end : pandas.Timestamp
        The last month. It should not be before ``start``.
 
    Returns
    -------
    int
        The number of calendar months in the range, for example 12 for
        October 2023 to September 2024.
    """
    return (end.year - start.year) * 12 + end.month - start.month + 1


def year_cuts(fy):
    """Check whether a fiscal year is missing the first or last months.
 
    Parameters
    ----------
    fy : int
        The fiscal year to check.
 
    Returns
    -------
    tuple of bool
        ``(starts_late, ends_early)``. ``starts_late`` is True if October of the
        year is not in the data, and ``ends_early`` is True if September is not.
    """
    start, end = year_months(fy)
    return start > pd.Timestamp(fy - 1, 10, 1), end < pd.Timestamp(fy, 9, 1)


@lru_cache
def read_lookup():
    """Read the immigrant visa classes from the lookup table.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    pandas.DataFrame
        The rows of ``data/lookups/visa_classes.csv`` whose ``visa_type`` is
        ``"IV"``, with columns including ``code``, ``category`` and
        ``description``.
    """
    path = data_manager.LOOKUP_FOLDER / "visa_classes.csv"
    lookup = pd.read_csv(path, keep_default_na=False)
    return lookup[lookup["visa_type"] == "IV"]


@lru_cache
def visa_class_codes():
    """Map every visa type menu choice (group, category or single code) to its codes.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    dict of str to list of str
        ``{name: list of visa class codes}``. A single code maps to a list
        containing just itself.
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
    """Map each visa class code to its name from the lookup table.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    dict of str to str
        ``{visa class code: description}``, for example
        ``{"IR1": "Spouse of a U.S. citizen"}``.
    """
    return read_lookup().set_index("code")["description"].to_dict()


def code_name(code):
    """Return the name of one visa class code.
 
    Parameters
    ----------
    code : str
        A visa class code, for example ``"IR1"``.
 
    Returns
    -------
    str
        The description from the lookup table, or ``"(no name available)"``
        if the code is not in it.
    """
    return code_names().get(code, "(no name available)")


@lru_cache
def codes_in_data():
    """Find the visa class codes that actually appear in the data.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    set of str
        Every distinct value of ``visa_class`` in the country-level data.
    """
    return set(data_manager.load_data("country")["visa_class"])


@lru_cache
def categories_in(group):
    """List the lookup categories inside a menu group that have data.
 
    Parameters
    ----------
    group : str
        One of the names in ``GROUP_NAMES``, for example ``"Employment"``.
 
    Returns
    -------
    list of str
        Category names in alphabetical order, keeping only categories with at
        least one code in the data. The "Other" group has no categories, so it
        returns an empty list.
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
    """Find the codes in a group or category with the most visas issued.
 
    Parameters
    ----------
    visa : str
        A key of ``visa_class_codes()``: a group, a category or a single code.
    how_many : int
        The most codes to return.
 
    Returns
    -------
    list of str
        Up to ``how_many`` visa class codes, ordered from the most visas issued
        over the whole data to the fewest.
    """
    data = data_manager.load_data("country")
    data = data[data["visa_class"].isin(visa_class_codes()[visa])]
    totals = data.groupby("visa_class")["issuances"].sum()
    return list(totals.sort_values(ascending=False).index[:how_many])


@lru_cache
def country_names():
    """List the countries in the data for the "Where from" menu.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    list of str
        Every country name in alphabetical order, leaving out entries in
        ``NOT_COUNTRIES`` (such as "No Nationality"), which are not countries.
    """
    names = data_manager.load_data("country")["name"].unique()
    return sorted(name for name in names if name not in NOT_COUNTRIES)


def biggest_countries(how_many):
    """Find the countries with the most visas issued over the whole data.
 
    Parameters
    ----------
    how_many : int
        The most countries to return.
 
    Returns
    -------
    list of str
        Up to ``how_many`` country names, biggest first, leaving out entries
        in ``NOT_COUNTRIES``.
    """
    data = data_manager.load_data("country")
    data = data[~data["name"].isin(NOT_COUNTRIES)]
    totals = data.groupby("name")["issuances"].sum().sort_values(ascending=False)
    return list(totals.index[:how_many])


def get_table(places, visa, start, end):
    """Ask the data manager for monthly issuances for a selection.
 
    Parameters
    ----------
    places : str or list of str
        ``"all"`` for every country, or a list of country names.
    visa : str
        ``ALL_TYPES``, or a key of ``visa_class_codes()`` (a group, a category
        or a single code).
    start : pandas.Timestamp or str
        The first month, included.
    end : pandas.Timestamp or str
        The last month, included.
 
    Returns
    -------
    table : pandas.DataFrame
        Monthly issuances with the columns ``period``, ``name``, ``visa_class``
        and ``issuances``, as returned by ``data_manager.query``.
    notes : list of str
        Notes about the selection to show with the numbers.
 
    Raises
    ------
    ValueError
        If ``data_manager.query`` does not recognize a filter value.
    """
    classes = "all" if visa == ALL_TYPES else visa_class_codes()[visa]
    return data_manager.query("country", places, classes, start, end)


def place_list(place):
    """Turn the "Where from" menu value into the form the data manager wants.
 
    Parameters
    ----------
    place : str
        ``ALL_COUNTRIES`` or a single country name.
 
    Returns
    -------
    str or list of str
        ``"all"`` for ``ALL_COUNTRIES``, otherwise ``[place]``.
    """
    return "all" if place == ALL_COUNTRIES else [place]


def show_notes(notes):
    """Create the notes section, with notes about single visa codes in a closed section.
 
    Parameters
    ----------
    notes : list of str
        Notes returned by the data manager.
 
    Returns
    -------
    list of dash.html components
        An ``html.Ul`` of the general notes, followed by an ``html.Details``
        with the code notes if there are any.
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
    """Make the headline number and the text around it.
 
    Parameters
    ----------
    place : str
        ``ALL_COUNTRIES`` or a single country name.
    visa : str
        ``ALL_TYPES``, or a key of ``visa_class_codes()``.
    fy : int
        The selected fiscal year.
 
    Returns
    -------
    number : str
        The total visas issued for the selection, with thousands separators.
    sentence : str
        A sentence describing what the number counts, including a note when
        the year is missing months.
    delta : str
        The percent change from the same months a year earlier, or an
        explanation of why there is nothing fair to compare with.
    """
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
    """Add a light band behind the selected fiscal year to a time chart, in place.
 
    Parameters
    ----------
    fig : plotly.graph_objects.Figure
        A chart with dates on the x axis.
    fy : int
        The fiscal year to shade.
 
    Returns
    -------
    plotly.graph_objects.Figure
        The same figure. If it has no traces it is returned unchanged.
    """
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
    """Make the "Over time" chart: one line for the whole selection.
 
    Parameters
    ----------
    place : str
        ``ALL_COUNTRIES`` or a single country name.
    visa : str
        ``ALL_TYPES``, or a key of ``visa_class_codes()``.
    fy : int
        The fiscal year to shade on the chart.
 
    Returns
    -------
    fig : plotly.graph_objects.Figure
        A line chart of monthly issuances over all the data, or a message
        figure if nothing matches.
    numbers : pandas.DataFrame or None
        The numbers behind the chart, or None if there is nothing to plot.
    notes : list of str
        Notes from the data manager about the selection.
    """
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
    """Give each chosen item a color slot it keeps while it stays chosen.
 
    Parameters
    ----------
    slots : list of str or None
        The current slots, one per color. None marks a free slot.
    places : list of str
        The items chosen now (countries or forms).
 
    Returns
    -------
    list of str or None
        The updated slots, the same length as ``slots``. Items that no longer
        fit are left out.
    """
    slots = [name if name in places else None for name in slots]
    for name in places:
        if name not in slots and None in slots:
            slots[slots.index(None)] = name
    return slots


def compare_chart(places, visa, fy, slots):
    """Make the "Compare" chart: one line for each chosen country.
 
    Parameters
    ----------
    places : list of str
        The country names to compare. May be empty.
    visa : str
        ``ALL_TYPES``, or a key of ``visa_class_codes()``.
    fy : int
        The fiscal year to shade on the chart.
    slots : list of str or None
        Color slots from ``keep_slots``. A country's index in this list picks
        its color from ``COLORS``.
 
    Returns
    -------
    fig : plotly.graph_objects.Figure
        A line chart of monthly issuances, or a message figure asking the user
        to choose a country.
    numbers : pandas.DataFrame or None
        The numbers behind the chart, or None if no country is chosen.
    """
    if not places:
        return message_figure("Choose a country above to see its line."), None
    first, last = find_months()
    table, _ = get_table(places, visa, first, last)
    colors = {name: COLORS[i] for i, name in enumerate(slots) if name}
    fig, numbers = make_chart(table, "line", color_by="name", color_map=colors)
    return shade_year(fig, fy), numbers


def country_table(visa, fy):
    """Make the "Table" tab: every country for one fiscal year.
 
    Parameters
    ----------
    visa : str
        ``ALL_TYPES``, or a key of ``visa_class_codes()``.
    fy : int
        The fiscal year to tabulate.
 
    Returns
    -------
    pandas.DataFrame
        One row per country with at least one visa, with the columns
        ``Country``, ``Visas issued`` and ``Share %``. If the same months a
        year earlier are in the data, it also has ``Change`` and ``Change %``.
        ``Change %`` is missing (NaN) when the earlier year had fewer than 100
        visas, because small counts give misleading percentages.
    """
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
    """Find the first and last quarter in the USCIS forms data.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    tuple of str
        ``(first, last)``, quarter labels like ``"FY2021 Q2"``.
    """
    forms = data_manager.load_forms().sort_values("date")
    return forms["quarter"].iloc[0], forms["quarter"].iloc[-1]


@lru_cache
def form_menu():
    """Create the options for the USCIS form menu.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    list of dict
        One option per form or form type from ``data_manager.form_choices``,
        each with ``label`` (the form number with its title beside it),
        ``value`` (the form number) and ``search`` (text the menu searches).
    """
    return [
        {"label": menu_label(name, title), "value": name, "search": f"{name} {title}"}
        for name, title in data_manager.form_choices()
    ]


def forms_chart(series, measure, slots):
    """Make the "USCIS forms" chart: one line for each chosen form.
 
    Parameters
    ----------
    series : list of str
        Form names from ``data_manager.form_choices``, for example
        ``["I-130", "I-485"]``. May be empty.
    measure : str
        A key of ``FORM_MEASURE_INFO``, for example ``"backlog"`` or
        ``"months"``.
    slots : list of str or None
        Color slots from ``keep_slots``.
 
    Returns
    -------
    fig : plotly.graph_objects.Figure
        A line chart by fiscal quarter, or a message figure if no form is
        chosen or nothing matches.
    numbers : pandas.DataFrame or None
        The numbers behind the chart, or None if there is nothing to plot.
    notes : list of str
        Notes from the data manager about the selection.
    """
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
    """Turn the numbers behind the forms chart into a table for the page.
 
    Parameters
    ----------
    numbers : pandas.DataFrame
        The table returned by ``forms_chart``, indexed by quarter with one
        column per form.
    measure : str
        A key of ``FORM_MEASURE_INFO``. It sets how the numbers are formatted.
 
    Returns
    -------
    data : list of dict
        One record per quarter, newest first, for ``dash_table.DataTable``.
    columns : list of dict
        Column definitions for the table: ``Quarter`` and one numeric column
        per form.
    """
    numbers = numbers.sort_index(ascending=False).reset_index()
    numbers = numbers.rename(columns={"period": "Quarter"})
    specifier = FORM_MEASURE_INFO[measure][2]
    columns = [{"name": "Quarter", "id": "Quarter"}]
    columns += [number_column(name, specifier) for name in numbers.columns[1:]]
    return numbers.to_dict("records"), columns


def brand_text(tab):
    """Make the line at the top of the page that says what it is showing.
 
    Parameters
    ----------
    tab : str
        The selected tab: ``"time"``, ``"compare"``, ``"table"`` or ``"forms"``.
 
    Returns
    -------
    list
        An ``html.B`` with the app name, followed by a description of the
        data and the date range it covers.
    """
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
    """Return the source citation shown under the USCIS forms tab.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    str
        A citation for the USCIS quarterly All Forms reports, including the
        range of quarters in the data.
    """
    start, end = forms_quarters()
    return (
        "Source: U.S. Citizenship and Immigration Services, the quarterly All "
        f"Forms reports, {start} to {end}. USCIS counts forms, not people. "
        "The numbers may be revised later."
    )


# ---------- the layout ----------


def number_column(name, specifier):
    """Make a numeric column definition for a ``dash_table.DataTable``.
 
    Parameters
    ----------
    name : str
        The column title, also used as its id.
    specifier : str
        A d3-format string, for example ``","`` or ``"+.0f"``.
 
    Returns
    -------
    dict
        A column definition with ``name``, ``id``, ``type`` and ``format``.
    """
    return {
        "name": name,
        "id": name,
        "type": "numeric",
        "format": {"specifier": specifier},
    }


def codes_hint(visa, how_many=4):
    """List the biggest codes in a group or category to show beside its name.
 
    Parameters
    ----------
    visa : str
        A key of ``visa_class_codes()``.
    how_many : int, optional
        The most codes to list. The default is 4.
 
    Returns
    -------
    str
        The codes joined with commas, for example ``"IR1, CR1, IR2, IR5"``,
        ending with ``", ..."`` if the group has more codes.
    """
    hint = ", ".join(top_codes(visa, how_many))
    if len(visa_class_codes()[visa]) > how_many:
        hint += ", ..."
    return hint


def menu_label(name, hint):
    """Make a menu label with a name and a grey hint beside it.
 
    Parameters
    ----------
    name : str
        The main text, for example a group name or a form number.
    hint : str
        The extra text, shown in a span with the CSS class ``codes``.
 
    Returns
    -------
    dash.html.Span
        The label component.
    """
    return html.Span([name, html.Span("  " + hint, className="codes")])


def group_options():
    """Build the options for the visa type menu.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    list of dict
        An "All visa types" option, then one option per group in
        ``GROUP_NAMES`` with its biggest codes shown beside its name. Each
        option has ``label`` and ``value``; group options also have ``search``.
    """
    options = [{"label": ALL_TYPES, "value": ALL_TYPES}]
    for name in GROUP_NAMES:
        label = menu_label(name, codes_hint(name))
        options.append({"label": label, "value": name, "search": name})
    return options


def category_options(group):
    """Build the options for the second menu, which narrows down a visa type group.
 
    Parameters
    ----------
    group : str
        One of the names in ``GROUP_NAMES``.
 
    Returns
    -------
    list of dict
        An "All ..." option for the whole group, then one option per category
        or code. If the group would only have one choice, just the "All ..."
        option is returned.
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
    """Make a collapsible table of every code in a group with its name.
 
    Parameters
    ----------
    group : str
        One of the names in ``GROUP_NAMES``.
 
    Returns
    -------
    dash.html.Details
        A section that starts closed, containing a two-column table of codes
        and names.
    """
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
    """Build the whole page layout, which Dash calls each time the page loads.
 
    Parameters
    ----------
    None
 
    Returns
    -------
    dash.html.Div
        The page: the headline, the filters (where from, visa type, category,
        fiscal year), the four tabs and their panels, the download button, the
        notes, the source footer, and two ``dcc.Store`` components that hold
        the color slots for the Compare and USCIS forms charts.
    """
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
    """Fill the category menu to match the chosen visa type (Dash callback).
 
    Parameters
    ----------
    group : str
        The chosen visa type: ``ALL_TYPES`` or one of ``GROUP_NAMES``.
 
    Returns
    -------
    options : list of dict
        The options for the "category" menu.
    value : str
        The value to select, which is the whole group.
    disabled : bool
        True when there is nothing to narrow down, so the menu is greyed out.
    """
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
    """Add the country chosen in Where from to the Compare tab (Dash callback).
 
    Parameters
    ----------
    place : str
        The country chosen in "Where from", or ``ALL_COUNTRIES``.
    chosen : list of str
        The countries already in the Compare menu.
 
    Returns
    -------
    list of str or dash.no_update
        The Compare countries with ``place`` added at the end, dropping the
        oldest one if that would go over ``MAX_COMPARE``. Returns
        ``no_update`` if ``place`` is ``ALL_COUNTRIES`` or already chosen.
    """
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
    """Update the headline number and the text around it (Dash callback).
 
    Parameters
    ----------
    place : str
        ``ALL_COUNTRIES`` or a single country name.
    visa : str
        The value of the "category" menu.
    fy : int
        The selected fiscal year.
 
    Returns
    -------
    tuple of str
        ``(number, sentence, delta)`` from ``hero_text``.
    """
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
    """Show the panel for the chosen tab and hide the others (Dash callback).
 
    Parameters
    ----------
    tab : str
        The selected tab: ``"time"``, ``"compare"``, ``"table"`` or ``"forms"``.
 
    Returns
    -------
    list
        Nine values, in the order of the callback outputs: a style dict for each
        of the four panels, the visa headline, the notes and the visa help
        (``{}`` to show, ``{"display": "none"}`` to hide), then the top line
        from ``brand_text`` and the source citation for the footer.
    """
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
    """Update the USCIS forms chart, its notes and its table (Dash callback).
 
    Parameters
    ----------
    chosen : list of str or None
        The forms chosen in the menu. Only the first ``MAX_FORMS`` are shown.
    measure : str
        A key of ``FORM_MEASURE_INFO``.
    slots : list of str or None
        The current color slots, read from the "form-slots" store.
 
    Returns
    -------
    fig : plotly.graph_objects.Figure
        The forms chart.
    note : str
        The caption above the chart.
    notes : dash.html.Ul
        Notes from the data manager.
    data : list of dict
        The table records, empty if there is nothing to show.
    columns : list of dict
        The table column definitions, empty if there is nothing to show.
    slots : list of str or None
        The updated color slots, saved back to the "form-slots" store.
    """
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
    """Update the Over time chart and the notes under it (Dash callback).
 
    Parameters
    ----------
    place : str
        ``ALL_COUNTRIES`` or a single country name.
    visa : str
        The value of the "category" menu.
    fy : int
        The fiscal year to shade.
 
    Returns
    -------
    fig : plotly.graph_objects.Figure
        The time chart.
    note : str
        The caption above the chart.
    notes : list of dash.html components
        The notes section from ``show_notes``.
    """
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
    """Update the Compare chart and its color slots (Dash callback).
 
    Parameters
    ----------
    chosen : list of str
        The countries chosen in the Compare menu. Only the first
        ``MAX_COMPARE`` are shown.
    visa : str
        The value of the "category" menu.
    fy : int
        The fiscal year to shade.
    slots : list of str or None
        The current color slots, read from the "slots" store.
 
    Returns
    -------
    fig : plotly.graph_objects.Figure
        The compare chart.
    note : str
        The caption above the chart.
    slots : list of str or None
        The updated color slots, saved back to the "slots" store.
    """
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
    """Update the country table on the Table tab (Dash callback).
 
    Parameters
    ----------
    place : str
        The country chosen in "Where from". Its row is shown in bold.
    visa : str
        The value of the "category" menu.
    fy : int
        The fiscal year to tabulate.
    search : str or None
        Text to filter country names by, ignoring case. Empty or None shows
        every country.
 
    Returns
    -------
    data : list of dict
        The table records from ``country_table``.
    columns : list of dict
        The column definitions with number formats.
    style : list of dict
        Conditional styles that highlight the chosen country's row.
    note : str
        The caption above the table.
    """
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
    """Download a CSV of the numbers behind the tab being shown (Dash callback).
 
    Parameters
    ----------
    _ : int
        The button's click count. Only used to trigger the callback.
    tab : str
        The selected tab: ``"time"``, ``"compare"``, ``"table"`` or ``"forms"``.
    place : str
        The country chosen in "Where from".
    visa : str
        The value of the "category" menu.
    fy : int
        The selected fiscal year.
    chosen : list of str
        The countries chosen in the Compare menu.
    slots : list of str or None
        The color slots for the Compare chart.
    forms : list of str or None
        The forms chosen in the USCIS forms menu.
    measure : str
        The chosen USCIS measure, a key of ``FORM_MEASURE_INFO``.
    form_slots : list of str or None
        The color slots for the USCIS forms chart.
 
    Returns
    -------
    dict or dash.no_update
        Download data from ``dcc.send_data_frame`` for a file named
        ``visatracking.csv``, or ``no_update`` if there is nothing to download.
    """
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
