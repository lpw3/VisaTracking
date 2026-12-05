import importlib

import pytest


@pytest.mark.parametrize(
    "name",
    [
        "visatracking",
        "visatracking.pdf_transcription",
        "visatracking.data_visualization",
    ],
)
def test_imports(name):
    importlib.import_module(name)
