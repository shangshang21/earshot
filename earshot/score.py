"""不写代码也能弹：一份 JSON 谱子进来，一段音乐出去。格式见 docs/SCORE.md。
Play a JSON score without writing code. Format: docs/SCORE.md."""
import json
from pathlib import Path
import numpy as np
from .crate import shelf
from .band import SR, Band, dark, level, master, pitch, ride, room, write
def tag(name, p):
    """这一声部在听写报告里叫什么。没有固定音高的敲打单独标出来，免得谁看见“只听见 12%”就去加音量。"""
    s = shelf().get(p['instrument'], {}); k = p.get('role') or name
    return k + '*' if s.get('family') == 'drums' and p['instrument'] != 'timpani' and k not in ('melody', 'lead') else k
def perform(score, out=None, log=print):
    s = score if isinstance(score, dict) else json.loads(Path(score).read_text(encoding='utf-8')); B = 60 / s['bpm']; sw = s.get('swing', .5)
    T = lambda b: (np.floor(b) + (lambda f: f / .5 * sw if f <= .5 else sw + (f - .5) / .5 * (1 - sw))(b - np.floor(b))) * B      # 摇摆：半拍的位置往后挪
    end = max(T(n[0]) + n[2] * B for p in s['parts'].values() for n in p['notes']); D = s.get('seconds', end + 1.2); bd = Band(D, 2.5, s.get('seed', 1)); mix = 0; wet = 0
    for name, p in s['parts'].items():
        bd.add(name, p['instrument'], cc=[(int(a), b) for a, b in p.get('cc', {}).items()]); N = [(float(T(n[0])), n[1], n[2] * B, n[3] if len(n) > 3 else .7) for n in p['notes']]
        for a, b in p.get('pedal', []): bd.pedal(name, T(a) + .05, T(b))
        lead = p.get('role') == 'lead'
        if lead: bd.sing(name, [(t, q, d, v) for t, q, d, v in N], scoop=p.get('scoop', 60), vibrato=p.get('vibrato', 30))
        else:
            for t, q, d, v in N:
                if isinstance(q, list): bd.chord(name, t, q, d, v, p.get('roll', .012), part=tag(name, p))
                else: bd.note(name, t, q, d, v, part=tag(name, p))
        x = bd.render(name); x = ride(x, N) if lead else x; x = dark(x, p['tone']) if p.get('tone') else x; x = level(x, p.get('db', 0)); a = p.get('pan', 0.); x = x * np.array([1 - max(0, a), 1 + min(0, a)]); mix = mix + x; wet = wet + x * p.get('reverb', .2); log(f'  {name}：{len(N)} 个音')
    x = master((mix + room(wet, s.get('room', 1.5)))[:int((D + .8) * SR)]); x *= np.interp(np.arange(len(x)) / SR, [0, .01, D - .2, D + .8], [0, 1, 1, 0])[:, None]
    if out: write(out, x); Path(out).with_suffix('.notes.json').write_text(json.dumps(sorted(bd.score, key=lambda n: n[0]), ensure_ascii=False))
    return x
