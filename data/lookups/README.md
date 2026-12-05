# Lookup tables

First draft of the two lookup tables the Metadata Catalog needs (see `design/component_spec.md`). They were built from the sample files we downloaded, so they only list the codes and posts that showed up in those months (Oct 2021, Jan 2022, Oct 2022, Oct 2025). New ones will turn up as we add months. The Dataset Builder's unmapped list is supposed to catch them.

## visa_classes.csv

One row per `visa_type` and `code`. The same code can mean different things for immigrant (IV) and non-immigrant (NIV) visas. E1, E2, E3, F1 and T5 all do, so always look up both columns.

`confidence` says where the description came from:

- `regulation`: copied from 22 CFR 42.11 (IV) or 22 CFR 41.12 (NIV).
- `State legend`: from the State Department's own `Immigrant Visa Symbols 2024` PDF (GV1 to GV3).
- `State Visa Bulletin`: F2A and F2B, as the Visa Bulletin defines them. The legend backs them up, since F21 to F23 cite INA 203(a)(2)(A) and F24 and F25 cite 203(a)(2)(B).
- `inferred from regulation`: the report code looks like a regulation symbol with its last digit dropped (E1 for E11 to E15, so principal and family are combined). The description is the regulation's heading for that group, and `notes` lists the symbols. State's legend only defines the detailed symbols, not these shortened report codes, so this is as far as the documents go. C2A is in this group.
- `State source (via search)`: BBBCC, BBBCV and C4/D3 (NIV). The names are State's. BBBCC and BBBCV are the card and Lincoln foil forms of the B1/B2 Border Crossing Card, which State's Foreign Affairs Manual text confirms. The wording of the two names comes from a pasted summary of the FY2021 Annual Report, Table XV(B), which we have not opened ourselves. C4/D3 is a new combined transit and crewmember class for lightering vessels, announced by State in September 2024 and covered in 9 FAM 402.8, so it is not in the regulation text and only shows up in 2025. Its description is a descriptive label, not a verbatim title. We read all of these through web search, not on State's pages, because those are blocked for scripts.
- `needs review`: CQ and SW (IV). They came from web searches and are not in State's immigrant legend. Someone should check them against a State source.

State also publishes a non-immigrant legend, `Nonimmigrant Visa Symbols.pdf`, in the same folder as the monthly NIV reports. Checking the three `State source (via search)` rows against it would close them out.

`seen_in` lists which of our sample months the code appeared in. SI, SQ and CQ only appear in the FY2022 files, before the codes were split into SI1 to SI3 and SQ1 to SQ3.

## posts.csv

One row per post name in the by-Post reports. `country` comes from Wikipedia's list of U.S. diplomatic missions. Five posts were fixed by hand, and anything unusual is in the `review` column.

There are two region columns:

- `un_region` is the UN sub-region for the country (from the `country_converter` package).
- `region` is the one the app should use. It is the same, except that Mexico gets its own region. The UN puts Mexico in "Central America", which would put Ciudad Juarez, the biggest immigrant-visa post, in with Guatemala, Honduras and El Salvador. Story 14 means those countries, so Central America here is Belize, Guatemala, Honduras, El Salvador, Nicaragua, Costa Rica and Panama.

"Department" is in the NIV post report but is not a city. It has A1, A2, G1, G3, G4 and NATO visas, so it is probably the State Department itself. It has no country. Keep the rows, because the grand total only adds up with them. Leave them out of country and region filters.
