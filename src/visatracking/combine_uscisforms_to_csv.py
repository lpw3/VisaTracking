"""Combine the USCIS quarterly "All Forms" reports (.csv and .xlsx) into one CSV.
 
The other USCIS scripts reuse ``table_from_rows``, ``finish_table`` and
``check_total`` so every source ends up with the same columns. Run from the
repository root with::
 
    python src/visatracking/combine_uscisforms_to_csv.py
"""

import csv
import re
from pathlib import Path

import pandas as pd

INPUT_FOLDER = Path("data/uscis_form_data_csv_excel")  # where the USCIS files are
OUTPUT_FILE = Path(
    "data/processed/uscis_forms_csv_excel.csv"
)  # where the combined CSV will go

# Read the first 8 columns of every file (current quarter's values)
RAW_COLUMNS = [
    "form",
    "title",
    "received",
    "approved",
    "denied",
    "completed",
    "pending",
    "time",
]

# Column names for the final CSV
COLUMNS = [
    "fiscal_quarter",
    "fiscal_year",
    "calendar_year",
    "form_category",
    "form_number",
    "form_title",
    "total_forms_received",
    "forms_approved",
    "percent_forms_approved",
    "forms_denied",
    "percent_forms_denied",
    "forms_completed",
    "forms_pending_backlog",
    "median_processing_time_months",
]


def quarter_from_name(path):
    """Read the fiscal quarter and year from a USCIS report file name.
 
    Parameters
    ----------
    path : pathlib.Path
        A report file whose name contains the fiscal year and quarter, for
        example ``"Quarterly_All_Forms_FY2022_Q1.csv"``. Case is ignored.
 
    Returns
    -------
    tuple of int
        ``(quarter, fiscal_year)``, for example ``(1, 2022)``.
 
    Raises
    ------
    AttributeError
        If the file name does not contain a fiscal year and quarter.
    """
    match = re.search(
        r"fy(\d{4})_?q(\d)", path.name, flags=re.IGNORECASE
    )  # finds quarter name from file name, regardless of capitalization
    return int(match.group(2)), int(match.group(1))  # (quarter, fiscal year)


def clean_form_number(text):
    """Remove a footnote number attached to a form number or category name.
 
    Parameters
    ----------
    text : str
        The text of a form cell, for example ``"I-600 7"``, ``"I-6007"`` or
        ``"Waivers23"``.
 
    Returns
    -------
    str
        The cleaned form number, for example ``"I-600"``. Any ``"TOTAL ..."``
        becomes ``"TOTAL"`` and any ``"DS-230 ..."`` becomes ``"DS-230"``.
    """
    text = re.sub(
        r"\s+\d{1,2}$", "", text
    )  # removes footnote after a space: "I-600 7" -> "I-600"
    text = re.sub(
        r"^([A-Z]+-\d{3})\d{1,2}$", r"\1", text
    )  # removes footnote glued onto form number: "I-6007" -> "I-600" (form numbers have 3 digits)
    text = re.sub(
        r"(?<=[A-Za-z)])\d{1,2}$", "", text
    )  # removes footnote glued onto a word: "Waivers23" -> "Waivers"
    if text.startswith("TOTAL"):  # the PDFs say "TOTAL - ALL FORMS"
        text = "TOTAL"
    if text.startswith("DS-230"):  # some files say "DS-230 (IV)", others "DS-230"
        text = "DS-230"
    return text.strip()


def to_number(text):
    """Turn the text of a report cell into a number.
 
    Parameters
    ----------
    text : str or object
        A cell value, for example ``"1,234"``, ``"-"``, ``"N/A"`` or ``"D"``.
 
    Returns
    -------
    float, int or None
        The number as a float, 0 for ``"-"``, or None for values USCIS did not
        give (``"N/A"``, ``"D"`` for withheld, ``"H"`` for hidden, or blank).
    """
    text = str(text).replace(",", "").strip()  # "1,234" -> "1234"
    if text == "-":
        return 0
    try:
        return float(text)
    except ValueError:  # "N/A", "D", "H", "null", ""
        return None


def table_from_rows(rows, path):
    """Turn the rows of one USCIS report into a table of forms and their quarter.
 
    Parameters
    ----------
    rows : list of list of str
        The report's rows as text cells: form, title, then received, approved,
        denied, completed, pending and median months.
    path : pathlib.Path
        The report file, used to read the fiscal year and quarter.
 
    Returns
    -------
    pandas.DataFrame
        One row per form, from the TOTAL row to the start of the footnotes, with
        the columns ``form_category``, ``form_number``, ``form_title``,
        ``received``, ``approved``, ``denied``, ``completed``, ``pending``,
        ``time``, ``fiscal_quarter``, ``fiscal_year`` and ``calendar_year``.
 
    Raises
    ------
    AttributeError
        If the fiscal year and quarter cannot be read from ``path``.
    """
    quarter, fiscal_year = quarter_from_name(path)
    records = []
    category = ""
    started = False
    for row in rows:
        form = row[0]
        if form.startswith("TOTAL"):  # data starts at the TOTAL row
            started, category = True, "Total"
        if not started or not form:  # skip the title rows above TOTAL, and blank rows
            continue
        if re.match(
            r"^(\d|Table Key|Notes|Source)", form
        ):  # footnotes start here: stop
            break
        if not any(
            row[2:8]
        ):  # a row with a name but no numbers is a category, e.g. "Family Based"
            category = form
            continue
        records.append(
            [category, clean_form_number(form), row[1]]
            + [to_number(v) for v in row[2:8]]
        )

    table = pd.DataFrame(
        records,
        columns=["form_category", "form_number", "form_title"] + RAW_COLUMNS[2:],
    )
    table["fiscal_quarter"] = quarter
    table["fiscal_year"] = fiscal_year
    table["calendar_year"] = (
        fiscal_year - 1 if quarter == 1 else fiscal_year
    )  # Q1 is Oct-Dec of the year before
    return table


def finish_table(table):
    """Rename the columns, add approval and denial percentages, and order the columns.
 
    Parameters
    ----------
    table : pandas.DataFrame
        A table from ``table_from_rows``, or several stacked together.
 
    Returns
    -------
    pandas.DataFrame
        The table with the columns in ``COLUMNS``. Counts are whole numbers
        that allow blanks (``Int64``), and the percentages are blank when no
        forms were completed.
    """
    table = table.rename(
        columns={
            "received": "total_forms_received",
            "approved": "forms_approved",
            "denied": "forms_denied",
            "completed": "forms_completed",
            "pending": "forms_pending_backlog",
            "time": "median_processing_time_months",
        }
    )
    completed = table["forms_completed"].where(
        table["forms_completed"] > 0
    )  # prevents division by zero
    table["percent_forms_approved"] = (table["forms_approved"] / completed * 100).round(
        1
    )
    table["percent_forms_denied"] = (table["forms_denied"] / completed * 100).round(1)
    for column in [
        "total_forms_received",
        "forms_approved",
        "forms_denied",
        "forms_completed",
        "forms_pending_backlog",
    ]:
        table[column] = (
            table[column].round().astype("Int64")
        )  # whole numbers that allow blanks
    return table[COLUMNS]


def check_total(table, path):
    """Print how far the form rows of one report are from its TOTAL row.
 
    Parameters
    ----------
    table : pandas.DataFrame
        A table from ``table_from_rows``.
    path : pathlib.Path
        The report file, used in the printed message.
 
    Returns
    -------
    None
        A line with the row count and the difference is printed. The rows are
        not expected to match exactly, because withheld values are missing and
        DS-230 and EOIR rows are left out of TOTAL.
 
    Raises
    ------
    IndexError
        If the table has no TOTAL row.
    """
    total = table.loc[table["form_number"] == "TOTAL", "received"].iloc[0]
    forms = table[~table["form_number"].str.match(r"TOTAL|DS-230|EOIR")]
    difference = forms["received"].sum() - total
    print(
        f"{path.name}: {len(table)} rows, forms received add up to {difference:+,.0f} vs. TOTAL"
    )


def read_file(path):
    """Read one USCIS .csv or .xlsx report into a clean table and print its total check.
 
    Parameters
    ----------
    path : pathlib.Path
        The report file. CSV files are read as UTF-8, or as Windows-1252 if
        that fails.
 
    Returns
    -------
    pandas.DataFrame
        The table from ``table_from_rows``.
 
    Raises
    ------
    AttributeError
        If the fiscal year and quarter cannot be read from the file name.
    IndexError
        If the report has no TOTAL row.
    """
    if path.suffix == ".xlsx":
        df = pd.read_excel(path, header=None, dtype=str, keep_default_na=False)
        rows = df.values.tolist()
    else:
        # csv.reader copes with rows of different lengths, which pandas does not
        try:  # most files are UTF-8, but one is in the older Windows encoding
            with open(path, encoding="utf-8-sig") as f:
                rows = list(csv.reader(f))
        except UnicodeDecodeError:
            with open(path, encoding="cp1252") as f:
                rows = list(csv.reader(f))
    rows = [
        (row + [""] * 8)[:8] for row in rows
    ]  # keep the quarter's 8 columns (pad short rows)
    rows = [[str(cell).strip() for cell in row] for row in rows]  # remove extra spaces
    table = table_from_rows(rows, path)
    check_total(table, path)
    return table


if __name__ == "__main__":
    files = sorted(INPUT_FOLDER.glob("*.csv")) + sorted(INPUT_FOLDER.glob("*.xlsx"))
    combined = pd.concat([read_file(f) for f in files], ignore_index=True)
    combined = finish_table(combined)
    combined = combined.sort_values(
        ["fiscal_year", "fiscal_quarter"], kind="stable"
    )  # keep each file's row order
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(OUTPUT_FILE, index=False)
    print(f"\nWrote {len(combined)} rows from {len(files)} files to {OUTPUT_FILE}")
