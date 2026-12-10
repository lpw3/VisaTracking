# VisaTracking
An interactive platform for U.S. visa data visualization. A project for CSE 583 AUT 26

This package is intended for researchers, domain experts, analysts, and any general knowledge seeker who would be interested
in analyzing visa data over periods of time. As of V1, this package is NOT intended for visa holders who would be interested
in comparing any personal estimated wait times to historical visa data. 

To install the package, run the following from the repository root:

```
pip install visatracking
```

To run the interactive visualization app, run the following command:

```
python -m visatracking.app
```

then open http://127.0.0.1:8050. From there, the user can examine various visa issuance statistics, as well as USCIS forms that
have been approved, denied, and waiting. Statistics can be examined over time, various visa types, as well as from different
countries. Currently, interactive app supports data from FY2021 through FY2026.

This project was done under collaboration between Abigail Harward, Rithikesh Muddana, Lauren Woycyznski, and Jasper Dong.

TODO:
- Add team member collaborations
- Add AI Disclosure
