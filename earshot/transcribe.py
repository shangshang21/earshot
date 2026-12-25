# Copyright 2022 Spotify AB. Licensed under the Apache License, Version 2.0 (see data/basic-pitch.LICENSE).
# 改编自 Spotify 的 Basic Pitch 0.4.0：模型原样，外面的流程改写成只靠 numpy、scipy 和 onnxruntime，不再需要 TensorFlow 和 librosa。
# Changed from the original: rewritten to depend only on numpy, scipy and onnxruntime; pitch bends removed.
"""把声音听成一个个音。/ Audio to notes."""
import struct
from pathlib import Path
import numpy as np
from scipy.signal import argrelmax, resample_poly
RATE, HOP, WIN, LOW = 22050, 256, 22050 * 2 - 256, 21
OVER = 30
STEP = WIN - OVER * HOP
# 每个模型窗口产生 172 帧，去掉交叠部分后正好覆盖 STEP 个样本。
# 裁尾和音符时间用同一个比例，不能取整成每秒 86 帧。
FRAMES = 172 - OVER
_s = None
def _run(y):
    global _s
    if _s is None:
        import onnxruntime as ort; o = ort.SessionOptions(); o.log_severity_level = 3; _s = ort.InferenceSession(str(Path(__file__).parent / 'data/basic-pitch.onnx'), o, providers=['CPUExecutionProvider'])
    z = np.concatenate([np.zeros(OVER // 2 * HOP, np.float32), y.astype(np.float32)]); W = [z[i:i + WIN] for i in range(0, len(z), STEP)]
    W = np.stack([np.pad(w, (0, WIN - len(w))) for w in W])[..., None]; A = {'note': [], 'onset': []}; N = {'note': 'StatefulPartitionedCall:1', 'onset': 'StatefulPartitionedCall:2'}
    for i in range(0, len(W), 8):
        for k, v in zip(N, _s.run(list(N.values()), {'serving_default_input_2:0': W[i:i + 8]})): A[k].append(v)
    n = (len(y) * FRAMES + STEP - 1) // STEP
    return [np.concatenate(A[k])[:, OVER // 2:-(OVER // 2)].reshape(-1, 88)[:n].astype(float)
            for k in ('note', 'onset')]
def transcribe(y, sr, onset=.45, frame=.28, shortest=.07, tol=11, *, with_frames=False):
    """回来 [(起, 止, 音高, 轻重 0–1)]，按时间排好。"""
    y = np.asarray(y, float); g = np.gcd(int(sr), RATE); y = resample_poly(y, RATE // g, int(sr) // g)
    duration = len(y) / RATE
    if len(y) < RATE // 2: y = np.pad(y, (0, RATE // 2 - len(y)))
    F, O = _run(y); n = len(F); least = int(round(shortest * RATE / HOP))
    # 模型会把几乎无声的混响尾巴当成新起音。按整段峰值排除低于 −60 dB 的帧。
    starts = np.arange(n) * STEP // FRAMES
    peaks = np.maximum.reduceat(np.abs(y), starts)
    quiet = peaks <= peaks.max() * .001
    F[quiet] = 0
    O[quiet] = 0
    # 有谱核对可复用同一次推理，保留模型原始起音，避免被下方的差分增强替代。
    raw_onsets = O
    d = np.min([np.concatenate([np.zeros((k, 88)), F])[k:] - np.concatenate([np.zeros((k, 88)), F])[:-k] for k in (1, 2)], axis=0).clip(0); d[:2] = 0; O = np.maximum(O, O.max() * d / max(d.max(), 1e-9))   # 忽然变响的地方也算起音
    P = np.zeros_like(O); q = argrelmax(O, axis=0); P[q] = O[q]; R = F.copy(); ev = []
    def wipe(a, b, f): R[a:b, max(0, f - 1):f + 2] = 0
    for s, f in zip(*[v[::-1] for v in np.where(P >= onset)]):
        if s >= n - 1: continue
        i = s + 1; k = 0
        while i < n - 1 and k < tol: k = k + 1 if R[i, f] < frame else 0; i += 1
        i -= k
        if i - s > least: wipe(s, i, f); ev.append((s, i, f, F[s:i, f].mean()))
    # 剩下的帧只会被擦掉。一次稳定排序代替每补一个音就重新找整张表的最大值。
    candidates = np.flatnonzero(R > frame)
    order = np.argsort(-R.flat[candidates], kind='stable')
    for index in candidates[order]:
        m, f = divmod(int(index), R.shape[1])
        if R[m, f] <= frame:
            continue
        R[m, f] = 0
        i = m + 1
        k = 0
        while i < n - 1 and k < tol: k = k + 1 if R[i, f] < frame else 0; wipe(i, i + 1, f); i += 1
        b = i - 1 - k; i = m - 1; k = 0
        while i > 0 and k < tol: k = k + 1 if R[i, f] < frame else 0; wipe(i, i + 1, f); i -= 1
        a = i + 1 + k
        if b - a > least: ev.append((a, b, f, F[a:b, f].mean()))
    seconds = STEP / (FRAMES * RATE)
    events = sorted((float(a * seconds), min(duration, float(b * seconds)), int(f) + LOW, float(v))
                    for a, b, f, v in ev if a * seconds < duration)
    events = _merge_releases(events, raw_onsets)
    return (events, (y, F, raw_onsets)) if with_frames else events


def _merge_releases(events, onsets):
    """延音中的小幅起伏会被帧差分切成多段。保留模型直接识别出的连击。"""
    merged = []
    previous = {}
    for start, end, pitch, velocity in events:
        last = previous.get(pitch)
        if last is not None and start - last[1] < .1:
            frame = round(start * RATE * FRAMES / STEP)
            local = onsets[max(0, frame - 3):frame + 4, pitch - LOW]
            if local.max() < .5:
                last[1] = max(end, last[1])
                last[3] = max(velocity, last[3])
                continue
        current = [start, end, pitch, velocity]
        merged.append(current)
        previous[pitch] = current
    return [tuple(event) for event in merged]


def corroborate(evidence, attack, pitch, heard):
    """独立复听的候选须与原混音中的局部起音、基频和延续相符。"""
    y, frames, onsets = evidence
    k = round(attack * RATE * FRAMES / STEP)
    col = pitch - LOW
    local = frames[max(0, k - 3):k + 14, col]
    if len(local) < 7 or local.mean() < .14:
        return False
    if onsets[max(0, k - 5):k + 6, col].max() < .35:
        return False

    width, size = 4096, 8192
    start = round(attack * RATE)
    center = 440 * 2**((pitch - 69) / 12) * size / RATE
    window = np.hanning(width)

    def spectrum(offset):
        segment = y[max(0, offset):offset + width]
        return np.abs(np.fft.rfft(segment * window[:len(segment)], size))

    def peak(spec, bin_at):
        lo, hi = round(bin_at * .97), round(bin_at * 1.03)
        if hi >= len(spec):
            return 0.
        return spec[lo:hi + 1].max()

    first = spectrum(start)
    fundamental = peak(first, center)
    if fundamental < max(1e-6, .025 * first.max()):
        return False
    if start >= width and fundamental < 1.3 * peak(spectrum(start - width), center):
        return False
    for spec in (first, spectrum(start + 1800)):
        shoulder = max(spec[round(center * .94)], spec[round(center * 1.06)])
        if peak(spec, center) <= 1.5 * shoulder:
            return False
    # 低音的泛音会随低音一同起落，必须额外见到目标音的第二分量。
    if any(a - .1 <= attack <= b and pitch - p in (12, 19, 24, 28, 31, 36)
           for a, b, p, _ in heard):
        return peak(first, 2 * center) >= .3 * fundamental
    return True


def verify_weak(evidence, t, pitch, duration):
    """复核弱起音。必须同时有模型激活、局部频谱峰和独立的二次谐波。"""
    y, frames, onsets = evidence
    if not 36 <= pitch <= 96 or duration < .16:
        return False
    start = round(t * RATE * FRAMES / STEP)
    column = pitch - LOW
    values = frames[max(0, start - 2):start + 16, column]
    if len(values) < 9 or values.mean() < .14:
        return False
    if onsets[max(0, start - 3):start + 13, column].max() < .3:
        return False

    # 约 200 ms 的两段重叠窗。邻近半音的泄漏或延音不能当作新起音。
    width, size = 4608, 16384
    at = round(t * RATE)
    center = 440 * 2**((pitch - 69) / 12) * size / RATE

    def spectrum(offset):
        segment = y[offset:offset + width]
        return np.abs(np.fft.rfft(segment * np.hanning(len(segment)), size))

    def peak(spec, bin_at):
        lo, hi = round(bin_at * .969), round(bin_at * 1.031)
        k = lo + spec[lo:hi + 1].argmax()
        if abs(k - bin_at) > .022 * bin_at:
            return 0.
        return spec[k]

    first = spectrum(at)
    fundamental = peak(first, center)
    if fundamental < .045 * first.max() or fundamental < 1e-6:
        return False
    # 单独的强峰可能是低音泛音。再检查目标音自己的第二个分量。
    if peak(first, 2 * center) < .8 * fundamental:
        return False
    if at >= width and fundamental < 1.4 * peak(spectrum(at - width), center):
        return False
    for spec in (first, spectrum(at + 1800)):
        shoulder = max(spec[round(center * .94)], spec[round(center * 1.06)])
        if peak(spec, center) <= 1.5 * shoulder:
            return False
    return True
def midi(notes, path, bpm=120):
    """存成标准 MIDI 文件。"""
    tk = lambda t: int(round(t * bpm / 60 * 480)); E = sorted([(tk(a), 1, p, max(1, min(127, int(v * 127)))) for a, b, p, v in notes] + [(tk(b), 0, p, 0) for a, b, p, v in notes]); o = bytearray(b'\x00\xff\x51\x03' + int(6e7 / bpm).to_bytes(3, 'big')); last = 0
    for t, on, p, v in E:
        d = t - last; last = t; q = [d & 127]
        while d > 127: d >>= 7; q.append(d & 127 | 128)
        o += bytes(q[::-1]) + bytes([0x90 if on else 0x80, p, v])
    o += b'\x00\xff\x2f\x00'; Path(path).write_bytes(b'MThd' + struct.pack('>IHHH', 6, 0, 1, 480) + b'MTrk' + struct.pack('>I', len(o)) + bytes(o))
