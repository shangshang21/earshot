"""把每件乐器弹一遍，量：音域、每个键准不准、三种力度各多响、按住能响多久。写进 earshot/data/measured.json。
Play every instrument and measure range, tuning, dynamics and ring time."""
import json, sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
import numpy as np
from pathlib import Path
from earshot import band, crate as sh
from earshot.band import SR, Band, aweight
OUT = Path(__file__).parent.parent / 'earshot/data/measured.json'
def off(y, k):                                       # 这个键实际响的音，离 k 差多少半音（先认八度，再量音分）
    y = y.mean(1); N = 1 << 18; X = np.abs(np.fft.rfft(y * np.hanning(len(y)), N)); f = np.fft.rfftfreq(N, 1 / SR); best = (-1, 0, 0)
    e = lambda q: X[(f > 440 * 2**((q - 69.5) / 12)) & (f < 440 * 2**((q - 68.5) / 12))].max(initial=0)
    for o in (-24, -12, 0, 12, 24):
        a = [e(k + o + 12 * np.log2(h)) for h in (1, 2, 3, 4, 5, 6)]; sub = [e(k + o + 12 * np.log2(h)) for h in (1.5, 2.5, .5)]; sc = sum(np.array(a) / np.arange(1, 7)**.25) - 1.1 * sum(sub) + (.15 * max(a) if a[0] > .08 * max(a) else -.6 * max(a))
        if sc > best[0]: best = (sc, o, 0)
    o = best[1]; c = []
    for h in (1, 2, 3, 4):
        q = k + o + 12 * np.log2(h); m = (f > 440 * 2**((q - 69.7) / 12)) & (f < 440 * 2**((q - 68.3) / 12)); i = np.argmax(np.where(m, X, 0)); c.append((X[i], 69 + 12 * np.log2(max(f[i], 1) / 440) - q))
    w = np.array(c); return o, float((w[:, 0] * w[:, 1]).sum() / w[:, 0].sum()) * 100
def speak(shot, live):                               # 开口要多久：从按下到响度爬到平稳时的一半，取几个键的中间值
    o = []
    for k in live[len(live) // 6::max(1, len(live) // 7)]:
        y = aweight(shot(k, .65, 1.1, .1).mean(1)); n = SR // 100; e = np.sqrt((y[:len(y) // n * n].reshape(-1, n)**2).mean(1)); e = np.convolve(e, np.ones(3) / 3, 'same'); o.append(int(np.argmax(e > .5 * np.median(e[30:90]))) * 10 - 20)
    return max(0, round(float(np.median(o))))
def one(s):
    import pysfizz
    f = sh.path(s['id']); y = pysfizz.Synth(SR, 64); y.load_sfz_file(f); keys = list(y.playable_keys); sf = s.get('shift', 0); r = dict(range=[keys[0] - sf, keys[-1] - sf], keys=len(keys)); tonal = (s['family'] != 'drums' or s['id'] == 'timpani') and not s.get('effects')
    def shot(k, v, d=1.6, tail=.4): b = Band(d, tail); b.src['x'] = (f, 64, [], {}); b.ev['x'] = [(.02, 1, k, int(v * 127)), (d, 0, k, 0)]; return b.render('x')
    db = lambda x: 20 * np.log10(np.abs(x).max() + 1e-9); mid = keys[len(keys) // 2]; mid = next((k for k in sorted(keys, key=lambda k: abs(k - mid)) if db(shot(k, .7)) > -60), mid)
    L = [round(db(shot(mid, v))) for v in (.3, .6, .95)]; r['dynamics_db'] = L[2] - L[0]; long = shot(mid, .8, 6., .2); e = np.array([np.abs(long[i:i + SR // 20]).max() for i in range(0, len(long) - SR // 20, SR // 20)]); r['ring_s'] = round(float(np.nonzero(e > e.max() * .03)[0][-1] / 20), 1) if e.max() > 0 else 0
    if tonal:                                       # 逐键弹：哪些键标着能弹其实没声音，哪些键不准，相邻两个键差多响
        X = {k: shot(k, .8, 1.1, .1) for k in keys}; Q = {k: 20 * np.log10(np.sqrt((aweight(x.mean(1))[int(.05 * SR):int(.6 * SR)]**2).mean()) + 1e-9) for k, x in X.items()}; m = np.median(list(Q.values())); live = [k for k in keys if Q[k] > m - 25 and (not s.get('clamp') or s['clamp'][0] <= k - sf <= s['clamp'][1])]
        r['range'] = [live[0] - sf, live[-1] - sf]; r['keys'] = len(live); dead = [k - sf for k in range(live[0], live[-1] + 1) if k not in live]
        if dead: r['silent_keys'] = dead
        T = {k: off(X[k][int(.12 * SR):int(1.05 * SR)], k - sf) for k in live}; r['octave_off'] = int(np.median([o for o, c in T.values()])); c = {k - sf: round(c) for k, (o, c) in T.items() if abs(k - live[len(live) // 2]) <= 24}; v = sorted(c.values()); r['tuning_cents'] = [v[len(v) // 20], v[-1 - len(v) // 20]]
        d = [abs(Q[a] - Q[b]) for a, b in zip(live, live[1:])]; r['key_to_key_db'] = round(float(np.percentile(d, 95)), 1) if d else 0
    if s['family'] in ('winds', 'bowed') and tonal and r['ring_s'] > 2.2: r['speak_ms'] = speak(shot, live)
    r['sounding'] = [k - sf for k in keys] if len(keys) <= 14 else None
    d = sh.HOME / s['repo'].split('/')[1]; F = [x for x in s['folders'] if x] or ['']; r['mb'] = max(1, round(sum(p.stat().st_size for a in F for p in (d / a).rglob('*') if p.is_file() and '.git' not in p.parts) / 2**20)); return {k: v for k, v in r.items() if v is not None}
if __name__ == '__main__':
    M = json.loads(OUT.read_text()) if OUT.exists() else {}; want = sys.argv[1:] or [i for i in sh.shelf() if i not in M]
    for i in want:
        try: M[i] = one({k: v for k, v in sh.shelf()[i].items()}); print(i, M[i], flush=True)
        except FileNotFoundError as e: print(i, '没装', str(e)[:90], flush=True)
        except Exception as e: print(i, '出错', repr(e)[:160], flush=True)
        OUT.write_text(json.dumps(M, ensure_ascii=False, indent=0))
