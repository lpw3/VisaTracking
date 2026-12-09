# Functional Specification

## Overview

The project, VisaTracking, turns U.S. government visa and immigration reports into clean, cited CSV datasets, and shows them in a web app that non-experts can use without code. 

Version 1 covers two sources:
- **State Department monthly immigrant visa (IV) issuances** from January 2021 to February 2026, by country of chargeability or place of birth and by consular post. Fiscal year 2022 and earlier are transcribed from PDFs; FY 2023 onward are derived from Excel files.
- **USCIS quarterly "All Forms" reports**, from January 2021 (FY 2021 Q2) to June 2026 (FY 2026 Q3). These data include forms received, approved, denied, completed, and pending, and median processing time, by form. Data for FY 2021 are transcribed from PDFs; data for FY 2022 and 2023 are derived from CSV files; data for FY 2024 onwards are derived from Excel files. 

This document covers VisaTracking's anticipated users, the needs/desires of these users, and how users might interact with VisaTracking. See design/component_spec.md for more information on how the project's various parts are built. This document draws on user stories that can be found in design/userstories.md

## Who are the users and what do they know?

Anticipated users of VisaTracking fall into three main categories, each with varying domain expertise and programming skills:

| User | Examples (user stories) | Immigration expertise | Data and programming skills | How they use VisaTracking |
|---|---|---|---|---|
| Public knowledge seeker | Visa applicants and families (1-4, 11, 12, 18), students and teachers (32), interested public (16) | Varying, but possibly limited: may not know visa class codes, for example | None or possibly limited to spreadsheets | Web app: pick filters, read charts and plain-language notes |
| Domain Expert | Journalists (5, 10), attorneys (14), legislative aides (15), researchers (6, 17, 21, 23, 24) | High in their field | Low to moderate; can open a CSV | Web app plus CSV downloads with citations |
| Programmer or data analyst | Data scientists (13, 20, 33), PhD students (8), team contributors | Low to moderate | Python and pandas, Git | Run the build scripts, read the CSVs in data/processed/, call data_manager and data_visualization |

Most users will not touch code; the web app and the CSV files are the main interace. The python interface serves contributors and technical analysts. 

Users are assumed to know: What a country is, and that the numbers are counts per period. 

Users are not assumed to know: Visa class codes (e.g. IR1, F2A), form numbers (I-130), fiscal years starting in October, or how State and USCIS reports differ. The system explains these wherever it shows them. 

## What information do users want from VisaTracking?

Users want to know how many visas are issued and how long immigration forms take to process, for a place and a period they choose, with a source they can cite. Version 1 answers the questions in the first table.

| Question users ask | Answered by | Version 1 |
| --- | --- | --- |
| How many immigrant visas went to people from a country, by month or year? | `issuances_by_country.csv`, web app | Yes |
| How many visas did a consulate issue, by visa class? | `issuances_by_post.csv` | Yes (CSV and Python only) |
| Which visa classes make up a country's issuances, and how has that changed? | `issuances_by_country.csv`, web app "Over time" tab | Yes |
| How do several countries compare in one fiscal year? | Web app "Compare" and "Table" tabs | Yes |
| What were the yearly totals across all countries or posts? | `issuances_by_country_years.csv`, `issuances_by_post_years.csv` | Yes, complete calendar years only |
| How many forms of a type did USCIS receive, approve and deny each quarter? | `uscis_forms.csv`, web app "USCIS forms" tab | Yes |
| What share of completed forms were approved or denied? | `percent_forms_approved`, `percent_forms_denied`, web app "USCIS forms" tab (approval rate) | Yes |
| How big is the USCIS backlog, and how long does a form take? | `forms_pending_backlog`, `median_processing_time_months`, web app "USCIS forms" tab | Yes |
| Where do these numbers come from? | `source_file` column, source note under every chart | Yes |

**Not in Version 1:** A personal wait-time estimate from a case number or filing date (stories 1, 4, 18), visa refusals and refusal reasons (7, 8, 9, 25), non-immigrant visas such as F-1 and B1/B2 (10, 24, 25), Visa Bulletin cutoff dates (28, 29), H-1B lottery results (26), field-office wait times (22), the National Visa Center stage (27), email alerts (30), and a Spanish version (11).

## Use cases

Six use cases are covered in Version 1. 

### Use case 1: See visas issued to one country over time

**User:** Public info-seeker (stories 6, 16, 32). 
**Goal:** Find out how many immigrant visas went to people from one country in a fiscal year.

1. The user opens the web app and picks a country under "Where from".
2. The app shows the year's total for that country and the change from the year before.
3. The user picks a visa type group (for example "Immediate relatives") and, optionally, one category within it.
4. The "Over time" tab shows a line chart of visas issued each month, with the chosen fiscal year shaded and a source note below.
5. If the year is not finished, the label says "so far" and a note says how many months are in.

### Use case 2: Compare countries and download the numbers

**User:** Domain expert (stories 14, 15, 21). 
**Goal:** Compare up to five countries in one fiscal year and keep the data for a memo.

1. The user opens the "Compare" tab and adds countries, up to five.
2. The app draws one line per country, using colors chosen to stay distinct for people with color blindness.
3. The "Table" tab lists every country for the year, searchable by name.
4. The user clicks the download button and gets a CSV of exactly what is on screen, with the source citation.

### Use case 3: Get a ready-made dataset without code

**User:** Researcher or analyst (stories 8, 13, 24). 
**Goal:** Generate one CSV of issuances by country, post or USCIS form.

1. The user downloads a file from `data/processed/` on GitHub.
2. The user opens it in a spreadsheet or pandas and filters by year, month, country or post, and visa class.
3. For yearly figures, the user opens the matching `_years.csv` file, which only includes years with all 12 months.
4. The `source_file` column tells the user which State Department report each row came from.

### Use case 4: Add a new month or quarter and rebuild

**User:** Contributor. 
**Goal:** Bring the datasets up to date after the State Department or USCIS publishes a new report.

1. The contributor downloads the report by hand and saves it in the matching `data/` folder, keeping the published file name.
2. The contributor runs the build scripts in order (see Programming interface).
3. Each script checks every file: the rows must add up to the file's own total, and the month in the title must match the file name. A file that fails stops the build with a message naming the file.
4. The scripts print the row counts and date range, and list any visa class not yet in `data/lookups/visa_classes.csv`.
5. The contributor adds any new codes to the lookup, runs `ruff check --fix . && ruff format .`, and opens a pull request with the new data.

### Use case 5: Query and chart the data in Python

**User:** Programmer (story 33). 
**Goal:** Generate a filtered table and a chart for a report or notebook.

1. The programmer calls `data_manager.query(...)` with a dataset, places, visa classes, a date range and a period length.
2. The function returns a table plus a list of notes (for example, that a year is incomplete or a code was renamed).
3. The programmer passes the table to `data_visualization.make_chart(...)` and gets a Plotly figure plus a plain table of the same numbers.
4. The programmer saves the chart with `save_html(fig, path)`.

### Use case 6: Track USCIS approvals and backlog for a form

**User:** Journalist or analyst (stories 5, 12, 20). 
**Goal:** See approval rate, backlog and processing time for one form over several years.

1. The user opens the "USCIS forms" tab in the web app, picks up to five forms (or one type of a form, like I-130 Immediate Relative) and what to show: backlog, median processing time, approval rate, or forms received, approved, denied or completed.
2. The tab draws one line per form by fiscal quarter, with the numbers in a table below, and the user can download them as a CSV.
3. A form that USCIS splits into rows is added up, except for processing time, which cannot be added. For that the user picks one type at a time, because the types can differ a lot (in FY2026 Q3 the median for I-130 was 13.0 months for an immediate relative and 43.3 months for any other relative).

The user can also work from the files directly:

1. The user opens `data/processed/uscis_forms.csv` (by quarter) or `uscis_forms_year.csv` (by calendar year).
2. The user filters on `form_number`, for example I-130, and adds up its rows where USCIS splits the form into types.
3. The user reads `percent_forms_approved`, `forms_pending_backlog` and `median_processing_time_months` (or their yearly versions).
4. Blank cells mean USCIS withheld or did not report the value; they are never zero.

## Programming interface

Programmers may use VisaTracking through three layers: build scripts that turn raw reports into CSVs, the CSV datasets themselves, and two Python modules that query and chart them. All commands run from the repository root, in the `visaenv` environment from `environment.yml`.

### Build scripts

Run each chain in this order. Every script is in `src/visatracking/` and is run as `python src/visatracking/<script>.py`.

| Order | Script | Reads | Writes |
| --- | --- | --- | --- |
| Visas 1 | `pdf_transcription.py` | `data/monthly_visas_pdf/*.pdf` | `data/monthly_visas_pdf_extracted.csv` |
| Visas 2 | `combine_to_csv.py` | `data/monthly_visa_excel/*.xlsx` | `issuances_by_post.csv`, `issuances_by_country.csv`, and their `_years.csv` versions |
| Visas 3 | `combine_totalvisa_csv.py` | the step 1 and step 2 outputs | the same four files, with the PDF months added |
| USCIS 1 | `combine_uscisforms_to_csv.py` | `data/uscis_form_data_csv_excel/*` | `uscis_forms_csv_excel.csv` |
| USCIS 2 | `pdf_transcription_uscisforms.py` | `data/uscis_form_data_pdf/*.pdf` | `data/uscis_forms_pdf_extracted.csv` |
| USCIS 3 | `combine_totalforms_csv.py` | the USCIS 1 and 2 outputs | `uscis_forms.csv` |
| USCIS 4 | `uscis_forms_by_year.py` | `uscis_forms.csv` | `uscis_forms_year.csv` |

Outputs will be exported to `data/processed/` unless a path is given. A script that finds a bad file stops with a `ValueError` naming it; it never writes a partial file.

### Datasets

| File | One row per | Columns |
| --- | --- | --- |
| `issuances_by_country.csv` | month, country, visa class | `year`, `month`, `country`, `visa_class`, `issuances`, `source_file` |
| `issuances_by_post.csv` | month, consular post, visa class | `year`, `month`, `post`, `visa_class`, `issuances`, `source_file` |
| `issuances_by_country_years.csv`, `issuances_by_post_years.csv` | calendar year, country or post, visa class | `year`, `country` or `post`, `visa_class`, `issuances` |
| `uscis_forms.csv` | fiscal quarter, form row | `fiscal_quarter`, `fiscal_year`, `calendar_year`, `form_category`, `form_number`, `form_title`, `total_forms_received`, `forms_approved`, `percent_forms_approved`, `forms_denied`, `percent_forms_denied`, `forms_completed`, `forms_pending_backlog`, `median_processing_time_months` |
| `uscis_forms_year.csv` | calendar year, form row | as above without the quarter columns; `forms_pending_backlog_year_end` and `average_median_processing_time_months` replace the quarterly backlog and time |

`year` and `month` in the visa files are calendar values. In the visa files, rows with "All" as the country or post are totals across all of them; leave them out before adding rows up.

### Python functions

| Function | Parameters | Returns | Errors |
| --- | --- | --- | --- |
| `data_manager.query(dataset, places, visa_classes, start, end, granularity="month", visa_type="IV", group_by="class")` | `dataset`: "country" or "post"; `places`, `visa_classes`: a list or "all"; `start`, `end`: "YYYY-MM"; `granularity`: "month", "fiscal\_year" or "calendar\_year"; `group_by`: "class" or "family" | `(table, notes)`: a DataFrame with `period`, `name`, `visa_class`, `issuances`, and a list of notes to show the user | `ValueError` naming a missing filter, an unknown option, or a start after the end |
| `data_visualization.make_chart(table, chart_type="line", color_by="visa_class", title="", source_note="")` | a `query` table; `chart_type`: "line" or "bar"; `color_by`: "name" or "visa\_class" | `(figure, table_version)`: a Plotly figure and a plain table of the same numbers for screen readers | `ValueError` for an unknown chart type or `color_by`; an empty table gives a figure that says there is nothing to plot |
| `data_visualization.save_html(fig, path)` | a figure and a file path | writes a web page that loads Plotly from the internet | none of its own |

Example:

```python
from visatracking import data_manager, data_visualization

table, notes = data_manager.query("post", "all", ["IR1"], "2023-01", "2023-12")
fig, table_version = data_visualization.make_chart(
    table, "bar", color_by="name", title="IR1"
)
data_visualization.save_html(fig, "ir1_by_post.html")
```

The web app starts with `python -m visatracking.app` (after `pip install -e .`), serves at http://127.0.0.1:8050, and reads the same CSV files through `data_manager`.

## Data conventions and limits

Every user, in the app or in the CSVs, needs these rules to read the numbers correctly.

- **Missing rows mean zero.** The State Department lists only non-zero combinations. The app fills in zeros only while a visa class or post was in use, and leaves a gap outside that range, so a retired code does not look like a drop to zero.
- **Blank is not zero.** In the USCIS files, `-` becomes 0, but `D` (withheld for privacy), `H` (hidden so a `D` can't be worked out) and `N/A` become blank. Sums over blanks leave them out, so some yearly totals are slightly low.
- **Calendar and fiscal years differ.** The federal fiscal year runs October to September. The visa CSVs use calendar `year` and `month`; the app's year menu uses fiscal years; the USCIS files carry both.
- **Codes and forms change.** Visa classes SI, SQ and CQ became SI1‚ÄìSI3 and SQ1‚ÄìSQ3 in fiscal year 2022; compare across the change with `group_by="family"`. USCIS split I-765 into four rows and I-130 into two, and renamed I-131 several times. Add a form's rows by `form_number` to compare across years.
- **Reports disagree slightly.** A State Department file's rows always add up to its own total, and the by-country and by-post totals match each month. USCIS form rows come within a few forms of the file's TOTAL row, except fiscal year 2024 Q4 (931 short in USCIS's own file).
- **Visas and forms, not people.** Issuances count visas, not people, and include no refusals. USCIS counts forms; one person can file several.
- **Numbers can be revised.** Both agencies may revise past figures. In the visa files, each row's `source_file` names the report version it came from.
