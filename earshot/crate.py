"""乐器架子：查目录、按需从原作者的仓库下载。这个库自己不带任何录音。
The shelf: look instruments up, download them from their original authors on demand. No samples are bundled here."""
import json, os, re, subprocess, sys, time
from functools import lru_cache
from pathlib import Path
HOME = Path(os.environ.get('EARSHOT_HOME', '~/.earshot/samples')).expanduser()
def _data(name): return json.loads((Path(__file__).parent / 'data' / name).read_text(encoding='utf-8'))
@lru_cache(None)
def shelf():
    """所有乐器：{id: {...}}，手写的说明和量出来的数据合在一起。"""
    m = _data('measured.json'); return {s['id']: {**s, **m.get(s['id'], {})} for s in _data('shelf.json')}
def find(text='', family=None):
    """按场景、名字、种类找：find('雨')、find('night')、find(family='winds')"""
    t = text.lower(); return [s for s in shelf().values() if (not family or s['family'] == family) and t in ' '.join(str(s.get(k, '')) for k in ('id', 'zh', 'en', 'scene', 'scene_en', 'note', 'note_en')).lower()]
def scene(text=''):
    """按场景要一份配方：谁领唱、谁垫底、多快、哪儿该空着。"""
    t = text.lower().strip(); return [c for c in _data('scenes.json') if not t or t in c['words'].split() or t in c['zh'] or t in c['en'].lower() or any(len(w) > 1 and w in t for w in c['words'].split())]
def path(id):
    """这件乐器的 .sfz 在哪；没装就报错并告诉你怎么装。"""
    if id not in shelf():
        raise ValueError(f'未知乐器 / unknown instrument: {id}. Use earshot list.')
    s = shelf()[id]; f = HOME / '_tuned' / f'{id}.sfz' if s.get('tune') or s.get('moved') else HOME / s['repo'].split('/')[1] / s['sfz']
    if not f.is_file() or not all((HOME / s['repo'].split('/')[1] / x).is_dir() for x in s['folders']): raise FileNotFoundError(f'{id} 还没装。运行 / run:  earshot get {id}')
    return str(f)
def _git(args, cwd=None, tries=6):
    for i in range(tries):
        r = subprocess.run(['git', '-c', 'http.version=HTTP/1.1', '-c', 'http.lowSpeedLimit=1000', '-c', 'http.lowSpeedTime=30', *args], cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors='replace')
        if r.returncode == 0: return
        time.sleep(2 * i)
    raise RuntimeError(r.stderr.strip()[-400:])
def get(*ids, log=print):
    """装乐器。大库只取要用的那几个文件夹。"""
    if not ids:
        raise ValueError('至少提供一个乐器 / expected at least one instrument id')
    for id in ids:
        if id not in shelf():
            raise ValueError(f'未知乐器 / unknown instrument: {id}. Use earshot list.')
    HOME.mkdir(parents=True, exist_ok=True)
    for id in dict.fromkeys(ids):
        s = shelf()[id]; name = s['repo'].split('/')[1]; d = HOME / name; dirs = [x for x in s['folders'] if x]; url = f"https://github.com/{s['repo']}"
        have = (d / s['sfz']).is_file() and all((d / x).is_dir() for x in dirs)
        if not have:
            log(f"{id}：从 {url} 下载 …")
            if not d.exists():
                b = ['-b', s['ref']] if s['ref'] else []
                _git(['clone', '-q', '--depth', '1', *b, *(['--filter=blob:none', '--sparse'] if dirs else []), url, str(d)])
            if dirs: _git(['sparse-checkout', 'add', *dirs], cwd=d)      # 锥形模式会自动带上同级的 .sfz；别把上一层文件夹加进来，那会连两个 G 的钢琴一起拖下来
        if s.get('tune') or s.get('moved'): _repair(s, d)
        path(id)
        log(f"{id}：好了　许可 {s['license']}　署名 {s['credit']}")
def _repair(s, d):                                   # 逐键校音、改正放错的路径：写成一份新的映射，原文件不动
    src = d / s['sfz']; base = os.path.relpath(src.parent, HOME / '_tuned'); out = []
    a, b = s.get('moved', ('', ''))
    for line in src.read_text(encoding='utf-8-sig').splitlines():
        m = re.match(r'sample=(.*[/_])([A-G]#?-?\d)(_.*)', line)
        out += [f'sample={base}/{m[1].replace(a, b, 1) if a else m[1]}{m[2]}{m[3]}', f"tune={-s.get('tune', {}).get(m[2], 0)}"] if m else [line]
    (HOME / '_tuned').mkdir(exist_ok=True); (HOME / '_tuned' / f"{s['id']}.sfz").write_text('\n'.join(out) + '\n', encoding='utf-8')
