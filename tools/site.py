"""网页要的三份数据：目录、声纹、耳朵的听写结果。"""
import json, subprocess, sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent)); sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
from pathlib import Path
import numpy as np
from earshot import crate, ear
from earshot.score import perform
from clips import prints
ARC = dict(keys=((.33, .15, 268), (.83, .10, 215)), mallets=((.44, .10, 52), (.92, .17, 102)), plucked=((.35, .08, 168), (.86, .19, 124)), bowed=((.34, .13, 12), (.79, .15, 48)), winds=((.31, .15, 290), (.86, .10, 338)), drums=((.19, .008, 60), (.88, .035, 85)))
def oklch(L, C, h):
    a, b = C * np.cos(np.radians(h)), C * np.sin(np.radians(h)); l, m, s = (L + .3963377774 * a + .2158037573 * b)**3, (L - .1055613458 * a - .0638541728 * b)**3, (L - .0894841775 * a - 1.2914855480 * b)**3
    v = np.array([4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.7076147010 * s])
    v = np.clip(v, 0, 1); v = np.where(v <= .0031308, 12.92 * v, 1.055 * v**(1 / 2.4) - .055); return '#%02x%02x%02x' % tuple(int(round(k * 255)) for k in v), float(v @ [.2126, .7152, .0722])
def tones(D, A):
    """一家一个色系；一家之内，声音越低沉底色越深，越尖越亮底色越浅。高低看声纹的重心。"""
    def mid(i): P = np.array([[int(c) for c in r] for r in A[i]], float)**2; return float((P.sum(0) * np.arange(P.shape[1])).sum() / P.sum())
    for f, (a, b) in ARC.items():
        G = sorted((s for s in D if s['family'] == f), key=lambda s: mid(s['id'])); lo, hi = mid(G[0]['id']), mid(G[-1]['id'])
        for k, s in enumerate(G):
            u = .72 * k / max(1, len(G) - 1) + .28 * (mid(s['id']) - lo) / max(1e-6, hi - lo); L, C, h = (p + (q - p) * u for p, q in zip(a, b)); c, y = oklch(L, C + .035 * np.sin(np.pi * u), h); s['tone'] = c; s['ink'] = int(y > .52); s['mid'] = round(u, 3)
    D.sort(key=lambda s: (list(ARC).index(s['family']), s['mid']))
R = Path(__file__).parent.parent; DROP = ('folders', 'ref', 'tune', 'key_to_key_db', 'octave_off', 'keys', 'shift', 'flat_velocity')
A = json.loads((R / 'docs/prints.json').read_text()); D = [{k: v for k, v in s.items() if k not in DROP} for s in crate.shelf().values() if s['id'] in A]; tones(D, A); (R / 'docs/data.json').write_text(json.dumps(D, ensure_ascii=False, separators=(',', ':'))); (R / 'docs/scenes.json').write_text((R / 'earshot/data/scenes.json').read_text()); print(len(D), '件进了网页')
if '--ear' in sys.argv or not (R / 'docs/ear.json').exists():
    S = json.loads((R / 'examples/rain-after-work.json').read_text()); E = {}
    for k, db in (('good', None), ('bad', 9)):
        if db is not None: S['parts']['bass']['db'] = db
        w = f'/tmp/_{k}.wav'; x = perform(S, w); subprocess.run([ear.ffmpeg(), '-v', 'error', '-y', '-i', w, '-c:a', 'libmp3lame', '-b:a', '128k', str(R / f'docs/clips/_{k}.mp3')], check=True)
        Q = ear.listen(w, w.replace('.wav', '.notes.json')); Q['file'] = 'rain-after-work.wav'; E[k] = dict(seconds=Q['seconds'], notes=[[a, p, b, v] for a, p, b, v in Q['notes']], chords=Q['chords'], loudness=Q['loudness_per_second'], report=ear.report(Q), print=prints(x, T=200, F=26) if k == 'good' else None); print(E[k]['report'])
    (R / 'docs/ear.json').write_text(json.dumps(E, ensure_ascii=False, separators=(',', ':')))
