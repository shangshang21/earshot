"""耳朵：把一段音乐拆成看得懂的东西——每个音、速度、调、每小节的和弦、哪里响哪里静，再画成一张图。
有谱子的话逐个音对：写下去的，别人到底听不听得见。
The ear: turn audio into notes, tempo, key, chords, dynamics and a piano-roll image; check it against a score if you have one."""
import json, math, os, shutil, subprocess
from pathlib import Path
import numpy as np
from scipy.signal import butter, correlate, resample_poly, sosfilt
from .band import SR, aweight
N12 = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']; name = lambda p: f'{N12[int(p) % 12]}{int(p) // 12 - 1}'
def ffmpeg():
    f = os.environ.get('FFMPEG') or shutil.which('ffmpeg')
    if f: return f
    try: import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError: raise SystemExit('要一个 ffmpeg：pip install imageio-ffmpeg，或者装系统的 / need ffmpeg')
def load(f):
    r = subprocess.run([ffmpeg(), '-v', 'error', '-i', str(f), '-vn', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode: raise ValueError(r.stderr.decode(errors='replace')[-300:])
    if not r.stdout:
        raise ValueError('音频为空 / empty audio')
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(float)
def notes(x, midi=None, *, with_frames=False):
    """听成一个个音 [(起, 止, 音高, 轻重)]。模型是 Spotify 的 Basic Pitch（Apache-2.0）。"""
    from .transcribe import midi as save, transcribe
    y = x.mean(1)
    result = transcribe(y / max(1e-6, np.abs(y).max()), SR, with_frames=with_frames)
    if midi:
        save(result[0] if with_frames else result, midi)
    return result
MAJ = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]); MIN = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
QUAL = {'': (0, 4, 7), 'm': (0, 3, 7), '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11), 'm7': (0, 3, 7, 10), 'sus4': (0, 5, 7), 'dim': (0, 3, 6), 'm7b5': (0, 3, 6, 10)}
def key(H):
    h = np.zeros(12); [h.__setitem__(p % 12, h[p % 12] + v * min(b - a, 2)) for a, b, p, v in H]; c = [(np.corrcoef(np.roll(t, k), h)[0, 1], N12[k] + m) for k in range(12) for t, m in ((MAJ, ' 大调 major'), (MIN, ' 小调 minor'))]; return sorted(c, reverse=True)[:2]
def chord(H, a, b):
    """这一段时间里最像哪个和弦。最低的那个音当根音的可能大一些。"""
    h = np.zeros(12); low = None
    for s, e, p, v in H:
        o = min(e, b) - max(s, a)
        if o > .04: h[p % 12] += v * min(o, 1.); low = p if low is None or p < low else low
    if h.sum() < .15: return '—'
    h = np.sqrt(h); h /= np.linalg.norm(h); best = max((sum(h[(r + i) % 12] for i in q) / np.sqrt(len(q)) - .02 * len(q) + (.12 if r == low % 12 else 0), N12[r] + n) for r in range(12) for n, q in QUAL.items()); return best[1]
def _pulse(bands, compress=False):
    # 只看比邻近时刻更强的起音。减掉均值，防止噪声在每个速度上都有高相关。
    flux = np.maximum(0, np.diff(bands, axis=0, prepend=bands[:1])).sum(1)
    onset = np.maximum(0, flux - np.convolve(flux, np.ones(41) / 41, 'same'))
    if compress:
        onset = np.sqrt(onset)
    centered = onset - onset.mean()
    ac = correlate(centered, centered, 'full', method='fft')[len(onset) - 1:]
    return onset / (onset.std() + 1e-9), ac / max(ac[0], 1e-12)


def beats(x):
    """速度和每一拍的时间，回来 (每分钟几拍, 每拍的秒, 稳不稳)。"""
    if len(x) < 4 * SR:
        return 0., np.array([]), False
    y = resample_poly(x.mean(1), 1, 2)
    n, hop = 1024, 220
    fps = SR / 2 / hop
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, n // 2), n)[::hop]
    # 分批做频谱，只留下每个频带的能量。
    bins = np.unique(np.geomspace(2, n // 2, 40).astype(int))
    bands = np.empty((len(frames), len(bins)))
    bass = np.empty((len(frames), 5))
    window = np.hanning(n)
    for start in range(0, len(frames), 512):
        batch = slice(start, start + 512)
        mag = np.log1p(200 * np.abs(np.fft.rfft(frames[batch] * window)) / n)
        bands[batch] = np.add.reduceat(mag, bins, axis=1)
        bass[batch] = mag[:, 1:6]  # 约 22–108 Hz
    onset, ac = _pulse(bands, compress=True)
    low, bass_ac = _pulse(bass)
    if ac[0] < .5:
        return 0., np.array([]), False

    tempos = np.arange(50, 200, .25)
    lag = 60 * fps / tempos
    times = np.arange(len(ac))

    def strength(multiple, curve=ac):
        return np.interp(lag * multiple, times, curve, right=0)

    # 旋律可能每 3/4 拍落一次。低音每两、四拍的重音可以帮忙区分附点和正拍。
    full = strength(1) + .5 * strength(2) + .75 * strength(3) + .5 * strength(4)
    low2, low4 = strength(2, bass_ac), strength(4, bass_ac)
    dotted = np.maximum(0, strength(1.5) - strength(1))
    support = full + 1.5 * dotted * np.clip(4 * np.minimum(low2, low4), 0, 1)
    prior = np.exp(-.5 * (np.log2(tempos / 108) / 1.1)**2)
    # 仅有偶数拍相关时不要报两倍速。等间距的强脉冲优先按每次敲击计拍。
    score = (support + 1.5 * low2 + low4) * prior
    score[np.maximum(strength(1), strength(1.5)) < .10] = 0
    score[strength(.5) > .80] *= .7
    best = score.argmax()
    # 快速鼓点或附点旋律容易把两拍一次的低音重音当成一拍。
    # 只有两倍速也有清晰脉冲、且低音在两拍和四拍均比一拍稳定时才选它。
    if tempos[best] < 100:
        twice = np.argmin(np.abs(tempos - 2 * tempos[best]))
        accent = min(low2[twice], low4[twice]) - strength(1, bass_ac)[twice]
        # 短段落的旋律起音可能很弱。低音在四拍反复、一拍间有重音差，
        # 且半拍没有明显脉冲时，用低音的重复性补足整段的节奏证据。
        if (low4[twice] > .25 and accent > .1 and strength(.5)[twice] < .1
                and score[twice] > .65 * score[best]):
            best = twice
            support[twice] += .5 * (low2[twice] + low4[twice])
        elif support[twice] > .45 and score[twice] + 1.4 * accent > score[best]:
            best = twice
    period = lag[best]
    # 动态规划找每一拍。速度用整段估计值，避免把拍间距量化到 10 毫秒。
    pulse = onset + .5 * low
    scores = pulse.copy()
    prev = np.full(len(pulse), -1)
    steps = np.arange(int(period * .6), int(period * 1.6) + 1)
    penalty = 90 * np.log(steps / period)**2
    for i in range(steps[0], len(pulse)):
        count = min(i - steps[0] + 1, len(steps))
        candidates = scores[i - steps[:count]] - penalty[:count]
        k = candidates.argmax()
        if candidates[k] > 0:
            scores[i] += candidates[k]
            prev[i] = i - steps[k]
    start = max(0, int(len(pulse) - period))
    i = start + scores[start:].argmax()
    beats_at = []
    while i >= 0:
        beats_at.append(i)
        i = prev[i]
    grid = np.array(beats_at[::-1]) / fps
    gaps = np.diff(grid)
    steady = len(grid) > 7 and score[best] > 0 and support[best] > .45 and gaps.std() < .07 * gaps.mean()
    return float(tempos[best]), grid, bool(steady)


def db(x, hop):
    # 保留最后不足一格的声音，短片段也至少有一个有效的响度值。
    starts = np.arange(0, len(x), hop)
    power = np.add.reduceat(x**2, starts) / np.minimum(hop, len(x) - starts)
    return 20 * np.log10(np.sqrt(power) + 1e-6)


def _check_score(x, heard, score, *, evidence=None, filtered=None):
    """先核对单声道，再复听差分和高通混音。听写和 MIDI 保持独立。"""
    by_pitch = {}
    for a, b, p, _ in heard:
        by_pitch.setdefault(p, []).append((a, b))

    hits = []
    missing = []
    for i, (t, p, duration, part) in enumerate(score):
        pitched = not part.endswith('*')
        late = np.clip(duration * .4, .16, .3)
        found = pitched and any(
            -.16 < a - t < late or a - .05 <= t + .06 <= b
            for a, b in by_pitch.get(p, ())
        )
        hits.append(bool(found))
        if pitched and not found:
            missing.append(i)

    extra = {}
    if not missing:
        return hits, extra
    side = (x[:, 0] - x[:, 1]) * .5
    peak = np.abs(side).max()
    from .transcribe import RATE, corroborate, transcribe

    def recheck(signal, rate, counts, side_pass):
        onsets = {}
        for a, b, p, confidence in transcribe(signal, rate):
            if b - a < .1 or confidence < .28:
                continue
            if side_pass and confidence >= .4:
                onsets.setdefault(p, []).append(a)
            elif evidence is not None and corroborate(evidence, a, p, heard):
                onsets.setdefault(p, []).append(a)
        for i in missing:
            t, p, _, part = score[i]
            # 只接纳时间吻合的起音，不凭延音补记。
            if not hits[i] and any(-.10 < a - t < .18 for a in onsets.get(p, ())):
                hits[i] = True
                counts[part] = counts.get(part, 0) + 1

    # 双单声道或只有极弱的残差时，不把底噪归一化后再分析。
    if peak >= max(1e-5, .01 * np.abs(x).max()):
        recheck(side / peak, SR, extra, True)
    if evidence is not None and filtered is not None and any(not hits[i] for i in missing):
        # 弱和声音符容易被持续的低音压住。用同一段混音去掉低频，再独立听一次。
        y = evidence[0]
        high = sosfilt(butter(3, 125, 'high', fs=RATE, output='sos'), y)
        level = np.abs(high).max()
        if level >= .01:
            recheck(high / level, RATE, filtered, False)
    return hits, extra


def _diagnose(x, score, hit, evidence):
    """按局部波形说明该去哪里复听。混音里无法直接断定哪个声部遮住了另一个。"""
    from .transcribe import verify_weak
    missed = []
    peak = np.abs(x).max()
    for index, (found, (t, p, duration, part)) in enumerate(zip(hit, score)):
        if found or part.endswith('*'):
            continue
        if t >= len(x) / SR:
            reason = 'outside_audio'
        else:
            start = int(t * SR)
            end = min(len(x), start + int(min(.3, max(.1, duration)) * SR))
            if np.abs(x[start:end]).max() <= max(1e-5, peak * .001):
                reason = 'quiet'
            elif evidence is not None and verify_weak(evidence, t, p, duration):
                reason = 'weak'
            elif any(q == p and other != part and a <= t < a + d
                     for a, q, d, other in score if not other.endswith('*')):
                reason = 'unison'
            else:
                reason = 'unclear'
        missed.append(dict(index=index, time=t, pitch=p, note=name(p), part=part, reason=reason))
    return missed


_ADVICE = {
    'outside_audio': '核对音频长度、谱面起点和导出范围',
    'quiet': '这一段接近静音，检查该轨是否静音或提前淡出',
    'weak': '有弱起音和频谱峰，可能是泛音。独奏该轨核对，也试听有无这一音的两个版本',
    'unison': '谱上有同音重叠，分别独奏两轨核对起音',
    'unclear': '先独奏该轨核对音高和起音，再与混音对照',
}


def _compare(R, x, H, S, evidence=None):
    filtered = {}
    hit, extra = _check_score(x, H, S, evidence=evidence, filtered=filtered)
    R['stereo_hits'] = extra
    R['filtered_hits'] = filtered
    R['heard'] = {}
    for found, (_, _, _, part) in zip(hit, S):
        counts = R['heard'].setdefault(part, [0, 0])
        counts[0] += found
        counts[1] += 1
    R['missed_notes'] = _diagnose(x, S, hit, evidence)

    ph = sosfilt(butter(2, 300, 'high', fs=SR, output='sos'), x.mean(1))
    n = 1 << 16
    # 每个半音的频带边界只算一次。
    edges = np.searchsorted(np.fft.rfftfreq(n, 1 / SR), 440 * 2**((np.arange(48, 105) - 69.5) / 12))
    top = tot = 0
    miss = []
    for found, (t, p, _, part) in zip(hit, S):
        if part != 'melody' or not 48 <= p < 104:
            continue
        a = int((t + .05) * SR)
        y = ph[a:a + SR // 5]
        if len(y) < 999:
            continue
        spectrum = np.abs(np.fft.rfft(y * np.hanning(len(y)), n))
        energy = np.maximum.reduceat(spectrum[:edges[-1]], edges[:-1])
        ok = energy[p - 48] > 1e-6 and energy.max() <= energy[p - 48] * 1.4
        tot += 1
        top += int(ok)
        if not ok and not found:
            miss.append([round(t, 1), name(p)])
    if tot:
        R['melody_on_phone'] = [top, tot]
        R['lost_notes'] = miss
    return hit


def _reference(score):
    if score is None or (isinstance(score, str) and not score):
        return []
    if isinstance(score, (str, Path)):
        score = json.loads(Path(score).read_text(encoding='utf-8'))
    if not isinstance(score, list):
        raise ValueError('核对谱应为音符数组 / expected an array of notes')
    for index, row in enumerate(score):
        if isinstance(row, (list, tuple)) and len(row) == 4:
            t, p, duration, part = row
            if (type(t) in (int, float) and 0 <= t < math.inf
                    and type(p) is int and 0 <= p <= 127
                    and type(duration) in (int, float) and 0 <= duration < math.inf
                    and isinstance(part, str) and part.strip()):
                continue
        raise ValueError(f'核对谱第 {index + 1} 个音无效 / invalid note {index + 1}: '
                         '[seconds, MIDI pitch, duration, part]')
    return score


def listen(f, score=None, png=None, midi=None, meter=4):
    """全部听一遍，回来一个字典。score 是 [[秒, 音高, 秒长, 声部], …]，主旋律的声部叫 melody。"""
    S = _reference(score)
    x = load(f)
    mono = x.mean(1)
    D = len(x) / SR
    H, evidence = notes(x, midi, with_frames=True) if S else (notes(x, midi), None)
    t, b, steady = beats(x); w = aweight(mono); hop = SR // 4; B = lambda *a: sosfilt(butter(4, *a, fs=SR, output='sos'), w)
    L = dict(low=db(B(200, 'low'), hop), mid=db(B([200, 2000], 'band'), hop), high=db(B(2000, 'high'), hop)); grid = list(b[::meter]) if steady else list(np.arange(0, D, 2.)); grid = [g for g in grid if g < D - .3] + [D]
    if grid[0] > .6: grid = [0.] + grid
    e = db(w, SR); sil = [i for i in range(len(e)) if e[i] < np.median(e) - 14]; W = lambda c: sum(v * min(q - a, 1.) for a, q, p, v in H if c(p))
    R = dict(file=Path(f).name, seconds=round(D, 2), notes=[[round(a, 3), p, round(q - a, 3), round(v, 2)] for a, q, p, v in H], tempo=round(t, 1) if steady else None, key=[[k, round(float(c), 2)] for c, k in key(H)] if H else [], chords=[[round(float(u), 2), chord(H, u, v)] for u, v in zip(grid, grid[1:])], loudness_per_second=[round(float(q)) for q in e], quiet_seconds=sil, band_db={k: round(float(10 * np.log10(np.mean(10**(v / 10))))) for k, v in L.items()}, peak_db=round(float(20 * np.log10(np.abs(x).max() + 1e-9)), 1), warnings=[])
    gap = R['band_db']['mid'] - R['band_db']['low']                             # 按人耳算，低音离中音至少要差出这么多
    if R['peak_db'] < -90:
        R['warnings'].append('音频静音 / silent audio')
    elif np.abs(mono).max() < 1e-5:
        R['warnings'].append('左右声道合并后几乎无声 / stereo cancels in mono')
    elif gap < 4 or (gap < 8 and W(lambda p: p < 52) > 1.5 * W(lambda p: p >= 64)): R['warnings'].append('低音盖过了上面，听的人只会记得那个低音 / bass masks everything above it')
    if R['peak_db'] > -.1: R['warnings'].append('削顶 / clipping')
    hit = _compare(R, x, H, S, evidence) if S else []
    if png:
        draw(png, D, H, L, S, hit)
    return R
def report(R, chords_per_line=8):
    """写成人和模型都能读的一段话。"""
    N = R['notes']; o = [f"{R['file']}　{R['seconds']} 秒，听出 {len(N)} 个音" + (f"，{name(min(n[1] for n in N))} 到 {name(max(n[1] for n in N))}" if N else '')]
    o.append('速度 ' + (f"每分钟 {R['tempo']:.0f} 拍" if R['tempo'] else '没有测出稳定的拍子') + (f"　调 {R['key'][0][0]}（把握 {R['key'][0][1]:.2f}），其次 {R['key'][1][0]}" if R['key'] else ''))
    C = R['chords']; o += ['和弦（秒:和弦，每格一小节）' if R['tempo'] else '和弦（秒:和弦，每格约两秒）'] + ['  ' + '  '.join(f'{t:.1f}:{c}' for t, c in C[i:i + chords_per_line]) for i in range(0, len(C), chords_per_line)]
    o.append('每秒响度 ' + ' '.join(map(str, R['loudness_per_second'][:120]))); b = R['band_db']; o.append(f"低音 {b['low']}　中音 {b['mid']}　高音 {b['high']} 分贝（按人耳）　最响处 {R['peak_db']}")
    if R['quiet_seconds']: o.append('安静的地方（秒）' + ' '.join(map(str, R['quiet_seconds'][:40])))
    if 'heard' in R: o += [f'  {k[:-1]}：写了 {n} 个。敲打没有固定音高，听写认不出来，别为这个加音量 / unpitched, not counted' if k.endswith('*') else f'  {k}：写了 {n} 个，听见 {h} 个（{100 * h // max(1, n)}%）' for k, (h, n) in R['heard'].items()]
    if R.get('stereo_hits'):
        o.append('  其中仅立体声差分复听检出 / stereo only: ' + '，'.join(f'{k} {v}' for k, v in R['stereo_hits'].items()))
    if R.get('filtered_hits'):
        o.append('  其中高通复听检出 / high-pass review: ' + '，'.join(f'{k} {v}' for k, v in R['filtered_hits'].items()))
    missed = R.get('missed_notes', [])
    if missed:
        o.append(f'未检出 {len(missed)} 个音 / missed notes')
        for reason, advice in _ADVICE.items():
            rows = [m for m in missed if m['reason'] == reason]
            if not rows:
                continue
            details = '，'.join(f"{m['time']:g}秒 {m['note']} {m['part']}" for m in rows[:8])
            if len(rows) > 8:
                details += f' 等 {len(rows)} 个'
            o.append(f'  {details}。{advice}')
    if 'melody_on_phone' in R: h, n = R['melody_on_phone']; o.append(f'手机喇叭里，{n} 个旋律音有 {h} 个站在最前面' + ('；听不清的 ' + ' '.join(f'{t}秒{p}' for t, p in R['lost_notes'][:12]) if R['lost_notes'] else ''))
    return '\n'.join(o + ['⚠️ ' + w for w in R['warnings']])
def draw(out, D, H, L, S, hit):
    from PIL import Image, ImageDraw, ImageFont
    W = int(np.clip(D * 30, 1200, 6000)); kx = (W - 60) / D; ps = [h[2] for h in H] + [s[1] for s in S] or [60, 72]; p0, p1 = min(ps) - 2, max(ps) + 2; r = 9; hh = (p1 - p0) * r; im = Image.new('RGB', (W, hh + 230), '#fbf9f4'); d = ImageDraw.Draw(im); ft = ImageFont.load_default(14); Y = lambda p: (p1 - p) * r
    for p in range(p0, p1):
        if p % 12 in (1, 3, 6, 8, 10): d.rectangle([50, Y(p), W, Y(p) + r - 1], fill='#f1ede4')
        if p % 12 == 0: d.text((8, Y(p) - 5), name(p), fill='#8a8172', font=ft); d.line([50, Y(p) + r, W, Y(p) + r], fill='#d9d2c3')
    for s in range(0, int(D) + 1, 2 if D < 120 else 10): d.line([50 + s * kx, 0, 50 + s * kx, hh + 200], fill='#e6e0d3'); d.text((52 + s * kx, hh + 205), str(s), fill='#8a8172', font=ft)
    for a, b, p, v in H: c = int(215 - 200 * min(1, v)); d.rectangle([50 + a * kx, Y(p) + 1, 50 + max(b, a + .03) * kx, Y(p) + r - 2], fill=(c, c, c))
    for (t, p, _, part), h in zip(S, hit):
        if part.endswith('*'): continue
        m = part == 'melody'; q = 5 if m else 3; cx, cy = 50 + t * kx, Y(p) + r / 2; d.ellipse([cx - q, cy - q, cx + q, cy + q], outline='#1c9a52' if h else '#e0301e', width=2 if m else 1)
    for (k, v), c in zip(L.items(), ('#3557c9', '#1c9a52', '#d98a1c')):
        if len(v) > 1: d.line([(50 + (i + .5) * .25 * kx, hh + 10 + float(np.clip(-v[i] - 10, 0, 60)) * 3) for i in range(len(v))], fill=c, width=2)
        d.text((60 + list(L).index(k) * 90, hh + 4), k, fill=c, font=ft)
    im.save(out)
def stems(f, out):
    """拆成人声、鼓、贝斯、其他四份。要另装 Demucs（MIT），第一次会下载模型。"""
    d = shutil.which('demucs')
    if not d: raise SystemExit('分轨要先装：pip install demucs（会带上 PyTorch，约 2 GB）')
    subprocess.run([d, '-o', str(out), str(f)], check=True)
