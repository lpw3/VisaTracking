"""Combine the monthly State Department visa Excel files into two CSV files.
 
One file has issuances by consular post and the other by country (foreign
state of chargeability or place of birth). Run from the repository root with::
 
    python src/visatracking/combine_to_csv.py
 
Importing this module creates ``data/processed`` if it does not exist.
"""

from pathlib import Path

import pandas as pd

INPUT_FOLDER = Path("data/monthly_visa_excel")  # where the Excel files are
OUTPUT_FOLDER = Path("data/processed")  # where the CSV files will go
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)


def read_one_file(path):
    """Read one monthly Excel report into a table and check it against its GRAND TOTAL.
 
    Parameters
    ----------
    path : pathlib.Path
        An Excel report whose name starts with the month, for example
        ``"OCTOBER 2022 - IV Issuances by Post and Visa Class.xlsx"``.
 
    Returns
    -------
    pandas.DataFrame
        One row per place and visa class, with the columns ``name``,
        ``visa_class``, ``issuances``, ``year``, ``month`` and ``source_file``.
 
    Raises
    ------
    ValueError
        If the rows do not add up to the file's GRAND TOTAL, or if the month
        cannot be read from the file name.
    IndexError
        If the report has no GRAND TOTAL row.
    """
    # header=None: don't treat any row as column names; skiprows=2: skip the title and header rows
    df = pd.read_excel(path, header=None, skiprows=2)
    df = df.iloc[
        :, :3
    ]  # keep only the first 3 columns (some files have extra empty ones)
    df.columns = ["name", "visa_class", "issuances"]

    total = df.loc[df["name"] == "GRAND TOTAL", "issuances"].iloc[
        0
    ]  # save the GRAND TOTAL value but remove grand total row
    df = df[df["name"] != "GRAND TOTAL"]
    df = df[df["visa_class"] != "Visa Class"]
    df = df.dropna()

    df["name"] = df[
        "name"
    ].str.strip()  # remove extra spaces, make sure issances are whole numbers
    df["issuances"] = df["issuances"].astype(int)

    # Check that rows add up to the file's GRAND TOTAL
    if df["issuances"].sum() != total:
        raise ValueError(
            f"{path.name}: rows add up to {df['issuances'].sum()}, GRAND TOTAL is {total}"
        )

    # The file name starts with the month, e.g. "OCTOBER 2022 - IV Issuances ..."; convert to columns "year" and "month" in final csv
    month_text = path.name.split(" - ")[0]
    date = pd.to_datetime(month_text, format="%B %Y")
    df["year"] = date.year
    df["month"] = date.month
    df["source_file"] = path.name
    return df


# list matching files; read each one into a table; stack tables into one
def combine(pattern, name_column, output_name):
    """Stack the Excel reports that match a pattern and write them to one CSV file.
 
    Parameters
    ----------
    pattern : str
        A glob pattern for file names in ``INPUT_FOLDER``, for example
        ``"*by Post*.xlsx"``.
    name_column : str
        The name to give the place column: ``"post"`` or ``"country"``.
    output_name : str
        The CSV file name to write in ``OUTPUT_FOLDER``.
 
    Returns
    -------
    None
        The table is written to ``OUTPUT_FOLDER / output_name`` and a summary
        line is printed.
 
    Raises
    ------
    ValueError
        If no files match ``pattern``, or if a file fails the check in
        ``read_one_file``.
    """
    files = sorted(INPUT_FOLDER.glob(pattern))
    tables = [read_one_file(f) for f in files]
    combined = pd.concat(tables, ignore_index=True)
    combined = combined.rename(
        columns={"name": name_column}
    )  # "name" -> "post" or "country"
    combined = combined[
        ["year", "month", name_column, "visa_class", "issuances", "source_file"]
    ]  # set column order
    combined = combined.sort_values(
        ["year", "month", name_column, "visa_class"]
    )  # sort the rows
    combined.to_csv(
        OUTPUT_FOLDER / output_name, index=False
    )  # save; index=False leaves out row numbers
    print(
        f"{output_name}: {len(files)} files, {len(combined)} rows, {combined['issuances'].sum()} issuances"
    )


# Runs when you run the file directly (not when another file imports it)
if __name__ == "__main__":
    combine("*by Post*.xlsx", "post", "issuances_by_post.csv")
    combine("*by FSC*.xlsx", "country", "issuances_by_country.csv")
