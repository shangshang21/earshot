# Copyright 2022 Spotify AB. Licensed under the Apache License, Version 2.0 (see data/basic-pitch.LICENSE).
# 改编自 Spotify 的 Basic Pitch 0.4.0：模型原样，外面的流程改写成只靠 numpy、scipy 和 onnxruntime，不再需要 TensorFlow 和 librosa。
# Changed from the original: rewritten to depend only on numpy, scipy and onnxruntime; pitch bends removed.
"""把声音听成一个个音。/ Audio to notes."""
import struct
from pathlib import Path
import numpy as np
from scipy.signal import argrelmax, resample_poly
RATE, HOP, WIN, LOW = 22050, 256, 22050 * 2 - 256, 21; FPS = RATE // HOP; OVER = 30; _s = None
def _run(y):
    global _s
    if _s is None:
        import onnxruntime as ort; o = ort.SessionOptions(); o.log_severity_level = 3; _s = ort.InferenceSession(str(Path(__file__).parent / 'data/basic-pitch.onnx'), o, providers=['CPUExecutionProvider'])
    step = WIN - OVER * HOP; z = np.concatenate([np.zeros(OVER // 2 * HOP, np.float32), y.astype(np.float32)]); W = [z[i:i + WIN] for i in range(0, len(z), step)]
    W = np.stack([np.pad(w, (0, WIN - len(w))) for w in W])[..., None]; A = {'note': [], 'onset': []}; N = {'note': 'StatefulPartitionedCall:1', 'onset': 'StatefulPartitionedCall:2'}
    for i in range(0, len(W), 8):
        for k, v in zip(N, _s.run(list(N.values()), {'serving_default_input_2:0': W[i:i + 8]})): A[k].append(v)
    n = int(len(y) * FPS / RATE); cut = lambda v: np.concatenate(v)[:, OVER // 2:-(OVER // 2)]; return [cut(A[k]).reshape(-1, 88)[:n].astype(float) for k in ('note', 'onset')]
def transcribe(y, sr, onset=.45, frame=.28, shortest=.07, tol=11):
    """回来 [(起, 止, 音高, 轻重 0–1)]，按时间排好。"""
    y = np.asarray(y, float); g = np.gcd(int(sr), RATE); y = resample_poly(y, RATE // g, int(sr) // g)
    if len(y) < RATE // 2: y = np.pad(y, (0, RATE // 2 - len(y)))
    F, O = _run(y); n = len(F); least = int(round(shortest * RATE / HOP))
    d = np.min([np.concatenate([np.zeros((k, 88)), F])[k:] - np.concatenate([np.zeros((k, 88)), F])[:-k] for k in (1, 2)], axis=0).clip(0); d[:2] = 0; O = np.maximum(O, O.max() * d / max(d.max(), 1e-9))   # 忽然变响的地方也算起音
    P = np.zeros_like(O); q = argrelmax(O, axis=0); P[q] = O[q]; R = F.copy(); ev = []
    def wipe(a, b, f): R[a:b, max(0, f - 1):f + 2] = 0
    for s, f in zip(*[v[::-1] for v in np.where(P >= onset)]):
        if s >= n - 1: continue
        i = s + 1; k = 0
        while i < n - 1 and k < tol: k = k + 1 if R[i, f] < frame else 0; i += 1
        i -= k
        if i - s > least: wipe(s, i, f); ev.append((s, i, f, F[s:i, f].mean()))
    while R.max() > frame:                                                              # 没有明显起音、但一直响着的，补上
        m, f = np.unravel_index(np.argmax(R), R.shape); R[m, f] = 0; i = m + 1; k = 0
        while i < n - 1 and k < tol: k = k + 1 if R[i, f] < frame else 0; wipe(i, i + 1, f); i += 1
        b = i - 1 - k; i = m - 1; k = 0
        while i > 0 and k < tol: k = k + 1 if R[i, f] < frame else 0; wipe(i, i + 1, f); i -= 1
        a = i + 1 + k
        if b - a > least: ev.append((a, b, f, F[a:b, f].mean()))
    T = np.arange(n + 1) * HOP / RATE - (HOP / RATE * (FPS * 2 - WIN / HOP) + .0018) * (np.arange(n + 1) // (FPS * 2)); return sorted((float(T[a]), float(T[b]), int(f) + LOW, float(v)) for a, b, f, v in ev)
def midi(notes, path, bpm=120):
    """存成标准 MIDI 文件。"""
    tk = lambda t: int(round(t * bpm / 60 * 480)); E = sorted([(tk(a), 1, p, max(1, min(127, int(v * 127)))) for a, b, p, v in notes] + [(tk(b), 0, p, 0) for a, b, p, v in notes]); o = bytearray(b'\x00\xff\x51\x03' + int(6e7 / bpm).to_bytes(3, 'big')); last = 0
    for t, on, p, v in E:
        d = t - last; last = t; q = [d & 127]
        while d > 127: d >>= 7; q.append(d & 127 | 128)
        o += bytes(q[::-1]) + bytes([0x90 if on else 0x80, p, v])
    o += b'\x00\xff\x2f\x00'; Path(path).write_bytes(b'MThd' + struct.pack('>IHHH', 6, 0, 1, 480) + b'MTrk' + struct.pack('>I', len(o)) + bytes(o))
