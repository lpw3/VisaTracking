"""Add up the quarterly USCIS form data into calendar years.
 
Reads ``data/processed/uscis_forms.csv`` and writes
``data/processed/uscis_forms_year.csv``, keeping only calendar years with all
four quarters. Counts are added up, the backlog is the year-end value, and the
processing time is the average of the quarterly medians. Run from the
repository root, after ``combine_totalforms_csv.py``::
 
    python src/visatracking/uscis_forms_by_year.py
 
This script has no functions: it reads and writes the files when it is run or
imported.
"""

from pathlib import Path

import pandas as pd

INPUT_FILE = Path("data/processed/uscis_forms.csv")
OUTPUT_FILE = Path("data/processed/uscis_forms_year.csv")

# Read the counts as whole numbers that allow blanks ("Int64")
COUNT_COLUMNS = [
    "total_forms_received",
    "forms_approved",
    "forms_denied",
    "forms_completed",
    "forms_pending_backlog",
]
quarters = pd.read_csv(INPUT_FILE, dtype={column: "Int64" for column in COUNT_COLUMNS})

# Keep only calendar years that have all 4 quarters
quarters_per_year = quarters.groupby("calendar_year")["fiscal_quarter"].nunique()
complete_years = quarters_per_year[quarters_per_year == 4].index
quarters = quarters[quarters["calendar_year"].isin(complete_years)]

# One row per calendar year and form. Grouping by title too keeps sub-types apart,
# e.g. "I-765 (DACA)" and "I-765 (Asylum)".
group = ["calendar_year", "form_category", "form_number", "form_title"]

# Received, approved, denied and completed: add up the quarters.
# min_count=1 leaves the total blank if every quarter was blank (withheld).
yearly = quarters.groupby(group, as_index=False, dropna=False).agg(
    total_forms_received=("total_forms_received", lambda x: x.sum(min_count=1)),
    forms_approved=("forms_approved", lambda x: x.sum(min_count=1)),
    forms_denied=("forms_denied", lambda x: x.sum(min_count=1)),
    forms_completed=("forms_completed", lambda x: x.sum(min_count=1)),
    average_median_processing_time_months=("median_processing_time_months", "mean"),
)

# Backlog uses the year-end value, from the
# October-December quarter (fiscal quarter 1 of the next fiscal year).
year_end = quarters[quarters["fiscal_quarter"] == 1]
year_end = year_end[group + ["forms_pending_backlog"]].rename(
    columns={"forms_pending_backlog": "forms_pending_backlog_year_end"}
)
yearly = yearly.merge(
    year_end, on=group, how="left"
)  # blank if the form had no Oct-Dec row

for column in [
    "total_forms_received",
    "forms_approved",
    "forms_denied",
    "forms_completed",
    "forms_pending_backlog_year_end",
]:
    yearly[column] = yearly[column].astype(
        "Int64"
    )  # keep counts as whole numers that allow blanks ("Int64")

# Percentages are derived from the yearly totals
completed = yearly["forms_completed"].where(
    yearly["forms_completed"] > 0
)  # prevent division by zero
yearly["percent_forms_approved"] = (yearly["forms_approved"] / completed * 100).round(1)
yearly["percent_forms_denied"] = (yearly["forms_denied"] / completed * 100).round(1)
yearly["average_median_processing_time_months"] = yearly[
    "average_median_processing_time_months"
].round(1)

# Put the columns in order and keep each year's forms in the order USCIS lists them
yearly = yearly[
    [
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
        "forms_pending_backlog_year_end",
        "average_median_processing_time_months",
    ]
]
first_seen = quarters.drop_duplicates(group).reset_index()[
    group + ["index"]
]  # where each form first appears
yearly = (
    yearly.merge(first_seen, on=group)
    .sort_values(["calendar_year", "index"])
    .drop(columns="index")
)

yearly.to_csv(OUTPUT_FILE, index=False)
print(f"Wrote {len(yearly)} rows to {OUTPUT_FILE}")
print(f"Complete calendar years: {list(complete_years)}")
