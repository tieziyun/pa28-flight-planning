// G-CEZO PA-28-161 Cadet - shared data and calculation functions.
// Sources (every default below is copied from one of these; see CLAUDE.md):
//   POH  = G-CEZO Pilot's Operating Handbook, Report VB-1360
//   WS   = G-CEZO Weight and Centre of Gravity Schedule, LW 4072 (Loadmasters, 29-Jan-08)
//   XLS  = "PA28 Mass & Balance Calculator.xlsx" / "Mass Balance and Performance Quick Ref Calculation Sheet Template.xlsx"
// Where sources differ, the default is the most conservative value.
// Aircraft data can be overridden on settings.html; flight assumptions on the pages that use them (this browser only).

const GCEZO_DEFAULTS = {
  reg: 'G-CEZO',
  type: 'Piper PA-28-161 Cadet',

  // WS Part A: Basic weight
  basic: { weight: 1533, arm: 85.05, moment: 130383 },

  // POH Fig 6-11 loading form: arms (inches aft of datum)
  arms: { front: 80.5, rear: 118.1, fuel: 95.0, baggage: 142.8 },

  // POH 2.11 Weight limits. Baggage: POH 50 lb (XLS says 200 lb - POH is the lower, used here)
  limits: {
    normal:  { ramp: 2332, takeoff: 2325, landing: 2325, baggage: 50 },
    utility: { ramp: 2027, takeoff: 2020, landing: 2020, baggage: 0 }, // POH 2.23: utility - no aft passengers
  },

  // POH 2.13 C.G. limits (straight line variation between points given)
  cg: {
    normal:  { w1: 1950, fwd1: 83.0, w2: 2325, fwd2: 87.0 },
    utility: { w1: 1950, fwd1: 83.0, w2: 2020, fwd2: 83.8 },
    aft: 93.0,
  },

  // POH Fig 6-11: fuel allowance for engine start, taxi & run up
  taxiAllowance: { weight: -7, arm: 95.0 },

  // POH 2.21 Fuel limitations; 6 lb/gal: POH Fig 6-13 loading graph
  fuel: { totalUSG: 50, unusableUSG: 2, usableUSG: 48, lbPerUSG: 6, tabsUSG: 34 }, // tabs 204 lb: XLS (not in POH)

  // POH 5 Fuel consumption (Fig 5-21 best power / Fig 5-23 best economy)
  fuelFlowGPH: {
    bestPower:   { 75: 10.0, 65: 8.8, 55: 7.8 },
    bestEconomy: { 75: 8.5,  65: 7.5, 55: 6.6 },
  },

  // POH 3.2 / 4.3 airspeeds
  speeds: { maxXwind: 17 },


  // Distance factors - XLS Quick Ref sheet "Further Factors (not included in charts)"; cumulative.
  // on: ticked by default.
  factors: [
    { id: 'uphill',   label: '2% uphill slope',         to: 1.1,  ld: null, on: false },
    { id: 'downhill', label: '2% downhill slope',       to: null, ld: 1.1,  on: false },
    { id: 'wetgrass', label: 'Wet grass',               to: 1.3,  ld: 1.35, on: false },
    { id: 'wetpaved', label: 'Wet paved surface',       to: null, ld: 1.15, on: false },
    { id: 'soft',     label: 'Soft ground or snow',     to: 1.25, ld: 1.25, on: false },
    { id: 'acft',     label: 'Factor for relevant a/c', to: 1.1,  ld: null, on: true },
  ],
  // Safety factor: XLS Template 1.33 / G-CMKX sheet 1.25 -> 1.33 (conservative). Landing 1.43 in both.
  safety: { to: 1.33, ld: 1.43 },

  // Wind credit applied to chart wind (conservative defaults: 50% of headwind, 150% of tailwind)
  wind: { headPct: 50, tailPct: 150 },

  // Pressure altitude = elevation + (1013 - QNH) x ftPerHpa
  pa: { ftPerHpa: 30, noHighQnhCredit: true },

  // Planning defaults (pilot / operator policy, not POH)
  plan: { reservePct: 0, reserveMin: 45, contingencyPct: 10, mixture: 'bestPower', power: 75, tas: 90, flightType: 'day' },
};

// Settings page registry: AIRCRAFT data only (things that change only when the aircraft changes).
// [path, label, source]
const GCEZO_PARAMS = [
  ['basic.weight', 'Basic weight (lb)', 'WS'], ['basic.moment', 'Basic moment (lb.in)', 'WS'], ['basic.arm', 'Basic C.G. (in) - info only, moment is used', 'WS'],
  ['arms.front', 'Arm: pilot & front passenger', 'POH Fig 6-11'], ['arms.rear', 'Arm: rear seats', 'POH Fig 6-11'],
  ['arms.fuel', 'Arm: fuel', 'POH Fig 6-11'], ['arms.baggage', 'Arm: baggage', 'POH Fig 6-11'],
  ['limits.normal.ramp', 'Normal: max ramp weight', 'POH 2.11'], ['limits.normal.takeoff', 'Normal: max take-off weight', 'POH 2.11'],
  ['limits.normal.landing', 'Normal: max landing weight', 'POH 2.11'], ['limits.normal.baggage', 'Normal: max baggage (XLS: 200)', 'POH 2.11'],
  ['limits.utility.ramp', 'Utility: max ramp weight', 'POH 2.11'], ['limits.utility.takeoff', 'Utility: max take-off weight', 'POH 2.11'],
  ['limits.utility.landing', 'Utility: max landing weight', 'POH 2.11'], ['limits.utility.baggage', 'Utility: max baggage', 'POH 2.11'],
  ['cg.normal.w1', 'Normal: weight for fwd limit 1', 'POH 2.13'], ['cg.normal.fwd1', 'Normal: fwd limit 1 (in)', 'POH 2.13'],
  ['cg.normal.w2', 'Normal: weight for fwd limit 2', 'POH 2.13'], ['cg.normal.fwd2', 'Normal: fwd limit 2 (in)', 'POH 2.13'],
  ['cg.utility.w1', 'Utility: weight for fwd limit 1', 'POH 2.13'], ['cg.utility.fwd1', 'Utility: fwd limit 1 (in)', 'POH 2.13'],
  ['cg.utility.w2', 'Utility: weight for fwd limit 2', 'POH 2.13'], ['cg.utility.fwd2', 'Utility: fwd limit 2 (in)', 'POH 2.13'],
  ['cg.aft', 'Aft limit (in)', 'POH 2.13'],
  ['taxiAllowance.weight', 'Start/taxi/run-up fuel allowance (lb, negative)', 'POH Fig 6-11'], ['taxiAllowance.arm', 'Allowance arm', 'POH Fig 6-11'],
  ['fuel.usableUSG', 'Usable fuel (USG)', 'POH 2.21'], ['fuel.lbPerUSG', 'Fuel density (lb/USG)', 'POH Fig 6-13'], ['fuel.tabsUSG', 'Fuel to tabs (USG)', 'XLS'],
  ['fuelFlowGPH.bestPower.75', 'Best power 75% (GPH)', 'POH Fig 5-21'], ['fuelFlowGPH.bestPower.65', 'Best power 65% (GPH)', 'POH Fig 5-21'], ['fuelFlowGPH.bestPower.55', 'Best power 55% (GPH)', 'POH Fig 5-21'],
  ['fuelFlowGPH.bestEconomy.75', 'Best economy 75% (GPH)', 'POH Fig 5-23'], ['fuelFlowGPH.bestEconomy.65', 'Best economy 65% (GPH)', 'POH Fig 5-23'], ['fuelFlowGPH.bestEconomy.55', 'Best economy 55% (GPH)', 'POH Fig 5-23'],
  ['speeds.maxXwind', 'Max demonstrated crosswind (kt)', 'POH 4.3'],
  ['factors.5.to', 'Aircraft-specific T/O factor ("factor for relevant a/c", G-CMKX sheet)', 'XLS'], ['factors.5.on', 'Apply aircraft factor by default (true/false)', 'conservative'],
];
// Flight assumptions: editable on the pages where they are used (not on Settings), shared between pages.
const GCEZO_ASSUME = ['wind.headPct', 'wind.tailPct', 'pa.ftPerHpa', 'pa.noHighQnhCredit'];

function _get(o, p) { return p.split('.').reduce((a, k) => a == null ? a : a[k], o); }
function _set(o, p, v) { const k = p.split('.'); const last = k.pop(); k.reduce((a, x) => a[x], o)[last] = v; }
function gcezoLoadOverrides() {
  try { return JSON.parse(localStorage.getItem('gcezo-settings') || '{}'); } catch (e) { return {}; }
}
// Unit conversions (XLS). Fixed - not editable. Verified against exact definitions:
//   1 lb = 0.45359237 kg exactly -> 2.2046226218 lb/kg ; 1 USG = 231 in^3 = 3.785411784 L exactly.
//   lbToKg is 1/kgToLb so conversions round-trip exactly.
const GCEZO_CONV = Object.freeze({ kgToLb: 2.20462262, lbToKg: 1 / 2.20462262, usgToL: 3.78541, lToUSG: 0.264172 });

const GCEZO = JSON.parse(JSON.stringify(GCEZO_DEFAULTS));
(() => {
  const ov = gcezoLoadOverrides();
  const allowed = new Set(GCEZO_PARAMS.map(x => x[0]));
  for (const [p, v] of Object.entries(ov)) if (allowed.has(p) && _get(GCEZO, p) !== undefined) _set(GCEZO, p, v);
  let as = {}; try { as = JSON.parse(localStorage.getItem('gcezo-assume') || '{}'); } catch (e) {}
  for (const p of GCEZO_ASSUME) if (p in as && typeof as[p] === typeof _get(GCEZO, p)) _set(GCEZO, p, as[p]);
})();
GCEZO.conv = GCEZO_CONV;
const GCEZO_FACTORS = GCEZO.factors;
const GCEZO_SAFETY = GCEZO.safety;

// ---------------------------------------------------------------------
// Weight & balance  (POH 6.7: moment = weight x arm; C.G. = total moment / total weight)
// ---------------------------------------------------------------------
function cgFwdLimit(weight, category) {
  const c = GCEZO.cg[category === 'utility' ? 'utility' : 'normal'];
  if (weight <= c.w1) return c.fwd1;
  return c.fwd1 + (weight - c.w1) * (c.fwd2 - c.fwd1) / (c.w2 - c.w1);
}
function cgAftLimit() { return GCEZO.cg.aft; }

function cgCheck(weight, cg, category, maxWeight) {
  const fwd = cgFwdLimit(weight, category), aft = cgAftLimit();
  return {
    fwd, aft,
    overweight: weight > maxWeight + 1e-9,
    tooFwd: cg < fwd - 1e-9,
    tooAft: cg > aft + 1e-9,
    ok: weight <= maxWeight + 1e-9 && cg >= fwd - 1e-9 && cg <= aft + 1e-9,
  };
}

function wbCalc(inp) {
  // inp: {front, rear, baggage, fuelUSG, tripFuelUSG, category}
  const A = GCEZO.arms, B = GCEZO.basic, F = GCEZO.fuel.lbPerUSG;
  const cat = inp.category || 'normal', L = GCEZO.limits[cat];
  const rows = [
    { item: 'Basic Empty Weight', w: B.weight, arm: B.moment / B.weight, m: B.moment },
    { item: 'Pilot and Front Passenger', w: inp.front, arm: A.front },
    { item: 'Passengers (Rear Seat)', w: inp.rear, arm: A.rear },
    { item: 'Fuel', w: inp.fuelUSG * F, arm: A.fuel },
    { item: 'Baggage', w: inp.baggage, arm: A.baggage },
  ];
  rows.forEach(r => { if (r.m === undefined) r.m = r.w * r.arm; });
  const sum = rs => rs.reduce((a, r) => ({ w: a.w + r.w, m: a.m + r.m }), { w: 0, m: 0 });
  const ramp = sum(rows);
  const taxi = { item: 'Fuel Allowance (start, taxi & run up)', w: GCEZO.taxiAllowance.weight, arm: GCEZO.taxiAllowance.arm };
  taxi.m = taxi.w * taxi.arm;
  const to = { w: ramp.w + taxi.w, m: ramp.m + taxi.m };
  const trip = { item: 'Trip Fuel', w: -inp.tripFuelUSG * F, arm: A.fuel };
  trip.m = trip.w * trip.arm;
  const ldg = { w: to.w + trip.w, m: to.m + trip.m };
  return {
    rows, taxi, trip,
    ramp: { ...ramp, cg: ramp.m / ramp.w, chk: cgCheck(ramp.w, ramp.m / ramp.w, cat, L.ramp) },
    takeoff: { ...to, cg: to.m / to.w, chk: cgCheck(to.w, to.m / to.w, cat, L.takeoff) },
    landing: { ...ldg, cg: ldg.m / ldg.w, chk: cgCheck(ldg.w, ldg.m / ldg.w, cat, L.landing) },
    baggageOver: inp.baggage > L.baggage,
    rearNotAllowed: cat === 'utility' && inp.rear > 0,
    fuelOver: inp.fuelUSG > GCEZO.fuel.usableUSG,
  };
}

// ---------------------------------------------------------------------
// Chart evaluation: follows the chart exactly as done by hand
//   OAT + pressure altitude -> reference line value
//   -> weight guide lines (from ref line 2325 lb)
//   -> wind guide lines (from ref line no wind)
// Interpolation between guide lines is linear.
// ---------------------------------------------------------------------
function _interp(x, xs, ys) {
  if (x <= xs[0]) return ys[0] + (ys[1] - ys[0]) * (x - xs[0]) / (xs[1] - xs[0]);
  const n = xs.length;
  if (x >= xs[n - 1]) return ys[n - 2] + (ys[n - 1] - ys[n - 2]) * (x - xs[n - 2]) / (xs[n - 1] - xs[n - 2]);
  let i = 0; while (xs[i + 1] < x) i++;
  return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i]);
}
function _family(fam, x, ref) {
  const c = [...fam.c].sort((p, q) => p[0] - q[0]); let i; // Fig 5-11 tailwind lines are stored highest first
  if (ref <= c[0][0]) i = 0;
  else if (ref >= c[c.length - 1][0]) i = c.length - 2;
  else { i = 0; while (c[i + 1][0] < ref) i++; }
  const a = c[i], b = c[i + 1], f = (ref - a[0]) / (b[0] - a[0]);
  return (1 - f) * _interp(x, fam.x, a[1]) + f * _interp(x, fam.x, b[1]);
}

// Wind actually entered into the charts after applying the wind credit settings.
// component: +ve headwind, -ve tailwind (kt)
function chartWind(component) {
  return component >= 0 ? component * GCEZO.wind.headPct / 100 : component * GCEZO.wind.tailPct / 100;
}

// Limits of the printed charts, read from the scanned POH. POH 5.3 (page 5-2) warns against extrapolating beyond them, so:
//   - where the real distance can only be shorter (colder, lower, lighter, more headwind) the chart's limit is held;
//   - where it could be longer (hotter, higher, heavier, more tailwind) no distance is given (NaN).
// cold / hot: OAT (C) at which each pressure-altitude line (0, 1000 ... ft) starts and stops, rounded to the safe side.
// tailMax: distance (ft) at which the printed tailwind lines stop.
const TO_LIMITS = {
  gr0:  { fig: 'Fig 5-7',  cold: [-6, -19, -31, -40, -40, -40, -40, -40], hot: [40, 40, 40, 40, 37, 31, 21, 9],  tailMax: 2600 },
  to0:  { fig: 'Fig 5-9',  cold: [6, -4, -12, -27, -40, -40, -40, -40],   hot: [40, 40, 40, 40, 40, 30, 17, 4],  tailMax: 4000 },
  gr25: { fig: 'Fig 5-11', cold: [11, 0, -12, -26, -40, -40, -40, -40],   hot: [38, 38, 38, 38, 38, 38, 32, 22], tailMax: 2400 },
  to25: { fig: 'Fig 5-13', cold: [7, -4, -14, -24, -35, -40, -40, -40],   hot: [38, 38, 37, 37, 37, 29, 18, 6],  tailMax: 4000 },
};
const LAND_LIMITS = { fig: 'Fig 5-35', hot: [40, 40, 40, 40, 40, 40, 40, 37, 34] };
const LAND_Y_BOTTOM = 1362; // Fig 5-35 bottom axis, where the lines start (heights in full-size scan pixels, y increases downwards)
const LAND_Y_TOP = 830;     // Fig 5-35 top end of the printed wind lines

const POH_EXTRAP = 'POH 5.3 (page 5-2) WARNING: "Performance information derived by extrapolation beyond the limits shown on the charts should not be used for flight planning purposes."';
const HOLD_NOTE = 'Using the limit of the chart when conditions are outside it is a workaround in this tool, not a POH procedure.';
// held / off: reasons. Returns the messages to show.
function _limitWarnings(held, off) {
  const w = off.map(t => t + ' No distance given.').concat(held);
  if (w.length) w.push(POH_EXTRAP);
  if (held.length) w.push(HOLD_NOTE);
  return w;
}
// An entry is missing: no distance at all (an empty box must never count as zero)
const NO_ENTRY = 'An entry is missing.';
const _given = (...v) => v.every(x => Number.isFinite(x));
// The one or two pressure-altitude lines used at pa (already within the chart): [[line index, share], ...]
function _paShares(pa, n) {
  const i = Math.min(Math.floor(pa / 1000), n - 2), f = pa / 1000 - i;
  return [[i, 1 - f], [i + 1, f]].filter(x => x[1] > 0);
}
// Guide lines; below the lowest printed line nothing is extrapolated:
//   weight, headwind: no longer than the lowest line, and never longer than the starting distance
//   tailwind: the lowest line's increase is added
function _guide(fam, x, ref, tail) {
  const lo = fam.c.find(c => c[0] === _famLow(fam));
  if (ref >= lo[0]) return _family(fam, x, ref);
  const at = _interp(x, fam.x, lo[1]);
  return tail ? ref + at - lo[0] : Math.min(ref, at);
}
function _famLow(fam) { return Math.min(...fam.c.map(c => c[0])); }
function _famTop(fam) { return Math.max(...fam.c.map(c => c[0])); }

// wind: +ve = headwind kt, -ve = tailwind kt (already factored by chartWind)
// Returns dist NaN when the chart gives no safe answer; held / off say why. low: guide steps below the lowest printed line.
function takeoffChart(key, pa, oat, weight, wind) {
  const ch = GCEZO_CHARTS[key], lim = TO_LIMITS[key], fig = lim.fig, held = [], off = [], low = [];
  if (!_given(pa, oat, weight, wind)) return { ref: NaN, afterWeight: NaN, dist: NaN, warn: [], held, off: [NO_ENTRY], low, weight, wind };
  if (pa > 7000) off.push(`${fig}: pressure altitude above the chart (7000 ft).`);
  if (pa < 0) held.push(`${fig}: pressure altitude below the chart. Sea level used.`);
  if (weight > 2325) off.push(`${fig}: weight above the chart (2325 lb).`);
  if (weight < 1600) held.push(`${fig}: weight below the chart. 1600 lb used.`);
  if (wind < -5) off.push(`${fig}: tailwind above the chart (5 kt).`);
  if (wind > 15) held.push(`${fig}: headwind above the chart. 15 kt used.`);
  const p = Math.min(Math.max(pa, 0), 7000), w = Math.min(Math.max(weight, 1600), 2325), k = Math.min(wind, 15);
  const use = _paShares(p, ch.pa.length);
  if (use.some(([i]) => oat > lim.hot[i])) off.push(`${fig}: OAT hotter than the printed line for this pressure altitude.`);
  if (use.some(([i]) => oat < lim.cold[i])) held.push(`${fig}: OAT colder than the printed line for this pressure altitude. The distance where the line starts is used (no credit for the cold).`);
  let d1 = NaN, d2 = NaN, d3 = NaN;
  if (!off.length) {
    d1 = use.reduce((a, [i, share]) => a + share * _interp(Math.max(oat, lim.cold[i]), ch.T, ch.pa[i][1]), 0);
    const step = (name, fam, x, ref, tail) => {
      const lo = _famLow(fam);
      if (ref > _famTop(fam) * 1.02) off.push(`${fig}: distance above the highest ${name} guide line.`); // 2%: digitisation tolerance
      const out = _guide(fam, x, ref, tail);
      if (ref < lo) {
        held.push(`${fig}: distance below the lowest ${name} guide line. That line is used.`);
        low.push({ tail, ref, lo, at: _interp(x, fam.x, fam.c.find(c => c[0] === lo)[1]), out });
      }
      return out;
    };
    d2 = w < 2325 ? step('weight', ch.weight, w, d1, false) : d1;
    d3 = k > 0 ? step('headwind', ch.headwind, k, d2, false) : k < 0 ? step('tailwind', ch.tailwind, -k, d2, true) : d2;
    if (k < 0 && d3 > lim.tailMax) off.push(`${fig}: distance beyond the end of the tailwind lines (${lim.tailMax} ft).`);
    if (off.length) d3 = NaN;
  }
  return { ref: d1, afterWeight: d2, dist: d3, warn: _limitWarnings(held, off), held, off, low, weight: w, wind: k };
}

// Fig 5-35 landing: gross weight 2325 lb only (no weight correction on chart).
// Wind lines given for 15 kt headwind, no wind, 5 kt tailwind; linear interpolation between them.
function landingChart(pa, oat, wind) {
  const L = GCEZO_CHARTS.land, fig = LAND_LIMITS.fig, held = [], off = [];
  if (!_given(pa, oat, wind)) return { groundRoll: NaN, over50: NaN, warn: [], held, off: [NO_ENTRY], y: NaN, belowChart: false, wind, lines: {} };
  if (pa > 8000) off.push(`${fig}: pressure altitude above the chart (8000 ft).`);
  if (pa < 0) held.push(`${fig}: pressure altitude below the chart. Sea level used.`);
  if (wind < -5) off.push(`${fig}: tailwind above the chart (5 kt).`);
  if (wind > 15) held.push(`${fig}: headwind above the chart. 15 kt used.`);
  const p = Math.min(Math.max(pa, 0), 8000), k = Math.min(wind, 15), use = _paShares(p, L.pa.length);
  if (use.some(([i]) => oat > LAND_LIMITS.hot[i])) off.push(`${fig}: OAT hotter than the printed line for this pressure altitude.`);
  const yLine = use.reduce((a, [i, share]) => a + share * _interp(Math.max(oat, -40), L.T, L.pa[i][1]), 0);
  const belowChart = yLine > LAND_Y_BOTTOM, y = belowChart ? LAND_Y_BOTTOM : yLine;
  if (belowChart || oat < -40) held.push(`${fig}: OAT colder than the printed line for this pressure altitude. The distance where the line starts is used (no credit for the cold).`);
  if (!off.length && y < LAND_Y_TOP) off.push(`${fig}: this OAT and pressure altitude are above the top of the printed wind lines.`);
  const Y = y / 1000, ft = x => L.ft.ft0 + (x - L.ft.x0) / L.ft.pxft;
  const d = L.lines.map(l => off.length ? NaN : ft(l.p[0] + l.p[1] * Y + l.p[2] * Y * Y));
  const w = (h, z, t) => k >= 0 ? z + (h - z) * k / 15 : z + (t - z) * (-k) / 5;
  return { groundRoll: w(d[0], d[1], d[2]), over50: w(d[3], d[4], d[5]), warn: _limitWarnings(held, off), held, off, y, belowChart, wind: k,
    lines: { grHW15: d[0], gr0: d[1], grTW5: d[2], a50HW15: d[3], a50_0: d[4], a50TW5: d[5] } };
}

// ---------------------------------------------------------------------
// Misc
// ---------------------------------------------------------------------
// Pressure altitude = elevation + (1013 - QNH) x ft/hPa; optionally no credit when QNH > 1013
function pressureAlt(elevFt, qnh) {
  let d = (1013 - qnh) * GCEZO.pa.ftPerHpa;
  if (GCEZO.pa.noHighQnhCredit && d < 0) d = 0;
  return elevFt + d;
}

// Runway wind components. windDir/rwyHdg in degrees (wind FROM). +HW, +XW right
function windComponents(windDir, windKt, rwyHdg) {
  const a = (windDir - rwyHdg) * Math.PI / 180;
  return { head: windKt * Math.cos(a), cross: windKt * Math.sin(a) };
}

// Nav leg wind triangle (from nav-leg-calculator.html, unchanged maths):
// A = wind direction - track. WCA = arcsin[(wind / TAS) x sin A]. True heading = track + WCA.
// Groundspeed = TAS x cos WCA - wind x cos A. Time = distance / groundspeed x 60.
// Magnetic = True + West variation, - East variation.
function navLeg(tc, d, tas, wd, ws, v, vew) {
  const rad = Math.PI / 180;
  if (!(tas > 0)) return { err: 'Enter a TAS above zero.' };
  if (!isFinite(tc) || tc < 0 || tc > 360) return { err: 'Track must be 0–360°.' };
  if (!(d > 0)) return { err: 'Enter a distance above zero.' };
  if (!isFinite(wd) || wd < 0 || wd > 360 || !(ws >= 0)) return { err: 'Check the wind direction (0–360°) and speed.' };
  const A = (wd - tc) * rad;
  const x = (ws / tas) * Math.sin(A);
  if (Math.abs(x) >= 1) return { err: "Crosswind is stronger than TAS: this track can't be held." };
  const wca = Math.asin(x);
  const gs = tas * Math.cos(wca) - ws * Math.cos(A);
  if (!(gs > 1)) return { err: 'Groundspeed is zero or negative: headwind too strong.' };
  const th = tc + wca / rad;
  const varSigned = vew === 'W' ? v : -v;
  const mh = th + varSigned;
  return { wca: wca / rad, th, mh, gs, time: d / gs * 60 };
}
function hdgNorm(h) { h = ((h % 360) + 360) % 360; const r = Math.round(h) % 360; return r === 0 ? 360 : r; }
function hdgTxt(h) { return String(hdgNorm(h)).padStart(3, '0') + '°'; }
function mmss(min) { let s = Math.round(min * 60); const m = Math.floor(s / 60); s = s % 60; return m + ':' + String(s).padStart(2, '0'); }
function wcaTxt(wca) { const w = Math.round(wca); return w === 0 ? '0°' : Math.abs(w) + '° ' + (w > 0 ? 'R' : 'L'); }

// Wind triangle. Returns heading, ground speed, wind correction angle.
function windTriangle(tc, tas, windDir, windKt) {
  const r = Math.PI / 180, wa = (windDir - tc) * r;
  const s = windKt * Math.sin(wa) / tas;
  if (Math.abs(s) > 1) return null;
  const wca = Math.asin(s);
  const gs = tas * Math.cos(wca) - windKt * Math.cos(wa);
  let hdg = (tc + wca / r) % 360; if (hdg < 0) hdg += 360;
  return { wca: wca / r, gs, hdg };
}

if (typeof module !== 'undefined') module.exports = { GCEZO, GCEZO_DEFAULTS, GCEZO_PARAMS, wbCalc, cgFwdLimit, takeoffChart, landingChart, chartWind, GCEZO_FACTORS, GCEZO_SAFETY, pressureAlt, windComponents, windTriangle, navLeg, hdgTxt, mmss, wcaTxt };
