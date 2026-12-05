# Lookup tables

First draft of the two lookup tables the Metadata Catalog needs (see `design/component_spec.md`). They were built from the sample files we downloaded, so they only list the codes and posts that showed up in those months (Oct 2021, Jan 2022, Oct 2022, Oct 2025). New ones will turn up as we add months. The Dataset Builder's unmapped list is supposed to catch them.

Nothing here has been checked against the State Department's own symbol list yet. Rows marked `needs review` or `NOT FOUND` need a person to look.

## visa_classes.csv

One row per `visa_type` and `code`. The same code can mean different things for immigrant (IV) and non-immigrant (NIV) visas. E1, E2, E3, F1 and T5 all do, so always look up both columns.

`confidence` says where the description came from:

- `regulation`: copied from 22 CFR 42.11 (IV) or 22 CFR 41.12 (NIV).
- `inferred from regulation`: the report code looks like a regulation symbol with its last digit dropped (E1 for E11 to E15, so principal and family are combined). The description is the regulation's heading for that group. `notes` lists the symbols.
- `needs review`: from a web search or from my reading of the regulation (F2A, F2B, C2A, CQ, GV1 to GV3, SW, BBBCC, BBBCV). Check these against State's `Immigrant Visa Symbols_2024.pdf`, which sits on the monthly issuances page.
- `NOT FOUND`: `C4/D3` (NIV). Not in the regulation and nothing turned up.

`seen_in` lists which of our sample months the code appeared in. SI, SQ and CQ only appear in the FY2022 files, before the codes were split into SI1 to SI3 and SQ1 to SQ3.

## posts.csv

One row per post name in the by-Post reports. `country` comes from Wikipedia's list of U.S. diplomatic missions. `region` is the UN sub-region for that country (from the `country_converter` package). Five posts were fixed by hand, and anything unusual is in the `review` column.

Mexico: the UN puts Mexico in "Central America", so Ciudad Juarez, Mexico City, Guadalajara and the other Mexican posts show up under that region. Story 14 probably means Guatemala, Honduras, El Salvador and so on. We need to decide whether to leave it or give Mexico its own region.

"Department" is in the NIV post report but is not a city. It has A1, A2, G1, G3, G4 and NATO visas, so it is probably the State Department itself. It has no country.
