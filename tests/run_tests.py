"""Test runner for the G-CEZO tools. See TEST_PLAN.md.   python tests/run_tests.py [--pictures]
Drives the real pages in headless Chrome and compares them with formulas written separately here (from the POH, the club
spreadsheets and the project rules), with the worksheet drawings, and with the POH scan (scan_read.json).
Needs Python 3 and Chrome (set CHROME=... if it is not found). Pictures also need pillow. Works on a throwaway copy of tools/."""
import json, math, os, pathlib, random, re, shutil, subprocess, sys, html, itertools, csv, collections
from bisect import bisect_right
import stamp_version
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; OUT = HERE / 'results'; OUT.mkdir(exist_ok=True)
WORK = pathlib.Path(os.environ.get('TEST_WORK', '/tmp/gcezo-tests')); CH = json.loads(re.search(r'GCEZO_CHARTS\s*=\s*(\{.*\})', (ROOT / 'tools/gcezo-charts.js').read_text(), re.S)[1])
SCAN = json.loads((HERE / 'scan_read.json').read_text())
CHROME = os.environ.get('CHROME') or next((p for p in ['/mnt/c/Program Files/Google/Chrome/Application/chrome.exe', shutil.which('google-chrome'), shutil.which('chromium')] if p and os.path.exists(p)), None)
WIN = bool(CHROME) and CHROME.startswith('/mnt/')
native = lambda p: subprocess.check_output(['wslpath', '-w', str(p)], text=True).strip() if WIN else str(p)
FT = 0.3048

# ---------- expected values: written here independently of the JavaScript ----------
def lerp(x, xs, ys):
    if xs[0] > xs[-1]: xs, ys = xs[::-1], ys[::-1]
    i = min(max(bisect_right(xs, x) - 1, 0), len(xs) - 2); t = (x - xs[i]) / (xs[i + 1] - xs[i]); return ys[i] * (1 - t) + ys[i + 1] * t
# Printed limits, entered by hand from the POH scan (cold / hot end of each 1000 ft line, tailwind line top)
COLD = {'gr0': [-6, -19, -31] + [-40] * 5, 'to0': [6, -4, -12, -27] + [-40] * 4, 'gr25': [11, 0, -12, -26] + [-40] * 4, 'to25': [7, -4, -14, -24, -35] + [-40] * 3}
HOT = {'gr0': [40] * 4 + [37, 31, 21, 9], 'to0': [40] * 5 + [30, 17, 4], 'gr25': [38] * 6 + [32, 22], 'to25': [38, 38, 37, 37, 37, 29, 18, 6], 'land': [40] * 7 + [37, 34]}
TAILTOP = {'gr0': 2600, 'to0': 4000, 'gr25': 2400, 'to25': 4000}; INF = float('nan')
def lines(pa, top):
    lo = min(int(pa // 1000), top - 1); f = pa / 1000 - lo; return [(i, s) for i, s in ((lo, 1 - f), (lo + 1, f)) if s > 0]
def between(ref, curves, x, xs):  # curves sorted by value at the start
    refs = [c[0] for c in curves]; i = min(max(bisect_right(refs, ref) - 1, 0), len(refs) - 2)
    a, b = lerp(x, xs, curves[i][1]), lerp(x, xs, curves[i + 1][1]); return a + (b - a) * (ref - refs[i]) / (refs[i + 1] - refs[i])
def expect_to(key, pa, oat, w, wind):
    """-> dict(d1,d2,d3,held)  d3 is NaN when the chart must refuse"""
    c = CH[key]; bad = dict(d1=INF, d2=INF, d3=INF, held=False)
    if pa > 7000 or w > 2325 or wind < -5: return bad
    held = pa < 0 or w < 1600 or wind > 15; p = max(pa, 0); W = max(w, 1600); k = min(wind, 15); d1 = 0
    for i, s in lines(p, 7):
        if oat > HOT[key][i]: return bad
        held |= oat < COLD[key][i]; d1 += s * lerp(max(oat, COLD[key][i]), c['T'], c['pa'][i][1])
    def stage(fam, x, ref, tail):
        cs = sorted(c[fam]['c']); low = cs[0]
        if ref > cs[-1][0] * 1.02: return INF, False
        if ref >= low[0]: return between(ref, cs, x, c[fam]['x']), False
        at = lerp(x, c[fam]['x'], low[1]); return (ref + at - low[0] if tail else min(ref, at)), True
    d2 = d1; h2 = h3 = False
    if W < 2325: d2, h2 = stage('weight', W, d1, False)
    d3 = d2
    if k > 0: d3, h3 = stage('headwind', k, d2, False)
    if k < 0: d3, h3 = stage('tailwind', -k, d2, True)
    if d3 != d3 or (k < 0 and d3 > TAILTOP[key]): return bad
    return dict(d1=d1, d2=d2, d3=d3, held=held or h2 or h3)
def expect_ld(pa, oat, wind):
    L = CH['land']; bad = dict(gr=INF, d50=INF, y=INF, held=False)
    if pa > 8000 or wind < -5: return bad
    held = pa < 0 or wind > 15 or oat < -40; k = min(wind, 15); ls = lines(max(pa, 0), 8)
    if any(oat > HOT['land'][i] for i, _ in ls): return bad
    y = sum(s * lerp(max(oat, -40), L['T'], L['pa'][i][1]) for i, s in ls)
    if y > 1362: y, held = 1362, True
    if y < 830: return bad
    d = [L['ft']['ft0'] + (l['p'][0] + l['p'][1] * y / 1e3 + l['p'][2] * y * y / 1e6 - L['ft']['x0']) / L['ft']['pxft'] for l in L['lines']]
    mix = lambda h, z, t: z + (h - z) * k / 15 if k >= 0 else z + (t - z) * -k / 5
    return dict(gr=mix(*d[:3]), d50=mix(*d[3:]), y=y, held=held)
# ---------- the same procedure on the values read off the printed chart ----------
def scan_to(key, pa, oat, w, wind):
    c = SCAN[key]; p = max(pa, 0); W = max(w, 1600); k = min(wind, 15); d = 0
    for i, s in lines(p, 7): t = c['pa'][str(i * 1000)]; d += s * lerp(max(oat, COLD[key][i]), [a[0] for a in t], [a[1] for a in t])
    def stage(fam, x, ref, i0, tail=False):
        cs = sorted(((t[i0][1], [a[1] for a in t]) for t in c[fam])); xs = [a[0] for a in c[fam][0]]
        if ref > cs[-1][0] * 1.03: return None
        if ref >= cs[0][0]: return between(ref, cs, x, xs)
        at = lerp(x, xs, cs[0][1]); return ref + at - cs[0][0] if tail else min(ref, at)
    if W < 2325: d = stage('weight', W, d, -1)
    if k > 0 and d: d = stage('headwind', k, d, 0)
    if k < 0 and d: d = stage('tailwind', -k, d, 0, True)
    return d
def scan_ld(pa, oat, wind):
    c = SCAN['land']; k = min(wind, 15); bottom = c['wind']['gr_0'][-1][0]; lv = 0
    for i, s in lines(max(pa, 0), 8): t = c['pa'][str(i * 1000)]; lv += s * lerp(max(oat, -40), [a[0] for a in t], [a[1] for a in t])
    lv = min(lv, bottom); d = {n: lerp(lv, [a[0] for a in t], [a[1] for a in t]) for n, t in c['wind'].items()}
    mix = lambda q: d[q + '_0'] + (d[q + '_hw15'] - d[q + '_0']) * k / 15 if k >= 0 else d[q + '_0'] + (d[q + '_tw5'] - d[q + '_0']) * -k / 5
    return dict(gr=mix('gr'), d50=mix('d50'))

# Aircraft data, typed in from the POH / weight schedule / club sheets
AC = {'basic.weight': 1533, 'basic.moment': 130383, 'arms.front': 80.5, 'arms.rear': 118.1, 'arms.fuel': 95.0, 'arms.baggage': 142.8,
      'limits.normal.ramp': 2332, 'limits.normal.takeoff': 2325, 'limits.normal.landing': 2325, 'limits.normal.baggage': 50,
      'limits.utility.ramp': 2027, 'limits.utility.takeoff': 2020, 'limits.utility.landing': 2020, 'limits.utility.baggage': 0,
      'cg.normal.w1': 1950, 'cg.normal.fwd1': 83.0, 'cg.normal.w2': 2325, 'cg.normal.fwd2': 87.0, 'cg.utility.w1': 1950, 'cg.utility.fwd1': 83.0, 'cg.utility.w2': 2020, 'cg.utility.fwd2': 83.8,
      'cg.aft': 93.0, 'taxiAllowance.weight': -7, 'taxiAllowance.arm': 95.0, 'fuel.usableUSG': 48, 'fuel.lbPerUSG': 6, 'fuel.tabsUSG': 34,
      'fuelFlowGPH.bestPower.75': 10.0, 'fuelFlowGPH.bestPower.65': 8.8, 'fuelFlowGPH.bestPower.55': 7.8, 'fuelFlowGPH.bestEconomy.75': 8.5, 'fuelFlowGPH.bestEconomy.65': 7.5, 'fuelFlowGPH.bestEconomy.55': 6.6,
      'speeds.maxXwind': 17, 'factors.5.to': 1.1, 'factors.5.on': True, 'basic.arm': 85.05}
FACT = {'to': {'uphill': 1.1, 'wetgrass': 1.3, 'soft': 1.25, 'acft': 1.1, 'saf': 1.33}, 'ld': {'downhill': 1.1, 'wetgrass': 1.35, 'wetpaved': 1.15, 'soft': 1.25, 'saf': 1.43}}  # club sheets
def expect_wb(a, cat, front, rear, bag, fuel, trip):  # lb, lb, lb, USG, USG
    w = a['basic.weight'] + front + rear + bag + fuel * a['fuel.lbPerUSG']
    m = a['basic.moment'] + front * a['arms.front'] + rear * a['arms.rear'] + bag * a['arms.baggage'] + fuel * a['fuel.lbPerUSG'] * a['arms.fuel']
    pts = {'ramp': (w, m)}; w += a['taxiAllowance.weight']; m += a['taxiAllowance.weight'] * a['taxiAllowance.arm']; pts['takeoff'] = (w, m)
    w -= trip * a['fuel.lbPerUSG']; m -= trip * a['fuel.lbPerUSG'] * a['arms.fuel']; pts['landing'] = (w, m); n = 0; g = f'cg.{cat}.'
    for p, (w, m) in pts.items():
        cg = m / w; f = a[g + 'fwd1'] + max(0, w - a[g + 'w1']) * (a[g + 'fwd2'] - a[g + 'fwd1']) / (a[g + 'w2'] - a[g + 'w1'])
        n += (w > a[f'limits.{cat}.{p}'] + 1e-9) + (cg < f - 1e-9) + (cg > a['cg.aft'] + 1e-9)
    n += (bag > a[f'limits.{cat}.baggage']) + (cat == 'utility' and rear > 0) + (fuel > a['fuel.usableUSG'])
    return {p: (w, m / w) for p, (w, m) in pts.items()}, n
def expect_fuel(a, s):
    g = s['gph'] if s['gph'] != '' else a[f"fuelFlowGPH.{s['mix']}.{s['pwr']}"]; taxi = -a['taxiAllowance.weight'] / a['fuel.lbPerUSG']
    cr = g * s['cruise'] / 60; trip = s['climb'] + cr; ct = trip * s['cont'] / 100; al = g * s['alt'] / 60; rs = g * s['res'] / 60
    return dict(taxi=taxi, cruise=cr, trip=trip, cont=ct, alt=al, res=rs, req=taxi + trip + ct + al + rs, endur=(s['fob'] - taxi) / g * 60, gph=g)
def expect_nav(tc, d, tas, wd, ws, var, ew):
    t = math.radians(tc); w = math.radians(wd)                                    # vector method, not the tool's arcsin form
    wx, wy = -ws * math.sin(w), -ws * math.cos(w); along = wx * math.sin(t) + wy * math.cos(t); across = wx * math.cos(t) - wy * math.sin(t)
    if abs(across) >= tas: return None
    gs = along + math.sqrt(tas ** 2 - across ** 2)
    if gs <= 1: return None
    vx, vy = gs * math.sin(t) - wx, gs * math.cos(t) - wy; th = math.degrees(math.atan2(vx, vy)) % 360
    return dict(wca=(th - tc + 180) % 360 - 180, th=th, mh=(th + (var if ew == 'W' else -var)) % 360, gs=gs, time=d / gs * 60)

# ---------- scenarios ----------
R = random.Random(161)
def perf(name, **k):
    s = dict(name=name, elev=0, qnh=1013, oat=15, w=2325, flap='0', rwy=270, wd=270, ws=0, to_avail=0, ld_avail=0, head=50, tail=150, fph=30, noq=True, fac={}); s.update(k); return s
P = [perf('P01 Tool defaults'),
     perf('P02 POH example 0 flap ground roll (Fig 5-7)', elev=1500, oat=27, ws=15, head=100), perf('P03 POH example 0 flap over 50 ft (Fig 5-9)', elev=500, oat=38, ws=15, head=100),
     perf('P04 POH example 25 flap (Fig 5-11, 5-13)', elev=1500, oat=27, w=2175, flap='25', ws=15, head=100), perf('P05 POH example landing (Fig 5-35)', elev=2500, oat=24)]
n = 6
def addp(name, **k):
    global n; P.append(perf(f'P{n:02d} {name}', **k)); n += 1
for fl in ('0', '25'):
    for t in (-40, -30, -20, -10, 0, 5, 10, 20, 30, 37, 38, 39, 40, 41): addp(f'OAT {t} C, flaps {fl}', oat=t, flap=fl)
    for e in (-200, 1000, 2000, 3500, 5000, 7000, 7100, 8000, 8100): addp(f'Elevation {e} ft, 5 C, flaps {fl}', elev=e, oat=5, flap=fl)
    for w in (1500, 1600, 1750, 1950, 2100, 2200, 2324, 2326, 2400): addp(f'Weight {w} lb, flaps {fl}', w=w, flap=fl)
    for ws in (5, 10, 15, 30, 31, 40): addp(f'Headwind {ws} kt (50% credit), flaps {fl}', ws=ws, flap=fl)
    for ws in (1, 2, 3, 3.3, 4, 6): addp(f'Tailwind {ws} kt (150%), flaps {fl}', ws=ws, wd=90, flap=fl)
    for wd in (0, 180, 225, 315, 360): addp(f'Wind {wd}/18, runway 270, flaps {fl}', wd=wd, ws=18, flap=fl)
for q in (960, 990, 1012, 1014, 1030, 1050):
    for nq in (True, False): addp(f'QNH {q}, no-credit rule {"on" if nq else "off"}', qnh=q, noq=nq, elev=800)
for f in (27, 28.5, 30): addp(f'{f} ft per hPa, QNH 980', fph=f, qnh=980)
for h in (0, 25, 50, 100): addp(f'Headwind credit {h}%', head=h, ws=12)
for h in (100, 125, 150, 200): addp(f'Tailwind applied {h}%', tail=h, ws=2.4, wd=90)
for a, b in ((10, 350), (350, 10), (360, 180), (1, 359)): addp(f'North wrap: runway {a}, wind {b}/10', rwy=a, wd=b, ws=10, tail=100)
for f in ('uphill', 'wetgrass', 'soft', 'downhill', 'wetpaved'): addp(f'Factor on: {f}', fac={f: (True, None)}, to_avail=900, ld_avail=700)
addp('Aircraft factor off', fac={'acft': (False, None)}); addp('Safety factor off', fac={'saf': (False, None)}); addp('All factors on', fac={f: (True, None) for f in ('uphill', 'wetgrass', 'soft', 'downhill', 'wetpaved')})
addp('Edited factors', fac={'saf': (True, 1.5), 'wetgrass': (True, 1.6), 'acft': (True, 1.2)})
for av in (300, 478, 479, 783, 784, 2000): addp(f'Runway available {av} m', to_avail=av, ld_avail=av)
for i in range(300):
    addp('Random mix', elev=R.randrange(-200, 8300, 50), qnh=R.randint(975, 1040), oat=R.randint(-42, 41), w=R.randint(1550, 2340), flap=R.choice(('0', '25')), rwy=R.randrange(10, 361, 10), wd=R.randint(0, 360), ws=R.choice((0, 2, 4, 8, 15, 25)),
         to_avail=R.randint(300, 1500), ld_avail=R.randint(300, 1200), head=R.choice((0, 50, 100)), tail=R.choice((100, 150)), fph=R.choice((27, 30)), noq=R.random() < .6,
         fac={f: (R.random() < .5, None) for f in ('uphill', 'wetgrass', 'soft', 'downhill', 'wetpaved', 'acft')})
W = []
def wb(name, **k): s = dict(name=f'W{len(W) + 1:02d} {name}', cat='normal', mu='lb', p1=170, p2=0, p3=0, bag=0, fu='usg', fuel=48, trip=8, btn=None); s.update(k); W.append(s)
wb('Solo, full fuel'); wb('Two up', p2=180); wb('Four up, over weight', p2=180, p3=340, bag=50); wb('Exactly 50 lb baggage', bag=50); wb('Baggage 51 lb', bag=51); wb('Aft C.G.', p1=110, p3=400, bag=50, fuel=10)
wb('Ramp limit exceeded', p1=230, p2=230, fuel=48, bag=49); wb('Forward C.G. near max weight', p1=300, p2=300, fuel=30); wb('Utility OK', cat='utility', fuel=30); wb('Utility with rear passenger', cat='utility', p3=100, fuel=20)
wb('Utility baggage', cat='utility', bag=1, fuel=20); wb('Utility over weight', cat='utility', p2=200); wb('Kilograms', mu='kg', p1=80, p2=75, p3=20, bag=10); wb('Litres', fu='l', fuel=150, trip=30); wb('kg and litres', mu='kg', fu='l', p1=80, bag=5, fuel=120, trip=25)
wb('Over usable fuel', fuel=49); wb('Zero fuel', fuel=0, trip=0); wb('Full button', btn='full', fuel=1); wb('Tabs button', btn='tabs', fuel=1); wb('Tabs button, litres', btn='tabs', fu='l', fuel=1)
for i in range(80): wb('Random', cat=R.choice(('normal', 'utility')), mu=R.choice(('lb', 'kg')), p1=R.randint(50, 130), p2=R.randint(0, 120), p3=R.choice((0, 0, R.randint(20, 160))), bag=R.randint(0, 60), fu=R.choice(('usg', 'l')), fuel=R.randint(5, 50), trip=R.randint(0, 5))
F = []
def fu(name, **k): s = dict(name=f'F{len(F) + 1:02d} {name}', mix='bestPower', pwr='75', gph='', cruise=60, climb=1.4, climbt=8.5, cont=10, ftype='day', res=45, alt=0, fob=48); s.update(k); F.append(s)
for m, p, t in itertools.product(('bestPower', 'bestEconomy'), ('75', '65', '55'), ('day', 'dayLocal', 'night')): fu(f'{m} {p}% {t}', mix=m, pwr=p, ftype=t)
for g in (6, 9.3, 12): fu(f'Fuel flow override {g}', gph=g)
for r, t in ((9, 'dayLocal'), (10, 'dayLocal'), (29, 'day'), (30, 'day'), (44, 'night'), (45, 'night')): fu(f'Reserve {r} min {t}', res=r, ftype=t)
fu('Not enough fuel', fob=15, cruise=90); fu('Over usable fuel', fob=50); fu('Zero contingency', cont=0); fu('Alternate 30 min', alt=30); fu('Zero cruise', cruise=0)
for i in range(60): fu('Random', mix=R.choice(('bestPower', 'bestEconomy')), pwr=R.choice(('75', '65', '55')), cruise=R.randint(0, 240), climb=R.randint(0, 40) / 10, cont=R.choice((0, 5, 10, 20)), res=R.randint(10, 60), alt=R.randint(0, 60), fob=R.randint(10, 50), ftype=R.choice(('day', 'night', 'dayLocal')))
NAV = []
for st in (dict(tas=90, wd=240, ws=20, v=0, vew='W'), dict(tas=90, wd=0, ws=15, v=3, vew='W'), dict(tas=105, wd=360, ws=30, v=2.5, vew='E'), dict(tas=60, wd=45, ws=65, v=1, vew='W'), dict(tas=110, wd=123, ws=0, v=0, vew='E')):
    for pl in (False, True): NAV.append(dict(st, perLeg=pl, legs=[dict(name=f'L{t}', tc=t, d=10 + t / 10, wd=R.randint(0, 360) if t % 20 else '', ws=R.randint(0, 40) if t % 20 else '', alt='', msa='', freq='') for t in range(0, 361, 10)]))
PRE = [dict(p1=R.randint(55, 110), p2=R.choice((0, R.randint(50, 100))), p3=R.choice((0, 0, 60)), bag=R.randint(0, 22), cat=R.choice(('normal', 'normal', 'utility')), fob=R.randint(15, 48), mix=R.choice(('bestPower', 'bestEconomy')), pwr=R.choice(('75', '65', '55')), climb=1.4, cont=10, res=45, alt=R.choice((0, 20)), ftype=R.choice(('day', 'night')),
        elev=R.randrange(0, 3000, 100), qnh=R.randint(985, 1035), oat=R.randint(-15, 32), flap=R.choice(('0', '25')), rwy=270, wd=R.randint(180, 360), ws=R.randint(0, 20), avail=R.randint(500, 1200)) for _ in range(60)]
OV = {k: (v if isinstance(v, bool) else round(v * 1.01, 4)) for k, v in AC.items()}; OV['factors.5.on'] = False; OV['cg.aft'] = 92.0; OV['speeds.maxXwind'] = 15
BLUE = {'basic.weight': 1574, 'basic.moment': 1574 * 85.76, 'taxiAllowance.weight': 0}   # first sheet of the club M&B spreadsheet, which has no taxi allowance
GRID = dict(pa=[-300, 0, 400, 1000, 1700, 2500, 3300, 4000, 4900, 5500, 6200, 7000, 7300, 8000, 8200], oat=[-45, -40, -30, -20, -10, -3, 0, 6, 11, 15, 22, 30, 38, 40, 41], w=[1500, 1600, 1730, 1900, 2050, 2200, 2325, 2350], wind=[-6, -5, -3, -1, 0, 4, 9, 15, 20])

BOX = ('elev', 'qnh', 'oat', 'rwy', 'wd', 'ws'); FB = {'to': ('uphill', 'wetgrass', 'soft', 'acft', 'saf'), 'ld': ('downhill', 'wetgrass', 'wetpaved', 'soft', 'saf')}
BLANK = [[f'{x}_{b}', ''] for x in ('to', 'ld') for b in BOX] + [['to_w', '']] + [[f'{x}_{f}_v', v] for x in ('to', 'ld') for f in FB[x] for v in ('', '0', '0.5', '0.99', '-2')] + [[a, ''] for a in ('as_head', 'as_tail', 'as_fph')]
BLANKPRE = [f'{x}_{b}' for x in ('to', 'ld') for b in BOX] + ['to_saf_v', 'ld_saf_v', 'p1', 'fob', 'as_head', 'as_tail', 'as_fph']
NEED = {'wb': ('p1', 'fuel', 'trip'), 'fuel': ('cruise', 'climb', 'climbt', 'cont', 'res', 'alt', 'fob')}; NONE = ('p2', 'p3', 'bag')  # NONE: blank means nobody / nothing there
PREFUEL = ('climb', 'climbt', 'cont', 'res', 'alt', 'fob'); PREWB = ('p1', 'fob', 'climb')
# ---------- pages ----------
SETF = r'''window.onerror=m=>{document.title='JSERR '+m};const E=(i,v)=>{const e=document.getElementById(i);if(!e)throw Error('no '+i);if(e.type==='checkbox')e.checked=v;else e.value=v;return e};const go=e=>e.dispatchEvent(new Event('input',{bubbles:true}));
const T=(r,q)=>[...r.querySelectorAll(q)].map(e=>e.textContent.trim());const OUTB=i=>{const r=document.getElementById(i);return{b:T(r,'.kv b'),big:T(r,'.big'),pill:T(r,'.pill'),msg:T(r,'.msg'),lbl:T(r,'svg.sheet text'),paths:[...r.querySelectorAll('svg.sheet')].map(s=>[...s.querySelectorAll('polyline')].map(p=>p.getAttribute('points').split(' ').map(q=>q.split(',').map(Number))))}};
const DONE=o=>{const p=document.createElement('pre');p.id='zz';p.className='noabbr';p.textContent='@@'+JSON.stringify(o)+'@@';document.body.innerHTML='';document.body.append(p)};'''
def setperf(s, page='performance'):
    return s
PERFJS = r'''const run=s=>{E('as_head',s.head);E('as_tail',s.tail);E('as_fph',s.fph);E('as_noq',s.noq);['as_head','as_tail','as_fph','as_noq'].forEach(i=>go(document.getElementById(i)));
for(const x of['to','ld']){E(x+'_elev',s.elev);E(x+'_qnh',s.qnh);E(x+'_oat',s.oat);E(x+'_rwy',s.rwy);E(x+'_wd',s.wd);E(x+'_ws',s.ws);E(x+'_avail',s[x+'_avail']);for(const f of['uphill','wetgrass','soft','acft','downhill','wetpaved','saf']){const c=document.getElementById(x+'_'+f);if(!c)continue;const d=DEF[x+f]||(DEF[x+f]=[c.checked,document.getElementById(x+'_'+f+'_v').value]);const q=s.fac[f];c.checked=q?q[0]:d[0];E(x+'_'+f+'_v',q&&q[1]!=null?q[1]:d[1])}}
E('to_w',s.w);go(E('to_flap',s.flap));};const DEF={};'''
def page(name, src, js, pre='{}', nav=None):
    h = (ROOT / 'tools' / src).read_text(); p = "<script>localStorage.clear();localStorage.setItem('gcezo-settings'," + json.dumps(json.dumps(pre)) + ");" + (f"localStorage.setItem('gcezo-nav',{json.dumps(json.dumps(nav))});" if nav else '') + '</script>'
    h = h.replace('<link rel="stylesheet"', p + '<link rel="stylesheet"', 1).replace('</body>', '<script>' + SETF + js + '</script></body>')
    (WORK / 'tools' / f't_{name}.html').write_text(h); return name
def chrome(name, *args):
    prof = WORK / f'prof_{name}'; url = 'file:' + ('' if not WIN else '') + native(WORK / 'tools' / f't_{name}.html').replace('\\', '/')
    return subprocess.run([CHROME, '--headless', '--disable-gpu', '--no-first-run', f'--user-data-dir={native(prof)}', *args, url], capture_output=True, timeout=100, encoding='utf8', errors='replace').stdout
def dump(name):
    o = chrome(name, '--dump-dom'); m = re.search(r'<pre id="zz"[^>]*>@@(.*?)@@</pre>', o, re.S)
    if not m: raise SystemExit(f'{name}: page did not finish: ' + str(re.findall(r'<title>.*?</title>', o)[:1]))
    return json.loads(html.unescape(m[1]))

# ---------- comparison ----------
rows = []; sums = collections.OrderedDict()
def check(group, what, ok, scen, got='', want='', keep=True):
    g = sums.setdefault((group, what), [0, 0, []]); g[0 if ok else 1] += 1
    if not ok and len(g[2]) < 6: g[2].append(f'{scen}: got {got}, expected {want}')
    if keep: rows.append([group, what, scen, got, want, 'PASS' if ok else 'FAIL'])
nums = lambda t: [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', t.replace('−', '-'))]
near = lambda a, b, tol: (a is None or a != a) and b != b or (a == a and b == b and a is not None and abs(a - b) <= tol + 1e-9)
SH = None
def inv(pairs, px):
    p = sorted(pairs, key=lambda q: q[1]); i = 0
    while i < len(p) - 2 and px > p[i + 1][1]: i += 1
    (a, b), (c, d) = p[i], p[i + 1]; return a + (px - b) * (c - a) / (d - b)
def unbend(key, path):
    """Drawn path (half-size page pixels) -> straight chart positions, undoing the page bend."""
    w = CH[key]['warp']; out = []
    for px, py in path:
        px *= 2; py *= 2; X, Y = px, py
        for _ in range(30):
            a, b = X / 2000, Y / 1400; q = [a ** i * b ** j for i, j in ((0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2), (3, 0), (2, 1), (1, 2), (0, 3))]; k = 12 if X >= w['panel'][1] else 10 if X > w['panel'][0] else None
            X, Y = px - sum(m * n for m, n in zip(w['u'], q)) - (w['u'][k] + w['u'][k + 1] * b if k else 0), py - sum(m * n for m, n in zip(w['v'], q))
        out.append((X, Y))
    return out
def conditions(s):
    d = (1013 - s['qnh']) * s['fph']; pa = s['elev'] + (max(d, 0) if s['noq'] else d); a = math.radians(s['wd'] - s['rwy'])
    h = s['ws'] * math.cos(a); return pa, h, s['ws'] * abs(math.sin(a)), h * (s['head'] if h >= 0 else s['tail']) / 100
def product(side, fac):
    f = 1
    for k, v in FACT[side].items():
        on, val = fac.get(k, (k in ('acft', 'saf'), None)); f *= (val or v) if on else 1
    return f
def cmp_side(g, nm, side, o, s, w, av):
    pa, hd, xw, cw = conditions(s); f = product(side, s.get('fac', {}))
    if side == 'to': ks = ('gr0', 'to0') if s['flap'] == '0' else ('gr25', 'to25'); ex = [expect_to(k, pa, s['oat'], w, cw) for k in ks]; gr, d50 = ex[0]['d3'], ex[1]['d3']; held = ex[0]['held'] or ex[1]['held']
    else: ex = expect_ld(pa, s['oat'], cw); gr, d50, held = ex['gr'], ex['d50'], ex['held']
    lab = 'Take-off' if side == 'to' else 'Landing'
    if g.startswith('B'):
        b = o['b']; check(g, lab + ': pressure altitude and wind', near(nums(b[0])[0], pa, .5) and near(nums(b[1])[0], hd, .05) and near(nums(b[2])[0], cw, .05) and near(nums(b[3])[0], xw, .05), nm, b[:4], [round(x, 1) for x in (pa, hd, cw, xw)])
        t = [(nums(x) or [INF])[0] for x in b[4:6]]; check(g, lab + ': ground roll and 50 ft distance', near(t[0], gr, .5) and near(t[1], d50, .5), nm, t, [round(gr, 1), round(d50, 1)])
        check(g, lab + ': factor and required distance', near(nums(b[6])[0], f, .0005) and (near((nums(o['big'][0]) or [INF])[0], d50 * f * FT, .5) if d50 == d50 else 'No distance' in o['big'][0]), nm, [b[6], o['big'][0]], [round(f, 3), round(d50 * f * FT, 1)])
        check(g, lab + ': crosswind limit flag', ('demo' in b[3]) == (xw > 17), nm, b[3], xw > 17)
        if av > 0 and d50 == d50: check(g, lab + ': sufficient / insufficient', ('Insufficient' in ' '.join(o['pill'])) == (d50 * f * FT > av), nm, o['pill'], round(d50 * f * FT, 1))
    off = gr != gr or d50 != d50; m = ' '.join(o['msg'])
    check(g, lab + ': warnings shown only when outside the chart', ('POH 5.3' in m) == (off or held) and ('No distance given' in m) == off and (off or ('workaround' in m) == held), nm, m[:90], f'refuse={off} hold={held}')
    # worksheet: read the drawn path back through the axis scales
    if side == 'to':
        for k, e, path, i in zip(ks, ex, o['paths'], (0, 1)):
            q = SH[k]; w_ = lab + ' worksheet'
            if e['d3'] != e['d3']: check('C Worksheets', w_ + ': no path when outside the chart', path == [], nm + ' ' + k); continue
            pt = unbend(k, path[0]); D = lambda p: inv(q['D'], p[1]); W_ = min(max(w, 1600), 2325); kk = min(cw, 15); xk = q['K'][0][1] + (q['K'][-1][1] - q['K'][0][1]) * abs(kk) / 15
            fwd = lambda pairs, v: inv([(b, a) for a, b in pairs], v); at = lambda x: min(pt, key=lambda p: abs(p[0] - x)); tol = .8 if k.startswith('gr') else 1.0
            xr, xw_ = fwd(q['Wt'], 2325), fwd(q['Wt'], W_); ref, wt, nowind, wind = at(xr), at(xw_), at(q['K'][0][1]), at(xk); up = [p for p in pt if abs(p[0] - pt[0][0]) < .5]
            check('C Worksheets', w_ + ': starts at the OAT', near(inv(q['T'], pt[0][0]), min(max(s['oat'], -40), 40), .06) and near(D(pt[0]), q['dMin'], tol), nm + ' ' + k, round(inv(q['T'], pt[0][0]), 2), s['oat'])
            check('C Worksheets', w_ + ': meets reference line at the right distance', abs(ref[0] - xr) < .4 and near(D(up[-1]), e['d1'], tol) and near(D(ref), e['d1'], tol), nm + ' ' + k, round(D(ref), 1), round(e['d1'], 1))
            check('C Worksheets', w_ + ': weight step', abs(wt[0] - xw_) < .4 and near(D(wt), e['d2'], tol) and near(D(nowind), e['d2'], tol), nm + ' ' + k, round(D(wt), 1), round(e['d2'], 1))
            check('C Worksheets', w_ + ': wind step and result', abs(wind[0] - xk) < .4 and near(D(wind), e['d3'], tol) and near(D(pt[-1]), e['d3'], tol), nm + ' ' + k, round(D(pt[-1]), 1), round(e['d3'], 1))
            check('C Worksheets', w_ + ': printed label', near(nums(o['lbl'][sum(1 for z in ex[:i] if z['d3'] == z['d3'])])[0], e['d3'], .5), nm + ' ' + k, o['lbl'], round(e['d3'], 1))
    else:
        w_ = 'Landing worksheet'; path = o['paths'][0]
        if off: check('C Worksheets', w_ + ': no path when outside the chart', path == [], nm)
        else:
            q = SH['land']; F_ = CH['land']['ft']; X = lambda p: F_['ft0'] + (p[0] - F_['x0']) / F_['pxft']; a, b_ = [unbend('land', z) for z in path]; up = [p for p in a if abs(p[0] - a[0][0]) < .5]; dn = [p for p in a if abs(p[0] - a[-1][0]) < .5]
            check('C Worksheets', w_ + ': starts at the OAT', near(inv(q['T'], a[0][0]), max(s['oat'], -40), .06), nm); check('C Worksheets', w_ + ': height on the chart', near(up[-1][1], ex['y'], .3) and near(dn[0][1], ex['y'], .3), nm, round(up[-1][1], 1), round(ex['y'], 1))
            check('C Worksheets', w_ + ': 50 ft and ground roll read off the bottom axis', near(X(a[-1]), d50, .4) and near(X(b_[-1]), gr, .4) and abs(a[-1][1] - 1362) < .3, nm, [round(X(a[-1]), 1), round(X(b_[-1]), 1)], [round(d50, 1), round(gr, 1)])
            t = [nums(x)[-1] for x in o['lbl']]; check('C Worksheets', w_ + ': printed labels', near(t[0], d50, .5) and near(t[1], gr, .5), nm, o['lbl'], [round(d50), round(gr)])
    return gr, d50, f

def main():
    global SH
    if WORK.exists(): shutil.rmtree(WORK)
    WORK.mkdir(parents=True); shutil.copytree(ROOT / 'tools', WORK / 'tools'); jobs = []
    page('grid', 'performance.html', f"const G={json.dumps(GRID)},o=[],l=[];const r=x=>isFinite(x)?+x.toFixed(6):null;for(const k of['gr0','to0','gr25','to25'])for(const p of G.pa)for(const t of G.oat)for(const w of G.w)for(const v of G.wind){{const a=takeoffChart(k,p,t,w,v);o.push([r(a.dist),a.held.length?1:0,a.off.length?1:0])}}for(const p of G.pa)for(const t of G.oat)for(const v of G.wind){{const a=landingChart(p,t,v);l.push([r(a.groundRoll),r(a.over50),a.held.length?1:0,a.off.length?1:0])}}DONE({{o,l,sh:GCEZO_SHEETS,td:{{charts:GCEZO_CHARTS,sheets:GCEZO_SHEETS,limits:TO_LIMITS,landLimits:LAND_LIMITS}}}})", {})
    parts = [P[i::4] for i in range(4)]
    for i, p in enumerate(parts): page(f'perf{i}', 'performance.html', PERFJS + f"DONE({json.dumps(p)}.map(s=>{{run(s);return[OUTB('to_out'),OUTB('ld_out')]}}))", {})
    page('blank', 'performance.html', PERFJS + f"const base={json.dumps(P[0])},F0={{fac:{{uphill:[true,null],wetgrass:[true,null],soft:[true,null],downhill:[true,null],wetpaved:[true,null]}}}};" + "const B=(i,v)=>{run({...base,...F0});go(E(i,v));const r=[i,v,OUTB('to_out'),OUTB('ld_out'),T($('maths'),'.eqnote').join(' ')];if(i.startsWith('as_')){E(i,{as_head:50,as_tail:150,as_fph:30}[i]);go($(i))}return r};" + f"DONE({json.dumps(BLANK)}.map(([i,v])=>B(i,v)))", {})
    page('blankpre', 'preflight.html', f"DONE({json.dumps(BLANKPRE)}.map(i=>{{const o=$(i).value;go(E(i,''));const r=[i,'',OUTB('to_out'),OUTB('ld_out'),[...$('summary').querySelectorAll('.msg.bad')].map(m=>m.textContent).join(' ')];go(E(i,o));return[...r,OUTB('to_out').b[5]]}}))", {})
    wbjs = "const g=()=>({b:T($('sum'),'b'),msg:T($('status'),'.msg'),t:T($('tbl'),'tr.tot td'),env:[...$('env').querySelectorAll('circle')].map(c=>[+c.getAttribute('cx'),+c.getAttribute('cy')]),fuel:$('fuel').value});const w=s=>{for(const k of['cat','mu','p1','p2','p3','bag','fu','fuel','trip'])E(k,s[k]);go($('trip'));if(s.btn)document.querySelector(`[data-f=${s.btn}]`).click();return g()};"
    page('wb', 'weight-balance.html', wbjs + f'DONE({json.dumps(W)}.map(w))', {}); page('wbov', 'weight-balance.html', wbjs + f"DONE({{r:{json.dumps(W[:20])}.map(w),v:Object.fromEntries(GCEZO_PARAMS.map(p=>[p[0],_get(GCEZO,p[0])]))}})", OV)
    page('blue', 'weight-balance.html', wbjs + f"DONE(w({json.dumps(dict(W[0], p1=155, bag=5, fuel=30, trip=8))}))", BLUE)
    page('fuel', 'fuel.html', f"DONE({json.dumps(F)}.map(s=>{{for(const k in s)if(k!=='name')E(k,s[k]);go($('fob'));return{{t:[...$('out').querySelectorAll('tr')].slice(1).map(r=>T(r,'td')),p:T($('out'),'.pill'),b:T($('out'),'.kv b')}}}}))", {})
    for i, st in enumerate(NAV): page(f'nav{i}', 'nav-legs.html', "DONE({log:[...$('log').querySelectorAll('tbody tr')].map(r=>T(r,'td')),tot:T($('log'),'tfoot td')})", {}, st)
    page('set', 'settings.html', f"const ov2={json.dumps(OV)},ch=(p,v)=>{{const e=document.querySelector(`[data-p=\"${{p}}\"]`);e.value=String(v);e.dispatchEvent(new Event('change'))}};const all=GCEZO_PARAMS.map(p=>p[0]);all.forEach(p=>ch(p,ov2[p]));const s1=localStorage.getItem('gcezo-settings');document.querySelector('[data-r=\"basic.weight\"]').click();const s2=localStorage.getItem('gcezo-settings');ch('basic.moment','');const s3=localStorage.getItem('gcezo-settings');$('resetall').click();DONE({{all,s1,s2,s3,s4:localStorage.getItem('gcezo-settings')}})", {})
    legs = dict(tas=90, wd=240, ws=20, v=1, vew='W', perLeg=False, legs=[dict(name='A', tc=172, d=30), dict(name='B', tc=38, d=27), dict(name='C', tc=290, d=30)])
    page('pre', 'preflight.html', f"DONE({json.dumps(PRE)}.map(s=>{{for(const k of['p1','p2','p3','bag','cat','fob','mix','pwr','climb','cont','res','alt','ftype'])E(k,s[k]);for(const x of['to','ld']){{for(const k of['elev','qnh','oat','rwy','wd','ws','avail'])E(x+'_'+k,s[k])}}go(E('to_flap',s.flap));return{{to:OUTB('to_out'),ld:OUTB('ld_out'),fuel:T($('fuelout'),'.kv b'),wb:T($('wbtbl'),'tr.tot td'),wm:T($('wbmsg'),'.msg'),sum:[...$('summary').querySelectorAll('.msg')].map(m=>[m.className,m.textContent])}}}}))", {}, legs)
    page('blankwb', 'weight-balance.html', wbjs + f"const base={json.dumps(dict(W[0], p1=170, p2=150, p3=100, bag=20, fuel=20))};const f=o=>({{...g(),maths:$('maths').textContent,sum:$('sum').textContent,tbl:$('tbl').textContent}});DONE({json.dumps(NEED['wb'] + NONE)}.map(i=>{{w(base);const a=f();go(E(i,''));const b=f();go(E(i,'0'));const z=f();go(E(i,base[i]));return[i,a,b,z,f()]}}))", {})
    page('blankfuel', 'fuel.html', f"const f=()=>({{t:$('out').textContent,m:$('maths').textContent}});DONE({json.dumps(NEED['fuel'] + ('gph',))}.map(i=>{{const o=$(i).value,a=f();go(E(i,''));const b=f();go(E(i,o));return[i,a,b,f()]}}))", {})
    page('blankpre2', 'preflight.html', f"E('p2',70);E('p3',50);E('bag',10);E('fob',20);go($('fob'));const f=()=>({{fuel:$('fuelout').textContent,wbm:$('wbmsg').textContent,wbt:$('wbtbl').textContent,env:$('env').innerHTML.length,to:$('to_out').textContent,bad:[...$('summary').querySelectorAll('.msg.bad')].map(m=>m.textContent).join(' '),m:$('maths').textContent}});DONE({json.dumps(tuple(dict.fromkeys(PREFUEL + PREWB + NONE)))}.map(i=>{{const o=$(i).value,a=f();go(E(i,''));const b=f();go(E(i,'0'));const z=f();go(E(i,o));return[i,a,b,z,f()]}}))", {}, legs)
    names = ['blankwb', 'blankfuel', 'blankpre2', 'grid', 'pre', 'fuel', 'wb', 'wbov', 'blue', 'set', 'blank', 'blankpre'] + [f'perf{i}' for i in range(4)] + [f'nav{i}' for i in range(len(NAV))]
    with ThreadPoolExecutor(4) as ex: res = dict(zip(names, ex.map(dump, names)))
    SH = res['grid']['sh']; (OUT / 'tool_data.json').write_text(json.dumps(res['grid']['td']))  # used by scan_read.py
    # A: every combination, straight through the functions, against the formula and the scan
    it = iter(res['grid']['o']); err = collections.defaultdict(list); combos = 0
    for k in ('gr0', 'to0', 'gr25', 'to25'):
        for p, t, w, v in itertools.product(GRID['pa'], GRID['oat'], GRID['w'], GRID['wind']):
            d, h, off = next(it); e = expect_to(k, p, t, w, v); combos += 1; sc = f'{k} PA{p} {t}C {w}lb wind{v}'
            check('A Every combination', 'Take-off function = formula', near(INF if d is None else d, e['d3'], 1e-4) and off == (e['d3'] != e['d3']) and (off or h == e['held']), sc, d, e['d3'], False)
            if d is not None:
                r = scan_to(k, p, t, w, v)
                if r: err[k, 'tailwind' if v < 0 else 'no tailwind'].append(((d - r) / r * 100, d - r, sc, d, r))
    it = iter(res['grid']['l'])
    for p, t, v in itertools.product(GRID['pa'], GRID['oat'], GRID['wind']):
        g, d, h, off = next(it); e = expect_ld(p, t, v); combos += 1; sc = f'landing PA{p} {t}C wind{v}'
        check('A Every combination', 'Landing function = formula', near(INF if d is None else d, e['d50'], 1e-4) and near(INF if g is None else g, e['gr'], 1e-4) and off == (e['d50'] != e['d50']) and (off or h == e['held']), sc, d, e['d50'], False)
        if d is not None:
            r = scan_ld(p, t, v); err['landing 50 ft', 'all'].append(((d - r['d50']) / r['d50'] * 100, d - r['d50'], sc, d, r['d50'])); err['landing ground roll', 'all'].append(((g - r['gr']) / r['gr'] * 100, g - r['gr'], sc, g, r['gr']))
    scan = []
    for (k, z), v in err.items():
        lo, hi = min(v), max(v); scan.append(dict(chart=k, wind=z, n=len(v), mean=round(sum(x[0] for x in v) / len(v), 2), short=round(lo[0], 1), short_ft=round(lo[1]), short_at=lo[2], long=round(hi[0], 1), long_ft=round(hi[1]), long_at=hi[2], over3=sum(abs(x[0]) > 3 for x in v), short3=sum(x[0] < -3 for x in v)))
        for x in v: check('D Against the POH scan', f'{k}, {z}: within 3%', abs(x[0]) <= 3, x[2], round(x[3]), round(x[4]), False)
    # B, C: through the page
    got = [None] * len(P)
    for i in range(4): got[i::4] = res[f'perf{i}']
    shot = {}
    for s, (a, b) in zip(P, got):
        t = cmp_side('B Take-off / landing page', s['name'], 'to', a, s, s['w'], s['to_avail']); l = cmp_side('B Take-off / landing page', s['name'], 'ld', b, s, 2325, s['ld_avail']); shot[s['name'][:3]] = (t, l)
    for nm, side, i, k, want in (('P02', 0, 0, 'gr0', 1150), ('P03', 0, 1, 'to0', 2100), ('P04', 0, 0, 'gr25', 975), ('P04', 0, 1, 'to25', 1600), ('P05', 1, 0, 'land', 660), ('P05', 1, 1, 'land', 1190)):
        v = shot[nm][side][i]; check('D Against the POH scan', 'POH printed worked examples: within 3%', abs(v / want - 1) <= .03, f'{nm} {k}', round(v), want)
    BYEYE = {'gr25 headwind 1': 444 / 601, 'gr25 headwind 5': 1035 / 1400}  # Fig 5-11: lines printed out of step with their neighbours; ends read by eye
    # a line read off the wrong ink (a label, or the dashed example beside it) stands out from its neighbours, even if both readings agree
    for k in ('gr0', 'to0', 'gr25', 'to25'):
        for fam, e in (('weight', 0), ('headwind', -1), ('tailwind', -1)):
            q = [(c[0], c[1][e] / c[0]) for c in sorted(CH[k][fam]['c'])]
            for i in range(1, len(q) - 1): m = BYEYE.get(f'{k} {fam} {i}', (q[i - 1][1] + q[i + 1][1]) / 2); check('D Against the POH scan', 'Each guide line in step with the lines either side (within 4%)', abs(q[i][1] / m - 1) <= .04, f'{k} {fam} {q[i][0]:.0f} ft', round(q[i][1], 3), round(m, 3))
        for t_ in range(-40, 41, 10):
            v = [lerp(t_, CH[k]['T'], p[1]) for p in CH[k]['pa']]; check('D Against the POH scan', 'Pressure-altitude lines in order, never crossing', all(b > a for a, b in zip(v, v[1:])), f'{k} {t_} C', [round(x) for x in v])
    # Fig 5-11: the POH drew its example half way between two guide lines at 15 kt although it starts 30% of the way up, hence 3%
    # is the scan reader itself right? it must reproduce the POH's own printed answers
    for nm, v, want in (('Fig 5-7', scan_to('gr0', 1500, 27, 2325, 15), 1150), ('Fig 5-9', scan_to('to0', 500, 38, 2325, 15), 2100), ('Fig 5-11', scan_to('gr25', 1500, 27, 2175, 15), 975), ('Fig 5-13', scan_to('to25', 1500, 27, 2175, 15), 1600), ('Fig 5-35 ground roll', scan_ld(2500, 24, 0)['gr'], 660), ('Fig 5-35 over 50 ft', scan_ld(2500, 24, 0)['d50'], 1190)):
        check('D Against the POH scan', 'Scan reader reproduces the POH worked examples within 2% (Fig 5-11: 3%)', abs(v / want - 1) <= (.03 if nm == 'Fig 5-11' else .02), nm, round(v), want); print('scan reader', nm, round(v), 'POH', want)
    # E W&B
    def dowb(g, a, s, o):
        k = 2.20462262 if s['mu'] == 'kg' else 1; f = 0.264172 if s['fu'] == 'l' else 1; fuel = s['fuel']
        if s['btn']: fuel = float(o['fuel']); wt = a['fuel.usableUSG'] if s['btn'] == 'full' else a['fuel.tabsUSG']; check(g, 'Full / Tabs buttons', near(fuel, wt * (3.78541 if f != 1 else 1), .051), s['name'], fuel, wt)
        e, n_ = expect_wb(a, s['cat'], (s['p1'] + s['p2']) * k, s['p3'] * k, s['bag'] * k, fuel * f, s['trip'] * f); b = o['b']
        L = nums(b[2]); check(g, 'Take-off and landing weight and C.G.', near(nums(b[0])[0], e['takeoff'][0], .05) and near(nums(b[1])[0], e['takeoff'][1], .005) and near(L[0], e['landing'][0], .05) and near(L[1], e['landing'][1], .005), s['name'], b, [[round(x, 2) for x in e[q]] for q in ('takeoff', 'landing')])
        z = 0 if 'Within' in ' '.join(o['msg']) else len(o['msg']); check(g, 'Limit messages (number raised)', z == n_, s['name'], o['msg'], n_)
        x, y = o['env'][0]; cg = 82 + (x - 44) / (440 - 56) * 12; w = 1200 + (300 - 32 - y) / (300 - 44) * 1200; check(g, 'C.G. envelope plot position', near(cg, e['takeoff'][1], .001) and near(w, e['takeoff'][0], .01), s['name'], [round(cg, 2), round(w, 1)], [round(q, 2) for q in e['takeoff'][::-1]])
    for s, o in zip(W, res['wb']): dowb('E Weight & balance', AC, s, o)
    for s, o in zip(W, res['wbov']['r']): dowb('H Aircraft settings', OV, s, o)
    b = res['blue']['b']; check('E Weight & balance', 'Club spreadsheet: same loading gives 1914 lb @ 86.35, 1866 lb @ 86.13', near(nums(b[0])[0], 1914, .05) and near(nums(b[1])[0], 86.3520, .005) and near(nums(b[2])[0], 1866, .05) and near(nums(b[2])[1], 86.1295, .005), 'PA28-161 W&B sheet', b, '1914 / 86.35 / 1866 / 86.13')
    # F fuel
    for s, o in zip(F, res['fuel']):
        e = expect_fuel(AC, s); t = {r[0]: [float(x) for x in r[1:]] for r in o['t']}; g = 'F Fuel'
        w = {'Start, taxi & run-up': e['taxi'], 'Climb': s['climb'], 'Cruise': e['cruise'], 'Contingency': e['cont'], 'Alternate': e['alt'], 'Final reserve': e['res'], 'Required': e['req'], 'Extra': s['fob'] - e['req']}
        check(g, 'Every line in USG, litres and lb', all(near(t[k][0], v, .05) and near(t[k][1], v * 3.78541, .05) and near(t[k][2], v * 6, .5) for k, v in w.items()), s['name'], t.get('Required'), round(e['req'], 3))
        mn = {'dayLocal': 10, 'day': 30, 'night': 45}[s['ftype']]; j = ' '.join(o['p']); check(g, 'Sufficient / reserve / usable flags', ('insufficient' in j) == (s['fob'] < e['req']) and ('below' in j) == (s['res'] < mn) and ('exceeds' in j) == (s['fob'] > 48), s['name'], j, [s['fob'] >= e['req'], s['res'] >= mn])
        h, m = nums(o['b'][2]); check(g, 'Endurance', near(h * 60 + m, e['endur'], .51), s['name'], o['b'][2], round(e['endur'], 1))
    # G nav
    for i, st in enumerate(NAV):
        tot = 0; g = 'G Nav legs'
        for leg, r in zip(st['legs'], res[f'nav{i}']['log']):
            own = st['perLeg'] and leg['wd'] != ''; wd, ws = (leg['wd'], leg['ws']) if own else (st['wd'], st['ws']); e = expect_nav(leg['tc'], leg['d'], st['tas'], wd, ws, st['v'], st['vew']); c = r[3:] if st['perLeg'] else r[2:]; sc = f"track {leg['tc']} wind {wd}/{ws} TAS {st['tas']}"
            if e is None: check(g, 'Impossible legs refused', len(r) < 9, sc, r[:3], 'message'); continue
            if len(r) < 9: check(g, 'Impossible legs refused', False, sc, r, 'a result'); continue
            sec = lambda t: int(t.split(':')[0]) * 60 + int(t.split(':')[1]); da = lambda a, b: abs((a - b + 180) % 360 - 180); tot += e['time']; wc = nums(c[0])[0] * (-1 if 'L' in c[0] else 1)
            check(g, 'WCA, headings, groundspeed, time', near(wc, e['wca'], .5) and da(nums(c[1])[0], e['th']) <= .501 and da(nums(c[2])[0], e['mh']) <= .501 and near(nums(c[4])[0], e['gs'], .5) and near(sec(c[5]), e['time'] * 60, .5), sc, c[:6], {k: round(v, 2) for k, v in e.items()})
    # H settings
    x = res['set']; s1 = json.loads(x['s1']); g = 'H Aircraft settings'
    for p in x['all']: check(g, 'Default value matches source; change is saved and reaches the calculators', p in AC and s1.get(p, AC[p]) == OV[p] and res['wbov']['v'][p] == OV[p], p, [s1.get(p), res['wbov']['v'][p]], OV[p])
    check(g, 'Reset one', 'basic.weight' not in json.loads(x['s2']), 'basic.weight'); check(g, 'Blank entry ignored', x['s3'] == x['s2'], 'basic.moment'); check(g, 'Reset all', x['s4'] == '{}', 'all')
    # I preflight
    tn = sum(expect_nav(l['tc'], l['d'], 90, 240, 20, 1, 'W')['time'] for l in legs['legs'])
    for i, (s, o) in enumerate(zip(PRE, res['pre'])):
        g = 'I Pre-flight page'; nm = f'R{i + 1:02d}'; K = 2.20462262; e = expect_fuel(AC, dict(s, gph='', cruise=tn)); q, n_ = expect_wb(AC, s['cat'], (s['p1'] + s['p2']) * K, s['p3'] * K, s['bag'] * K, s['fob'], e['trip'])
        check(g, 'Fuel required', near(nums(o['fuel'][2])[0], e['req'], .05), nm, o['fuel'][2], round(e['req'], 2)); t = o['wb']; check(g, 'Weights and C.G.', all(near(float(t[j]), v, tol) for j, v, tol in ((1, q['ramp'][0], .05), (5, q['takeoff'][0], .05), (6, q['takeoff'][1], .005), (9, q['landing'][0], .05), (10, q['landing'][1], .005))) and len(o['wm']) == n_, nm, t, n_)
        s2 = dict(s, head=50, tail=150, fph=30, noq=True, fac={}); fails = []
        for side, lab in (('to', 'Take-off'), ('ld', 'Landing')):
            gr, d50, f = cmp_side(g, nm, side, o[side], s2, q['takeoff'][0], s['avail']); r = d50 * f * FT; u = (nums(o[side]['b'][5]) or [INF])[0] if d50 == d50 else INF
            check(g, lab + ': required distance (weight from step 6)', near(u, r, .5) if d50 == d50 else 'No distance' in o[side]['b'][5], nm, o[side]['b'][5], round(r, 1)); fails.append(not r <= s['avail'])
        sm = [('bad' in c.split(), t) for c, t in o['sum']]; got_ = [any(b and t.startswith(l + ':') and ('vs' in t or 'no distance' in t) for b, t in sm) for l in ('Take-off', 'Landing')]
        check(g, 'Summary marks distance too long or missing as failed', got_ == fails, nm, got_, fails)
    # K saved copies
    for p in sorted((ROOT / 'tools').glob('*.html')): t = p.read_text(); check('K Script versions', 'Every page links the current scripts and styles (else run stamp_version.py)', '?v=' in t and t == stamp_version.stamped(t), p.name)
    # J blanks
    for pg, rs in (('Take-off / landing page', res['blank']), ('Pre-flight page', res['blankpre'])):
        for i, v, to, ld, txt, *back in rs:
            hit = [i[:2]] if i[:3] in ('to_', 'ld_') else ['to', 'ld'] if i.startswith('as_') else ['to']; res_ = {x: (o['big'][0] if o['big'] else o['b'][5]) for x, o in (('to', to), ('ld', ld))}
            ok = all(('No distance' in res_[x] and 'check the entries' in res_[x]) == (x in hit) for x in res_) and all(any('empty' in m or 'below 1' in m for m in (to if x == 'to' else ld)['msg']) for x in hit)
            if not i.endswith('_v'): ok &= all((to if x == 'to' else ld)['paths'] in ([[], []], [[]]) for x in hit)
            check('J Blank or silly entries', pg + ': no distance, a message naming the box, no worksheet path; the other side unaffected', ok, f'{i} = "{v}"', '; '.join(f'{x}: {res_[x]}' for x in hit), 'No distance')
            check('J Blank or silly entries', pg + (': maths says why' if 'landing' in pg else ': summary marks it failed'), ('No distance calculated' in txt) if 'landing' in pg else 'no distance' in txt, f'{i} = "{v}"', txt[:80])
            if back: check('J Blank or silly entries', pg + ': distance returns when the box is filled in', back[0].endswith(' m'), i, back[0])
    g = 'J Blank or silly entries'
    for i, a, b, z, back in res['blankwb']:
        if i in NONE: check(g, 'Weight & balance page: blank passenger or baggage = typing 0', b == z and b != a and b['b'] != [], i, b['b'], z['b'])
        else: check(g, 'Weight & balance page: blank needed box gives no result and names the box', a['b'] != [] and 'empty. No weight and balance result given' in ' '.join(b['msg']) and len(b['msg']) == 1 and not b['sum'] and not b['tbl'] and not b['env'] and 'Nothing calculated' in b['maths'], i, b['msg'])
        check(g, 'Weight & balance page: result returns when filled in', back == a, i)
    for i, a, b, back in res['blankfuel']:
        if i == 'gph': check(g, 'Fuel page: blank fuel-flow override still uses the POH figure', a == b and '(POH)' in b['t'], i)
        else: check(g, 'Fuel page: blank needed box gives no result and names the box', 'Required' in a['t'] and b['t'].count('empty. No fuel result given') == 1 and 'Required' not in b['t'] and 'sufficient' not in b['t'] and 'Nothing calculated' in b['m'], i, b['t'])
        check(g, 'Fuel page: result returns when filled in', back == a, i)
    for i, a, b, z, back in res['blankpre2']:
        f_, w_, t_ = 'No fuel result' in b['fuel'], 'No weight and balance result' in b['wbm'], 'No distance' in b['to']; lab = 'Pre-flight page, steps 5 to 7: '
        if i in NONE: check(g, lab + 'blank passenger or baggage = typing 0', b == z and b != a and not (f_ or w_ or t_), i, [f_, w_, t_])
        else: check(g, lab + 'blank needed box stops only the results that use it, and fails the summary', [f_, w_, t_] == [i in PREFUEL, i in PREWB, i in ('p1', 'fob')] and ('Fuel: no result' in b['bad']) == f_ and ('balance: no result' in b['bad']) == w_ and ('required' in b['fuel']) != f_ and bool(b['wbt']) != w_ and bool(b['env']) != w_ and 'Nothing calculated' in b['m'], i, [f_, w_, t_])
        check(g, lab + 'results return when filled in', back == a and not any('No ' + q in a[k] for k, q in (('fuel', 'fuel'), ('wbm', 'weight'), ('to', 'distance'))), i)
    with open(OUT / 'results.csv', 'w', newline='') as f: c = csv.writer(f); c.writerow(['group', 'check', 'scenario', 'tool', 'expected', 'result']); c.writerows(rows)
    json.dump(dict(scan=scan, combos=combos, counts=dict(perf=len(P), wb=len(W), fuel=len(F), nav=sum(len(x['legs']) for x in NAV), pre=len(PRE), settings=len(x['all']) if isinstance(x, dict) and 'all' in x else len(AC)), checks=[[a, b, *v] for (a, b), v in sums.items()]), open(OUT / 'summary.json', 'w'), indent=1)
    for (a, b), (p, f, ex_) in sums.items(): print(f'{"ok  " if not f else "FAIL"} {a:27} {b:75} {p:6} pass {f:5} fail'); [print('        ', z[:230]) for z in ex_[:3]]
    print(); [print(z) for z in scan]

# ---------- pictures ----------
PIC = [('01', 'to', 'POH example, flaps 0, 1500 ft 27 C 15 kt headwind (printed: Fig 5-7 1150 ft)', dict(elev=1500, oat=27, ws=15, head=100)),
       ('02', 'to', 'POH example, flaps 0, 500 ft 38 C 15 kt headwind (printed: Fig 5-9 2100 ft)', dict(elev=500, oat=38, ws=15, head=100)),
       ('03', 'to', 'POH example, flaps 25, 1500 ft 27 C 2175 lb 15 kt headwind (printed: 975 / 1600 ft)', dict(elev=1500, oat=27, w=2175, flap='25', ws=15, head=100)),
       ('04', 'to', 'Cold, flaps 0, sea level -10 C: line start held', dict(oat=-10)), ('05', 'to', 'Cold, flaps 25, sea level -20 C: line start held', dict(oat=-20, flap='25')),
       ('06', 'to', 'Light and cold, flaps 25, 1700 lb 0 C 16 kt headwind', dict(oat=0, w=1700, flap='25', ws=16)), ('07', 'to', 'Tailwind, flaps 0, 2000 ft 15 C 3 kt tailwind (4.5 kt used)', dict(elev=2000, ws=3, wd=90)),
       ('08', 'to', 'Tailwind, flaps 25, 2000 ft 15 C 3 kt tailwind (4.5 kt used)', dict(elev=2000, ws=3, wd=90, flap='25')), ('09', 'to', 'High, light, flaps 0, 5500 ft 5 C 1900 lb 10 kt headwind', dict(elev=5500, oat=5, w=1900, ws=10)),
       ('10', 'to', 'Too hot and high, flaps 0, 6000 ft 30 C: refused', dict(elev=6000, oat=30)), ('11', 'to', 'Too much tailwind, flaps 25, 6 kt: refused', dict(ws=6, wd=90, flap='25')),
       ('12', 'ld', 'POH example, 2500 ft 24 C no wind (printed: 660 / 1190 ft)', dict(elev=2500, oat=24)), ('13', 'ld', 'Landing, 1000 ft 20 C 20 kt headwind (10 kt used)', dict(elev=1000, oat=20, ws=20)),
       ('14', 'ld', 'Landing, 3000 ft 10 C 3 kt tailwind (4.5 kt used)', dict(elev=3000, oat=10, ws=3, wd=90)), ('15', 'ld', 'Landing, sea level -20 C: bottom axis held', dict(oat=-20)), ('16', 'ld', 'Landing, 7000 ft 30 C: refused', dict(elev=7000, oat=30))]
def pictures():
    from PIL import Image
    shutil.rmtree(WORK, ignore_errors=True); WORK.mkdir(parents=True); shutil.copytree(ROOT / 'tools', WORK / 'tools'); pics = OUT / 'pictures'; pics.mkdir(exist_ok=True); jobs = []; table = []
    for no, side, title, kw in PIC:
        s = perf(title, **kw); pa, hd, xw, cw = conditions(s); r = lambda v: 'refused' if v is None or v != v else f'{v:.0f} ft'
        if side == 'to':
            ks = (('gr0', 'Fig 5-7 ground roll'), ('to0', 'Fig 5-9 over 50 ft')) if s['flap'] == '0' else (('gr25', 'Fig 5-11 ground roll'), ('to25', 'Fig 5-13 over 50 ft')); a = [(l, (v := expect_to(k, pa, s['oat'], s['w'], cw)['d3']), scan_to(k, pa, s['oat'], s['w'], cw) if v == v else None) for k, l in ks]
        else: e = expect_ld(pa, s['oat'], cw); sc = scan_ld(pa, s['oat'], cw) if e['gr'] == e['gr'] else dict(gr=None, d50=None); a = [('Fig 5-35 ground roll', e['gr'], sc['gr']), ('Fig 5-35 over 50 ft', e['d50'], sc['d50'])]
        cap = json.dumps([[l, r(x), r(y)] for l, x, y in a])
        page('pic' + no, 'performance.html', PERFJS + f"run({json.dumps(s)});const o=document.getElementById('{side}_out'),kv=T(o,'.kv b'),tl=[kv[4],kv[5]],sv=[...o.querySelectorAll('svg.sheet')],c={cap};document.body.innerHTML='<div class=noabbr style=\"padding:14px;background:#fff;color:#000;font:20px system-ui\"><b>{no}. {title}</b><table style=\"font-size:18px;color:#000\"><tr><th>Chart<th>Tool<th>Formula check<th>Read from POH scan</tr>'+c.map((x,i)=>`<tr><td>${{x[0]}}<td>${{tl[i].startsWith('-')?'refused':tl[i]}}<td>${{x[1]}}<td>${{x[2]}}</tr>`).join('')+'</table></div>';const d=document.body.firstChild;sv.forEach(x=>d.append(x));", {})
        jobs.append((no, side)); table.append((no, title, a))
    def shoot(j):
        png = WORK / f'p{j[0]}.png'; h = 1660 if j[1] == 'to' else 930
        chrome('pic' + j[0], '--hide-scrollbars', f'--screenshot={native(WORK)}{chr(92) if WIN else "/"}p{j[0]}.png', f'--window-size=1130,{h}'); Image.open(png).convert('RGB').save(pics / f'{j[0]}.jpg', quality=82)
    with ThreadPoolExecutor(4) as ex: list(ex.map(shoot, jobs))
    json.dump(table, open(OUT / 'pictures.json', 'w'), indent=1)
if __name__ == '__main__': pictures() if '--pictures' in sys.argv else main()
