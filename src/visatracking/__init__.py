"""VisaTracking: interactive visualization of U.S. visa and USCIS form data.
 
Modules
-------
data_manager
    Query the processed visa issuance and USCIS form data.
data_visualization
    Make interactive Plotly charts from data manager tables.
app
    The Dash web app (run with ``python -m visatracking.app``).
combine_to_csv, combine_totalvisa_csv, pdf_transcription
    Build the processed visa issuance CSVs from State Department reports.
combine_uscisforms_to_csv, pdf_transcription_uscisforms, combine_totalforms_csv,
uscis_forms_by_year
    Build the processed USCIS form CSVs from USCIS quarterly reports.
"""
