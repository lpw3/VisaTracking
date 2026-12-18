## Use Cases

### Use case 1: See visas issued to one country over time

**User:** Public info-seeker (user stories 6, 16, 32). 
**Goal:** Find out how many immigrant visas went to people from one country in a fiscal year.

1. The user opens the web app and picks a country under "Where from".
2. The app shows the year's total for that country and the change from the year before.
3. The user picks a visa type group (for example "Immediate relatives") and, optionally, one category within it.
4. The "Over time" tab shows a line chart of visas issued each month, with the chosen fiscal year shaded and a source note below.
5. If the year is not finished, the label says "so far" and a note says how many months are in.

### Use case 2: Compare countries and download the numbers

**User:** Domain expert (user stories 14, 15, 21). 
**Goal:** Compare up to five countries in one fiscal year and keep the data for a memo.

1. The user opens the "Compare" tab and adds countries, up to five.
2. The app draws one line per country, using colors chosen to stay distinct for people with color blindness.
3. The "Table" tab lists every country for the year, searchable by name.
4. The user clicks the download button and gets a CSV of exactly what is on screen, with the source citation.

### Use case 3: Get a ready-made dataset without code

**User:** Researcher or analyst (user stories 8, 13, 24). 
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

**User:** Programmer (user story 33). 
**Goal:** Generate a filtered table and a chart for a report or notebook.

1. The programmer calls `data_manager.query(...)` with a dataset, places, visa classes, a date range and a period length.
2. The function returns a table plus a list of notes (for example, that a year is incomplete or a code was renamed).
3. The programmer passes the table to `data_visualization.make_chart(...)` and gets a Plotly figure plus a plain table of the same numbers.
4. The programmer saves the chart with `save_html(fig, path)`.

### Use case 6: Track USCIS approvals and backlog for a form

**User:** Journalist or analyst (user stories 5, 12, 20). 
**Goal:** See approval rate, backlog and processing time for one form over several years.

1. The user opens the "USCIS forms" tab in the web app, picks up to five forms (or one type of a form, like I-130 Immediate Relative) and what to show: backlog, median processing time, approval rate, or forms received, approved, denied or completed.
2. The tab draws one line per form by fiscal quarter, with the numbers in a table below, and the user can download them as a CSV.
3. A form that USCIS splits into rows is added up, except for processing time, which cannot be added. For that the user picks one type at a time, because the types can differ a lot (in FY2026 Q3 the median for I-130 was 13.0 months for an immediate relative and 43.3 months for any other relative).

### Use cases not supported by Version 1: Personalized estimates based on historic wait times

**User:** The Visa Seeker (user stories 1, 2, 3).
**Goal:** Calculate an estimated wait time for their specific visa based on historical data.

##  Version Plans
**V1:** Data compiled across year, visa type, and country. Examples of data type include issues, approvals, denials, wait times, refusal reasons, etc.
- Raw data as CSV files (pulled from multiple spreadsheets and PDF files)
- User friendly data visualization of major topics for quick view

**V2:** Resources for visa seekers such as personalized estimates.

