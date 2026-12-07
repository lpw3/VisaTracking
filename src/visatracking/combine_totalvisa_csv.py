# Add the historic visa issuance data (converted from PDFs) to the combined CSV files in data/processed.
# Run from the repository root with:  python src/visatracking/combine_totalvisa_csv.py

from pathlib import Path

import pandas as pd

PDF_CSV = Path("data/monthly_visas_pdf_extracted.csv")
OUTPUT_FOLDER = Path("data/processed")

pdf = pd.read_csv(
    PDF_CSV
)  # columns: year, month, report_type, location, visa_class, issuances

pdf["source_file"] = PDF_CSV.name  # add source file column

# Use report_type to assign each row to issuances_by_post or issuances_by_country
for report_type, name_column, output_name in [
    ("post", "post", "issuances_by_post.csv"),
    ("fsc", "country", "issuances_by_country.csv"),
]:
    new = pdf[pdf["report_type"] == report_type]  # keep only this report's rows
    new = new.rename(
        columns={"location": name_column}
    )  # "location" -> "post" or "country"
    new = new[["year", "month", name_column, "visa_class", "issuances", "source_file"]]

    existing = pd.read_csv(OUTPUT_FOLDER / output_name)
    existing = existing[existing["source_file"] != PDF_CSV.name]

    combined = pd.concat(
        [existing, new], ignore_index=True
    )  # stack rows from the two tables
    combined = combined.sort_values(["year", "month", name_column, "visa_class"])
    combined.to_csv(OUTPUT_FOLDER / output_name, index=False)
    first = combined.sort_values(["year", "month"]).iloc[0]  # earliest row month/year
    last = combined.sort_values(["year", "month"]).iloc[-1]  # latest row month/year
    print(
        f"{output_name}: added {len(new)} rows, now {len(combined)} rows "  # print size and date range of new combined file
        f"from {first['month']}/{first['year']} to {last['month']}/{last['year']}"
    )
