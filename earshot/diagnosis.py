"""对照同一次演奏的混音与独立声部。/ Compare the mix with parts from the same render."""
from collections import defaultdict
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import ear
from .crate import shelf
from .score import perform
from .validation import _prepare


def _compare(missed, events, stems):
    """按稳定排序后的音符序号对齐，保留同一 role 下的实际声部名。"""
    by_part = defaultdict(list)
    for item in missed:
        index = item['index']
        note, part = events[index]
        if part in stems and not note[3].endswith('*'):
            by_part[part].append(index)

    hits = {}
    for part, indices in by_part.items():
        x = np.load(stems[part], allow_pickle=False)
        targets = [events[i][0] for i in indices]
        found, _ = ear._check_score(x, ear.notes(x), targets)
        hits.update(zip(indices, found))

    rows = []
    for item in missed:
        index = item['index']
        if index not in hits:
            continue
        (t, pitch, duration, label), part = events[index]
        overlap = set()
        unison = set()
        for (start, key, length, _), other in events:
            if other == part or start >= t + duration or start + length <= t:
                continue
            overlap.add(other)
            if key == pitch and other in stems:
                unison.add(other)
        status = 'solo_only' if hits[index] else 'uncertain'
        if unison:
            advice = '同音重叠，分开试听起音，试着错开两轨'
        elif not hits[index]:
            advice = '核对音高、起音和采样，试听有无此音的两个版本'
        elif overlap:
            advice = '可能有遮蔽，先降低重叠声部或错开起音，再听混音'
        else:
            advice = '对比混响前的声部和混音，检查混响与音量'
        rows.append(dict(index=index, time=t, pitch=pitch, note=item['note'], part=part,
                         label=label, mix_reason=item['reason'], status=status,
                         overlap=sorted(overlap), unison=sorted(unison), advice=advice))
    return rows


def play(score, out, *, download=False, log=lambda *_: None, png=None):
    """演奏并复听漏音。临时声部只用于诊断，混音报告原样返回。"""
    score, _, _, _, _ = _prepare(score)
    out = Path(out)
    if out.suffix.lower() != '.wav':
        raise ValueError('输出请用 .wav / expected a .wav output')
    reference = out.with_suffix('.notes.json')
    events = []
    stems = {}
    with ExitStack() as cleanup, TemporaryDirectory(dir=out.parent) as folder:
        # 同名输出不能覆盖已有文件。中途失败只清理本次占用的路径。
        for path in (out, reference):
            path.touch(exist_ok=False)
            cleanup.callback(path.unlink, missing_ok=True)

        def capture(part, notes, x):
            events.extend((note, part) for note in notes)
            instrument = score['parts'][part]['instrument']
            info = shelf().get(instrument, {})
            if info.get('family') == 'drums' and instrument != 'timpani':
                return
            if all(note[3].endswith('*') for note in notes):
                return
            # 只以数字命名临时文件，声部名可以包含斜杠或其他特殊字符。
            path = Path(folder) / f'{len(stems)}.npy'
            np.save(path, x.astype(np.float32), allow_pickle=False)
            stems[part] = path

        perform(score, out, download=download, log=log, capture=capture)
        mix = ear.listen(out, reference, png)
        events.sort(key=lambda pair: pair[0][0])
        rows = _compare(mix['missed_notes'], events, stems)
        cleanup.pop_all()
    return mix, rows


def report(rows):
    if not rows:
        return '声部复听：没有需要复听的有音高漏音 / no pitched misses to review'
    only = sum(row['status'] == 'solo_only' for row in rows)
    lines = [f'声部复听 / solo review：仅独奏检出 {only}，两边均未确认 {len(rows) - only}。混音评分照旧。']
    for row in rows[:20]:
        result = '仅独奏检出' if row['status'] == 'solo_only' else '两边均未确认'
        names = row['unison'] or row['overlap']
        overlap = f"（重叠声部 {'、'.join(names)}）" if names else ''
        lines.append(f"  {row['time']:g}秒 {row['note']} {row['part']}：{result}{overlap}。{row['advice']}")
    if len(rows) > 20:
        lines.append(f'  另有 {len(rows) - 20} 个漏音 / more missed notes')
    return '\n'.join(lines)
