# G-CEZO tools: test plan and results

> **UNOFFICIAL - FOR REFERENCE ONLY.** Passing these tests does not make the tools approved. Check every figure against the POH.

Run on 31 Dec 2026 against the working copy (cold-weather, chart-limit, chart re-reading and empty-box changes included).

## 1. What each answer is checked against

| Method | How it works | What it can catch |
|---|---|---|
| **Formula** | The same sums written again in Python from the POH, the club spreadsheets and the project rules. Nav legs use vectors instead of the tool's arcsine formula. | Wrong maths, wrong constants, settings that do nothing |
| **Worksheet** | The red and blue paths are read back off the drawing through the chart's axes: OAT, weight, wind and distance at every step. | A drawing that does not match the number beside it |
| **POH scan** | Every printed line and the printed grid are measured on the scanned POH page, corrected for page tilt, then the chart is worked in the same way. | Chart lines or axes that were digitised wrongly |

**How independent is the POH scan check?** Partly. The tool's chart data and the check values are read from the same scan by the same program, from two separate sets of points along each line. So it catches noise and copying errors, but not a line both readings mistake for another. Four other checks cover that: the POH's own printed answers, each guide line compared with its neighbours, how much of each line has ink under it, and every line drawn over the scan and looked at.

**Pass marks:** rounding only for formula, about 1 ft for worksheets, 3% for the POH scan (the accuracy the README gives).

## 2. Scenarios

| Group | What is varied | Scenarios |
|---|---|---|
| A. Every combination | 4 take-off charts x 15 pressure altitudes (-300 to 8200 ft) x 15 temperatures (-45 to 41 C) x 8 weights (1500 to 2350 lb) x 9 winds (6 kt tail to 20 kt head), plus landing | 66,825 |
| B. Take-off / landing page | Each input swept alone through and past its limits, flaps 0 and 25, wind all round the compass, QNH 960 to 1050 with the no-credit rule on and off, ft per hPa, wind credits, every factor on, off and edited, runway length just enough and just short, plus 300 random mixes | 445 |
| C. Worksheets | Every worksheet drawn in groups B and I | see results |
| D. Against the POH scan | Every group A result that gives a distance, plus the POH worked examples | see results |
| E. Weight & balance | Normal and utility, lb and kg, USG and litres, each limit broken, Full and Tabs buttons, the club spreadsheet's own loading, 80 random | 101 |
| F. Fuel | Every mixture, power and flight type, fuel-flow override, reserves either side of the minimum, 60 random | 92 |
| G. Nav legs | Tracks 0 to 360 in 10 degree steps, 5 wind and TAS set-ups, main and per-leg wind, legs that cannot be flown | 370 |
| H. Aircraft settings | Every setting changed, saved, reset, and followed through to the calculators; 20 loadings re-run with all of them changed | 38 settings |
| I. Pre-flight page | Random whole flights: fuel, weight and balance, take-off, landing and the summary | 60 |
| J. Blank or silly entries | Every box a result needs left empty, on the take-off / landing, pre-flight, fuel and weight & balance pages; blank passengers and baggage; every factor empty, 0, negative or below 1 | 109 |
| K. Script versions | Every page links the current version of the scripts, so a browser cannot mix a new page with old saved scripts | 6 pages |

Not tested: phone layouts, other browsers, printing, the planning tick lists, and the climb chart (Fig 5-19), which you read yourself.

## 3. Results

**113,899 checks: 113,898 passed, 1 failed.** Every row for groups B, C and E to K is in [results/results.csv](results/results.csv).

| Group | Check | Pass | Fail |
|---|---|---:|---:|
| A Every combination | Take-off function = formula | 64,800 | 0 |
| A Every combination | Landing function = formula | 2,025 | 0 |
| B Take-off / landing page | Take-off: pressure altitude and wind | 445 | 0 |
| B Take-off / landing page | Take-off: ground roll and 50 ft distance | 445 | 0 |
| B Take-off / landing page | Take-off: factor and required distance | 445 | 0 |
| B Take-off / landing page | Take-off: crosswind limit flag | 445 | 0 |
| B Take-off / landing page | Take-off: warnings shown only when outside the chart | 445 | 0 |
| B Take-off / landing page | Landing: pressure altitude and wind | 445 | 0 |
| B Take-off / landing page | Landing: ground roll and 50 ft distance | 445 | 0 |
| B Take-off / landing page | Landing: factor and required distance | 445 | 0 |
| B Take-off / landing page | Landing: crosswind limit flag | 445 | 0 |
| B Take-off / landing page | Landing: warnings shown only when outside the chart | 445 | 0 |
| B Take-off / landing page | Take-off: sufficient / insufficient | 168 | 0 |
| B Take-off / landing page | Landing: sufficient / insufficient | 183 | 0 |
| C Worksheets | Take-off worksheet: starts at the OAT | 689 | 0 |
| C Worksheets | Take-off worksheet: meets reference line at the right distance | 689 | 0 |
| C Worksheets | Take-off worksheet: weight step | 689 | 0 |
| C Worksheets | Take-off worksheet: wind step and result | 689 | 0 |
| C Worksheets | Take-off worksheet: printed label | 689 | 0 |
| C Worksheets | Landing worksheet: starts at the OAT | 362 | 0 |
| C Worksheets | Landing worksheet: height on the chart | 362 | 0 |
| C Worksheets | Landing worksheet: 50 ft and ground roll read off the bottom axis | 362 | 0 |
| C Worksheets | Landing worksheet: printed labels | 362 | 0 |
| C Worksheets | Take-off worksheet: no path when outside the chart | 321 | 0 |
| C Worksheets | Landing worksheet: no path when outside the chart | 143 | 0 |
| D Against the POH scan | gr0, tailwind: within 3% | 3,064 | 0 |
| D Against the POH scan | gr0, no tailwind: within 3% | 5,110 | 0 |
| D Against the POH scan | to0, tailwind: within 3% | 3,079 | 0 |
| D Against the POH scan | to0, no tailwind: within 3% | 5,176 | 0 |
| D Against the POH scan | gr25, tailwind: within 3% | 3,146 | 0 |
| D Against the POH scan | gr25, no tailwind: within 3% | 5,285 | 0 |
| D Against the POH scan | to25, tailwind: within 3% | 2,876 | 0 |
| D Against the POH scan | to25, no tailwind: within 3% | 4,795 | 0 |
| D Against the POH scan | landing 50 ft, all: within 3% | 1,256 | 0 |
| D Against the POH scan | landing ground roll, all: within 3% | 1,256 | 0 |
| D Against the POH scan | POH printed worked examples: within 3% | 5 | **1** |
| D Against the POH scan | Each guide line in step with the lines either side (within 4%) | 109 | 0 |
| D Against the POH scan | Pressure-altitude lines in order, never crossing | 36 | 0 |
| D Against the POH scan | Scan reader reproduces the POH worked examples within 2% (Fig 5-11: 3%) | 6 | 0 |
| E Weight & balance | Take-off and landing weight and C.G. | 100 | 0 |
| E Weight & balance | Limit messages (number raised) | 100 | 0 |
| E Weight & balance | C.G. envelope plot position | 100 | 0 |
| E Weight & balance | Full / Tabs buttons | 3 | 0 |
| E Weight & balance | Club spreadsheet: same loading gives 1914 lb @ 86.35, 1866 lb @ 86.13 | 1 | 0 |
| F Fuel | Every line in USG, litres and lb | 92 | 0 |
| F Fuel | Sufficient / reserve / usable flags | 92 | 0 |
| F Fuel | Endurance | 92 | 0 |
| G Nav legs | WCA, headings, groundspeed, time | 335 | 0 |
| G Nav legs | Impossible legs refused | 35 | 0 |
| H Aircraft settings | Take-off and landing weight and C.G. | 20 | 0 |
| H Aircraft settings | Limit messages (number raised) | 20 | 0 |
| H Aircraft settings | C.G. envelope plot position | 20 | 0 |
| H Aircraft settings | Full / Tabs buttons | 3 | 0 |
| H Aircraft settings | Default value matches source; change is saved and reaches the calculators | 38 | 0 |
| H Aircraft settings | Reset one | 1 | 0 |
| H Aircraft settings | Blank entry ignored | 1 | 0 |
| H Aircraft settings | Reset all | 1 | 0 |
| I Pre-flight page | Fuel required | 60 | 0 |
| I Pre-flight page | Weights and C.G. | 60 | 0 |
| I Pre-flight page | Take-off: warnings shown only when outside the chart | 60 | 0 |
| I Pre-flight page | Take-off: required distance (weight from step 6) | 60 | 0 |
| I Pre-flight page | Landing: warnings shown only when outside the chart | 60 | 0 |
| I Pre-flight page | Landing: required distance (weight from step 6) | 60 | 0 |
| I Pre-flight page | Summary marks distance too long or missing as failed | 60 | 0 |
| J Blank or silly entries | Take-off / landing page: no distance, a message naming the box, no worksheet path; the other side unaffected | 66 | 0 |
| J Blank or silly entries | Take-off / landing page: maths says why | 66 | 0 |
| J Blank or silly entries | Pre-flight page: no distance, a message naming the box, no worksheet path; the other side unaffected | 19 | 0 |
| J Blank or silly entries | Pre-flight page: summary marks it failed | 19 | 0 |
| J Blank or silly entries | Pre-flight page: distance returns when the box is filled in | 19 | 0 |
| J Blank or silly entries | Weight & balance page: blank needed box gives no result and names the box | 3 | 0 |
| J Blank or silly entries | Weight & balance page: result returns when filled in | 6 | 0 |
| J Blank or silly entries | Weight & balance page: blank passenger or baggage = typing 0 | 3 | 0 |
| J Blank or silly entries | Fuel page: blank needed box gives no result and names the box | 7 | 0 |
| J Blank or silly entries | Fuel page: result returns when filled in | 8 | 0 |
| J Blank or silly entries | Fuel page: blank fuel-flow override still uses the POH figure | 1 | 0 |
| J Blank or silly entries | Pre-flight page, steps 5 to 7: blank needed box stops only the results that use it, and fails the summary | 7 | 0 |
| J Blank or silly entries | Pre-flight page, steps 5 to 7: results return when filled in | 10 | 0 |
| J Blank or silly entries | Pre-flight page, steps 5 to 7: blank passenger or baggage = typing 0 | 3 | 0 |
| K Script versions | Every page links the current scripts and styles (else run stamp_version.py) | 6 | 0 |

### The failure that is left

The POH's printed example on Fig 5-11 (flaps 25 ground roll) says **975 ft; the tool gives 945 ft, 3.1% less**. The tool follows the printed guide lines. The POH's example line starts about 30% of the way between two guide lines but ends about half way, so it was not drawn in proportion. The chart data was not bent to match, and the test is left failing so the difference stays visible.

| POH printed example | POH | Tool |
|---|---:|---:|
| P02 gr0 | 1150 ft | 1138 ft |
| P03 to0 | 2100 ft | 2101 ft |
| P04 gr25 | 975 ft | 945 ft |
| P04 to25 | 1600 ft | 1573 ft |
| P05 land | 660 ft | 657 ft |
| P05 land | 1190 ft | 1188 ft |

(P02 to P05 are the examples on Figs 5-7, 5-9, 5-11 and 5-13, and 5-35. `gr` is ground roll and `to` is over 50 ft; 0 and 25 are the flap settings.)

### Fixed: take-off distances that read short

The scanned pages are bent as well as tilted, and the first digitising ignored that. The printed grid is now measured all over each chart and every line is read against it. Before the fix the tool was up to 8% (54 ft) short of the chart on Fig 5-9 with a light aircraft and a strong headwind. The worksheets now bend their paths to follow the printed grid.

Tool against the check readings now (negative: the tool is shorter than the chart, the unsafe direction):

| Chart | Wind | Compared | Average | Furthest short | Furthest long | More than 3% short |
|---|---|---:|---:|---|---|---:|
| Fig 5-7 ground roll, flaps 0 | tailwind | 3,064 | -0.0% | -0.3% (-3 ft) | +0.3% (+4 ft) | 0 |
| Fig 5-7 ground roll, flaps 0 | no tailwind | 5,110 | -0.0% | -0.5% (-3 ft) | +0.4% (+3 ft) | 0 |
| Fig 5-9 over 50 ft, flaps 0 | tailwind | 3,079 | +0.0% | -0.3% (-2 ft) | +0.3% (+5 ft) | 0 |
| Fig 5-9 over 50 ft, flaps 0 | no tailwind | 5,176 | +0.0% | -0.3% (-2 ft) | +0.5% (+6 ft) | 0 |
| Fig 5-11 ground roll, flaps 25 | tailwind | 3,146 | -0.1% | -0.7% (-13 ft) | +0.1% (+1 ft) | 0 |
| Fig 5-11 ground roll, flaps 25 | no tailwind | 5,285 | -0.1% | -1.1% (-11 ft) | +0.4% (+1 ft) | 0 |
| Fig 5-13 over 50 ft, flaps 25 | tailwind | 2,876 | -0.1% | -0.3% (-8 ft) | +0.3% (+9 ft) | 0 |
| Fig 5-13 over 50 ft, flaps 25 | no tailwind | 4,795 | -0.1% | -0.4% (-4 ft) | +0.4% (+8 ft) | 0 |
| Fig 5-35 landing over 50 ft | all | 1,256 | -0.0% | -0.1% (-1 ft) | +0.0% (+0 ft) | 0 |
| Fig 5-35 landing ground roll | all | 1,256 | -0.0% | -0.1% (0 ft) | +0.0% (+0 ft) | 0 |

The default safety factors (1.33 take-off, 1.43 landing) are larger than these errors, but they are not meant to cover chart-reading error.

### Fixed: an empty box counted as zero

An empty box, or a ticked factor that is empty or below 1, now gives no distance, a message naming the box, and a failed item on the pre-flight summary. Before, an empty take-off weight gave 293 m where the default weight gave 783 m. On the pre-flight page this includes the pilot weight and fuel on board, because the take-off weight comes from them. An empty runway length still only means "not entered".

The fuel and weight & balance results follow the same rule, on their own pages and in steps 5 and 6 of the pre-flight page: a blank box they need gives no result and is named. Blank passengers, rear seats and baggage count as none. A blank fuel-flow override still means the POH figure.

### Known limits

- The highest tailwind line is not printed on Figs 5-7, 5-11 and 5-13. There the tool uses the percentage increase of the line below it.
- The top tailwind lines on Fig 5-9 are only partly printed, so their readings are the weakest.
- A blank TAS, wind speed or variation in the navigation log (step 4 of the pre-flight page) is still stored as zero. A blank wind speed therefore counts as calm in the leg times and the fuel worked out from them.

## 4. Worksheet pictures

Taken from the real page. Each one shows the tool's answer, the formula check and the value read from the POH scan.

| Picture | Scenario | Chart | Tool and formula | POH scan |
|---|---|---|---:|---:|
| [01](results/pictures/01.jpg) | POH example, flaps 0, 1500 ft 27 C 15 kt headwind (printed: Fig 5-7 1150 ft) | Fig 5-7 ground roll | 1138 ft | 1138 ft |
|  |  | Fig 5-9 over 50 ft | 2102 ft | 2100 ft |
| [02](results/pictures/02.jpg) | POH example, flaps 0, 500 ft 38 C 15 kt headwind (printed: Fig 5-9 2100 ft) | Fig 5-7 ground roll | 1156 ft | 1157 ft |
|  |  | Fig 5-9 over 50 ft | 2101 ft | 2101 ft |
| [03](results/pictures/03.jpg) | POH example, flaps 25, 1500 ft 27 C 2175 lb 15 kt headwind (printed: 975 / 1600 ft) | Fig 5-11 ground roll | 945 ft | 947 ft |
|  |  | Fig 5-13 over 50 ft | 1573 ft | 1576 ft |
| [04](results/pictures/04.jpg) | Cold, flaps 0, sea level -10 C: line start held | Fig 5-7 ground roll | 602 ft | 602 ft |
|  |  | Fig 5-9 over 50 ft | 1516 ft | 1515 ft |
| [05](results/pictures/05.jpg) | Cold, flaps 25, sea level -20 C: line start held | Fig 5-11 ground roll | 908 ft | 908 ft |
|  |  | Fig 5-13 over 50 ft | 1262 ft | 1262 ft |
| [06](results/pictures/06.jpg) | Light and cold, flaps 25, 1700 lb 0 C 16 kt headwind | Fig 5-11 ground roll | 450 ft | 451 ft |
|  |  | Fig 5-13 over 50 ft | 670 ft | 670 ft |
| [07](results/pictures/07.jpg) | Tailwind, flaps 0, 2000 ft 15 C 3 kt tailwind (4.5 kt used) | Fig 5-7 ground roll | 1657 ft | 1657 ft |
|  |  | Fig 5-9 over 50 ft | 2744 ft | 2744 ft |
| [08](results/pictures/08.jpg) | Tailwind, flaps 25, 2000 ft 15 C 3 kt tailwind (4.5 kt used) | Fig 5-11 ground roll | 1620 ft | 1626 ft |
|  |  | Fig 5-13 over 50 ft | 2399 ft | 2405 ft |
| [09](results/pictures/09.jpg) | High, light, flaps 0, 5500 ft 5 C 1900 lb 10 kt headwind | Fig 5-7 ground roll | 1042 ft | 1043 ft |
|  |  | Fig 5-9 over 50 ft | 1867 ft | 1865 ft |
| [10](results/pictures/10.jpg) | Too hot and high, flaps 0, 6000 ft 30 C: refused | Fig 5-7 ground roll | refused | refused |
|  |  | Fig 5-9 over 50 ft | refused | refused |
| [11](results/pictures/11.jpg) | Too much tailwind, flaps 25, 6 kt: refused | Fig 5-11 ground roll | refused | refused |
|  |  | Fig 5-13 over 50 ft | refused | refused |
| [12](results/pictures/12.jpg) | POH example, 2500 ft 24 C no wind (printed: 660 / 1190 ft) | Fig 5-35 ground roll | 657 ft | 657 ft |
|  |  | Fig 5-35 over 50 ft | 1188 ft | 1188 ft |
| [13](results/pictures/13.jpg) | Landing, 1000 ft 20 C 20 kt headwind (10 kt used) | Fig 5-35 ground roll | 516 ft | 516 ft |
|  |  | Fig 5-35 over 50 ft | 995 ft | 995 ft |
| [14](results/pictures/14.jpg) | Landing, 3000 ft 10 C 3 kt tailwind (4.5 kt used) | Fig 5-35 ground roll | 803 ft | 803 ft |
|  |  | Fig 5-35 over 50 ft | 1389 ft | 1389 ft |
| [15](results/pictures/15.jpg) | Landing, sea level -20 C: bottom axis held | Fig 5-35 ground roll | 588 ft | 588 ft |
|  |  | Fig 5-35 over 50 ft | 1109 ft | 1109 ft |
| [16](results/pictures/16.jpg) | Landing, 7000 ft 30 C: refused | Fig 5-35 ground roll | refused | refused |
|  |  | Fig 5-35 over 50 ft | refused | refused |

Checked by eye on all 16: the path starts at the right temperature, meets the right altitude line (or runs level from where that line starts, when colder), follows the guide lines, and ends at the labelled distance. Refused cases show no path.

## 5. Running it again

```
python3 tests/run_tests.py               # all checks, about 30 seconds
python3 tests/run_tests.py --pictures    # the 16 pictures (needs pillow)
```

After changing any script or style file in `tools/`, run `python3 tests/stamp_version.py` before committing. It updates the version number on the links in each page.

The test runner needs Chrome, and works on a temporary copy of `tools/`. `scan_read.py` reads the POH charts again and needs the POH PDF, which must never be committed. Its `build` step rewrites `tools/gcezo-charts.js`; the check readings are kept in `scan_read.json`.
