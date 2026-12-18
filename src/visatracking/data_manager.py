"""Answer questions about the combined visa issuance data.

The Data Manager sits between the CSV files in data/processed and the charts.
It picks out the rows the user asked for, adds months up into years if
needed, and fills in zeros only for months where a visa class (or post) was
actually in use. Outside that range the value is left empty (NaN) so a chart
shows a gap instead of a drop to zero.

It also answers questions about the USCIS forms file (query_forms below).

Example:
    table, notes = query("post", ["Ciudad Juarez"], ["IR1", "CR1"],
                         "2023-01", "2024-12")
"""

import re
from pathlib import Path

import pandas as pd

PROCESSED_FOLDER = Path("data/processed")
LOOKUP_FOLDER = Path("data/lookups")

# for each dataset: the csv file and the name of the column with the place
DATASETS = {
    "country": ("issuances_by_country.csv", "country"),
    "post": ("issuances_by_post.csv", "post"),
}

GRANULARITIES = ["month", "fiscal_year", "calendar_year"]

NOTES = [
    (
        "These count visas issued by consulates only, so people who adjusted "
        "status inside the U.S. are not counted."
    ),
    "The reports only count issuances. There are no refusals in them.",
    "The State Department may revise the monthly numbers later.",
]


def load_data(dataset, folder=PROCESSED_FOLDER):
    """Read one combined issuance CSV and add a date column.
 
    Parameters
    ----------
    dataset : str
        ``"country"`` or ``"post"``.
    folder : str or pathlib.Path, optional
        The folder with the processed CSV files. The default is
        ``PROCESSED_FOLDER``.
 
    Returns
    -------
    pandas.DataFrame
        The file's rows with the place column renamed to ``name``, a ``date``
        column (the first day of the month), and a ``visa_type`` column, which
        is ``"IV"`` if the file has none.
 
    Raises
    ------
    ValueError
        If ``dataset`` is not ``"country"`` or ``"post"``.
    FileNotFoundError
        If the CSV file does not exist.
    """
    if dataset not in DATASETS:
        raise ValueError(f"Unknown dataset '{dataset}', use 'country' or 'post'")
    filename, place_column = DATASETS[dataset]

    df = pd.read_csv(Path(folder) / filename)
    df = df.rename(columns={place_column: "name"})
    df["date"] = pd.to_datetime({"year": df["year"], "month": df["month"], "day": 1})
    if "visa_type" not in df.columns:
        df["visa_type"] = "IV"
    return df


def check_filters(**filters):
    """Check that every filter has a value.
 
    Parameters
    ----------
    **filters
        Filter names and values, for example ``places=["Mexico"]``.
 
    Returns
    -------
    None
        Returns nothing if every filter has a value.
 
    Raises
    ------
    ValueError
        Naming the first filter that is None or empty.
    """
    for name, value in filters.items():
        if value is None or (hasattr(value, "__len__") and len(value) == 0):
            raise ValueError(f"Missing filter: {name}")


def resolve_names(requested, available, label, notes):
    """Turn a list of requested names (or "all") into the names that are in the data.
 
    Parameters
    ----------
    requested : str or list of str
        ``"all"``, a single name, or a list of names.
    available : pandas.Series
        The names in the data.
    label : str
        What the names are, used in the note, for example ``"visa class"``.
    notes : list of str
        The notes for the query. Names that are not in the data are added to
        it, in place.
 
    Returns
    -------
    list of str
        Every available name (sorted) for ``"all"``, otherwise the requested
        names that are in the data, in the order they were asked for.
    """
    available = sorted(available.unique())
    if requested == "all":
        return available
    if isinstance(requested, str):
        requested = [requested]

    missing = [name for name in requested if name not in available]
    if missing:
        notes.append(f"Not in the data ({label}): {', '.join(missing)}")
    return [name for name in requested if name in available]


def first_and_last(df, column):
    """Find the first and last month each value of a column shows up in the data.
 
    Parameters
    ----------
    df : pandas.DataFrame
        A table with a ``date`` column.
    column : str
        The column to group by, for example ``"visa_class"`` or ``"name"``.
 
    Returns
    -------
    pandas.DataFrame
        Indexed by the values of ``column``, with ``min`` and ``max`` columns
        holding the first and last dates.
    """
    return df.groupby(column)["date"].agg(["min", "max"])


def add_period(table, granularity):
    """Add a period column with the month, calendar year or fiscal year of each row.
 
    Parameters
    ----------
    table : pandas.DataFrame
        A table with a ``date`` column. It is changed in place.
    granularity : str
        ``"month"``, ``"calendar_year"`` or ``"fiscal_year"``.
 
    Returns
    -------
    pandas.DataFrame
        The same table with a ``period`` column: the date for ``"month"``,
        otherwise the year as an integer.
    """
    if granularity == "month":
        table["period"] = table["date"]
    elif granularity == "calendar_year":
        table["period"] = table["date"].dt.year
    else:
        # the fiscal year starts in October, so Oct-Dec belong to the next year
        table["period"] = table["date"].dt.year + (table["date"].dt.month >= 10)
    return table


def reporting_notes(visa_classes, visa_type="IV", folder=LOOKUP_FOLDER):
    """Collect the lookup table's reporting notes for the selected visa classes.
 
    Parameters
    ----------
    visa_classes : list of str
        The visa class codes in the selection.
    visa_type : str, optional
        ``"IV"`` or ``"NIV"``. The default is ``"IV"``.
    folder : str or pathlib.Path, optional
        The folder with ``visa_classes.csv``. The default is ``LOOKUP_FOLDER``.
 
    Returns
    -------
    list of str
        One note per class with a reporting note, like ``"SQ: ..."``. Empty if
        the lookup file does not exist.
    """
    path = Path(folder) / "visa_classes.csv"
    if not path.exists():
        return []

    lookup = pd.read_csv(path, keep_default_na=False)
    wanted = (
        (lookup["visa_type"] == visa_type)
        & lookup["code"].isin(visa_classes)
        & (lookup["reporting_note"] != "")
    )
    return [f"{row.code}: {row.reporting_note}" for row in lookup[wanted].itertuples()]


def load_families(visa_type="IV", folder=LOOKUP_FOLDER):
    """Map each visa class code to the class family it is added up into.
 
    Parameters
    ----------
    visa_type : str, optional
        ``"IV"``, ``"NIV"`` or ``"both"``. The default is ``"IV"``.
    folder : str or pathlib.Path, optional
        The folder with ``visa_classes.csv``. The default is ``LOOKUP_FOLDER``.
 
    Returns
    -------
    dict of str to str
        ``{code: family}`` for codes with a ``class_family`` in the lookup, for
        example ``{"SQ1": "SQ"}``. Empty if the lookup file or column is missing.
    """
    path = Path(folder) / "visa_classes.csv"
    if not path.exists():
        return {}

    lookup = pd.read_csv(path, keep_default_na=False)
    if "class_family" not in lookup.columns:
        return {}
    if visa_type != "both":
        lookup = lookup[lookup["visa_type"] == visa_type]
    lookup = lookup[lookup["class_family"] != ""]
    return lookup.set_index("code")["class_family"].to_dict()


def incomplete_period_notes(grid, loaded_months, granularity):
    """Warn about each year in the selection with fewer than twelve months of data.
 
    Parameters
    ----------
    grid : pandas.DataFrame
        The query grid, with ``date`` and ``period`` columns.
    loaded_months : set of pandas.Timestamp
        The months that have a data file.
    granularity : str
        ``"month"``, ``"calendar_year"`` or ``"fiscal_year"``.
 
    Returns
    -------
    list of str
        One note per incomplete year. Always empty for ``"month"``.
    """
    if granularity == "month":
        return []

    months = grid[grid["date"].isin(loaded_months)].drop_duplicates("date")
    counts = months.groupby("period").size()
    label = "Fiscal year" if granularity == "fiscal_year" else "Calendar year"
    return [
        f"{label} {period} only has {count} months of data in this selection, "
        "so its total is not a full year."
        for period, count in counts.items()
        if count < 12
    ]


def query(
    dataset,
    places,
    visa_classes,
    start,
    end,
    granularity="month",
    visa_type="IV",
    group_by="class",
    folder=PROCESSED_FOLDER,
    lookup_folder=LOOKUP_FOLDER,
):
    """Return the visa issuances for a selection, plus notes to show with them.
 
    Parameters
    ----------
    dataset : str
        ``"country"`` or ``"post"``.
    places : str or list of str
        Country or post names, or ``"all"``.
    visa_classes : str or list of str
        Visa class codes, or ``"all"``.
    start : str or pandas.Timestamp
        The first month, for example ``"2023-01"``. It is included.
    end : str or pandas.Timestamp
        The last month, for example ``"2024-12"``. It is included.
    granularity : str, optional
        ``"month"`` (the default), ``"fiscal_year"`` or ``"calendar_year"``.
    visa_type : str, optional
        ``"IV"`` (the default), ``"NIV"`` or ``"both"``.
    group_by : str, optional
        ``"class"`` (the default) keeps every code separate. ``"family"`` adds
        up the codes that share a ``class_family`` in the lookup and puts the
        family name in the ``visa_class`` column.
    folder : str or pathlib.Path, optional
        The folder with the processed CSV files. The default is
        ``PROCESSED_FOLDER``.
    lookup_folder : str or pathlib.Path, optional
        The folder with the lookup tables. The default is ``LOOKUP_FOLDER``.
 
    Returns
    -------
    table : pandas.DataFrame
        The columns ``period``, ``name``, ``visa_class`` and ``issuances``.
        Months where a class or post was not in use, or with no data file, are
        NaN rather than zero. Empty if nothing matches.
    notes : list of str
        Notes to show with the numbers, including why the table is empty if it
        is.
 
    Raises
    ------
    ValueError
        If a filter is missing, ``granularity`` or ``group_by`` is not a known
        value, ``dataset`` is unknown, or ``start`` is after ``end``.
    """
    check_filters(places=places, visa_classes=visa_classes, start=start, end=end)
    if granularity not in GRANULARITIES:
        raise ValueError(f"Unknown granularity '{granularity}'")
    if group_by not in ("class", "family"):
        raise ValueError(f"Unknown group_by '{group_by}', use 'class' or 'family'")

    start = pd.Timestamp(start).to_period("M").to_timestamp()
    end = pd.Timestamp(end).to_period("M").to_timestamp()
    if start > end:
        raise ValueError("The start date is after the end date")

    notes = list(NOTES)
    if visa_type == "both":
        notes.append(
            "Immigrant visas are counted by country of chargeability or place "
            "of birth and non-immigrant visas by nationality, which are not "
            "always the same thing."
        )

    df = load_data(dataset, folder)
    if visa_type != "both":
        df = df[df["visa_type"] == visa_type]
    empty = pd.DataFrame(columns=["period", "name", "visa_class", "issuances"])
    if df.empty:
        notes.append(f"There is no {visa_type} data in the files yet.")
        return empty, notes

    families = {}
    if group_by == "family":
        families = load_families(visa_type, lookup_folder)
        df = df.assign(visa_class=df["visa_class"].map(lambda c: families.get(c, c)))
        if isinstance(visa_classes, str) and visa_classes != "all":
            visa_classes = [visa_classes]
        if visa_classes != "all":
            # picking SQ1 in family mode means the whole SQ family
            visa_classes = [families.get(code, code) for code in visa_classes]
            visa_classes = list(dict.fromkeys(visa_classes))

    names = resolve_names(places, df["name"], dataset, notes)
    classes = resolve_names(visa_classes, df["visa_class"], "visa class", notes)
    notes += reporting_notes(classes, visa_type, lookup_folder)
    for family in classes:
        members = sorted(code for code, fam in families.items() if fam == family)
        if len(members) > 1:
            notes.append(f"{family} adds up {', '.join(members)}.")

    # add up duplicate rows: a few State Department files list the same
    # place and class twice in one month
    months = pd.date_range(start, end, freq="MS")
    picked = df[
        df["name"].isin(names)
        & df["visa_class"].isin(classes)
        & df["date"].isin(months)
    ]
    monthly = picked.groupby(["date", "name", "visa_class"])["issuances"].sum()

    # one row for every month, place and class, empty where there is no data
    everything = pd.MultiIndex.from_product(
        [months, names, classes], names=["date", "name", "visa_class"]
    )
    grid = monthly.reindex(everything).reset_index()

    # a class (and a post) is "in use" from the first month it shows up in the
    # data to the last one. Zeros only make sense inside that range.
    class_range = first_and_last(df, "visa_class")
    first = grid["visa_class"].map(class_range["min"])
    last = grid["visa_class"].map(class_range["max"])
    if dataset == "post":
        post_range = first_and_last(df, "name")
        first = pd.concat([first, grid["name"].map(post_range["min"])], axis=1).max(
            axis=1
        )
        last = pd.concat([last, grid["name"].map(post_range["max"])], axis=1).min(
            axis=1
        )

    loaded_months = set(df["date"])
    in_use = (grid["date"] >= first) & (grid["date"] <= last)
    in_use = in_use & grid["date"].isin(loaded_months)
    grid["issuances"] = grid["issuances"].fillna(0).where(in_use)

    grid = add_period(grid, granularity)
    notes += incomplete_period_notes(grid, loaded_months, granularity)

    # min_count=1 keeps a period empty when all of its months are empty
    result = grid.groupby(["period", "name", "visa_class"], as_index=False)[
        "issuances"
    ].sum(min_count=1)

    if result["issuances"].isna().all():
        notes.append("There is no data for this selection in these months.")
        return empty, notes
    return result, notes


# ---------- USCIS forms ----------

FORMS_FILE = "uscis_forms.csv"

# what a user can ask for, and the column it comes from (None = worked out)
FORM_MEASURES = {
    "received": "total_forms_received",
    "approved": "forms_approved",
    "denied": "forms_denied",
    "completed": "forms_completed",
    "backlog": "forms_pending_backlog",
    "months": "median_processing_time_months",
    "approval_rate": None,
}

FORM_NOTES = [
    "USCIS counts forms, not people or visas, and one person can file several forms.",
    "A gap in a line means USCIS did not publish that number. It is not a zero.",
]

MEASURE_NOTES = {
    "backlog": (
        "The backlog is the number of forms still waiting at the end of the "
        "quarter, so the quarters should not be added together."
    ),
    "months": "Median processing time in months, for the forms finished in the quarter.",
    "approval_rate": (
        "The share of the forms finished in the quarter that were approved "
        "(approved divided by completed)."
    ),
}

QUARTER_FIRST_MONTH = {1: 10, 2: 1, 3: 4, 4: 7}


def load_forms(folder=PROCESSED_FOLDER):
    """Read the quarterly USCIS forms file, dropping TOTAL rows and adding date columns.
 
    Parameters
    ----------
    folder : str or pathlib.Path, optional
        The folder with ``uscis_forms.csv``. The default is
        ``PROCESSED_FOLDER``.
 
    Returns
    -------
    pandas.DataFrame
        The file's rows plus ``date`` (the first day of the quarter),
        ``quarter`` (like ``"FY2024 Q1"``) and ``kind`` (the type at the end of
        the title for forms USCIS splits into several rows, otherwise ``""``).
 
    Raises
    ------
    FileNotFoundError
        If ``uscis_forms.csv`` does not exist.
    """
    df = pd.read_csv(Path(folder) / FORMS_FILE)
    df = df[df["form_number"] != "TOTAL"].copy()

    year = df["fiscal_year"] - (df["fiscal_quarter"] == 1)
    month = df["fiscal_quarter"].map(QUARTER_FIRST_MONTH)
    df["date"] = pd.to_datetime({"year": year, "month": month, "day": 1})
    df["quarter"] = "FY" + df["fiscal_year"].astype(str)
    df["quarter"] += " Q" + df["fiscal_quarter"].astype(str)

    kind = df["form_title"].str.extract(r"\(([^()]*)\)\s*$")[0]
    rows_in_quarter = df.groupby(["quarter", "form_number"])["form_number"].transform(
        "size"
    )
    split = rows_in_quarter > 1
    # a form can have types only if every row in its split quarters has one
    all_have_a_kind = kind.notna()[split].groupby(df["form_number"][split]).all()
    clean = set(all_have_a_kind[all_have_a_kind].index)
    df["kind"] = kind.where(split & df["form_number"].isin(clean), "").fillna("")
    return df


def series_name(form, kind):
    """Make the display name of a form, or of one type of a form.
 
    Parameters
    ----------
    form : str
        The form number, for example ``"I-130"``.
    kind : str
        The type of the form, or ``""`` for the whole form.
 
    Returns
    -------
    str
        For example ``"I-130 (Immediate Relative)"``, or just ``"I-130"`` if
        ``kind`` is empty.
    """
    return f"{form} ({kind})" if kind else form


def form_choices(folder=PROCESSED_FOLDER):
    """List every form, and every type of a form USCIS splits, that can be asked for.
 
    Parameters
    ----------
    folder : str or pathlib.Path, optional
        The folder with ``uscis_forms.csv``. The default is
        ``PROCESSED_FOLDER``.
 
    Returns
    -------
    list of tuple of (str, str)
        ``(name, title)`` pairs. The title is the newest one in the file,
        without the type at the end.
    """
    df = load_forms(folder).sort_values("date")
    choices = []
    for form, rows in df.groupby("form_number"):
        titles = rows["form_title"].dropna()
        title = titles.iloc[-1] if len(titles) else ""
        kinds = sorted(set(rows["kind"]) - {""})
        if kinds:
            title = re.sub(r"\s*\([^()]*\)\s*$", "", title)
        choices.append((form, title))
        choices += [(series_name(form, kind), title) for kind in kinds]
    return choices


def form_values(rows, measure):
    """Work out one value of a measure per quarter from the rows of one form or type.
 
    Parameters
    ----------
    rows : pandas.DataFrame
        The rows of one form or type from ``load_forms``.
    measure : str
        A key of ``FORM_MEASURES``.
 
    Returns
    -------
    pandas.Series
        Indexed by ``date`` and ``quarter``. Counts are added up, the approval
        rate is approved divided by completed, and the median months of several
        rows are averaged, weighted by forms completed. A quarter with no
        number is NaN.
    """
    by_quarter = rows.groupby(["date", "quarter"])
    if measure == "approval_rate":
        approved = by_quarter["forms_approved"].sum(min_count=1)
        completed = by_quarter["forms_completed"].sum(min_count=1)
        return (approved / completed * 100).where(completed > 0)
    if measure != "months":
        # min_count=1 so a quarter stays empty if USCIS gave no number
        return by_quarter[FORM_MEASURES[measure]].sum(min_count=1)

    # Medians can not be added up. If a form has several rows, average them,
    # counting the rows with more finished forms for more.
    months = rows["median_processing_time_months"]
    usable = months.notna() & (rows["forms_completed"] > 0)
    rows = rows.assign(
        weight=rows["forms_completed"].where(usable),
        weighted=(months * rows["forms_completed"]).where(usable),
    )
    by_quarter = rows.groupby(["date", "quarter"])
    weight = by_quarter["weight"].sum()
    average = by_quarter["weighted"].sum() / weight
    return average.where(weight > 0, by_quarter["median_processing_time_months"].mean())


def query_forms(series, measure, start=None, end=None, folder=PROCESSED_FOLDER):
    """Return one measure for some USCIS forms by quarter, plus notes to show with them.
 
    Parameters
    ----------
    series : str or list of str
        Names from ``form_choices``. A form like ``"I-130"`` adds up all of its
        rows; a type like ``"I-130 (Immediate Relative)"`` is just that row.
    measure : str
        A key of ``FORM_MEASURES``, for example ``"backlog"`` or ``"months"``.
    start : str or pandas.Timestamp, optional
        Leave out quarters whose first month is before this, for example
        ``"2022-01"``. The default None keeps every quarter.
    end : str or pandas.Timestamp, optional
        Leave out quarters whose first month is after this. The default None
        keeps every quarter.
    folder : str or pathlib.Path, optional
        The folder with ``uscis_forms.csv``. The default is
        ``PROCESSED_FOLDER``.
 
    Returns
    -------
    table : pandas.DataFrame
        The columns ``period`` (like ``"FY2024 Q1"``), ``date``, ``name`` and
        ``value``, oldest quarter first. Empty if nothing matches.
    notes : list of str
        Notes to show with the numbers.
 
    Raises
    ------
    ValueError
        If ``series`` or ``measure`` is missing, or ``measure`` is not a key of
        ``FORM_MEASURES``.
    """
    check_filters(series=series, measure=measure)
    if measure not in FORM_MEASURES:
        raise ValueError(f"Unknown measure '{measure}'")
    if isinstance(series, str):
        series = [series]

    notes = list(FORM_NOTES)
    if measure in MEASURE_NOTES:
        notes.append(MEASURE_NOTES[measure])

    df = load_forms(folder)
    names = [name for name, _ in form_choices(folder)]
    found = [name for name in series if name in names]
    missing = [name for name in series if name not in names]
    if missing:
        notes.append(f"Not in the data (form): {', '.join(missing)}")

    if start is not None:
        df = df[df["date"] >= pd.Timestamp(start).to_period("M").to_timestamp()]
    if end is not None:
        df = df[df["date"] <= pd.Timestamp(end).to_period("M").to_timestamp()]

    tables = []
    for name in found:
        rows = df[df["form_number"] == name]
        whole_form = not rows.empty
        if not whole_form:
            kinds = df["form_number"] + " (" + df["kind"] + ")"
            rows = df[kinds == name]
        if rows.empty:
            continue
        values = form_values(rows, measure).rename("value").reset_index()
        values["name"] = name
        tables.append(values)

        several_rows = rows.groupby("quarter").size().max() > 1
        if whole_form and several_rows and measure == "months":
            notes.append(
                f"{name} is in several rows in the USCIS file, so its processing "
                "time here is an average of the rows (by how many forms each "
                "finished), not a real median. Pick one type to see its median."
            )
        elif whole_form and several_rows:
            notes.append(
                f"{name} is in several rows in the USCIS file. They are added up."
            )

    empty = pd.DataFrame(columns=["period", "date", "name", "value"])
    if not tables:
        notes.append("There is no data for this selection.")
        return empty, notes
    result = pd.concat(tables).rename(columns={"quarter": "period"})
    result = result.sort_values(["date", "name"])[["period", "date", "name", "value"]]
    return result.reset_index(drop=True), notes
