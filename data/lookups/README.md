# Lookup tables

First draft of the two lookup tables the Metadata Catalog needs (see `design/component_spec.md`). They were built from the sample files we downloaded, so they only list the codes and posts that showed up in those months (Oct 2021, Jan 2022, Oct 2022, Oct 2025). New ones will turn up as we add months. The Dataset Builder's unmapped list is supposed to catch them. Later we checked every code in the full data (53 months) against the table and added the 21 that were missing. Only one is left, see below.

## visa_classes.csv

One row per `visa_type` and `code`. The same code can mean different things for immigrant (IV) and non-immigrant (NIV) visas. E1, E2, E3, F1 and T5 all do, so always look up both columns.

`confidence` says where the description came from:

- `regulation`: copied from 22 CFR 42.11 (IV) or 22 CFR 41.12 (NIV).
- `State legend`: from the State Department's own symbol lists. That is `Immigrant Visa Symbols 2024` for GV1 to GV3, and `Nonimmigrant Visa Symbols` for BBBCC and BBBCV (the legend writes them as B-1/B-2/BCC and B-1/B-2/BCV).
- `State Visa Bulletin`: F2A and F2B, as the Visa Bulletin defines them. The legend backs them up, since F21 to F23 cite INA 203(a)(2)(A) and F24 and F25 cite 203(a)(2)(B).
- `inferred from regulation`: the report code looks like a regulation symbol with its last digit dropped (E1 for E11 to E15, so principal and family are combined). The description is the regulation's heading for that group, and `notes` lists the symbols. State's legend only defines the detailed symbols, not these shortened report codes, so this is as far as the documents go. C2A is in this group.
- `State annual report`: CQ (IV). The FY2024 Annual Report, Table II, has a footnote that defines it: the conditional SQ category for certain Afghan special immigrant applicants who got visas under a medical exam waiver authorized in August 2021. Table II says CQ visas are counted inside SQ totals.
- `State announcement`: C4/D3 (NIV). A new combined transit and crewmember class for lightering vessels. State announced it in September 2024, 9 FAM 402.8 covers it, and the FY2024 Annual Report's Table XV(B) lists it as "Combination lightering and transit". We read these through a law-firm summary and web search, not on State's own pages, which are blocked for scripts. It is not in the regulation text or the Nonimmigrant Visa Symbols legend we have, and it only shows up in our 2025 sample. The description is a descriptive label, not a verbatim title.
- `State source (via search)`: SW (IV). Defined in 9 FAM 502.5-12(B) as the surviving family of an SQ1-eligible person. We have not opened the FAM page. In our Oct 2025 sample it appears only for Afghanistan, next to SQ1 to SQ3, which fits. The description is not a verbatim title.

- `inferred from State legend`: like `inferred from regulation`, but for codes whose numbered symbols are in State's `Immigrant Visa Symbols 2024` legend and not in the regulation text we used. These are NH, NR, NU, RH, RI, RR and RU (EB-5 investors, with spouse and children), BC, SF, SG and SK (Employment 4th preference), and B2A and B2B. B2A and B2B work like C2A, F2A and F2B, where State's reports use a letter for the numbered symbols: B2A is B21 to B23 and B2B is B24 and B25. The legend writes SF, SG and SK with a dash in the older FY2000 list (SF-1), and the data has no digit at all.
- `federal source (via search)`: CQ1 to CQ3. USCIS, HHS ORR and AILA guidance, as shown in search results (we did not open those pages), says these are the class codes for Afghan special immigrants admitted as conditional permanent residents under the medical exam waiver. We did not find a source that spells out what 1, 2 and 3 mean, so we took it from SQ1 to SQ3 (principal, spouse, child). They are in the SQ family: CQ stops after June 2022 and CQ1 to CQ3 start in July 2022, the month SQ became SQ1 to SQ3.
- `inferred, please check`: E4. It is not a symbol in 22 CFR 42.11 or in the legend. State's own PDFs print it between E3 and EW, and only from Dec 2021 to Aug 2022, so it is an employment class, and a State chart found by web search (the link no longer works) names an E4 category for Employment 4th preference. We have no legend to confirm it.

SW is still worth checking if someone gets access to the FAM page. E4 is a guess from where State prints it. SSC (3 visas, Republic of the Congo, Aug 2022, in the PDF extract only) is the one code in the data that is not in the table, because we could not find it in any legend or search result. It may be a misprint in State's PDF. Until it is found it shows up under Other in the app.

All the other non-immigrant codes (67) are in both 22 CFR 41.12 and State's `Nonimmigrant Visa Symbols` legend, which is why their `source` names both.

`seen_in` lists which of our sample months the code appeared in. SI, SQ and CQ only appear in the FY2022 files, before the codes were split into SI1 to SI3 and SQ1 to SQ3.

`reporting_note` is filled in for SI, SQ and CQ and for the numbered codes that replaced them (SI1 to SI3, SQ1 to SQ3), because the reporting changed for those. In the full data SQ and CQ stop after June 2022 and SQ1 to SQ3 start in July 2022. SI stops after May 2022 and SI1 to SI3 start in August 2022, but the numbers are small, so that date is fuzzier.

`class_family` is filled in for those same codes: SQ, CQ and SQ1 to SQ3 are the SQ family, and SI and SI1 to SI3 are the SI family. Adding up a family gives a like-for-like series across the change, and the Data Manager can group by it. Without that, SQ1 on its own looks like a drop of about 85% in July 2022, when really the family moved into SQ2 and SQ3. The original codes are never changed, the family is only a label.

BX also has no note. It shows up in only 15 of the 53 months, spread across the whole period, so it is just a rare code and was not recoded.

`category` for the EB-5 codes merges the regulation's two headings (petitions filed before and on or after March 15, 2022) into one, so a chart by category doesn't split EB-5 in two. The original heading is kept in `notes`. Non-immigrant codes have no category because 22 CFR 41.12 has no headings.

## posts.csv

One row per post name in the by-Post reports. `post_id` is a lowercase slug of the name (`osaka-kobe`, `n-djamena`), safe to use in file names, unlike the names themselves. `country` comes from Wikipedia's list of U.S. diplomatic missions. Five posts were fixed by hand, and anything unusual is in the `review` column.

There are two region columns:

- `un_region` is the UN sub-region for the country (from the `country_converter` package).
- `region` is the one the app should use. It is the same, except that Mexico gets its own region. The UN puts Mexico in "Central America", which would put Ciudad Juarez, the biggest immigrant-visa post, in with Guatemala, Honduras and El Salvador. Story 14 means those countries, so Central America here is Belize, Guatemala, Honduras, El Salvador, Nicaragua, Costa Rica and Panama.

"Department" is in the NIV post report but is not a city. It has A1, A2, G1, G3, G4 and NATO visas, so it is probably the State Department itself. It has no country. Keep the rows, because the grand total only adds up with them. Leave them out of country and region filters.
