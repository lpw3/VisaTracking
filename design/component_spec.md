# Component Specification

## Overview

The project has two halves. The build side takes files published by the State Department and USCIS and turns them into clean CSV datasets. The app side lets someone pick filters, see a chart, and download the data with citations.

V1 covers both immigrant (IV) and non-immigrant (NIV) visas. The State Department publishes the two in the same layout, so most of the code is shared. The differences are listed under "What the data looks like".

Build side: Source Registry, Raw File Intake, Table Extractor, Dataset Builder, Metadata Catalog.
App side: Data Manager, Visualization Manager, Web App.

## What the data looks like

For V1 we are using the State Department's monthly immigrant visa (IV) and non-immigrant visa (NIV) issuance reports for FY2022 to FY2026. USCIS quarterly "All Forms" data goes into the datasets too. It was left out of the charts at first (decision from 12/3, see #11, which only mentioned immigrant visas; NIV was added to V1 after that), but on 12/9 we added one "USCIS forms" tab to the app. It shows forms received, approved, denied and waiting, approval rate and median processing time by form and fiscal quarter, and it is kept apart from the visa numbers because it counts forms, not visas. The stories about wait times and approval rates (1 to 4, 11 to 13, 16 to 20) are now covered for USCIS forms. Consular visa wait times are not in our data, so those stay for a later version.

For each visa type the State Department publishes two reports every month: issuances by nationality (the file name says "FSC or Place of Birth", FSC being foreign state of chargeability) and issuances by consular post. FY2022 months are PDFs and FY2023 onward are Excel. We opened a sample of each for immigrant visas (the October 2021 and January 2022 nationality PDFs, the October 2021 post PDF, the October 2022 nationality and post Excel files, and the October 2025 nationality Excel). What held across all of them:

- Three columns: country (or post), visa class, issuances. A GRAND TOTAL row at the end.
- The month and fiscal year are only in a title line like "October 2021 (FY 2022)", not in a column.
- Only non-zero combinations are listed. A missing row means zero.
- The FY2022 PDFs have a real text layer, so pdfplumber reads them directly and we have not needed OCR.
- Every file's rows add up exactly to its own GRAND TOTAL.
- A few visa class codes changed during FY2022. SQ and CQ stop after June 2022 and SQ1 to SQ3 start in July 2022, and SI is replaced by SI1 to SI3 around the same time (the numbers for SI are small).
- The two reports describe the same issuances. In the two months we could compare, the grand totals were equal. In October 2022 every class total matched. In October 2021 IR1 and IR2 were each off by one case between the reports.

The NIV reports come as "by Nationality" and "by Post" files with the same title banner, the same three columns and the same GRAND TOTAL row. We opened the October 2021 nationality PDF (75 pages, all text) and the October 2025 nationality and post Excel files. All three add up to their own totals, and in October 2025 the nationality and post reports have the same grand total (814,846) and identical totals for all 69 visa classes. The differences from the immigrant files:

- Visa class codes are not all short. B1/B2, C1/D and C4/D3 have slashes, BBBCC, BBBCV and NATO2 to NATO6 are five characters, and D and I are one letter. B1/B2 and BBBCC together are about 84% of all issuances in October 2025.
- We did not see the code change that the immigrant codes had. 67 codes appear in both October 2021 and October 2025, and the few that don't look like months with no issuances. That is one month on each side, so it is not settled.
- The nationality column has entries that are not countries: "*Non-Nationality Based Issuances" (real rows, with the asterisk as part of the name), "British National Overseas (Hong Kong) Passport" and "Palestinian Authority Travel Document".
- The nationality files end with a footnote about non-nationality based issuances. In Excel it is a row below the GRAND TOTAL. In the PDF it is the whole last page.
- Immigrant reports count by country of chargeability or place of birth, NIV reports by nationality. These are not always the same thing.
- Post names include `N`Djamena` and `Osaka/Kobe`, so post names should not be used in file names or paths. There are 216 posts in the October 2025 NIV report.
- The files are bigger: 814,846 issuances in October 2025 against 52,400 for immigrant visas, about 3,100 to 3,900 rows a month, and the October 2021 nationality PDF is 1.1 MB.
- These reports count issuances only. There are no refusals. V1 sticks to issuances, so the stories that need refusals (7, 8, 9 and part of 25) are left for a later version.

The USCIS file is one quarter per workbook, with forms in rows and received / approved / denied / completions / pending / median processing time (months) in columns. Things that will bite: footnote numbers are stuck onto form names (`I-58912`) and the number changes from file to file; the same form code appears on several rows (I-130, I-485, I-765, I-131, N-400), so form alone is not a key; and the TOTAL row leaves out the DS-230 and EOIR Adjustment rows (footnote 22).

## Datasets

These are the tables everything else agrees on.

| Dataset | Columns |
|---|---|
| issuances_by_country | month (first day of month), fiscal_year, visa_type, country, country_raw, visa_class, issuances, source_id |
| issuances_by_post | month, fiscal_year, visa_type, post_id, post, visa_class, issuances, source_id |
| uscis_all_forms | fiscal_year, quarter, category, form, form_title, received, approved, denied, completions, pending, processing_time_months, source_id |

Here visa_type is IV or NIV, and country means country of chargeability or place of birth for IV and nationality for NIV.

Lookup tables, kept as CSV files in `data/lookups/` (first draft in PR #16, with a README there):

- visa_classes: visa_type, code, description, category, class_family, reporting_note, source, confidence, notes. It is keyed on visa_type and code together, because E1, E2, E3, F1 and T5 mean different things for immigrant and non-immigrant visas.
- posts: post_id, post, country, region, plus the UN region, continent and a review column. Region is the UN sub-region except that Mexico has its own, so Central America means Belize, Guatemala, Honduras, El Salvador, Nicaragua, Costa Rica and Panama.
- an alias and flag list for country names, not a table. It joins "China - mainland born" (immigrant) with "China - mainland" (non-immigrant) and "Macau" with "Macau S.A.R.", and flags the entries that are not countries ("*Non-Nationality Based Issuances", "British National Overseas (Hong Kong) Passport", "Palestinian Authority Travel Document").

Each class code's and post's first and last month seen are worked out by the Dataset Builder from every month it loads. They go in the build output and are not edited by hand.

The data files live in git: the raw downloads in `data/raw/` and the built CSVs in `data/processed/`, so a fresh clone has everything. We estimate about 60 MB in total with NIV (a rough guess, we have not seen an NIV by-Post PDF), and the largest single file we have seen is about 1.1 MB, well under GitHub's limits for a single file.

Zero rows are not stored. The Data Manager fills them in as zeros between a class code's (or post's) first and last month seen, and leaves a gap outside that range. Otherwise a retired code like SI would look like it dropped to zero, and so would a post that opened or closed, when really the code or post was not in use. Plotly breaks a line at a gap. For USCIS we only keep the quarter columns, since the fiscal-year-to-date ones can be rebuilt.

## Components

### 1. Source Registry (from #7)

What it does: keeps the list of every source we use, with publisher, report name, the URL of each file, format, period covered, citation text, and when we last retrieved it. We can't just build URLs by formula. USCIS files sit under two different folders (`/data/` and `/reports/`) and some have a `_v1` suffix and some don't, and the two October 2021 State Department PDFs we downloaded were named `OCTOBER2021 - ...` and `OCTOBER 2021 - ...`. The sources behind the lookup tables go in the Registry too (22 CFR 42.11 and 41.12, State's Immigrant and Nonimmigrant Visa Symbols lists, the FY2024 Annual Report's Table II, the Visa Bulletin), so every class description can be traced.

Takes in: source records we enter (publisher, report, URL, format, period, cadence), and, from Raw File Intake, a record of each file we have (name, date retrieved, by hand or by script).

Gives back: the list of expected files to Raw File Intake (id, URL, format, month); citation text and link for a source id to the Dataset Builder, Data Manager and Sources page.

When something is wrong: a record missing a required field is rejected and the field is named. A duplicate URL gives a warning pointing at the existing record. A broken link is marked "link broken" and we keep the last working URL and file. A source not checked successfully within one cadence period is marked "possibly stale".

Checks: a valid record returns a citation with title, publisher, period and link. A record with no URL is rejected with "URL required". Raw File Intake only ever gets active sources.

### 2. Raw File Intake (#12)

What it does: gets the downloaded files into `data/raw/` and checks that we have all of them. The State Department files are downloaded by hand, because a quick scripted request to travel.state.gov was refused with a 403 while the same files download fine in a browser. So the work here is a fixed place for the files, a Registry entry for each one, and a check that compares the months we expect against the files that are actually there. File names are not consistent (`OCTOBER2021 - ...` and `OCTOBER 2021 - ...`), so the check goes by the month printed inside each file, using the same title-line reader as the Table Extractor, not by the file name.

Fetching files automatically is left for later. The USCIS listing page can be read by script to find its file links (the URLs don't follow a pattern, so the links have to be read from the page). If we add that, it plugs in here and nothing else in the pipeline changes.

Takes in: the files we download, and the list of expected months and reports from the Source Registry.

Gives back: raw files under `data/raw/<source_id>/`, a record of each file for the Registry (name, month found inside it, size, date retrieved, by hand or by script), and a list of files that are missing, duplicated or unexpected.

When something is wrong: a month with no file is listed as missing and shows up in the build report. Two files for the same month and report are listed as duplicates, and neither is used until someone picks one. A file whose month we don't expect is listed as unexpected. Nothing is overwritten or deleted.

Checks: a folder with a file for every expected month reports nothing missing. Taking one file out reports that month as missing. Two copies of the same month are listed as duplicates. `OCTOBER2021 - ...` and `OCTOBER 2021 - ...` are both recognized as October 2021.

### 3. Table Extractor (#11)

What it does: turns one raw file into a plain table. There are three readers.

- State Department PDF: read the text layer with pdfplumber and match each line as `name, visa class, number`, taking the last piece as the number and the piece before it as the class, with no assumption about how long the class code is or what it looks like (NIV has B1/B2, BBBCC and D). Skip the title, header and "Page N of M" lines. OCR only comes in if a page has no text layer, which we have not seen yet.
- State Department Excel: skip the two banner rows, read the three columns, and stop at the GRAND TOTAL row. Anything below it, like the NIV footnote, is ignored.
- USCIS All Forms: find the header row, carry the category down from the divider rows, strip the footnote digits off form names, drop the footnote text at the bottom.

All of them read the month and fiscal year out of the title line, and drop the GRAND TOTAL row after using it to check the file. A leading `*` on a name is part of the name, not a footnote marker: the "*Non-Nationality Based Issuances" rows are real data (they add up to 66 issuances in October 2025). The three lines of NIV footnote text on the last PDF page are on a short list of known lines to ignore.

Takes in: file path, source id, report type (immigrant or non-immigrant, by country or by post).

Gives back: a table (month, fiscal_year, name, visa_class, issuances, plus the printed grand total), or the USCIS form table.

When something is wrong: if the rows don't add up to the GRAND TOTAL, if any line can't be parsed (other than the known footnote lines), or if the month can't be found, nothing is returned and the error says which file, page and line. We never pass on a partial table. A password-protected or unreadable PDF returns "cannot open".

Checks, immigrant visas: the October 2021 nationality PDF gives 1,468 rows adding up to 36,245. The January 2022 one gives 1,460 rows and 33,039. The October 2021 post PDF gives 1,271 rows and 36,245. The October 2022 post Excel gives 1,386 rows and 44,750. The October 2025 nationality Excel gives 1,681 rows and 52,400.

Checks, non-immigrant visas: the October 2021 nationality PDF gives 3,105 rows adding up to 296,442, with its three footnote lines ignored. The October 2025 post Excel gives 3,936 rows and 814,846, and the nationality Excel gives 3,312 rows and 814,846 even though it has a footnote row below the grand total.

A copy of a file with one number changed should fail the total check.

### 4. Dataset Builder (from #7, "create datasets")

What it does: runs the extractor over every raw file, stacks all the months, applies the lookups (class codes, the country alias and flag list, post to country), works out each class code's and post's first and last month seen, and writes the CSVs into `data/processed/`. For the SI, SQ and CQ notes it also records the first month the numbered codes (SI1 to SI3, SQ1 to SQ3) appear, so the warning date comes from the data and not from an assumption. It also compares the two State Department reports month by month, separately for immigrant and non-immigrant visas: the grand totals must be equal (a failure if not), and class totals should be equal or very close (a warning if not, since October 2021 differs by one case).

Takes in: extracted tables, the lookup tables, and a list of which sources to include.

Gives back: `issuances_by_country.csv`, `issuances_by_post.csv`, `uscis_all_forms.csv`, and a build report with rows per month, files that failed, and any codes or names that were not in a lookup.

When something is wrong: a month that failed extraction is left out and listed in the report, so a gap is never silent. A class code, country or post that is not in a lookup is kept as published and listed as unmapped, not dropped. The "Department" entry in the non-immigrant by-Post report is not a post and has no country. It is kept, because the grand total only adds up with it.

Checks: building from the eight sample files (five immigrant, three non-immigrant) gives the row counts above. Adding a row with a made-up class code shows up in the unmapped list. Two reports with different grand totals for the same month fail the build for that month.

### 5. Metadata Catalog (from #7)

What it does: holds the lookup tables and a summary of what is in the datasets: which months exist for each one and which countries, posts and visa classes appear. The app uses it to fill the dropdowns, so people only see choices that return data.

Takes in: the lookup tables (CSV files kept in the repo, edited by hand by the maintainers and by open source contributors through pull requests) and the processed datasets.

Gives back: option lists for a dataset, the description and category for a class code, coverage per dataset, and the date of the last build.

Notes: a first draft of the class and post tables is in `data/lookups/` (PR #16). It covers 59 immigrant and 70 non-immigrant class codes and 218 post names (137 immigrant, 216 non-immigrant) from our sample months, so new codes and posts will turn up as we add months. Descriptions come from 22 CFR 42.11 and 41.12, State's symbol lists and the annual report, and each row records how solid its source is. Post ids are lowercase slugs of the name, because names like `Osaka/Kobe` can't go in file names.

The shortened immigrant codes (E1, F4 and so on) are combined versions of State's detailed symbols (E11 to E15 and so on), and their descriptions are the regulation's headings. There is no crosswalk table for the codes that changed in mid-2022. SQ and CQ were reported together until June 2022, and SQ1 to SQ3 replace them from July 2022 (SI and SI1 to SI3 follow the same pattern, with very small numbers). The original codes are kept and those codes get a `reporting_note`. Two families get a `class_family` label, SQ (SQ, CQ and SQ1 to SQ3) and SI (SI and SI1 to SI3), and the Data Manager can group by it, so the series line up like for like. Without that, SQ1 on its own looks like an 85% drop in July 2022, when the family really moved into SQ2 and SQ3. The regulation's two EB-5 headings are merged into one category. Mexico has its own region, so Central America does not include it.

Still needing a person: `SW`, which we only have from a summary of the FAM, and the 12 posts flagged in the `review` column. Maintainers and contributors review these the same way, with a pull request that edits the CSV. New class codes and posts that show up in the build report's unmapped list are handled the same way.

When something is wrong: a class code with no description is shown as the code with "no description yet".

Checks: asking for the options for issuances_by_post returns the posts that appear in the data and none that don't.

### 6. Data Manager

What it does: sits between the CSVs and everything the user sees. It answers two questions: what can I choose from, and give me the rows for this selection. It sums to month, fiscal year or calendar year (story 6 wants 2024, and fiscal years don't line up with that), fills in zero months within a class code's or post's first and last month seen (and leaves a gap outside it), attaches citations from the Registry, and builds the download.

Takes in: a dataset name; a visa type (immigrant, non-immigrant or both); a country or post (one or several); a visa class or category; a date range; the granularity; and whether to keep every visa class separate or group them by class family. Every filter needs a value, and "all" counts as one.

Gives back: a table (period, name, visa_class, issuances) plus notes to show with it, for example that these count visas issued by consulates only, so people who adjusted status inside the U.S. are not counted, that there are no refusals in them, that immigrant visas are counted by country of chargeability or place of birth and non-immigrant visas by nationality (not always the same thing), and that the monthly numbers may be revised later (the State Department page reportedly calls them preliminary, so check the exact wording before we quote it). A class with a reporting note (SI, SQ and CQ) brings the note along. The "Department" entry in the non-immigrant by-Post report has no country, so it is left out of country and region filters but still counted in totals. If nothing matches it returns an empty result with the reason. If a filter is missing it returns an error that names the filter.

Download: a CSV, with the citations in a small text file alongside it so the CSV loads cleanly in pandas and Excel.

Checks: Nepal, all classes, calendar 2024 gives twelve months. A post that did not exist in the chosen period gives an empty result with a message. Leaving out the date range returns an error naming the date range. A retired code like SI shows a gap after its last month, not zeros. Afghanistan's SQ family by month reads 2,606 in June 2022 and 1,903 in July 2022, while SQ and SQ1 on their own read 2,601 and 402.

### 7. Visualization Manager (#10, #4)

What it does: takes the table from the Data Manager and a chart type and returns an interactive figure. V1 has two chart types: a line chart over time and a bar chart comparing countries, posts or classes for a period. Each chart also has a plain table version for screen readers (story 31). The figure can be saved as an image or HTML.

Takes in: the table, the chart type, what to color by (class, country or post), a title, and a source note.

Gives back: a figure and the table version.

When something is wrong: an empty table gives a "nothing to plot" message instead of a blank chart. If there are more than ten series, show the ten largest and group the rest as "Other", and say so in the legend. When the selection includes a class with a reporting note and the date range spans the change, a warning goes under the chart, for example "SQ is reported differently from July 2022, group by class family to compare." The date comes from the data.

Checks: the Nepal table gives one line per visa class. An empty table gives the message and no figure. A line for SI stops at its last month, with the warning under the chart.

The plotting library is Plotly. The interface above does not depend on it.

### 8. Web App (#4, #5, #6)

What it does: the page the user actually sees. Dropdowns (including immigrant or non-immigrant) filled from the Metadata Catalog, a check that every filter has a value (with an error pointing at the missing one), the chart, a download button that only works once the filters are complete, and a Sources page that lists every source with its citation and link.

Takes in: the user's selections.

Gives back: the page, and the downloaded files.

When something is wrong: errors from the Data Manager are shown as plain messages. If nothing matches we suggest widening the date range.

Checks: submitting with a missing filter shows an error naming it, runs no query and leaves the download button off. The Sources page links to every source in the Registry. Translating the finished page in Chrome (to Spanish, say) and then changing filters, drawing a chart, triggering an error and downloading a file still works, and codes like IR1 stay as they are.

The app is built with Dash. Plotly does not give us dropdowns or error messages by itself, and Dash adds them. It is made by the company behind Plotly, is built around Plotly charts, and handles the filters, the required-field checks and error messages (#4) and the download button (#5). Dash is open source (MIT license) and free to use.

Running it: the app runs locally on each person's own computer, there is no hosted version in V1. Someone clones the repo (the data files are in it), creates the conda environment from `environment.yml`, installs the package, and starts the app with one command that goes in the README. Dash serves the app at a local address in the browser (port 8050 by default). The catch is that V1 is for people who can install Python and run a command. The non-technical users in the user stories would need a hosted version, which is not part of V1.

Translation: V1 relies on the browser's built-in translate (Chrome and others) and does not have a language selector in the page. That covers the translation edge case in #6 and story 11 through the browser instead. To keep it working we set the page language to English, keep all text as real text (the table version of each chart is), write whole sentences in plain English with abbreviations spelled out, and mark visa classes, form numbers and other codes `translate="no"`. Two things we have not tested and need to check as soon as the first Dash page works: whether Plotly's chart titles and legends get translated (Plotly draws its text as SVG, which the browser can usually read, but we have not tried it), and whether Dash copes with Chrome rewriting its text (Dash runs on React in the browser, and React apps can throw errors when they next update text that Chrome has changed).

## How the pieces work together

### An attorney looks at consulates (story 14)

1. The app asks the Metadata Catalog for the options for issuances_by_post: visa types, posts, visa classes with descriptions, months covered.
2. The user picks immigrant visas, the posts in Central America (the catalog expands the region into posts, and Central America does not include Mexico), the family-based visa classes, and January 2023 to December 2024.
3. The app checks that every filter has a value. If one is missing it says which.
4. The app asks the Data Manager for issuances_by_post with those filters (visa type IV), by month.
5. The Data Manager reads the CSV, filters it, fills in zero months, and returns the table plus the notes and citations.
6. The app gives the table to the Visualization Manager and shows the line chart, the table version, and the source note.
7. The user clicks download. The Data Manager returns the CSV and the citation file.

If nothing matches in step 5, the user sees "no issuances for this selection" and no chart.

### A maintainer adds a new month

1. The new file's URL goes into the Source Registry.
2. The file is downloaded (by hand for the State Department files) and dropped into `data/raw/`. Raw File Intake records it and checks that nothing is missing or duplicated.
3. The Table Extractor reads it and checks it against its own GRAND TOTAL.
4. The Dataset Builder rebuilds the CSVs, compares the two reports for that month, and writes the build report.
5. If the build report lists unmapped class codes or posts, a maintainer or contributor adds them to the lookup CSVs in a pull request and the builder is run again.
6. The Metadata Catalog picks up the new month and the app shows it.

This is also what story 33 and the social scientist use case ask for, a documented way to add a source.

## Preliminary plan

In priority order:

1. Settle the open questions below.
2. Write down the dataset columns above. A first draft of the lookup tables is in `data/lookups/` (PR #16), so what is left is review (`SW` and the flagged posts) and the country alias and flag list. The visa_type column goes in from the start so immigrant and non-immigrant visas share the same tables.
3. Source Registry and Raw File Intake (#12): the one-time download of the State Department files (immigrant and non-immigrant) and the USCIS files, a Registry entry for each, and the completeness check. The NIV files are downloaded now so nobody has to go back for them.
4. Table Extractor: Excel reader first, then the PDF reader (#11), each with its total check and tests using the sample numbers above. USCIS reader after that.
5. Dataset Builder with the cross-report check.
6. Metadata Catalog.
7. Data Manager.
8. Visualization Manager (#10) and a bare Dash app with the filters and the chart, plus the README steps for running it locally.
9. Download and the Sources page (#5, #6).
10. Non-immigrant visas (in V1): the NIV class codes are already in the lookups, so add the non-immigrant entries to the country alias and flag list and run the same extractor and builder on the NIV files. The files are already in from step 3, so only that list and the checks are new work. Do this as soon as the immigrant pipeline works end to end, before polishing the app. Stories 10, 24 and 25 need it.
11. If there is time: fetching the USCIS files automatically, a built-in language selector, and policy events marked on charts.

Later versions: charts for the USCIS data, which answer the wait time and approval rate stories (1 to 4, 11 to 13, 16 to 20); refusal data (stories 7, 8, 9 and part of 25), which needs a source other than these reports; and the V2 estimates.

Tests go in with each component. CI works now, so each one should land with at least a test using a sample file.

## Open questions

None right now.
