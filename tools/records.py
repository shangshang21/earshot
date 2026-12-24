"""封面上的十张唱片：每张截二十几秒，配上自己的声纹。前五张来自 examples 里的谱子，后五张是同一批乐器给短片配的乐。
python tools/records.py 短片配乐所在的文件夹"""
import json, subprocess, sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent)); sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
from pathlib import Path
import numpy as np
from earshot import ear
from earshot.band import SR, write
from earshot.score import perform
from clips import prints
R = Path(__file__).parent.parent; FILMS = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else None; OUT = []
X = R / 'examples'
LIST = [('rain', '下班遇雨', 'Rain after work', X / 'rain-after-work.json', None), ('eatery', '坐，别站着', 'Sit down, will you', X / 'village-eatery.json', 12.9), ('lake', '月见湖', 'The lake at night', X / 'lake-at-night.json', 40.0), ('line', '晾衣绳', 'The clothesline', X / 'clothesline.json', 28.0), ('river', '水乡', 'River town', X / 'river-town.json', None),
        ('watchman', '夜班员', 'The watchman', '02-hose', 'auto'), ('shift', '骑手', 'The courier', '05-neon', 'auto'), ('puppet', '断了一根签子', 'A broken rod', '14-shadow', 'auto'), ('road', '没说去哪儿', 'Didn’t say where', '18-road', 'auto'), ('strand', '一根头发', 'One strand of hair', '10b-nouveau', 'auto')]
def load(p):
    b = subprocess.run([ear.ffmpeg(), '-v', 'error', '-i', str(p), '-f', 'f32le', '-ac', '2', '-ar', str(SR), '-'], capture_output=True).stdout; return np.frombuffer(b, np.float32).reshape(-1, 2).astype(float)
for i, zh, en, src, at in LIST:
    if isinstance(src, Path): w = f'/tmp/_r_{i}.wav'; perform(json.loads(src.read_text()), w); x = load(w)
    else: x = load(FILMS / src / 'out/music.wav')
    n = int(24 * SR); m = x.mean(1); e = np.array([np.sqrt((m[k:k + SR]**2).mean()) for k in range(0, len(m) - SR, SR)]); at = float(np.argmax([np.median(e[k:k + 24]) + .5 * e[k:k + 24].min() for k in range(max(1, len(e) - 23))])) if at == 'auto' else (at or 0.)
    x = x[int(at * SR):int(at * SR) + n]; t = np.arange(len(x)) / SR; end = t[-1]; x = x * np.interp(t, [0, .02 if at == 0 else .5, max(1, end - 2), end], [0, 1, 1, 0])[:, None]; x *= .11 / np.sqrt((x**2).mean()); k = np.abs(x).max(); x = x if k < .93 else np.tanh(x / .93) * .93
    w = f'/tmp/_r_{i}_cut.wav'; write(w, x); subprocess.run([ear.ffmpeg(), '-v', 'error', '-y', '-i', w, '-c:a', 'libmp3lame', '-b:a', '112k', str(R / f'docs/clips/_{i}.mp3')], check=True)
    OUT.append(dict(id=i, zh=zh, en=en, seconds=round(len(x) / SR, 1), print=prints(x, T=200, F=26))); print(i, at, round(len(x) / SR, 1), flush=True)
(R / 'docs/records.json').write_text(json.dumps(OUT, ensure_ascii=False, separators=(',', ':')))
