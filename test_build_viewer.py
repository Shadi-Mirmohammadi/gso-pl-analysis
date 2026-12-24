import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from build_viewer import HEADER_ROWS, load_folder, parse_name, read_columns, render_page, subtract_dark
from make_example import write_files, write_spectrum

REPO = Path(__file__).parent


def numbers_in(page):
    """The numbers that a page contains, read back from its script."""
    line = next(line for line in page.splitlines() if line.startswith("const D = "))
    return json.loads(line.removeprefix("const D = ").rstrip(";"))


@pytest.mark.parametrize("stem, sample, excitation", [
    ("254.6 nm", "Amazon", 254.6),          # wavelength only: the default sample
    ("260", "Amazon", 260),
    ("Bharat 266.6 nm", "Bharat", 266.6),
    ("bharat 250nm", "Bharat", 250),
    ("266.6 Bharat", "Bharat", 266.6),      # wavelength first
    ("Synthetic A 240 nm", "Synthetic A", 240),
])
def test_file_names(stem, sample, excitation):
    assert parse_name(stem) == (sample, excitation)


@pytest.mark.parametrize("stem", ["notes", "266..6", "Sample 2", "250 nm 2", "Bharat 250 nm copy"])
def test_other_file_names_are_refused(stem):
    assert parse_name(stem) is None


def test_dark_subtraction():
    # The dark spectrum is a straight line on a coarser grid, so its value at every wavelength is known.
    nm = np.array([400, 401, 402, 403])
    dark_nm, dark_counts = np.array([398, 402, 406]), np.array([98, 102, 106])
    signal = np.array([0, 50, 3000, -20])
    counts = signal + nm - 300
    assert subtract_dark(nm, counts, dark_nm, dark_counts).tolist() == [0, 50, 3000, 0]


def test_page_contains_the_synthetic_curves(tmp_path):
    write_files(tmp_path)
    (tmp_path / "notes.xlsx").touch()             # no wavelength in the name
    (tmp_path / "~$dark.xlsx").touch()            # left by Excel while a file is open
    data = numbers_in(render_page(load_folder(tmp_path)))

    found = []
    for spectrum in data["spectra"]:
        nm, counts = data["axes"][spectrum["axis"]], spectrum["counts"]
        assert (nm[0], nm[-1], len(nm)) == (330, 800, len(counts))
        assert counts[-1] == 0                    # no peak at 800 nm, so nothing is left without the dark level
        found.append((spectrum["sample"], spectrum["excitation"], nm[np.argmax(counts)], max(counts)))
    assert found == [
        ("Synthetic A", 240, 450, 4000),          # sample, excitation (nm), peak (nm), peak height (counts)
        ("Synthetic A", 250, 500, 4000),
        ("Synthetic A", 260, 550, 4000),
        ("Synthetic A", 270, 600, 4000),
        ("Synthetic A", 280, 650, 4000),
        ("Synthetic B", 250, 500, 2000),
        ("Synthetic B", 270, 600, 2000),
    ]
    assert (data["trans_nm"][0], data["trans_percent"][0]) == (225, 12.5)
    assert (data["trans_nm"][-1], data["trans_percent"][-1]) == (320, 60)


def test_rows_are_sorted_and_gaps_are_left_out(tmp_path):
    write_spectrum(tmp_path / "reversed.xlsx", [500, 400, 300], [5, None, 3])
    nm, counts = read_columns(tmp_path / "reversed.xlsx", HEADER_ROWS)
    assert (nm.tolist(), counts.tolist()) == ([300, 500], [3, 5])


def test_empty_and_repeated_spectra_are_left_out(tmp_path, capsys):
    write_files(tmp_path)
    expected = load_folder(tmp_path)
    shutil.copy(tmp_path / "dark.xlsx", tmp_path / "Synthetic B 280 nm.xlsx")                 # nothing above the dark level
    shutil.copy(tmp_path / "Synthetic B 270 nm.xlsx", tmp_path / "Synthetic B 270nm.xlsx")    # the same spectrum again
    assert load_folder(tmp_path) == expected
    printed = capsys.readouterr().out
    assert "Skipped Synthetic B 280 nm.xlsx: zero everywhere" in printed
    assert "Synthetic B at 270 nm is there already" in printed


def test_published_page_matches_the_template():
    page = (REPO / "index.html").read_text(encoding="utf-8")
    data = numbers_in(page)
    measured = {key: data[key] for key in ("trans_nm", "trans_percent", "axes", "spectra")}
    assert {spectrum["sample"] for spectrum in measured["spectra"]} == {"Amazon", "Bharat"}
    assert render_page(measured) == page


@pytest.mark.parametrize("name", ["Amazon vs Bharat_PL.html", "pl_interactive.html"])
def test_earlier_addresses_lead_to_the_page(name):
    assert 'content="0; url=index.html"' in (REPO / name).read_text(encoding="utf-8")


def test_earlier_command_in_the_data_folder(tmp_path):
    write_files(tmp_path)
    for name in ("build_viewer.py", "Amazon vs Bharat_PL.py"):
        shutil.copy(REPO / name, tmp_path)
    subprocess.run([sys.executable, "Amazon vs Bharat_PL.py"], cwd=tmp_path, check=True)
    page = (tmp_path / "Amazon vs Bharat_PL.html").read_text(encoding="utf-8")
    assert len(numbers_in(page)["spectra"]) == 7
