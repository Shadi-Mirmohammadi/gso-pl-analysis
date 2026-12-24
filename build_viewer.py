"""Build an interactive web page from a folder of photoluminescence (PL) spectra.

The folder holds Excel files:

    dark.xlsx                  dark spectrum of the spectrometer
    Transmission spectra.xlsx  transmission of a crystal: wavelength (nm), percent
    Bharat 266.6 nm.xlsx       one PL spectrum per sample and excitation wavelength

Give the folder on the command line, or copy this file into the folder and run it there:

    python build_viewer.py path/to/folder
    python build_viewer.py

The page template is at the end of this file, so only one file has to be copied.
"""
import argparse
import html
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

DARK_FILE = "dark.xlsx"
TRANSMISSION_FILE = "Transmission spectra.xlsx"
HEADER_ROWS = 6             # lines above the numbers in a spectrometer file
TRANS_RANGE = (225, 320)    # nm, upper plot
PL_RANGE = (330, 800)       # nm, lower plot
STACK_OFFSET = 500          # counts between neighbouring curves
DEFAULT_SAMPLE = "Amazon"   # for files named only by wavelength, such as "260 nm.xlsx"

# Labels and text of the GdScO3 page. Other samples keep their names and get a neutral title.
LABELS = {"Amazon": "Crystal A", "Bharat": "Crystal B"}
TITLE = "GdScO₃ photoluminescence viewer"
ABOUT = ("Two nominally undoped GdScO₃ crystals emit red light under deep-UV excitation. "
         "The red lines come from europium present at only 1 to 2 ppm. At the 250 nm setting the strongest "
         "line of both crystals is at 491 nm, and at 266.6 nm it is the europium line at 590 nm. The upper plot "
         "is the transmission of Crystal A. The excitation wavelengths are laser settings. The real values are "
         "0.4 to 3 nm shorter, so the laser peaks lie to the left of the dotted lines.")
START = (266.6, 612)        # nm, first position of the red and of the black line


def parse_name(stem):
    """Sample and excitation wavelength (nm) from a file name without extension, or None."""
    nm = r"(?P<nm>\d{3}(\.\d+)?)"    # three digits, decimals are optional
    patterns = [
        nm + r"(\s*nm)?",                                      # "260 nm" or "260"
        r"(?P<name>[A-Za-z][\w -]*?)\s+" + nm + r"(\s*nm)?",   # "Bharat 250 nm"
        nm + r"\s*(?P<name>" + "|".join(LABELS) + ")",         # "266.6 Bharat"
    ]
    for pattern in patterns:
        m = re.fullmatch(pattern, stem, re.IGNORECASE)
        if m:
            sample = m.groupdict().get("name", DEFAULT_SAMPLE)
            return sample[0].upper() + sample[1:], float(m["nm"])    # "bharat" and "Bharat" are one sample
    return None


def read_columns(path, header_rows):
    """The first two columns of an Excel file, sorted by wavelength: wavelength (nm) and signal."""
    table = pd.read_excel(path, header=None, skiprows=header_rows)
    try:
        table = table[[0, 1]].astype(float).dropna().sort_values(0)
    except ValueError as error:
        raise SystemExit(f"{path.name}: {error}. Expected {header_rows} header lines, then numbers.")
    return table[0].to_numpy(), table[1].to_numpy()


def subtract_dark(nm, counts, dark_nm, dark_counts):
    """Counts above the dark spectrum. Negative values are set to zero."""
    return np.clip(counts - np.interp(nm, dark_nm, dark_counts), 0, None)


def find_spectra(folder):
    """All PL files in the folder as (sample, excitation, path), sorted."""
    found = []
    for path in folder.glob("*.xlsx"):
        if path.name.lower() in (DARK_FILE.lower(), TRANSMISSION_FILE.lower()):
            continue
        parsed = parse_name(path.stem)
        if parsed:
            found.append((*parsed, path))
        else:
            print(f"Skipped {path.name}: no excitation wavelength in the name")
    return sorted(found)


def load_folder(folder):
    """Read all files in the folder and return the numbers that go into the page."""
    folder = Path(folder)
    for name in (DARK_FILE, TRANSMISSION_FILE):
        if not (folder / name).exists():
            raise SystemExit(f"{name} not found in {folder.resolve()}")
    files = find_spectra(folder)
    if not files:
        raise SystemExit(f"No PL spectra found in {folder.resolve()}")

    dark_nm, dark_counts = read_columns(folder / DARK_FILE, HEADER_ROWS)
    axes, spectra = [], []
    for sample, excitation, path in files:
        nm, counts = read_columns(path, HEADER_ROWS)
        counts = subtract_dark(nm, counts, dark_nm, dark_counts)
        inside = (nm >= PL_RANGE[0]) & (nm <= PL_RANGE[1])
        if not counts[inside].any():
            print(f"Skipped {path.name}: zero everywhere after dark subtraction")
            continue
        if any((s["sample"], s["excitation"]) == (sample, excitation) for s in spectra):
            print(f"Skipped {path.name}: {sample} at {excitation:g} nm is there already")
            continue
        axis = np.round(nm[inside], 2).tolist()
        if axis not in axes:    # spectra with the same wavelength axis share it
            axes.append(axis)
        spectra.append({"sample": sample, "excitation": excitation, "axis": axes.index(axis),
                        "counts": np.rint(counts[inside]).astype(int).tolist()})

    trans_nm, trans = read_columns(folder / TRANSMISSION_FILE, 0)
    inside = (trans_nm >= TRANS_RANGE[0]) & (trans_nm <= TRANS_RANGE[1])
    return {"trans_nm": trans_nm[inside].tolist(), "trans_percent": trans[inside].tolist(),
            "axes": axes, "spectra": spectra}


def render_page(data):
    """Put the numbers and the text into the page template."""
    names = list(dict.fromkeys(s["sample"] for s in data["spectra"]))    # every sample once, in order
    if set(names) == set(LABELS):
        title, about = TITLE, ABOUT
    else:
        title = "Photoluminescence viewer: " + ", ".join(names)
        about = f"Number of spectra: {len(data['spectra'])}."

    numbers = {"samples": [{"name": n, "label": LABELS.get(n, n)} for n in names],
               "trans_range": TRANS_RANGE, "pl_range": PL_RANGE, "stack_offset": STACK_OFFSET,
               "start": START, **data}
    page = PAGE.replace("{{TITLE}}", html.escape(title)).replace("{{ABOUT}}", html.escape(about))
    page = page.replace("{{STACK_OFFSET}}", str(STACK_OFFSET))
    return page.replace("{{DATA}}", json.dumps(numbers, separators=(",", ":")))


def build(folder, output):
    """Read the folder and write the page."""
    data = load_folder(folder)
    output.write_text(render_page(data), encoding="utf-8")
    print(f"Saved {output} with {len(data['spectra'])} spectra")


def main(output_name="pl_viewer.html"):
    parser = argparse.ArgumentParser(description="Build an interactive page from a folder of PL spectra.")
    parser.add_argument("folder", nargs="?", type=Path, default=Path(__file__).parent,
                        help="folder with the Excel files (default: the folder of this script)")
    parser.add_argument("-o", "--output", type=Path,
                        help=f"page to write (default: {output_name} in the data folder)")
    args = parser.parse_args()
    build(args.folder, args.output or args.folder / output_name)


PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<style>
  body { max-width: 1160px; margin: 0 auto; padding: 14px 16px 24px; background: #fff; color: #222;
         font: 15px/1.45 system-ui, -apple-system, "Segoe UI", Arial, sans-serif; }
  h1 { font-size: 22px; line-height: 1.25; margin: 0 0 4px; }
  p { margin: 0 0 8px; }
  a { color: #1f5fb4; }
  button { font: inherit; font-size: 14px; padding: 5px 13px; margin: 0 6px 4px 0; cursor: pointer;
           border: 1px solid #888; border-radius: 4px; background: #fff; color: #222; }
  button[aria-pressed="true"] { background: #333; border-color: #333; color: #fff; }
  #trans_plot { height: 27vh; min-height: 190px; max-height: 270px; }
  #pl_plot { height: 47vh; min-height: 320px; max-height: 560px; }
  /* A finger moving sideways drags a line. Up and down still scrolls the page. */
  #trans_plot, #pl_plot { touch-action: pan-y pinch-zoom; user-select: none; -webkit-user-select: none; }
  #trans_plot .nsewdrag, #pl_plot.on-line .nsewdrag { cursor: ew-resize !important; }
  :focus-visible { outline: 2px solid #1f5fb4; outline-offset: 2px; }
  #legend { display: flex; flex-wrap: wrap; gap: 1px 22px; font-size: 14px; margin: 4px 0 0 56px; }
  #legend i { display: inline-block; width: 22px; height: 3px; margin-right: 7px; vertical-align: middle; }
  #notes { max-width: 780px; margin-top: 14px; font-size: 14px; color: #444; }
  @media (max-width: 600px) {
    body { padding: 10px 10px 20px; }
    h1 { font-size: 20px; }
    #trans_plot { height: 24vh; }
    #pl_plot { height: 43vh; }
    #legend { margin-left: 4px; font-size: 13px; }
  }
</style>
</head>
<body>
<h1>{{TITLE}}</h1>
<p>Drag the red line to choose the excitation wavelength. The closest spectrum is highlighted below.</p>
<div id="buttons" role="group" aria-label="Sample"></div>
<div id="trans_plot" tabindex="0" role="slider" aria-label="Excitation wavelength in nm"></div>
<div id="legend">Loading the plots</div>
<div id="pl_plot" tabindex="0" role="slider" aria-label="Emission wavelength in nm"></div>
<div id="notes">
  <p>{{ABOUT}}</p>
  <p>Each curve is the photoluminescence (PL) spectrum for one excitation wavelength. The dark spectrum is
  subtracted, and the curves are stacked with an offset of {{STACK_OFFSET}} counts. Counts are not corrected for
  laser power or exposure time, so heights cannot be compared between spectra.</p>
  <p>The excitation is the third harmonic of a laser. The dotted lines show where light from the laser itself and
  from its second harmonic is expected, at 3 and 1.5 times the excitation wavelength.</p>
  <p>The black line marks an emission wavelength and can be dragged too. The left and right arrow keys move the
  line of the selected plot. With a mouse, drag across the lower plot to zoom in and double-click to reset.</p>
  <p><a href="https://github.com/Shadi-Mirmohammadi/gso-pl-analysis">Python code on GitHub</a></p>
</div>
<script src="https://cdn.plot.ly/plotly-basic-3.1.0.min.js"
        onerror="document.getElementById('legend').textContent = 'The plotting library could not be loaded from cdn.plot.ly.'"></script>
<script>
const D = {{DATA}};

const COLORS = ['#1f5fb4', '#d97706', '#1a9e9e', '#a3257a'];    // one per sample
const RED = '#d62728', BLACK = '#222', GREY = '#cfcfcf', LASER = '#666';
const transDiv = document.getElementById('trans_plot');
const plDiv = document.getElementById('pl_plot');

let [excitation, emission] = D.start;    // position of the red and of the black line, nm
let filter = 'All';                      // sample chosen with the buttons
let picks = [];                          // the highlighted spectrum of each sample, or null

D.spectra.forEach((s, i) => {
  s.nm = D.axes[s.axis];
  s.y = s.counts.map(c => c + i * D.stack_offset);
});

// Which spectra to highlight

const isVisible = sample => filter === 'All' || filter === sample;
const visibleSpectra = () => D.spectra.filter(s => isVisible(s.sample));

function closest(spectra, nm) {
  let best = null;
  for (const s of spectra) {
    if (!best || Math.abs(s.excitation - nm) < Math.abs(best.excitation - nm)) best = s;
  }
  return best;
}

// The spectrum excited closest to nm, and the closest one of every other sample
// if it was excited within 2 nm of that.
function pickSpectra(nm) {
  const best = closest(visibleSpectra(), nm);
  const near = visibleSpectra().filter(s => Math.abs(s.excitation - best.excitation) <= 2);
  return D.samples.map(({name}) => closest(near.filter(s => s.sample === name), best.excitation));
}

const pickedNm = () => closest(picks.filter(Boolean), excitation).excitation;

// The two plots

const touch = window.matchMedia('(pointer: coarse)').matches;    // no zoom by dragging on a phone
const font = {family: 'system-ui, -apple-system, "Segoe UI", Arial, sans-serif', size: 13, color: '#444'};
const margin = {t: 24, r: 14, b: 40, l: 56};
const title = text => ({text, font: {size: 13}});
const curve = (color, width) => ({mode: 'lines', line: {color, width}, hoverinfo: 'skip', showlegend: false});
const highest = Math.max(...D.spectra.map(s => Math.max(...s.y)));

Plotly.newPlot(transDiv, [{x: D.trans_nm, y: D.trans_percent, ...curve(BLACK, 1.5)}], {
  font, margin, dragmode: false,
  xaxis: {title: title('Wavelength (nm)'), range: D.trans_range, fixedrange: true},
  yaxis: {title: title('Transmission (%)'), rangemode: 'tozero', fixedrange: true}
}, {responsive: true, displayModeBar: false});

Plotly.newPlot(plDiv, [
  ...D.spectra.map(s => ({x: s.nm, y: s.y, ...curve(GREY, 1)})),
  ...D.samples.map((s, i) => ({x: [], y: [], ...curve(COLORS[i % COLORS.length], 2)}))    // the highlighted ones
], {
  font, margin, dragmode: touch ? false : 'zoom',
  xaxis: {title: title('Emission wavelength (nm)'), range: [...D.pl_range]},    // a copy, because Plotly changes it when zooming
  yaxis: {title: title(`PL intensity (counts, offset ${D.stack_offset} per curve)`), range: [0, 1.04 * highest]}
}, {responsive: true, displaylogo: false, displayModeBar: touch ? false : 'hover', doubleClick: 'reset'});

// Vertical lines

function verticalLine(div, nm, text, color, dash, inside) {
  const [left, right] = div._fullLayout.xaxis.range;
  return {
    type: 'line', x0: nm, x1: nm, yref: 'paper', y0: 0, y1: 1, line: {color, dash, width: 1.5},
    label: {text: nm >= left && nm <= right ? `${text} nm` : '', textposition: 'end', textangle: 0,
            xanchor: nm < (left + right) / 2 ? 'left' : 'right', yanchor: inside ? 'top' : 'bottom',
            font: {color, size: inside ? 11 : 13}}
  };
}

function handle(nm, height, color) {    // round grip on a line that can be dragged
  return {type: 'circle', xanchor: nm, yref: 'paper', yanchor: height, xsizemode: 'pixel', ysizemode: 'pixel',
          x0: -8, x1: 8, y0: -8, y1: 8, fillcolor: color, line: {color: '#fff', width: 2}};
}

function plLines() {
  const laser = 3 * pickedNm();
  return [
    verticalLine(plDiv, laser, `laser ${laser.toFixed(0)}`, LASER, 'dot', true),
    verticalLine(plDiv, laser / 2, `2nd harmonic ${(laser / 2).toFixed(0)}`, LASER, 'dot', true),
    verticalLine(plDiv, emission, `emission ${emission.toFixed(1)}`, BLACK, 'dash'),
    handle(emission, 0.9, BLACK)
  ];
}

// After zooming, set the labels again: some lines are outside the plot now.
plDiv.on('plotly_relayout', change => {
  if (!change.shapes) Plotly.relayout(plDiv, {shapes: plLines()});
});

// Actions

const clamp = (nm, [low, high]) => Math.min(Math.max(nm, low), high);

function moveExcitation(nm) {
  excitation = clamp(nm, D.trans_range);
  Plotly.relayout(transDiv, {shapes: [
    verticalLine(transDiv, excitation, `excitation ${excitation.toFixed(1)}`, RED, 'dash'),
    handle(excitation, 0.5, RED)
  ]});
  transDiv.setAttribute('aria-valuenow', excitation.toFixed(1));

  const newPicks = pickSpectra(excitation);
  if (newPicks.some((s, i) => s !== picks[i])) {    // the lower plot changes only with the spectra
    picks = newPicks;
    Plotly.update(plDiv, {x: picks.map(s => s ? s.nm : []), y: picks.map(s => s ? s.y : [])}, {shapes: plLines()},
                  picks.map((s, i) => D.spectra.length + i));
    drawLegend();
  }
}

function moveEmission(nm) {
  emission = clamp(nm, D.pl_range);
  Plotly.relayout(plDiv, {shapes: plLines()});
  plDiv.setAttribute('aria-valuenow', emission.toFixed(1));
}

function setFilter(name) {
  filter = name;
  for (const b of document.querySelectorAll('#buttons button')) b.setAttribute('aria-pressed', b.value === name);
  Plotly.restyle(plDiv, {visible: D.spectra.map(s => isVisible(s.sample))}, D.spectra.map((s, i) => i));
  picks = [];    // so that the curves and the legend are drawn again
  moveExcitation(excitation);
}

function drawLegend() {
  const legend = document.getElementById('legend');
  legend.replaceChildren();
  const add = (color, text) => {
    const item = document.createElement('span'), key = document.createElement('i');
    key.style.background = color;
    item.append(key, text);
    legend.append(item);
  };
  D.samples.forEach(({name, label}, i) => {
    if (!isVisible(name)) return;
    add(COLORS[i % COLORS.length], picks[i] ? `${label}, laser set to ${picks[i].excitation.toFixed(1)} nm`
                                            : `${label}: no spectrum near ${pickedNm().toFixed(1)} nm`);
  });
  add(GREY, 'other excitation wavelengths');
}

// Buttons, mouse, touch and keyboard

for (const {name, label} of [{name: 'All', label: 'All'}, ...D.samples]) {
  const button = document.createElement('button');
  button.value = name;
  button.textContent = label;
  button.onclick = () => setFilter(name);
  document.getElementById('buttons').append(button);
}

function pointerNm(div, e) {
  const axis = div._fullLayout.xaxis;
  return axis.p2d(e.clientX - div.getBoundingClientRect().left - axis._offset);
}

function onBlackLine(e) {
  const axis = plDiv._fullLayout.xaxis;
  const pixels = Math.abs(axis.d2p(pointerNm(plDiv, e)) - axis.d2p(emission));
  return pixels < (e.pointerType === 'mouse' ? 10 : 24);
}

// Left mouse button, pen or finger. On a Mac, ctrl-click is a right click.
const isPress = e => e.button === 0 && !e.ctrlKey;

let drag = null;    // the line that is being dragged, and the pointer that drags it
transDiv.addEventListener('pointerdown', e => {
  if (isPress(e)) drag = {pointer: e.pointerId, div: transDiv, move: moveExcitation, start: excitation};
});
plDiv.addEventListener('pointerdown', e => {
  if (isPress(e) && onBlackLine(e)) drag = {pointer: e.pointerId, div: plDiv, move: moveEmission, start: emission};
});
document.addEventListener('pointermove', e => {
  if (drag && drag.pointer === e.pointerId) drag.move(pointerNm(drag.div, e));
});
document.addEventListener('pointerup', e => {
  if (!drag || drag.pointer !== e.pointerId) return;
  drag.move(pointerNm(drag.div, e));
  drag = null;
});
document.addEventListener('pointercancel', e => {    // the finger scrolls the page instead: put the line back
  if (!drag || drag.pointer !== e.pointerId) return;
  drag.move(drag.start);
  drag = null;
});
plDiv.addEventListener('pointermove', e => plDiv.classList.toggle('on-line', onBlackLine(e)));
for (const div of [transDiv, plDiv]) {
  for (const type of ['mousedown', 'touchstart']) {    // keep Plotly from zooming while a line is dragged
    div.addEventListener(type, e => { if (drag) e.stopPropagation(); }, true);
  }
}

transDiv.addEventListener('keydown', e => {    // to the next measured wavelength
  const measured = visibleSpectra().map(s => s.excitation).sort((a, b) => a - b);
  const next = e.key === 'ArrowRight' ? measured.find(nm => nm > excitation)
             : e.key === 'ArrowLeft' ? measured.filter(nm => nm < excitation).pop() : undefined;
  if (next !== undefined) { e.preventDefault(); moveExcitation(next); }
});
plDiv.addEventListener('keydown', e => {       // by 1 nm
  const step = {ArrowRight: 1, ArrowLeft: -1}[e.key];
  if (step) { e.preventDefault(); moveEmission(emission + step); }
});

for (const [div, range] of [[transDiv, D.trans_range], [plDiv, D.pl_range]]) {
  div.setAttribute('aria-valuemin', range[0]);
  div.setAttribute('aria-valuemax', range[1]);
}
setFilter('All');
moveEmission(emission);
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
