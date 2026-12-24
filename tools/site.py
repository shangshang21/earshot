"""网页要的三份数据：目录、声纹、耳朵的听写结果。"""
import json, subprocess, sys; sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent.parent)); sys.path.insert(0, str(__import__('pathlib').Path(__file__).parent))
from pathlib import Path
import numpy as np
from earshot import crate, ear
from earshot.score import perform
from clips import prints
R = Path(__file__).parent.parent; DROP = ('folders', 'ref', 'tune', 'key_to_key_db', 'octave_off', 'keys', 'shift', 'flat_velocity')
A = json.loads((R / 'docs/prints.json').read_text()); D = [{k: v for k, v in s.items() if k not in DROP} for s in crate.shelf().values() if s['id'] in A]; (R / 'docs/data.json').write_text(json.dumps(D, ensure_ascii=False, separators=(',', ':'))); (R / 'docs/scenes.json').write_text((R / 'earshot/data/scenes.json').read_text()); print(len(D), '件进了网页')
if '--ear' in sys.argv or not (R / 'docs/ear.json').exists():
    S = json.loads((R / 'examples/rain-after-work.json').read_text()); E = {}
    for k, db in (('good', None), ('bad', 9)):
        if db is not None: S['parts']['bass']['db'] = db
        w = f'/tmp/_{k}.wav'; x = perform(S, w); subprocess.run([ear.ffmpeg(), '-v', 'error', '-y', '-i', w, '-c:a', 'libmp3lame', '-b:a', '128k', str(R / f'docs/clips/_{k}.mp3')], check=True)
        Q = ear.listen(w, w.replace('.wav', '.notes.json')); Q['file'] = 'rain-after-work.wav'; E[k] = dict(seconds=Q['seconds'], notes=[[a, p, b, v] for a, p, b, v in Q['notes']], chords=Q['chords'], loudness=Q['loudness_per_second'], report=ear.report(Q), print=prints(x, T=200, F=26) if k == 'good' else None); print(E[k]['report'])
    (R / 'docs/ear.json').write_text(json.dumps(E, ensure_ascii=False, separators=(',', ':')))
