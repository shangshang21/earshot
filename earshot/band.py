"""乐手：把写下来的音弹出来。音高一律写真实音高，哪件乐器标高了标低了，这里自动换算。
The player. Pitches are always sounding pitch; octave quirks of each sample set are handled here."""
import re, wave
from pathlib import Path
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, fftconvolve, sosfilt
from .crate import path, shelf
SR = 44100; BLK = 64
_N = {n: i for i, n in enumerate(['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B'])}
def pitch(p):
    """'F#4' → 66；'Bb3' → 58；数字原样。"""
    if isinstance(p, str):
        m = re.fullmatch(r'([A-Ga-g])([#b]?)(-?[0-9])', p)
        if m:
            p = _N[m[1].upper()] + (m[2] == '#') - (m[2] == 'b') + 12 * (int(m[3]) + 1)
    if isinstance(p, (bool, np.bool_)) or not isinstance(p, (int, float, np.integer, np.floating)) or not 0 <= p <= 127 or int(p) != p:
        raise ValueError(f'音高须为 F#4、Bb3 或 MIDI 0–127 / invalid pitch: {p!r}')
    return int(p)


def playable(p, info, name):
    key = pitch(p)
    r = info.get('range')
    silent = info.get('silent_keys', ())
    if r and (not r[0] <= key <= r[1] or key in silent):
        missing = f'，其中 {silent} 没有录音' if silent else ''
        raise ValueError(f'{name}：{key} 弹不出来，能弹 {r[0]}–{r[1]}{missing} / not playable')
    return key
def _bend(f, deep=3):
    """从 .sfz（和它引用的文件）里读弯音范围，没写就是 200 音分。"""
    try: t = Path(f).read_text(encoding='utf-8', errors='replace')
    except OSError: return 200
    m = re.search(r'bend_?up=(\d+)', t)
    if m: return int(m[1]) or 200
    for i in re.findall(r'#include\s+"([^"]+)"', t) if deep else []:
        r = _bend(str(Path(f).parent / i), deep - 1)
        if r != 200: return r
    return 200
class Band:
    """b = Band(秒长); b.add('sax','sax-alto'); b.note('sax', 秒, 'F#4', 秒长, 0.7); x = b.render('sax')"""
    def __init__(s, seconds, tail=3., seed=1): s.dur = seconds + tail; s.ev = {}; s.src = {}; s.span = {}; s.rng = np.random.default_rng(seed); s.score = []
    def add(s, name, instrument, voices=256, cc=()):
        """instrument 写目录里的 id，或者直接给一个 .sfz 的路径。cc 是开头就拧好的旋钮 [(号, 值)]。"""
        f = instrument if instrument.endswith('.sfz') else path(instrument); info = {} if instrument.endswith('.sfz') else shelf()[instrument]
        s.src[name] = (f, voices, list(cc), info); s.ev[name] = []; s.span[name] = info.get('bend') or _bend(f)
    def note(s, name, t, p, d, v=.7, human=.005, part=None, early=0.):
        info = s.src[name][3]
        p = playable(p, info, name)
        t = max(0., t + s.rng.normal(0, human)); k = p + info.get('shift', 0); s.score.append([round(t, 3), p, round(d, 3), part or name])
        s.ev[name] += [(max(0., t - early), 1, k, int(np.clip(round(v * 127), 1, 127))), (t + d - early, 0, k, 0)]        # 谱子上记的是听见的时刻，不是按下的时刻
    def chord(s, name, t, ps, d, v=.45, roll=.012, part='chord'):
        """和弦：手指不是同时落下的，最上面那个音稍微亮一点。"""
        for j, p in enumerate(ps): s.note(name, t + j * roll, p, d, v * (.86 + .16 * j / max(1, len(ps) - 1)), part=part)
    def cc(s, name, t, c, v): s.ev[name].append((max(0., t), 2, c, int(np.clip(v, 0, 127))))
    def pedal(s, name, down, up): s.cc(name, down, 64, 127); s.cc(name, up, 64, 0)
    def bend(s, name, t, cents, span=None):
        """弯音，单位音分。每件乐器的弯音轮拧到底是多少不一样，这里自动认。"""
        span = span or s.span[name]; s.ev[name].append((max(0., t), 3, int(np.clip(cents / span * 8191, -8191, 8191)), 0))
    def sing(s, name, notes, scoop=60, vibrato=30, lag=.02):
        """吹的、拉的、唱的旋律。notes = [(秒, 音高, 秒长, 轻重)]。一句的头一个音从下面滑上来；长音先稳住，再起颤音。lag 是比拍子拖一点点。开口慢的乐器（二胡要两百毫秒才出声）会自动提前。"""
        end = -9; early = min(.22, max(0, s.src[name][3].get('speak_ms', 0) - 30) / 1000)
        for i, (t, p, d, v) in enumerate(notes):
            t += lag; fresh = t - end > .09; nxt = notes[i + 1][0] + lag if i + 1 < len(notes) else 1e9; end = t + d
            s.note(name, t, p, d + (.03 if nxt - end < .09 else 0), v, part='melody', early=early); c = scoop * (1 if fresh else .35 if d > .45 else 0) * s.rng.uniform(.7, 1.2)
            for k in range(int(d / .012)):
                x = k * .012; s.bend(name, t - early + x, -c * max(0, 1 - x / .1) ** 1.6 + vibrato * np.clip((x - .3) / .5, 0, 1) * np.sin(2 * np.pi * 5 * x))
            s.bend(name, t - early + d + .02, 0)
    def render(s, name):
        """弹这一个声部，回来一个 (采样数, 2) 的数组。采样器偶尔来不及读盘，整段空白，那就再弹一遍。"""
        for _ in range(4):
            x = s._render(name)
            if np.abs(x).max() > 1e-6 or not any(e[1] == 1 for e in s.ev[name]): break
        return x
    def _render(s, name):
        from pysfizz import _sfizz; from pysfizz.synth import suppress_stderr
        f, voices, cc, info = s.src[name]; y = _sfizz.Synth(SR, BLK); y.enable_freewheeling()
        with suppress_stderr(): ok = y.load_sfz_file(f)
        if not ok: raise RuntimeError('载不进 / cannot load ' + f)
        y.set_num_voices(voices); [y.cc(0, a, b) for a, b in cc]; E = sorted(s.ev[name], key=lambda e: (e[0], e[1])); k = 0; out = []
        for b in range(int(s.dur * SR / BLK)):
            while k < len(E) and E[k][0] * SR < (b + 1) * BLK:
                t, w, a, v = E[k]; dl = min(BLK - 1, max(0, int(t * SR) - b * BLK)); k += 1
                y.note_on(dl, a, v) if w == 1 else y.note_off(dl, a, 0) if w == 0 else y.pitch_wheel(dl, a) if w == 3 else y.cc(dl, a, v)
            l, r = y.render_block(); out.append(np.stack([np.array(l), np.array(r)], 1))
        return np.concatenate(out).astype(float)
def aweight(y):
    """按人耳的灵敏度过一遍：低音要打很大的折扣。"""
    X = np.fft.rfft(y); f = np.fft.rfftfreq(len(y), 1 / SR) + 1e-6
    return np.fft.irfft(X * 1.2589 * 12194**2 * f**4 / ((f*f + 20.6**2) * np.sqrt((f*f + 107.7**2) * (f*f + 737.9**2)) * (f*f + 12194**2)), len(y))
def loud(x):
    """只量它在响的时候有多响。"""
    y = aweight(x.mean(1)); n = SR // 4; e = np.sqrt((y[:len(y) // n * n].reshape(-1, n)**2).mean(1)); e = e[e > e.max() * .05]; return float(e.mean()) if len(e) else 1e-9
def dark(x, hz):
    """把高音慢慢收掉：hz 以上每高一倍减 12 分贝。小号、口琴、二胡刺耳的时候用。Gentle low-pass, 12 dB per octave."""
    return sosfilt(butter(2, hz, fs=SR, output='sos'), x, axis=0)
def level(x, db, ref=.027): return x * (ref * 10**(db / 20) / loud(x))
def ride(x, notes, span=18, lag=.02):
    """推子：采样里每个键录得有轻有重，逐个音量一遍，推回谱子上写的轻重。只用在一次只响一个音的旋律上。"""
    y = aweight(x.mean(1)); g = np.full(len(x) // 100 + 1, np.nan); G = []
    for t, p, d, v in notes: a, b = int((t + lag + .03) * SR), int((t + lag + max(.09, d * .8)) * SR); G.append(20 * np.log10(np.sqrt((y[a:b]**2).mean()) + 1e-9))
    m = np.median([r - span * n[3] for r, n in zip(G, notes)])
    for r, (t, p, d, v) in zip(G, notes): g[int((t + lag) * SR / 100):int((t + lag + d) * SR / 100)] = np.clip(m + span * v - r, -12, 12)
    i = np.arange(len(g)); ok = ~np.isnan(g)
    if not ok.any():
        return x
    g = gaussian_filter1d(np.interp(i, i[ok], g[ok]), SR / 100 * .012); return x * 10**(np.interp(np.arange(len(x)) / 100, i, g) / 20)[:, None]
def room(x, seconds=1.5, tone=5500, seed=7):
    """一间屋子的回声，只回湿的那一份，自己按比例加回去。"""
    n = int(seconds * 2.6 * SR); t = np.arange(n) / SR; ir = np.random.default_rng(seed).normal(0, 1, (n, 2)) * (np.exp(-t / (seconds * .42)) * np.clip(t / .01, 0, 1))[:, None]
    ir = sosfilt(butter(1, [150, tone], 'band', fs=SR, output='sos'), ir, axis=0); ir /= np.sqrt((ir**2).sum(0)); return np.stack([fftconvolve(x[:, c], ir[:, c])[:len(x)] for c in (0, 1)], 1)
def lufs(x):
    """BS.1770 的综合响度。"""
    y = sosfilt(np.array([[1.53084, -2.65098, 1.16907, 1, -1.66365, .71260]]), x, axis=0); y = sosfilt(np.array([[1, -2, 1, 1, -1.98917, .98920]]), y, axis=0)
    h = int(.1 * SR); p = (y[:len(y) // h * h].reshape(-1, h, 2)**2).mean(1).sum(1); p = np.convolve(p, np.ones(4) / 4, 'valid'); L = -.691 + 10 * np.log10(p + 1e-12); k = L > -70
    if not k.any():
        return -np.inf
    k &= L > -.691 + 10 * np.log10(p[k].mean() + 1e-12) - 10; return float(-.691 + 10 * np.log10(p[k].mean()))
def master(x, target=-16.5, ceiling=.89):
    """只做两件事：抬到手机上正常听的响度，冒尖的地方轻轻按住。不压缩，不加失真——那等于拿砂纸蹭真琴。"""
    x = sosfilt(butter(1, 30, 'high', fs=SR, output='sos'), x, axis=0)
    for _ in range(2):
        volume = lufs(x)
        if not np.isfinite(volume):
            raise ValueError('演奏无声或音频异常，请检查音色和音量 / silent or invalid render')
        x = x * 10**((target - volume) / 20); h = 64; n = len(x) // h + 1; e = np.abs(np.pad(x, ((0, n * h - len(x)), (0, 0)))).reshape(n, h, 2).max((1, 2)); g = np.minimum(1, ceiling / np.maximum(e, 1e-9)); w = 12
        g = np.lib.stride_tricks.sliding_window_view(np.pad(g, w, constant_values=1), 2 * w + 1).min(1); g = np.minimum(gaussian_filter1d(g, 5), g + .02); x = np.clip(x * np.interp(np.arange(len(x)), np.arange(n) * h + h / 2, g)[:, None], -ceiling, ceiling)
    return x
def write(f, x):
    with wave.open(str(f), 'wb') as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
