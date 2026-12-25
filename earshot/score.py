"""不写代码也能弹：一份 JSON 谱子进来，一段音乐出去。格式见 docs/SCORE.md。
Play a JSON score without writing code. Format: docs/SCORE.md."""
import json
from pathlib import Path

import numpy as np

from .band import SR, Band, dark, level, master, ride, room, write
from .crate import shelf
from .validation import _prepare, validate


def tag(name, p):
    """没有固定音高的敲打单独标出来，免得谁看见“只听见 12%”就去加音量。"""
    s = shelf().get(p['instrument'], {})
    k = p.get('role') or name
    return k + '*' if s.get('family') == 'drums' and p['instrument'] != 'timpani' and k not in ('melody', 'lead') else k


def perform(score, out=None, log=print, *, download=False, part=None, capture=None):
    """capture 可选，接收声部名、实际音符和混响前的声部音频。"""
    s, ids, beat, time_at, seconds = _prepare(score)
    parts = s['parts']
    if part is not None:
        if part not in parts or not parts[part]['notes']:
            raise ValueError(f'--part: 声部不存在或没有音符 / missing or empty part: {part}')
        parts = {part: parts[part]}
        ids = [parts[part]['instrument']] if parts[part]['instrument'] in ids else []
    if out and Path(out).suffix.lower() != '.wav':
        raise ValueError('输出请用 .wav / expected a .wav output')
    if out and not isinstance(score, dict) and Path(out).with_suffix('.notes.json').resolve() == Path(score).resolve():
        raise ValueError('音符表会覆盖原谱 / note list would overwrite the score')
    if download and ids:
        from .crate import get
        get(*ids, log=log)
    bd = Band(seconds, 2.5, s.get('seed', 1))
    mix = wet = 0
    for name, p in parts.items():
        if not p['notes']:
            continue
        start = len(bd.score)
        bd.add(name, p['instrument'], cc=[(int(a), b) for a, b in p.get('cc', {}).items()])
        notes = [(time_at(n[0]), n[1], n[2] * beat, n[3] if len(n) > 3 else .7) for n in p['notes']]
        for a, b in p.get('pedal', []):
            down, up = time_at(a), time_at(b)
            bd.pedal(name, min(down + .05, (down + up) / 2), up)
        lead = p.get('role') == 'lead'
        if lead:
            bd.sing(name, notes, scoop=p.get('scoop', 60), vibrato=p.get('vibrato', 30))
        else:
            label = tag(name, p)
            for t, q, d, v in notes:
                if isinstance(q, list):
                    bd.chord(name, t, q, d, v, p.get('roll', .012), part=label)
                else:
                    bd.note(name, t, q, d, v, part=label)
        x = bd.render(name)
        if not np.isfinite(x).all() or not np.any(x):
            raise ValueError(f'{name}: 声部无声或音频异常，请检查样本 / silent or invalid part, check samples')
        if lead:
            x = ride(x, notes)
        if p.get('tone'):
            x = dark(x, p['tone'])
        a = p.get('pan', 0.)
        x = level(x, p.get('db', 0)) * np.array([1 - max(0, a), 1 + min(0, a)])
        if capture is not None:
            capture(name, bd.score[start:], x[:int((seconds + .8) * SR)])
        mix = mix + x
        wet = wet + x * p.get('reverb', .2)
        log(f'  {name}：{len(notes)} 个音')
    if s.get('room', 1.5):
        mix += room(wet, s.get('room', 1.5))
    x = master(mix[:int((seconds + .8) * SR)])
    x *= np.interp(np.arange(len(x)) / SR, [0, .01, max(.01, seconds - .2), seconds + .8], [0, 1, 1, 0])[:, None]
    if out:
        write(out, x)
        Path(out).with_suffix('.notes.json').write_text(
            json.dumps(sorted(bd.score, key=lambda n: n[0]), ensure_ascii=False), encoding='utf-8')
    return x
