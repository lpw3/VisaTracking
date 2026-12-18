"""Extract USCIS quarterly "All Forms" data from PDF reports into a CSV.

The text in these PDFs has stray spaces inside numbers ("3 09" for 309), so
reading the text line by line doesn't work. Instead, this script looks at
where each word sits on the page: words in the same row and the same column
belong to the same cell, and their pieces are glued back together.

Run from the repository root with:
    python src/visatracking/pdf_transcription_uscisforms.py
"""

from pathlib import Path

import pandas as pd
import pdfplumber

# Keep columns consistent with combined csv files from combine_uscisforms_to_csv.py
from visatracking.combine_uscisforms_to_csv import (
    check_total,
    finish_table,
    table_from_rows,
)


def column_edges(page):
    """Find where the quarter's number columns and the data start on a page.

    Parameters
    ----------
    page : pdfplumber.page.Page
        One page of a USCIS report.

    Returns
    -------
    edges : list of float or None
        The left edges of the six number columns plus the start of the next
        column, or None if the page has no data table.
    data_top : float or None
        The y position where the data starts, or None if the page has no data
        table.
    """
    for table in page.find_tables():
        for row in table.rows:
            cells = row.cells  # each cell is (x0, top, x1, bottom), or None if merged
            if len(cells) >= 9 and all(cell is not None for cell in cells[2:9]):
                return [cell[0] for cell in cells[2:9]], row.bbox[
                    1
                ]  # defines edges and where data starts
    return None, None


def group_into_lines(words):
    """Group the words on a page into lines by their height.

    Parameters
    ----------
    words : list of dict
        Words from ``pdfplumber``'s ``extract_words``, each with ``top`` and
        ``x0`` positions.

    Returns
    -------
    list of list of dict
        The lines from top to bottom. Words less than 3 points apart in height
        are in the same line.
    """
    lines = []
    for word in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if (
            lines and abs(word["top"] - lines[-1][0]["top"]) < 3
        ):  # same height as the line before
            lines[-1].append(word)
        else:
            lines.append([word])
    return lines


def page_rows(page, description_x):
    """Read the data rows on one page, recombining split numbers back together.

    Parameters
    ----------
    page : pdfplumber.page.Page
        One page of a USCIS report.
    description_x : float
        The x position where the description (title) column starts.

    Returns
    -------
    list of list of str
        One row per line, as eight text cells: form, title and the six number
        columns. A page with no data table returns an empty list.
    """
    edges, data_top = column_edges(page)
    if edges is None:  # a page of footnotes: no data
        return []

    words = [w for w in page.extract_words(x_tolerance=1.5) if w["top"] >= data_top - 2]
    rows = []
    for line in group_into_lines(words):
        line = sorted(line, key=lambda w: w["x0"])  # left to right
        form = " ".join(w["text"] for w in line if w["x0"] < description_x)
        title = " ".join(
            w["text"] for w in line if description_x <= w["x0"] < edges[0] - 2
        )
        numbers = []
        for left, right in zip(
            edges[:-1], edges[1:], strict=True
        ):  # the 6 quarter columns
            pieces = [w["text"] for w in line if left - 2 <= w["x0"] < right - 2]
            numbers.append("".join(pieces))  # glue "3" + "09" back into "309"
        rows.append([form, title] + numbers)
    return rows


def extract_pdf(path):
    """Extract every data row from one USCIS PDF report and print its total check.

    Parameters
    ----------
    path : pathlib.Path
        The PDF report. Its name must contain the fiscal year and quarter, for
        example ``"quarterly_all_forms_fy2021_q2.pdf"``.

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
    rows = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            header = [w for w in page.extract_words() if w["text"] == "Description"]
            if not header:  # footnote pages have no "Description" header
                continue
            description_x = header[0]["x0"] - 3  # the description column starts here
            rows.extend(page_rows(page, description_x))
    table = table_from_rows(rows, path)
    check_total(table, path)
    return table


def extract_all(pdf_dir, output_csv):
    """Extract every USCIS PDF in a folder and write the combined table to one CSV file.

    Parameters
    ----------
    pdf_dir : str or pathlib.Path
        The folder with the PDF reports.
    output_csv : str or pathlib.Path
        The CSV file to write. Its folder is created if needed.

    Returns
    -------
    None
        The table from ``finish_table`` is written to ``output_csv`` and
        progress is printed.

    Raises
    ------
    FileNotFoundError
        If ``pdf_dir`` has no PDF files.
    """
    pdf_files = sorted(Path(pdf_dir).glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(f"No PDFs found in {pdf_dir}")

    tables = []
    for pdf_path in pdf_files:
        print(f"Processing: {pdf_path.name}")
        tables.append(extract_pdf(pdf_path))

    combined = finish_table(pd.concat(tables, ignore_index=True))
    output_csv = Path(output_csv)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output_csv, index=False)
    print(f"\nWrote {len(combined):,} rows to {output_csv}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Extract USCIS form data from quarterly PDFs."
    )
    parser.add_argument(
        "--pdf-dir",
        type=Path,
        default=Path("data/uscis_form_data_pdf"),
        help="Directory containing the PDF files",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/uscis_forms_pdf_extracted.csv"),
        help="Output CSV path",
    )
    args = parser.parse_args()
    extract_all(args.pdf_dir, args.output)
