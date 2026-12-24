"""给网页录试听：每件乐器说同一句话（一条五个音的小旋律），鼓打同一个小节。顺便存下声纹：横着是时间，竖着是从低到高二十四格音高，数字是响度。
Render the same short phrase on every instrument, plus a voiceprint for drawing."""
import json, subprocess, sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent))
import numpy as np
from pathlib import Path
from earshot import crate, band
from earshot.band import SR, Band, level, master, ride, room, write
from earshot.ear import ffmpeg
R = Path(__file__).parent.parent; OUT = R / 'docs/clips'; OUT.mkdir(parents=True, exist_ok=True); PF = R / 'docs/prints.json'
PH = [(0, 0, .5, .62), (.5, 7, .5, .66), (1., 9, .75, .74), (1.75, 7, .25, .56), (2., 4, 1.6, .66)]        # 秒、离主音几个半音、秒长、轻重
HI = dict(piano=67, rhodes=64, organ=60, guitar=57, banjo=57, vibraphone=65, kalimba=None, marimba=60)
def clip(s):
    i = s['id']; b = Band(3.9, .3, seed=3); b.add('x', i); r = s['range']
    if (s['family'] == 'drums' and i != 'timpani') or s.get('effects'):
        K = [int(k) for k in s.get('kit', {})] or s.get('sounding') or list(range(r[0], r[1] + 1)); q = lambda n: K[n % len(K)]
        if i == 'brush-kit': N = [(0, 36, .5, .5), *[(t, 51, .5, .6) for t in (0, .55, .92, 1.1, 1.65, 2.02, 2.2)], *[(t, 60, .54, .6) for t in (0, .55, 1.1, 1.65, 2.2)], (.55, 38, .3, .6), (1.65, 38, .3, .65), (2.75, 49, 1., .6)]
        elif i == 'jazz-kit': N = [(0, 36, .3, .7), *[(t, 51, .4, .6) for t in (0, .5, .83, 1., 1.5, 1.83)], (.5, 38, .3, .6), (1.5, 38, .3, .7), (1.83, 38, .2, .5), (2., 36, .4, .8), (2., 49, 1.6, .7)]
        elif s.get('ring_s', 0) > 2.2 or i in ('gong', 'cymbal', 'crash-cymbals', 'mark-tree'): N = [(0, q(0), 3.4, .75)]
        else: N = [(0, q(0), .4, .85), (.5, q(1), .3, .5), (.75, q(1), .3, .6), (1., q(0), .3, .8), (1.5, q(2), .3, .7), (1.75, q(1), .3, .5), (2., q(0), .6, .95), (2.25, q(1), .2, .45), (2.375, q(1), .2, .5), (2.5, q(3), .8, .85)]
        for t, k, d, v in N: b.note('x', t + .03, k, d, v)
        x = b.render('x')
    else:
        dead = set(s.get('silent_keys', ())); want = {'keys': 64, 'mallets': 67, 'plucked': 58, 'bowed': 66, 'winds': 66, 'drums': 45}[s['family']]; want = HI.get(i) or want
        ok = [k for k in range(r[0], r[1] - 8) if not dead & {k + n for _, n, _, _ in PH}] or [r[0]]; root = min(ok, key=lambda k: abs(k - min(max(want, r[0] + (r[1] - r[0]) // 5), r[1] - 9)) + (0 if (k - 2) % 12 == 0 else 3)); N = [(t + .03, root + n, d, v) for t, n, d, v in PH]
        if s['family'] in ('bowed', 'winds') and 'pizz' not in i: b.sing('x', N, scoop=45, vibrato=0 if 'vib' in s['sfz'].lower() else 24); x = ride(b.render('x'), N)
        else:
            for t, k, d, v in N: b.note('x', t, k, d + (.5 if s['family'] != 'keys' else 0), v)
            x = b.render('x')
    x = master(level(x, 0) + .22 * room(level(x, 0), 1.3), -18); x = x[:int(4. * SR)]; x *= np.interp(np.arange(len(x)) / SR, [0, .004, 3.3, 4], [0, 1, 1, 0])[:, None]; return x
def prints(x, T=72, F=24):
    y = x.mean(1); n = 8192; hop = len(y) // T; P = []
    f = np.fft.rfftfreq(n, 1 / SR); e = 55 * 2**(np.arange(F + 1) * 7.4 / F)
    for t in range(T):
        s = y[t * hop:t * hop + n]; s = np.pad(s, (0, n - len(s))); X = np.abs(np.fft.rfft(s * np.hanning(n))); P.append([float(np.sqrt((X[(f >= a) & (f < b)]**2).sum())) for a, b in zip(e, e[1:])])
    P = 20 * np.log10(np.array(P) + 1e-6); P = np.clip((P - P.max() + 48) / 48, 0, 1); return [''.join('0123456789'[int(v * 9.99) if v < 1 else 9] for v in r) for r in P]
if __name__ == '__main__':
    A = json.loads(PF.read_text()) if PF.exists() else {}
    for i in sys.argv[1:] or [i for i in crate.shelf() if i not in A]:
        s = crate.shelf()[i]
        if 'range' not in s: print(i, '还没量'); continue
        try: x = clip(s)
        except Exception as e: print(i, '出错', repr(e)[:200]); continue
        write('/tmp/_c.wav', x); subprocess.run([ffmpeg(), '-v', 'error', '-y', '-i', '/tmp/_c.wav', '-c:a', 'libmp3lame', '-b:a', '80k', '-ac', '2', str(OUT / f'{i}.mp3')], check=True); A[i] = prints(x); PF.write_text(json.dumps(A, separators=(',', ':'))); print(i, '好', flush=True)
