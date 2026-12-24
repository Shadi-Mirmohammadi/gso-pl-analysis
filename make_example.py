"""Write a small synthetic data set into the folder "example" and build a page from it.

    python make_example.py

The files have the layout that build_viewer.py expects. All numbers are invented. Every spectrum is one
Gaussian peak on a flat dark level, and the peak moves by 5 nm when the excitation moves by 1 nm.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from build_viewer import DARK_FILE, TRANSMISSION_FILE, build

FOLDER = Path(__file__).parent / "example"
DARK_LEVEL = 500    # counts
SAMPLES = {         # peak height above the dark level (counts), excitation wavelengths (nm)
    "Synthetic A": (4000, (240, 250, 260, 270, 280)),
    "Synthetic B": (2000, (250, 270)),
}


def write_spectrum(path, nm, counts):
    """An Excel file with six header lines, then wavelength and counts."""
    header = [["Synthetic data", ""]] * 5 + [["Wavelength (nm)", "Counts"]]
    pd.DataFrame(header + list(zip(nm, counts))).to_excel(path, header=False, index=False)


def write_files(folder):
    nm = np.arange(330, 851)
    write_spectrum(folder / DARK_FILE, nm, np.full(len(nm), DARK_LEVEL))
    for sample, (height, excitations) in SAMPLES.items():
        for excitation in excitations:
            center = 450 + 5 * (excitation - 240)    # 450 nm for 240 nm excitation, 650 nm for 280 nm
            peak = height * np.exp(-((nm - center) / 10) ** 2)
            write_spectrum(folder / f"{sample} {excitation} nm.xlsx", nm, DARK_LEVEL + peak)

    nm = np.arange(200, 351)
    transmission = pd.DataFrame({"nm": nm, "percent": 0.5 * (nm - 200)})    # a straight line
    transmission.to_excel(folder / TRANSMISSION_FILE, header=False, index=False)


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    write_files(FOLDER)
    build(FOLDER, FOLDER / "pl_viewer.html")
