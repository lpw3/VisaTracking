"""Extract IV issuance data from monthly PDF reports into a CSV."""

import csv
import re
from pathlib import Path

import pdfplumber

MONTHS = {
    "JANUARY": 1,
    "FEBRUARY": 2,
    "MARCH": 3,
    "APRIL": 4,
    "MAY": 5,
    "JUNE": 6,
    "JULY": 7,
    "AUGUST": 8,
    "SEPTEMBER": 9,
    "OCTOBER": 10,
    "NOVEMBER": 11,
    "DECEMBER": 12,
}

# Visa class: 1–3 uppercase letters optionally followed by a digit or letter
VISA_CLASS_RE = re.compile(r"^[A-Z]{1,3}[0-9]?[A-Z]?$")
NUMBER_RE = re.compile(r"^[\d,]+$")

SKIP_PATTERNS = [
    re.compile(r"^Immigrant Visa Issuances"),
    re.compile(r"^by Foreign State"),
    re.compile(r"^or Place of Birth"),
    re.compile(r"^Post\s+Visa Class\s+Issuances"),
    re.compile(r"^Foreign State"),
    re.compile(r"^Page \d+ of \d+"),
    re.compile(r"^GRAND TOTAL"),
    re.compile(r"^\(FY \d{4}\)"),
]


def _should_skip(line: str) -> bool:
    """Check whether a line of PDF text is a header, footer or blank line to skip.
 
    Parameters
    ----------
    line : str
        One line of text from a report page.
 
    Returns
    -------
    bool
        True if the line is blank, matches one of ``SKIP_PATTERNS``, or is a
        month header like ``"January 2022 (FY 2022)"``.
    """
    stripped = line.strip()
    if not stripped:
        return True
    for pat in SKIP_PATTERNS:
        if pat.match(stripped):
            return True
    # Skip the month/year header line like "January 2022 (FY 2022)"
    return bool(re.match(r"^[A-Z][a-z]+ \d{4}", stripped))


def _parse_line(line: str) -> tuple[str, str, int] | None:
    """Split one line of PDF text into a place, a visa class and a number of issuances.
 
    Parameters
    ----------
    line : str
        One line of text from a report page.
 
    Returns
    -------
    tuple of (str, str, int) or None
        ``(location, visa_class, issuances)``, or None if the line is not a
        data row.
    """
    parts = line.strip().rsplit(None, 2)
    if len(parts) != 3:
        return None
    location, visa_class, issuances_str = parts
    if not VISA_CLASS_RE.match(visa_class):
        return None
    if not NUMBER_RE.match(issuances_str):
        return None
    return location, visa_class, int(issuances_str.replace(",", ""))


def _parse_filename(path: Path) -> tuple[int, int, str] | None:
    """Read the month, year and report type from a monthly PDF file name.
 
    Parameters
    ----------
    path : pathlib.Path
        A PDF whose name starts with the month, for example
        ``"JANUARY 2022 - IV Issuances by Post and Visa Class.pdf"``.
 
    Returns
    -------
    tuple of (int, int, str) or None
        ``(month, year, report_type)``, where ``report_type`` is ``"post"``,
        ``"fsc"`` or ``"unknown"``. None if the month and year cannot be read.
    """
    stem = path.stem  # e.g. "JANUARY 2022 - IV Issuances by Post and Visa Class"
    # Normalize spacing variations like "JANUARY2022"
    stem = re.sub(r"([A-Z]{3,})(\d{4})", r"\1 \2", stem)

    month_match = re.match(r"([A-Z]+)\s+(\d{4})", stem)
    if not month_match:
        return None
    month_name, year_str = month_match.group(1), month_match.group(2)
    month = MONTHS.get(month_name)
    if month is None:
        return None
    year = int(year_str)

    if "by Post" in path.stem:
        report_type = "post"
    elif "FSC" in path.stem or "Place of Birth" in path.stem:
        report_type = "fsc"
    else:
        report_type = "unknown"

    return month, year, report_type


def extract_pdf(path: Path) -> list[dict]:
    """Extract every data row from one monthly visa issuance PDF.
 
    Parameters
    ----------
    path : pathlib.Path
        The PDF report.
 
    Returns
    -------
    list of dict
        One dict per row, with the keys ``year``, ``month``, ``report_type``,
        ``location``, ``visa_class`` and ``issuances``.
 
    Raises
    ------
    ValueError
        If the month and year cannot be read from the file name.
    """
    parsed = _parse_filename(path)
    if parsed is None:
        raise ValueError(f"Could not parse filename: {path.name}")
    month, year, report_type = parsed

    rows = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text() or ""
            for line in text.splitlines():
                if _should_skip(line):
                    continue
                result = _parse_line(line)
                if result is None:
                    continue
                location, visa_class, issuances = result
                rows.append(
                    {
                        "year": year,
                        "month": month,
                        "report_type": report_type,
                        "location": location,
                        "visa_class": visa_class,
                        "issuances": issuances,
                    }
                )
    return rows


def extract_all(pdf_dir: Path, output_csv: Path) -> None:
    """Extract every PDF in a folder and write all the rows to one CSV file.
 
    Parameters
    ----------
    pdf_dir : pathlib.Path
        The folder with the PDF reports.
    output_csv : pathlib.Path
        The CSV file to write. Its folder is created if needed.
 
    Returns
    -------
    None
        The rows are written to ``output_csv`` and progress is printed. A PDF
        that fails is reported and skipped.
 
    Raises
    ------
    FileNotFoundError
        If ``pdf_dir`` has no PDF files.
    """
    pdf_files = sorted(pdf_dir.glob("*.pdf"))
    if not pdf_files:
        raise FileNotFoundError(f"No PDFs found in {pdf_dir}")

    all_rows = []
    for pdf_path in pdf_files:
        print(f"Processing: {pdf_path.name}")
        try:
            rows = extract_pdf(pdf_path)
            all_rows.extend(rows)
            print(f"  → {len(rows)} rows")
        except Exception as exc:
            print(f"  ERROR: {exc}")

    fieldnames = ["year", "month", "report_type", "location", "visa_class", "issuances"]
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"\nWrote {len(all_rows):,} rows to {output_csv}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Extract IV issuance data from monthly PDFs."
    )
    parser.add_argument(
        "--pdf-dir",
        type=Path,
        default=Path("data/monthly_visas_pdf"),
        help="Directory containing the PDF files",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/monthly_visas_pdf_extracted.csv"),
        help="Output CSV path",
    )
    args = parser.parse_args()
    extract_all(args.pdf_dir, args.output)
