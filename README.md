# GdScO₃ Photoluminescence Viewer

[![tests](https://github.com/Shadi-Mirmohammadi/gso-pl-analysis/actions/workflows/tests.yml/badge.svg)](https://github.com/Shadi-Mirmohammadi/gso-pl-analysis/actions/workflows/tests.yml)

An interactive page for photoluminescence (PL) spectra measured at many excitation wavelengths. Drag the red line across the transmission spectrum, and the PL spectrum excited closest to that wavelength is highlighted. A Python script builds the page from a folder of Excel files.

[![The red line is dragged from 266.6 to 240 nm and back, and the PL spectrum excited closest to it is highlighted](viewer.gif)](https://shadi-mirmohammadi.github.io/gso-pl-analysis/)

**[Open the viewer](https://shadi-mirmohammadi.github.io/gso-pl-analysis/)**. It works with a mouse, on a touch screen and with the arrow keys.

The spectra are from two GdScO₃ crystals sold as undoped: Crystal A, a (100) substrate from Stonylab, and Crystal B, a (110) substrate from CrysTec. Both emit red light under deep-UV excitation. The red lines come from europium, present at only 1 to 2 ppm. At the 250 nm setting the strongest line of both crystals is at 491 nm, and at 266.6 nm it is the europium line at 590 nm.

Crystal A was measured at 34 laser settings from 233 to 288.3 nm, and Crystal B at 250, 263, 266 and 266.6 nm.

## Run it

```
git clone https://github.com/Shadi-Mirmohammadi/gso-pl-analysis
cd gso-pl-analysis
pip install -r requirements.txt
python make_example.py
```

`index.html` contains the measured spectra, dark-subtracted and rounded to whole counts. They are part of a paper in revision, so please write to me before you use them. The Excel files are not included.

`make_example.py` writes a small synthetic data set into `example/` and builds `example/pl_viewer.html` from it. Each synthetic spectrum is one Gaussian peak, which moves from 450 to 650 nm when the excitation goes from 240 to 280 nm.

For a folder of measured data:

```
python build_viewer.py path/to/folder
```

The page is saved in that folder as `pl_viewer.html`, or under the name given with `-o`. Without a folder, the script reads the one it is in, so it can also be copied to the data and run there. The folder holds these files:

| File | Content |
|---|---|
| `dark.xlsx` | Dark spectrum, subtracted from every PL spectrum |
| `Transmission spectra.xlsx` | Wavelength (nm) and transmission (%), without header lines |
| `Bharat 250 nm.xlsx` | PL spectrum: sample name, then excitation wavelength (`Bharat` is Crystal B) |
| `254 nm.xlsx` | PL spectrum of Crystal A, the default sample (`DEFAULT_SAMPLE` in the script) |

The dark and PL files have six header lines, then wavelength (nm) and counts. Files are skipped with a message if the name has no excitation wavelength, if the spectrum is zero everywhere, or if the same sample and wavelength came before.

## How it works

1. The dark spectrum is interpolated to the wavelengths of each PL spectrum and subtracted. Negative values are set to zero.
2. The spectra from 330 to 800 nm are sorted by sample and excitation wavelength, rounded to whole counts and written into the page. The page is a single file of 0.31 MB. Plotly draws the curves and is loaded from cdn.plot.ly.
3. When the red line moves, the page highlights the spectrum with the closest excitation wavelength. The closest spectrum of the other crystal is added if the two excitation wavelengths are at most 2 nm apart.
4. The excitation is the third harmonic of a laser. Dotted lines mark where light from the laser (3 times the excitation wavelength) and from its second harmonic (1.5 times) is expected.

## Limits

- Counts are not corrected for laser power or exposure time, so the heights of different spectra cannot be compared.
- The excitation wavelengths are laser settings. The leaked second harmonic shows that the real values are 0.4 to 3 nm shorter: the spectrum labeled 275.0 nm was excited at 273.3 nm.
- The transmission curve is Crystal A, as measured. Below about 260 nm only the positions of the lines are reliable.
- The curves are stacked with an offset of 500 counts, so the axis shows counts plus this offset.

## Tests

`pytest` checks the file name parsing, the dark subtraction on a case with a known answer, that empty and repeated spectra are left out, and that a page built from the synthetic files contains the expected peaks. It also checks that the published page, `index.html`, matches the current script.

`Amazon vs Bharat_PL.html`, `pl_interactive.html` and `Amazon vs Bharat_PL.py` are earlier names of the page and the script. They are kept so that existing links and commands still work.

## Author

Shadi Mirmohammadi  
Ph.D. student, Electrical & Computer Engineering, University of Utah  
Sensale-Rodriguez Lab
