# VisaTracking
An interactive platform for U.S. visa data visualization. A project for CSE 583 AUT 26

This package is intended for researchers, domain experts, analysts, and any general knowledge seeker who would be interested
in analyzing visa data over periods of time. As of V1, this package is NOT intended for visa holders who would be interested
in comparing any personal estimated wait times to historical visa data. 

## Installing the package

To install the package, clone the repository and run the following from the repository root:

```
git clone https://github.com/lpw3/VisaTracking.git
cd VisaTracking
pip install .
```

## Interactive web app

To run the interactive visualization app, run the following command from the repository root:

```
python -m visatracking.app
```

then open http://127.0.0.1:8050. From there, the user can examine various visa issuance statistics, as well as USCIS forms that have been approved, denied, and waiting. Statistics can be examined over time, various visa types, as well as from different countries. The **Download** button saves the numbers behind the current tab as a CSV file. Currently, interactive app supports data from FY2021 through FY2026.

## Using the package in Python

The processed data is included in the `data/` folder, so no download is needed.
Run these examples from the repository root, because the package reads its data
from `data/processed`.

Example:

```python
from visatracking import data_manager
from visatracking.data_visualization import make_chart, save_html

# Immigrant visas issued to spouses of U.S. citizens (IR1 and CR1)
# from Mexico and India, by fiscal year (FY2022 to FY2024)
table, notes = data_manager.query(
    "country",
    places=["Mexico", "India"],
    visa_classes=["IR1", "CR1"],
    start="2021-10",
    end="2024-09",
    granularity="fiscal_year",
)

# Make an interactive line chart, plus a table of the same numbers
fig, numbers = make_chart(table, "line", color_by="name", title="Spousal visas issued")
print(numbers)
save_html(fig, "spousal_visas.html")  # open this file in a browser

# USCIS forms still waiting (backlog) at the end of each fiscal quarter
forms, form_notes = data_manager.query_forms(["I-130", "I-485"], "backlog")
print(forms.tail())
```

Output:

```
name    India  Mexico
period
2022     3478   29450
2023     4394   23687
2024     5043   22132

       period       date   name      value
39  FY2026 Q1 2025-10-01  I-485  1330286.0
40  FY2026 Q2 2026-01-01  I-130  2359470.0
41  FY2026 Q2 2026-01-01  I-485  1437210.0
42  FY2026 Q3 2026-04-01  I-130  2404546.0
43  FY2026 Q3 2026-04-01  I-485  1560290.0
```

`query` also accepts `"post"` instead of `"country"` (to look by U.S. consulate), `"all"`
for places or visa classes, and `granularity="month"` or `"calendar_year"`. The `notes`
it returns explain limits of the data, such as years with missing months.

## Team Contributions

This project was done under collaboration between Abigail Harward, Rithikesh Muddana, Lauren Woycyznski, and Jasper Dong. The breakdown of team member contributions are listed below:

### All Team Members
- **Project concept and design:** All team members contributed to conceptualizing the project and making decisions about its final design.
- **Data sources:** Identified data sources to be used in Version 1.
- **Repository structure:** Made decisions about the repository structure, including which folders, files, and scripts should be created and how work should be allocated among teammates based on experience and interest.
- **Testing:** Wrote and reviewed tests in `tests/`

### Abigail Harward (@harwaa801)
- **Data sources:** Added the monthly immigrant visa issuance PDFs and Excel files (2021–2022) and the USCIS quarterly all-forms data (FY2022–FY2026).
- **Data processing:** Wrote the scripts that combine the raw files into analysis and visualization ready CSVs: `combine_to_csv.py`, `combine_totalvisa_csv.py`, `combine_totalforms_csv.py`, `combine_uscisforms_to_csv.py`, `pdf_transcription_uscisforms.py`, and `uscis_forms_by_year.py`. Produced the processed datasets in `data/processed/`.
- **Design docs:** Contributed user stories to `userstories.md`, created and expanded `use_cases.md` (including V1 vs. V2 scope), and drafted `functional_spec.md`.

### Lauren Woyczynski (@lpw3)
- **Repository setup:** Created the repository, license, and `.gitignore`. Set up the code and data folder structure.
- **Environment:** Built out `environment.yml` (including OCR/PDF-reading packages) and `pyproject.toml`.
- **PDF transcription:** Wrote `pdf_transcription.py` to extract visa issuance data from State Department PDFs. Created the initial `data_visualization.py`.
- **Design docs:** Wrote `constitution.md`, contributed user stories, and drafted and edited `use_cases.md`.

### Rithikesh Muddana (@Rithikesh-M)
- **Web app:** Built the interactive Dash app (`app.py`, `assets/style.css`), including visa type and category menus, visa codes next to names, and the USCIS forms tab.
- **Visualization:** Developed the Plotly line and bar charts in `data_visualization.py`, including restyling, axis labels, and fiscal-year labeling.
- **Data manager:** Wrote `data_manager.py`, including visa family grouping, the "Other" group, and USCIS forms support, along with lookup tables for visa class codes checked against State Department references.
- **Design docs:** Wrote `component_spec.md` and updated the specs as features were added.
- **CI and packaging:** Added ruff linting and coverage to the CI workflow, set the package version from git, and fixed `pyproject.toml` and the license configuration.

### Jasper Dong (@jmudong)
- **Packaging:** Created `pyproject.toml` and fixed its `dynamic` version field.
- **Continuous integration:** Created the GitHub Actions test workflow and extended it to multiple operating systems and Python versions.
- **Design docs:** Contributed user stories and uploaded the technology review (`Visa Tracking Tech Review.pdf`).
- **Documentation:** Drafted the project `README.md`.

## Generative AI Disclosure

Our team used generative AI tools (Claude) in the creation of this project:

- **Code generation:** AI tools helped write the source code, including the data-processing scripts (combine_to_csv.py; combine_totalforms_csv.py; combine_totalvisa_csv.py; combine_uscisforms_to_csv.py; pdf_transcription.py; pdf_transcription_uscisforms.py; uscis_forms_by_year.py), the Dash web app, and the Plotly chart functions.
- **Design document drafts:** AI tools drafted initial outlines and structure for the component and functional specification documents in the `design/` folder. 

The team was responsible for:

- **Project conceptualization and design:** choosing the problem, the intended users, the data sources, and the overall architecture and features of the software.
- **User Stories and Use Cases:** user stories and use cases were written by our team. 
- **Reviewing and editing code:** every piece of AI-generated code was read, tested, and revised by team members before it was merged.
- **Reviewing and editing design documents:** Design document outlines (e.g. functional and component specification) were reviewed, edited, and details were filled out by team members before publication.
- **Creating tests:** the team designed and wrote the test suite in `tests/`
- **Annotating code:** the team reviewed and edited the module- and function-level docstrings that document each function's purpose, inputs, and outputs to ensure that they appropriately described each function and were formatted correctly.

All final decisions about the content, correctness, and quality of this project were made by the team, and the team takes full responsibility for the work in this repository.

