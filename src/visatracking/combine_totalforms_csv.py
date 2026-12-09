# Combine the USCIS form data from the CSV/Excel files and from the PDFs into one CSV file.
# Run from the repository root, after the other two scripts:
#   python src/visatracking/combine_uscisforms_to_csv.py
#   python src/visatracking/pdf_transcription_uscisforms.py
#   python src/visatracking/combine_totalforms_csv.py

from pathlib import Path

import pandas as pd

CSV_EXCEL_FILE = Path(
    "data/processed/uscis_forms_csv_excel.csv"
)  # made by combine_uscisforms_to_csv.py
PDF_FILE = Path(
    "data/uscis_forms_pdf_extracted.csv"
)  # made by pdf_transcription_uscisforms.py
OUTPUT_FILE = Path("data/processed/uscis_forms.csv")

# Read the counts as whole numbers that allow blanks ("Int64"), so they aren't saved as 2021.0
COUNT_COLUMNS = [
    "total_forms_received",
    "forms_approved",
    "forms_denied",
    "forms_completed",
    "forms_pending_backlog",
]
number_types = {column: "Int64" for column in COUNT_COLUMNS}

csv_excel = pd.read_csv(CSV_EXCEL_FILE, dtype=number_types)
pdf = pd.read_csv(PDF_FILE, dtype=number_types)

# A quarter should only come from one source. If both have it, keep the CSV/Excel version.
quarter = ["fiscal_year", "fiscal_quarter"]
in_both = pdf[quarter].drop_duplicates().merge(csv_excel[quarter].drop_duplicates())
if not in_both.empty:
    print(
        f"These quarters are in both sources; using the CSV/Excel rows:\n{in_both.to_string(index=False)}"
    )
    pdf = pdf.merge(
        in_both, how="left", indicator=True
    )  # mark the PDF rows from those quarters
    pdf = pdf[pdf["_merge"] == "left_only"].drop(columns="_merge")  # and drop them

combined = pd.concat([pdf, csv_excel], ignore_index=True)  # stack the two tables
combined = combined.sort_values(
    quarter, kind="stable"
)  # oldest quarter first, rows in their original order
combined.to_csv(OUTPUT_FILE, index=False)

# Print which quarters are in the file, so a missing one is easy to spot
quarters = combined[quarter].drop_duplicates()
labels = [f"FY{year} Q{q}" for year, q in quarters.itertuples(index=False)]
print(f"Wrote {len(combined)} rows to {OUTPUT_FILE}")
print(f"{len(labels)} quarters: {', '.join(labels)}")
