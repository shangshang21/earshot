"""耳朵：把一段音乐拆成看得懂的东西——每个音、速度、调、每小节的和弦、哪里响哪里静，再画成一张图。
有谱子的话逐个音对：写下去的，别人到底听不听得见。
The ear: turn audio into notes, tempo, key, chords, dynamics and a piano-roll image; check it against a score if you have one."""
import json, os, shutil, subprocess
from pathlib import Path
import numpy as np
from scipy.signal import butter, resample_poly, sosfilt
from .band import SR, aweight
N12 = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']; name = lambda p: f'{N12[int(p) % 12]}{int(p) // 12 - 1}'
def ffmpeg():
    f = os.environ.get('FFMPEG') or shutil.which('ffmpeg')
    if f: return f
    try: import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError: raise SystemExit('要一个 ffmpeg：pip install imageio-ffmpeg，或者装系统的 / need ffmpeg')
def load(f):
    r = subprocess.run([ffmpeg(), '-v', 'error', '-i', str(f), '-vn', '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], stdin=subprocess.DEVNULL, capture_output=True)
    if r.returncode: raise SystemExit(r.stderr.decode()[-300:])
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(float)
def notes(x, midi=None):
    """听成一个个音 [(起, 止, 音高, 轻重)]。模型是 Spotify 的 Basic Pitch（Apache-2.0）。"""
    from .transcribe import midi as save, transcribe
    y = x.mean(1); H = transcribe(y / max(1e-6, np.abs(y).max()), SR)
    if midi: save(H, midi)
    return H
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
def beats(x):
    """速度和每一拍的时间，回来 (每分钟几拍, 每拍的秒, 稳不稳)。自由节奏的曲子会标成不稳。"""
    y = resample_poly(x.mean(1), 1, 2); n, hop = 1024, 220; sr = SR // 2; F = np.lib.stride_tricks.sliding_window_view(np.pad(y, n // 2), n)[::hop]; M = np.log1p(200 * np.abs(np.fft.rfft(F * np.hanning(n), axis=1)) / n)
    E = np.add.reduceat(M, np.unique(np.geomspace(2, n // 2, 40).astype(int)), axis=1); o = np.maximum(0, np.diff(E, axis=0, prepend=E[:1])).sum(1); fps = sr / hop; o = np.maximum(0, o - np.convolve(o, np.ones(41) / 41, 'same')); o /= o.std() + 1e-9
    if len(o) < 4 * fps: return 0., np.array([]), False
    ac = np.correlate(o, o, 'full')[len(o) - 1:] / len(o); B = np.arange(50, 200, .5); lag = 60 / B * fps; L = lambda m: np.interp(lag * m, np.arange(len(ac)), ac, right=0); sc = (L(1) + .5 * L(2) + .4 * L(4)) * np.exp(-.5 * (np.log2(B / 108) / .7)**2); bpm = float(B[sc.argmax()]); T = 60 / bpm * fps
    D = np.zeros(len(o)); prev = np.full(len(o), -1); lo, hi = int(T * .6), int(T * 1.6)                    # 动态规划：每一拍尽量落在有声音的地方，间隔又尽量匀
    for i in range(len(o)):
        D[i] = o[i]
        if i > lo: j = np.arange(max(0, i - hi), i - lo + 1); v = D[j] - 90 * np.log(np.maximum(i - j, 1) / T)**2; k = v.argmax(); D[i], prev[i] = (o[i] + v[k], j[k]) if v[k] > 0 else (o[i], -1)
    i = int(len(o) - T + D[int(len(o) - T):].argmax()) if len(o) > T else int(D.argmax()); b = []
    while i >= 0: b.append(i); i = prev[i]
    b = np.array(b[::-1]) / fps; g = np.diff(b); steady = len(b) > 7 and g.std() / g.mean() < .07 and ac[int(round(T))] > .12 * ac[0]; return (60 / float(np.median(g)) if len(g) else 0.), b, bool(steady)
def db(x, hop): n = len(x) // hop; return 20 * np.log10(np.sqrt((x[:n * hop].reshape(n, hop)**2).mean(1)) + 1e-6)
def listen(f, score=None, png=None, midi=None, meter=4):
    """全部听一遍，回来一个字典。score 是 [[秒, 音高, 秒长, 声部], …]，主旋律的声部叫 melody。"""
    x = load(f); mono = x.mean(1); D = len(x) / SR; H = notes(x, midi); t, b, steady = beats(x); w = aweight(mono); hop = SR // 4; B = lambda *a: sosfilt(butter(4, *a, fs=SR, output='sos'), w)
    L = dict(low=db(B(200, 'low'), hop), mid=db(B([200, 2000], 'band'), hop), high=db(B(2000, 'high'), hop)); grid = list(b[::meter]) if steady else list(np.arange(0, D, 2.)); grid = [g for g in grid if g < D - .3] + [D]
    if grid[0] > .6: grid = [0.] + grid
    e = db(w, SR); sil = [i for i in range(len(e)) if e[i] < np.median(e) - 14]; W = lambda c: sum(v * min(q - a, 1.) for a, q, p, v in H if c(p))
    R = dict(file=Path(f).name, seconds=round(D, 2), notes=[[round(a, 3), p, round(q - a, 3), round(v, 2)] for a, q, p, v in H], tempo=round(t, 1) if steady else None, key=[[k, round(float(c), 2)] for c, k in key(H)] if H else [], chords=[[round(float(u), 2), chord(H, u, v)] for u, v in zip(grid, grid[1:])], loudness_per_second=[round(float(q)) for q in e], quiet_seconds=sil, band_db={k: round(float(10 * np.log10(np.mean(10**(v / 10))))) for k, v in L.items()}, peak_db=round(float(20 * np.log10(np.abs(x).max() + 1e-9)), 1), warnings=[])
    gap = R['band_db']['mid'] - R['band_db']['low']                             # 按人耳算，低音离中音至少要差出这么多
    if gap < 4 or (gap < 8 and W(lambda p: p < 52) > 1.5 * W(lambda p: p >= 64)): R['warnings'].append('低音盖过了上面，听的人只会记得那个低音 / bass masks everything above it')
    if R['peak_db'] > -.1: R['warnings'].append('削顶 / clipping')
    if score:
        S = json.loads(Path(score).read_text()) if not isinstance(score, list) else score; hit = [any(-.16 < a - s[0] < max(.16, min(.3, s[2] * .4)) and p == s[1] for a, q, p, v in H) or any(a - .05 <= s[0] + .06 <= q and p == s[1] for a, q, p, v in H) for s in S]
        R['heard'] = {k: [sum(h for h, s in zip(hit, S) if s[3] == k), sum(s[3] == k for s in S)] for k in dict.fromkeys(s[3] for s in S)}; ph = sosfilt(butter(2, 300, 'high', fs=SR, output='sos'), mono); n = 1 << 16; fr = np.fft.rfftfreq(n, 1 / SR); P = np.arange(48, 104); top = tot = 0; miss = []
        for h, s in zip(hit, S):
            if s[3] != 'melody' or not 48 <= s[1] < 104: continue
            a = int((s[0] + .05) * SR); y = ph[a:a + SR // 5]
            if len(y) < 999: continue
            X = np.abs(np.fft.rfft(y * np.hanning(len(y)), n)); E = np.array([X[(fr > 440 * 2**((k - 69.5) / 12)) & (fr < 440 * 2**((k - 68.5) / 12))].max() for k in P]); ok = (E > E[s[1] - 48] * 1.4).sum() == 0; tot += 1; top += ok
            if not ok and not h: miss.append([round(s[0], 1), name(s[1])])
        if tot: R['melody_on_phone'] = [int(top), tot]; R['lost_notes'] = miss
        if png: draw(png, D, H, L, S, hit)
    elif png: draw(png, D, H, L, [], [])
    return R
def report(R, chords_per_line=8):
    """写成人和模型都能读的一段话。"""
    N = R['notes']; o = [f"{R['file']}　{R['seconds']} 秒，听出 {len(N)} 个音" + (f"，{name(min(n[1] for n in N))} 到 {name(max(n[1] for n in N))}" if N else '')]
    o.append('速度 ' + (f"每分钟 {R['tempo']:.0f} 拍" if R['tempo'] else '自由，没有稳定的拍子') + (f"　调 {R['key'][0][0]}（把握 {R['key'][0][1]:.2f}），其次 {R['key'][1][0]}" if R['key'] else ''))
    C = R['chords']; o += ['和弦（秒:和弦，每格一小节）'] + ['  ' + '  '.join(f'{t:.1f}:{c}' for t, c in C[i:i + chords_per_line]) for i in range(0, len(C), chords_per_line)]
    o.append('每秒响度 ' + ' '.join(map(str, R['loudness_per_second'][:120]))); b = R['band_db']; o.append(f"低音 {b['low']}　中音 {b['mid']}　高音 {b['high']} 分贝（按人耳）　最响处 {R['peak_db']}")
    if R['quiet_seconds']: o.append('安静的地方（秒）' + ' '.join(map(str, R['quiet_seconds'][:40])))
    if 'heard' in R: o += [f'  {k[:-1]}：写了 {n} 个。敲打没有固定音高，听写认不出来，别为这个加音量 / unpitched, not counted' if k.endswith('*') else f'  {k}：写了 {n} 个，听见 {h} 个（{100 * h // max(1, n)}%）' for k, (h, n) in R['heard'].items()]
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
    for (t, p, _, part), h in zip(S, hit): m = part == 'melody'; q = 5 if m else 3; cx, cy = 50 + t * kx, Y(p) + r / 2; d.ellipse([cx - q, cy - q, cx + q, cy + q], outline='#1c9a52' if h else '#e0301e', width=2 if m else 1)
    for (k, v), c in zip(L.items(), ('#3557c9', '#1c9a52', '#d98a1c')):
        if len(v) > 1: d.line([(50 + (i + .5) * .25 * kx, hh + 10 + float(np.clip(-v[i] - 10, 0, 60)) * 3) for i in range(len(v))], fill=c, width=2)
        d.text((60 + list(L).index(k) * 90, hh + 4), k, fill=c, font=ft)
    im.save(out)
def stems(f, out):
    """拆成人声、鼓、贝斯、其他四份。要另装 Demucs（MIT），第一次会下载模型。"""
    d = shutil.which('demucs')
    if not d: raise SystemExit('分轨要先装：pip install demucs（会带上 PyTorch，约 2 GB）')
    subprocess.run([d, '-o', str(out), str(f)], check=True)
