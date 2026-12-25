"""不写代码也能弹：一份 JSON 谱子进来，一段音乐出去。格式见 docs/SCORE.md。
Play a JSON score without writing code. Format: docs/SCORE.md."""
import json
import math
from pathlib import Path

import numpy as np

from .band import SR, Band, dark, level, master, playable, ride, room, write
from .crate import shelf


def tag(name, p):
    """没有固定音高的敲打单独标出来，免得谁看见“只听见 12%”就去加音量。"""
    s = shelf().get(p['instrument'], {})
    k = p.get('role') or name
    return k + '*' if s.get('family') == 'drums' and p['instrument'] != 'timpani' and k not in ('melody', 'lead') else k


def _number(value, field, low=None, high=None):
    if (type(value) not in (int, float) or abs(value) > 1e308 or not math.isfinite(value)
            or (low is not None and value < low) or (high is not None and value > high)):
        limits = f'[{low}, {high}]' if high is not None else f'≥ {low}' if low is not None else ''
        raise ValueError(f'{field}: 需要有限数字 / expected finite number {limits}, got {value!r}')
    return value


def _controls(part, field):
    for key, low, high in [('pan', -1, 1), ('reverb', 0, 1), ('db', -300, 300),
                           ('roll', 0, None), ('scoop', 0, None), ('vibrato', 0, None)]:
        if key in part:
            _number(part[key], f'{field}.{key}', low, high)
    if 'tone' in part and _number(part['tone'], f'{field}.tone', 0) >= SR / 2:
        raise ValueError(f'{field}.tone: 需要低于 / must be below {SR // 2} Hz')
    cc = part.get('cc', {})
    if not isinstance(cc, dict):
        raise ValueError(f'{field}.cc: expected {{"21": 60}}')
    for key, value in cc.items():
        if not str(key).isascii() or not str(key).isdecimal() or int(key) > 127 or type(value) is not int or not 0 <= value <= 127:
            raise ValueError(f'{field}.cc.{key}: MIDI controller and value must be integers 0–127')
    pedals = part.get('pedal', [])
    if not isinstance(pedals, list):
        raise ValueError(f'{field}.pedal: expected [[down, up], ...]')
    for index, pair in enumerate(pedals):
        label = f'{field}.pedal[{index}]'
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError(f'{label}: expected [down, up]')
        down, up = (_number(t, label, 0) for t in pair)
        if up <= down:
            raise ValueError(f'{label}: 抬起须晚于踩下 / up must follow down')


def _prepare(score, allow_sfz=True, max_seconds=None):
    """先检查结构和音域，整份谱子通过后再访问样本或下载。"""
    if not isinstance(score, dict):
        score = json.loads(Path(score).read_text(encoding='utf-8-sig'))
    if not isinstance(score, dict):
        raise ValueError('谱子须为 JSON 对象 / expected a JSON score object')
    bpm = _number(score.get('bpm'), 'bpm', 0)
    swing = _number(score.get('swing', .5), 'swing', 0, 1)
    if not bpm or not 0 < swing < 1:
        raise ValueError('bpm > 0, 0 < swing < 1')
    decay = _number(score.get('room', 1.5), 'room', 0, 30)
    if 0 < decay < .001:
        raise ValueError('room: expected 0 or at least 0.001 seconds')
    seed = score.get('seed', 1)
    if type(seed) is not int or seed < 0:
        raise ValueError('seed: expected a non-negative integer')
    parts = score.get('parts')
    if not isinstance(parts, dict) or not parts:
        raise ValueError('parts: 至少需要一个声部 / expected a non-empty object')

    beat = 60 / bpm

    def time_at(b):
        whole = math.floor(b)
        f = b - whole
        offset = f * 2 * swing if f <= .5 else swing + (f - .5) * 2 * (1 - swing)
        return (whole + offset) * beat

    end = 0
    ids = {}
    for name, part in parts.items():
        field = f'parts.{name}'
        if not isinstance(name, str) or not name.strip() or not isinstance(part, dict):
            raise ValueError(f'{field}: expected a named part object')
        instrument = part.get('instrument')
        if not isinstance(instrument, str) or not instrument.strip():
            raise ValueError(f'{field}.instrument: expected an instrument id')
        info = shelf().get(instrument)
        if info is None:
            if not allow_sfz or not instrument.endswith('.sfz'):
                raise ValueError(f'{field}.instrument: 未知乐器 / unknown instrument: {instrument}')
            if not Path(instrument).is_file():
                raise FileNotFoundError(f'{field}.instrument: 找不到 / missing SFZ: {instrument}')
            info = {}
        if not isinstance(part.get('role', ''), str):
            raise ValueError(f'{field}.role: expected a string')
        _controls(part, field)
        notes = part.get('notes')
        if not isinstance(notes, list):
            raise ValueError(f'{field}.notes: expected a list')
        if notes and info:
            ids[instrument] = None
        for index, note in enumerate(notes):
            label = f'{field}.notes[{index}]'
            if not isinstance(note, (list, tuple)) or len(note) not in (3, 4):
                raise ValueError(f'{label}: expected [beat, pitch, length, velocity?]')
            start = _number(note[0], f'{label}[0]', 0)
            duration = _number(note[2], f'{label}[2]', 0)
            if not duration:
                raise ValueError(f'{label}[2]: length must be positive')
            if len(note) == 4:
                _number(note[3], f'{label}[3]', 0, 1)
            chord = isinstance(note[1], list)
            keys = note[1] if chord else [note[1]]
            if not keys or (chord and part.get('role') == 'lead'):
                raise ValueError(f'{label}[1]: empty chord or chord in a lead part')
            for j, key in enumerate(keys):
                location = f'{label}[1]' + (f'[{j}]' if chord else '')
                try:
                    playable(key, info, instrument)
                except ValueError as exc:
                    raise ValueError(f'{location}: {exc}') from exc
            spread = (len(keys) - 1) * part.get('roll', .012)
            end = max(end, time_at(start) + duration * beat + spread)
    if not end:
        raise ValueError('parts: 全谱没有音符 / no notes')
    seconds = _number(score.get('seconds', end + 1.2), 'seconds', 0, max_seconds)
    if seconds + 1e-9 < end:
        raise ValueError(f'seconds: 最后一个音在 {end:g} 秒结束 / last note ends at {end:g}s')
    return score, list(ids), beat, time_at, seconds


def validate(score, *, allow_sfz=True, max_seconds=None):
    """检查字典或 JSON 文件，返回用到的目录乐器。/ Validate and return catalogue ids."""
    return _prepare(score, allow_sfz, max_seconds)[1]


def perform(score, out=None, log=print, *, download=False, part=None):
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
