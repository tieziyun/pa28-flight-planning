"""Reads the POH take-off and landing charts straight from the scanned POH (needs "G-CEZO POH.pdf", which is never committed).

1. The printed grid is measured all over the chart. The scanned page is bent as well as tilted, so a smooth correction in both
   directions is fitted ("warp"): how far the printed grid is from a perfectly straight one, in full-size scan pixels.
2. The ink of every printed line is followed. The lines already in tools/gcezo-charts.js only say where to look.
Each line is read twice, from two separate sets of points along it:
   "build" -> written to tools/gcezo-charts.js      "check" -> tests/scan_read.json, used by run_tests.py to test the tool.
Usage (after run_tests.py has written results/tool_data.json; needs pymupdf, pillow, numpy):
  python tests/scan_read.py CHART tests/results    for CHART = gr0, to0, gr25, to25, land (can run side by side)
  python tests/scan_read.py merge tests/results    writes tests/scan_read.json
  python tests/scan_read.py build tests/results    the same, and also rewrites the chart data in tools/gcezo-charts.js
"""
import json, re, sys, pathlib
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent; OUT = pathlib.Path(sys.argv[2])
PAGE = {'gr0': (107, 270), 'to0': (108, 270), 'gr25': (109, 270), 'to25': (110, 0), 'land': (121, 270)}  # PDF page, rotation
NO_TAIL = {'gr0': 2350, 'to0': 9999, 'gr25': 2350, 'to25': 3600}; TOP = {'gr0': 2590, 'to0': 3980, 'gr25': 2390, 'to25': 3980}  # start of the highest printed tailwind line; where they stop
CHARTS = ROOT / 'tools/gcezo-charts.js'

if sys.argv[1] in ('merge', 'build'):
    rnd = lambda x, n=1: round(x, n) if isinstance(x, float) else [rnd(i, n) for i in x] if isinstance(x, list) else {a: rnd(b, n) for a, b in x.items()} if isinstance(x, dict) else x
    R = {c: json.loads((OUT / f'scan_{c}.json').read_text()) for c in PAGE}
    (ROOT / 'tests/scan_read.json').write_text(json.dumps({c: rnd(r['check'] | {'quality': r['quality']}, 2) for c, r in R.items()}, separators=(',', ':')))
    if sys.argv[1] == 'build':
        t = CHARTS.read_text(); m = re.search(r'GCEZO_CHARTS\s*=\s*(\{.*\})', t, re.S)
        data = {c: rnd({a: b for a, b in r['build'].items() if a != 'warp'}, 1 if c != 'land' else 5) | {'warp': {a: [round(v, 3) for v in b] for a, b in r['build']['warp'].items()}} for c, r in R.items()}
        CHARTS.write_text(t[:m.start(1)] + json.dumps(data, separators=(',', ':')) + t[m.end(1):])
    for c in PAGE: (OUT / f'scan_{c}.json').unlink()
    raise SystemExit

import pymupdf
from PIL import Image
k = sys.argv[1]; D = json.loads((OUT / 'tool_data.json').read_text()); c = D['charts'][k]; sh = D['sheets'][k]
pg, rot = PAGE[k]; doc = pymupdf.open(ROOT / 'G-CEZO POH.pdf'); pm = pymupdf.Pixmap(doc, doc[pg - 1].get_images()[0][0])
if pm.n > 1: pm = pymupdf.Pixmap(pymupdf.csGRAY, pm)
A = 255 - np.asarray(Image.frombytes('L', (pm.width, pm.height), pm.samples).rotate(rot, expand=True), float); Z = A.shape[1] / sh['w'] / 2

def pw(p, v):
    p = sorted(p); i = 0
    while i < len(p) - 2 and v > p[i + 1][0]: i += 1
    (a, b), (e, d) = p[i], p[i + 1]; return b + (v - a) * (d - b) / (e - a)
inv = lambda p, px: pw([[b, a] for a, b in p], px)
def ink(x, y):
    x = np.clip(np.asarray(x, float) * Z, 0, A.shape[1] - 2); y = np.clip(np.asarray(y, float) * Z, 0, A.shape[0] - 2); i = x.astype(int); j = y.astype(int); f = x - i; g = y - j
    return A[j, i]*(1-f)*(1-g) + A[j, i+1]*f*(1-g) + A[j+1, i]*(1-f)*g + A[j+1, i+1]*f*g
def robust(X, v, tol, rounds=12):                                   # least squares, dropping outliers (labels, crossings)
    keep = np.ones(len(v), bool)
    for _ in range(rounds): q = np.linalg.lstsq(X[keep], v[keep], rcond=None)[0]; r = abs(X @ q - v); keep = r <= max(tol, 2.5 * np.median(r[keep]))
    return q, float(np.sqrt(np.mean(r[keep] ** 2))), int(keep.sum())
# ---------- 1. printed grid ----------
def basis(x, y): x = np.asarray(x, float) / 2000; y = np.asarray(y, float) / 1400; return np.stack([x ** 0, x, y, x*x, x*y, y*y, x**3, x*x*y, x*y*y, y**3], -1)
def grid_at(x, y, horiz, c0, R):
    t = np.arange(-18, 18.1, 1.); o = np.arange(-R, R + .1, .5) + c0
    m = np.array([(ink(x + t, np.full(t.shape, y + d)) if horiz else ink(np.full(t.shape, x + d), y + t)).mean() for d in o])
    m = np.convolve(m, np.ones(3) / 3, 'same')[1:-1]; o = o[1:-1]; i = m.argmax(); w = np.clip(m - (np.median(m) + m[i]) / 2, 0, None) * (abs(o - o[i]) <= 3)
    return float((w * o).sum() / w.sum()) if w.sum() > 0 else float(o[i])
# sideways, the weight and wind panels may also sit slightly off the temperature panel: a shift and a lean for each
PANEL = [(sh['T'][-1][1] + sh['Wt'][0][1]) / 2, (sh['Wt'][-1][1] + sh['K'][0][1]) / 2] if k != 'land' else [(1113 + 1260) / 2, 1e9]
def basis_u(x, y): x = np.asarray(x, float); y = np.asarray(y, float); w = 1. * ((x > PANEL[0]) & (x < PANEL[1])); h = 1. * (x >= PANEL[1]); return np.concatenate([basis(x, y), np.stack([w, w * y / 1400, h, h * y / 1400], -1)], -1)
def warp(pts, horiz):
    P = (basis if horiz else basis_u)([p[0] for p in pts], [p[1] for p in pts]); pred = np.zeros(len(pts))
    for it in range(5): v = np.array([grid_at(x, y, horiz, a, 14 if not it else 5) for (x, y), a in zip(pts, pred)]); q, rms, n = robust(P, v, 1.2); pred = P @ q
    return q, dict(rms_px=rms, used=n, of=len(v))
if k != 'land':
    top = {'gr0': 2400, 'gr25': 2400, 'to0': 4000, 'to25': 3500}[k]; x0, x1 = pw(sh['T'], -40), pw(sh['K'], 15)
    H = [(x, pw(sh['D'], d)) for d in range(sh['dMin'], top + 1, 400 if k[0] == 'g' else 500) for x in np.linspace(x0 + 10, x1 - 10, 40)]
    V = [pw(sh['T'], t) for t in range(-40, 41, 20)] + [pw(sh['Wt'], w) for w in (2325, 2200, 2000, 1800, 1600)] + [pw(sh['K'], w) for w in (0, 5, 10, 15)]; ys = np.linspace(pw(sh['D'], top) + 12, pw(sh['D'], sh['dMin']) - 12, 30)
else:
    F = c['ft']; xD = lambda d: F['x0'] + (d - F['ft0']) * F['pxft']
    H = [(x, y) for y in np.arange(1362, 830, -75.7) for x in np.linspace(520, 2140, 40)]; V = [pw(sh['T'], t) for t in range(-40, 41, 20)] + [xD(d) for d in range(400, 1601, 200)]; ys = np.linspace(845, 1350, 30)
wv, qv = warp(H, True); wu, qu = warp([(x, y) for x in V for y in ys], False)
place = lambda x, y: (x + basis_u(x, y) @ wu, y + basis(x, y) @ wv)    # straight chart position -> position on the scanned page
def flat(px, py):                                                    # and back
    x, y = px, py
    for _ in range(6): x, y = px - basis_u(x, y) @ wu, py - basis(x, y) @ wv
    return x, y
seed = place if 'warp' in c else (lambda x, y: (x, y))               # the first digitising ignored the bent page
# ---------- 2. ink of the lines (xs, ys: straight chart positions) ----------
def follow(xs, ys, thr=45, half=26, R=8):                             # R is kept small: the printed example (dashed) runs 13 px from some lines
    """-> straight-chart position of the ink near each point, or None. Looks at right angles to the line."""
    X, Y = seed(np.asarray(xs, float), np.asarray(ys, float)); r = []; o = np.arange(-R, R + .1, .5); t = np.arange(-half, half + .1, 1.)
    for i in range(len(X)):
        a, b = max(i - 1, 0), min(i + 1, len(X) - 1); L = np.hypot(X[b] - X[a], Y[b] - Y[a]); dx, dy = (X[b] - X[a]) / L, (Y[b] - Y[a]) / L
        m = np.array([ink(X[i] + t * dx - d * dy, Y[i] + t * dy + d * dx).mean() for d in o]); med = np.median(m); j = int(m.argmax())
        if m[j] - med < thr: r.append(None); continue
        w = np.clip(m - (med + m[j]) / 2, 0, None) * (abs(o - o[j]) <= 5); d = float((o * w).sum() / w.sum()); r.append(tuple(float(z) for z in flat(X[i] - d * dy, Y[i] + d * dx)))
    return r
COVER = {}
def fit(xs, ys, out_x, deg=3, **kw):
    """Smooth correction of the seed line ys(xs), read at out_x. Returns (build, check, rms px): alternate points along the line."""
    cover = []; got = follow(xs, ys, **kw); s = lambda x: np.interp(x, xs, ys); res = []; rm = []; mid, wid = np.mean(xs), np.ptp(xs); P = lambda x: np.stack([((np.asarray(x) - mid) / wid) ** j for j in range(deg + 1)], -1)
    for part in (0, 1):
        p = [g for i, g in enumerate(got) if g and i % 2 == part]
        if len(p) < deg + 4: return None
        px = np.array([a[0] for a in p]); v = np.array([a[1] - s(a[0]) for a in p]); q, rms, n = robust(P(px), v, .8); rm.append(rms); good = px[abs(P(px) @ q - v) <= 2]
        cover.append([round(len(good) / (len(got) / 2), 2), round(float(np.ptp(good) / wid), 2)]); res.append(s(out_x) + P(out_x) @ q)
    COVER[len(COVER)] = cover; return res[0], res[1], max(rm)
def solid(y0, y1, xs):
    """Headwind lines (printed straight and solid): the one straight line with ink along its whole length. Lettering and the dashed example
    beside it have gaps, so they score lower. -> {part: (start, end, share of the length inked)}"""
    best = {}; n0 = np.linspace(xs[0] + 6, xs[-1] - 4, 160); a0, b0 = [flat(*seed(x, y))[1] for x, y in ((xs[0], y0), (xs[-1], y1))]
    for part in (0, 1):
        n = n0[part::2]; u = (n - xs[0]) / (xs[-1] - xs[0])
        def dark(a, b): X, Y = place(n, a + (b - a) * u); return np.minimum(ink(X, Y), 200)
        A_, B_ = np.arange(-20, 20.1, .5), np.arange(-22, 22.1, .5); M = np.array([[dark(a0 + a, b0 + b).mean() for b in B_] for a in A_]); W = np.clip(M - M.max() + 25, 0, None); i, j = np.unravel_index(M.argmax(), M.shape)
        W = W * (abs(A_ - A_[i]) <= 2.5)[:, None] * (abs(B_ - B_[j]) <= 2.5)[None]; a, b_ = a0 + float((W.sum(1) * A_).sum() / W.sum()), b0 + float((W.sum(0) * B_).sum() / W.sum()); best[part] = (a, b_, float((dark(a, b_) > 120).mean()))
    return best
def dashed(y0, y5, xs, ytop):
    """Faint dashed tailwind lines: straight, from the start of the headwind line (known) to 5 kt. Finds the end height that puts most ink
    under the line compared with the paper either side. -> {part: (end height, contrast)}"""
    best = {}
    for part in (0, 1):
        n = np.arange(xs[0] + 5 + part / 2, xs[-1] - 1, 1.); u = (n - xs[0]) / (xs[-1] - xs[0])
        def score(e):
            v = y0 + (e - y0) * u; m = v > ytop; X, Y = place(n[m], v[m]); d = lambda q: np.minimum(ink(X, Y + q), 160).mean(); return float(d(0) - .5 * (d(-6) + d(6))) * np.sqrt(m.mean()) if m.sum() > 6 else -99.
        e = max(np.arange(y5 - 62, y5 + 30.1, .5), key=score); w = np.arange(e - 3, e + 3.1, .25); s = np.clip([score(v) - score(e) * .7 for v in w], 0, None); best[part] = (float((w * s).sum() / s.sum()), score(e))
    return best
out = {'build': {'warp': {'panel': PANEL, 'u': wu.tolist(), 'v': wv.tolist()}}, 'check': {}, 'quality': {'grid_horizontal': qv, 'grid_vertical': qu, 'lines_px': {}, 'unread': []}}
b, ck, Q = out['build'], out['check'], out['quality']['lines_px']
if k != 'land':
    lim = D['limits'][k]; Yd = lambda d: np.array([pw(sh['D'], v) for v in np.atleast_1d(d)]); dY = lambda y: [float(inv(sh['D'], v)) for v in y]
    T = c['T']; xT = np.array([pw(sh['T'], t) for t in T]); b['pa'] = []; b['T'] = T; ck['pa'] = {}
    for i, (pa, vals) in enumerate(c['pa']):
        ts = np.linspace(lim['cold'][i] + 1, lim['hot'][i] - 1, 40); xs = np.array([pw(sh['T'], t) for t in ts]); tt = np.clip(T, lim['cold'][i], lim['hot'][i]); sy = Yd(np.interp(ts, T, vals)); ends = np.array([lim['cold'][i], *ts[1:-1], lim['hot'][i]], float); f = fit(xs, sy, xs)
        if not f: out['quality']['unread'].append(f'pa {pa}'); continue
        # beyond the printed ends (never used by the tool) the end correction is carried on
        corr = lambda y: np.array(dY(y)) - np.interp(ts, T, vals); b['pa'].append([pa, [float(v) for v in np.array(vals) + np.interp(T, ts, corr(f[0]))]]); chk = np.interp(ends, T, vals) + np.interp(ends, ts, corr(f[1])); ck['pa'][str(pa)] = [[float(t), float(v)] for t, v in zip(ends, chk)]; Q[f'pa {pa}'] = f[2]; out['quality'].setdefault('cover', {})[f'pa {pa}'] = COVER[len(COVER) - 1]
    for fam, ax in (('weight', 'Wt'), ('headwind', 'K'), ('tailwind', 'K')):
        ux = c[fam]['x']; xs = np.array([pw(sh[ax], v) for v in ux]); o = np.argsort(xs); b[fam] = {'x': ux, 'c': []}; ck[fam] = []; i0 = -1 if fam == 'weight' else 0
        for ref, vals in sorted(c[fam]['c']):
            fine = np.linspace(xs[o][0] + 2, xs[o][-1] - 2, 44); sy = np.interp(fine, xs[o], Yd(vals)[o])
            if fam == 'headwind':
                z = solid(float(Yd(vals[0])[0]), float(Yd(vals[-1])[0]), xs); r = []; f = np.array(ux) / 15; Q[f'headwind {ref:.0f}'] = dict(inked=[z[p][2] for p in (0, 1)])
                for p in (0, 1): e = dY(z[p][:2]); r.append([float(v) for v in e[0] + (e[1] - e[0]) * f])
            elif fam == 'weight':
                f = fit(fine, sy, xs)
                if not f: out['quality']['unread'].append(f'{fam} {ref:.0f}'); continue
                Q[f'{fam} {ref:.0f}'] = f[2]; out['quality'].setdefault('cover', {})[f'{fam} {ref:.0f}'] = COVER[len(COVER) - 1]; r = [dY(f[0]), dY(f[1])]
            else:
                j = len(b[fam]['c']); hw = [b['headwind']['c'][j][0], ck['headwind'][j][0][1]]; f = np.array(ux) / 5
                if hw[0] > NO_TAIL[k]:                               # not printed: same percentage increase as the highest printed line
                    out['quality']['unread'].append(f'tailwind {hw[0]:.0f} (not printed)'); r = [[h * v / l[0] for v in l] for h, l in zip(hw, (b[fam]['c'][-1][1], [v for _, v in ck[fam][-1]]))]
                else:
                    z = {p: dashed(float(Yd(h)[0]), float(Yd(vals[-1])[0]), xs, float(Yd(TOP[k])[0])) for p, h in enumerate(hw)}; z = [z[0][0], z[1][1]]
                    ends = [dY([v[0]])[0] for v in z]; Q[f'tailwind {hw[0]:.0f}'] = dict(end_ft=ends, contrast=[v[1] for v in z]); r = [[float(v) for v in h + (e - h) * f] for h, e in zip(hw, ends)]
            b[fam]['c'].append([r[0][i0], r[0]]); ck[fam].append([[float(u), v] for u, v in zip(ux, r[1])])
else:
    b['T'] = [float(v) for v in range(-40, 41, 2)]; b['pa'] = []; b['ft'] = F; b['lines'] = []; ck['pa'] = {}; ck['wind'] = {}
    if 'pa' in c: old = [(np.array([pw(sh['T'], t) for t in c['T']]), np.array(l)) for _, l in c['pa']]
    else: old = [(np.array([510., 1113.]), c['slope'] * np.array([510., 1113.]) + h) for h in c['b']]
    curve = lambda q, x: np.stack([(np.asarray(x) / 1000) ** e for e in range(len(q))], -1) @ q
    for i, (ox, oy) in enumerate(old):                                # height on the chart against temperature
        hot = D['landLimits']['hot'][i]; xs = np.array([pw(sh['T'], t) for t in np.linspace(-39, hot - 1, 60)]); yy = np.interp(xs, ox, oy); m = yy < 1355; g = follow(xs[m], yy[m], R=24); r = []
        for part in (0, 1):
            p = [q for j, q in enumerate(g) if q and j % 2 == part]; x_ = np.array([q[0] for q in p]) / 1000; q, rms, n = robust(np.stack([x_ ** e for e in range(4)], -1), np.array([q[1] for q in p]), .8); r.append((q, x_.min() * 1000)); Q[f'pa {i * 1000} {"check" if part else "build"}'] = [rms, n, len(p)]
        lo = float(max(r[0][1], r[1][1])); X = np.array([pw(sh['T'], t) for t in b['T']])
        # below the first ink read (cold end) the line is carried on straight
        def ext(q, x, x0): s = (curve(q[0], x0 + 40) - curve(q[0], x0)) / 40; return np.where(x < x0, curve(q[0], x0) + s * (x - x0), curve(q[0], x))
        b['pa'].append([i * 1000, [float(v) for v in ext(r[0], X, lo)]]); ck['pa'][str(i * 1000)] = [[t, float(v)] for t, v in zip(b['T'], ext(r[1], X, lo))]
    for n_, l in zip(('gr_hw15', 'gr_0', 'gr_tw5', 'd50_hw15', 'd50_0', 'd50_tw5'), c['lines']):
        yy = np.linspace(850, 1345, 60); g = follow(curve(l['p'], yy) if 'pa' in c else l['p'][0] * yy + l['p'][1], yy, thr=25, half=30, R=16)
        for part in (0, 1):
            p = [q for j, q in enumerate(g) if q and j % 2 == part]; y_ = np.array([q[1] for q in p]) / 1000; q, rms, n = robust(np.stack([y_ ** e for e in range(3)], -1), np.array([q[0] for q in p]), 1.); Q[f'{n_} {"check" if part else "build"}'] = [rms, n, len(p)]
            if not part: b['lines'].append({'p': [float(v) for v in q]})
            else: ck['wind'][n_] = [[float(y), float(F['ft0'] + (curve(q, y) - F['x0']) / F['pxft'])] for y in np.linspace(830, 1362, 15)]
(OUT / f'scan_{k}.json').write_text(json.dumps(out)); print(k, json.dumps(out['quality']))
