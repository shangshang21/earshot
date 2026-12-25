"""Offline listening benchmark. Render once, then run each revision on the same WAVs."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from earshot import ear
from earshot.band import SR, write
from earshot.score import perform

ROOT = Path(__file__).resolve().parents[1]
HARMONY = {'chord', 'strings', 'keys', 'harmony'}


def study(seed, bpm, lead, keys, bass, spacing, level, rhythm, held=False):
    """Eight bars. Vary the voicing, register, dynamics and rhythm independently."""
    rng = np.random.default_rng(seed)
    root = int(rng.integers(47, 54))
    progression = [(0, 4, 7), (5, 9, 12), (2, 5, 9), (0, 4, 7)]
    if held:
        progression = [(0, 3, 7), (-4, 0, 3), (-2, 2, 5), (-5, -1, 2)]
    chords = []
    bottom = []
    for bar in range(8):
        voicing = progression[bar % 4]
        notes = [root + i for i in voicing]
        if rhythm == 'sevenths':
            notes.append(notes[0] + 11)
        if rhythm == 'inversions' and bar % 2:
            notes = notes[1:] + [notes[0] + 12]
        if rhythm == 'broken':
            chords.extend([bar * 4 + i, notes[j], .85, .48] for i, j in enumerate([0, 2, 1, 2]))
        elif rhythm == 'offbeat':
            chords.extend([bar * 4 + i, notes, 1.25, .5] for i in (.5, 2.5))
        else:
            chords.append([bar * 4, notes, 3.65, .5])
        bass_pitch = root + voicing[0] - 12
        if bass == 'cello' and bass_pitch < 36:
            bass_pitch += 12
        for i in (0, 2):
            bottom.append([bar * 4 + i, bass_pitch, 1.7, .6 if not i else .46])
    contour = [0, 4, 2, 7, 5, 9, 7, 2] if not held else [7, 3, 0, 2, 5, 3, 7, 10, 5]
    tune = []
    for i, beat in enumerate(np.arange(0, 32, spacing)):
        pitch = root + 18 + contour[i % len(contour)]
        velocity = (.8 if i % 4 == 0 else .62) + float(rng.uniform(-.05, .05))
        tune.append([float(beat), pitch, .86 * spacing, velocity])
    role = 'lead' if lead in ('sax-alto', 'flute', 'clarinet', 'violin', 'cello', 'trumpet') else 'melody'
    parts = {
        'tune': dict(instrument=lead, role=role, notes=tune),
        'harmony': dict(instrument=keys, notes=chords, db=level, pan=.25 if held else 0),
        'bass': dict(instrument=bass, notes=bottom, db=-12),
    }
    return dict(bpm=bpm, seed=seed, parts=parts, swing=.58 if rhythm == 'offbeat' else .5)


def cases():
    for path in sorted((ROOT / 'examples').glob('*.json')):
        yield path.stem, 'examples', json.loads(path.read_text(encoding='utf-8'))
    # Five independent variations of each texture. The last five in each
    # family use a different melody and progression and are scored separately.
    rhythms = ['blocks', 'sevenths', 'inversions', 'broken', 'offbeat']
    mixed = [
        ('piano', 'rhodes', 'upright-bass'),
        ('sax-alto', 'rhodes', 'upright-bass'),
        ('flute', 'piano', 'cello'),
        ('guitar', 'piano', 'upright-bass'),
        ('violin', 'guitar', 'cello'),
    ]
    for group in ('piano', 'mixed'):
        for i, bpm in enumerate([66, 82, 98, 114, 130, 76, 96, 116, 136, 156,
                                 72, 92, 112, 132, 152, 84, 104, 124, 144, 164]):
            held = i >= 15
            instruments = ('piano',) * 3 if group == 'piano' else mixed[i % 5]
            score = study(100 + i, bpm, *instruments, [.5, .75, 1, 1.5][i % 4],
                          [-4, -6, -9, -12][(i + i // 5) % 4], rhythms[(i + i // 5) % 5], held)
            yield f'{group}-{i:02}', group, score
    for i, instrument in enumerate(('kalimba', 'sax-alto', 'cello', 'guitar', 'flute')):
        score = study(200 + i, 80 + 15 * i, instrument, 'piano', 'piano', 1, -6, 'blocks', True)
        score['parts'] = {'tune': score['parts']['tune']}
        yield f'solo-{i}', 'solo', score
    for i, bpm in enumerate((56, 78, 102, 138, 178)):
        notes = []
        for beat in range(32):
            notes.append([beat, 36 if beat % 2 == 0 else 38, .25, .72])
            notes.append([beat + .5, 42, .2, .38])
        parts = {'kit': dict(instrument='jazz-kit', notes=notes)}
        yield f'kit-{i}', 'kit', dict(bpm=bpm, parts=parts, swing=.6 if i % 2 else .5)
    for name in ('silence', 'noise', 'single', 'sparse', 'irregular'):
        yield name, 'control', None


def render(folder, name, score):
    path = folder / f'{name}.wav'
    if score:
        perform(score, str(path), lambda _: None)
        return
    rng = np.random.default_rng(17)
    x = np.zeros((12 * SR, 2))
    if name == 'noise':
        x = rng.normal(0, .04, x.shape)
    for t in {'single': [2], 'sparse': [1, 6, 10], 'irregular': [1, 1.7, 2, 4, 5.9, 6.3, 8, 11]}.get(name, []):
        x[int(t * SR)] = .8
    write(path, x)
    path.with_suffix('.notes.json').write_text('[]')


def negatives(score):
    """Unique absent pitches. Keep clear of real attacks and sustained notes."""
    seen = set()
    for t, p, duration, part in score:
        if part not in HARMONY:
            continue
        for offset in (-2, -1, 1, 2, 3, 5, 12):
            pitch = p + offset
            if (t, pitch) in seen or any(
                    q == pitch and not role.endswith('*') and a - .3 <= t <= a + d + .3
                    for a, q, d, role in score):
                continue
            seen.add((t, pitch))
            yield [t, pitch, duration, 'absent']


def onset_matches(notes, score):
    """One-to-one, pitch exact, ±100 ms. A sustained note cannot cover a re-attack."""
    by_pitch = defaultdict(list)
    for a, p, _, _ in sorted(notes):
        by_pitch[p].append(a)
    matches = 0
    for t, p, _, part in sorted(score):
        if part.endswith('*'):
            continue
        times = by_pitch[p]
        while times and times[0] < t - .1:
            times.pop(0)
        if times and times[0] <= t + .1:
            times.pop(0)
            matches += 1
    return matches


def measure(folder, name, group, score):
    path = folder / f'{name}.wav'
    reference = json.loads(path.with_suffix('.notes.json').read_text())
    wrong = list(negatives(reference))
    start = perf_counter()
    report = ear.listen(path, reference + wrong)
    elapsed = perf_counter() - start
    counts = defaultdict(Counter)
    for part, (hit, total) in report.get('heard', {}).items():
        if part.endswith('*'):
            continue
        category = 'harmony' if part in HARMONY else part
        counts[category]['hit'] += hit
        counts[category]['total'] += total
    weak = Counter()
    for miss in report.get('missed_notes', []):
        if miss['reason'] == 'weak':
            weak['harmony' if miss['part'] in HARMONY else miss['part']] += 1
    target = score['bpm'] if score else None
    if name == 'river-town':
        target = None  # intentionally sparse, no clear pulse
    return dict(name=name, group=group, seconds=report['seconds'], elapsed=round(elapsed, 3),
                tempo=report['tempo'], target=target, counts=counts, weak=weak,
                onset=onset_matches(report['notes'], reference), predicted=len(report['notes']),
                expected=sum(not row[3].endswith('*') for row in reference),
                digest=hashlib.sha256(path.read_bytes() + path.with_suffix('.notes.json').read_bytes()).hexdigest())


def summary(rows):
    totals = defaultdict(Counter)
    steady = [row for row in rows if row['target'] is not None]
    controls = [row for row in rows if row['target'] is None]
    weak = Counter()
    for row in rows:
        weak.update(row.get('weak', {}))
        for category, counts in row['counts'].items():
            if category == 'harmony':
                category = row['group'] + ' harmony'
            totals[category].update(counts)
    for category, counts in totals.items():
        print(f'{category:18} {counts["hit"]:5}/{counts["total"]:5} {100 * counts["hit"] / counts["total"]:6.2f}%')
    if weak:
        print('Weak candidates (not hits)', dict(weak))
    correct = sum(row['tempo'] is not None and abs(row['target'] - row['tempo']) <= 1 for row in steady)
    uncertain = sum(row['tempo'] is None for row in steady)
    false = sum(row['tempo'] is not None for row in controls)
    print(f'BPM ±1 {correct}/{len(steady)}, uncertain {uncertain}/{len(steady)}, false steady {false}/{len(controls)}')
    pitched = [row for row in rows if row['expected']]
    matched = sum(row['onset'] for row in pitched)
    expected = sum(row['expected'] for row in pitched)
    predicted = sum(row['predicted'] for row in pitched)
    print(f'Raw onsets ±100 ms {matched}/{expected} recall, {matched}/{predicted} precision')
    print(f'{len(rows)} files, {sum(r["seconds"] for r in rows):.1f}s audio, {sum(r["elapsed"] for r in rows):.1f}s analysis')


def compare(rows, baseline):
    """Fail closed on changed audio, references, splits or tempo targets."""
    keys = ('name', 'group', 'digest', 'target')
    if len(rows) != len(baseline) or any(
            any(row[k] != old[k] for k in keys) for row, old in zip(rows, baseline)):
        raise ValueError('baseline and current results must use the same files and targets')
    print('Baseline')
    summary(baseline)
    print('Current')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, help='dedicated directory for WAVs and references')
    parser.add_argument('--render', action='store_true', help='create the corpus using local samples')
    parser.add_argument('--resume', action='store_true', help='keep complete WAV/reference pairs when rendering')
    parser.add_argument('--holdout', action='store_true', help='score the 15 reserved cases only')
    parser.add_argument('--development', action='store_true', help='exclude the reserved cases')
    parser.add_argument('--output', type=Path, help='save per-file JSON results')
    parser.add_argument('--compare', type=Path, help='verify digests and print the matching baseline')
    args = parser.parse_args()
    if args.holdout and args.development:
        parser.error('choose one split')
    if args.resume and not args.render:
        parser.error('--resume requires --render')
    if args.render and (args.output or args.compare):
        parser.error('render and measure in separate runs')
    args.folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, group, score in cases():
        held = group == 'solo' or (group in ('piano', 'mixed') and int(name[-2:]) >= 15)
        if (args.holdout and not held) or (args.development and held):
            continue
        if args.render:
            path = args.folder / f'{name}.wav'
            if args.resume and path.is_file() and path.with_suffix('.notes.json').is_file():
                continue
            print('render', name, flush=True)
            render(args.folder, name, score)
        else:
            row = measure(args.folder, name, group, score)
            rows.append(row)
            print(name, row['tempo'], row['target'], flush=True)
    if rows:
        if args.compare:
            compare(rows, json.loads(args.compare.read_text()))
        summary(rows)
        if args.output:
            args.output.write_text(json.dumps(rows, indent=2))


if __name__ == '__main__':
    main()
