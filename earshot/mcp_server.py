"""给没有命令行的聊天窗口用：把乐器架子、演奏器、耳朵接成 MCP。只包一层，干活的还是原来那几个文件。
MCP front door for chat apps without a shell. A thin wrapper: all the work is done by the same modules as the CLI."""
import functools, inspect, json, math, os, re, shutil, subprocess, sys, tempfile, threading, time
from contextlib import contextmanager
from itertools import count
from pathlib import Path
import anyio
try: from mcp.server.mcpserver import Image, MCPServer as Server; from mcp.server.mcpserver.exceptions import ToolError            # mcp 2.x
except ImportError: from mcp.server.fastmcp import FastMCP as Server, Image; from mcp.server.fastmcp.exceptions import ToolError    # mcp 1.x
from . import crate
from .validation import validate
OUT = Path(os.environ.get('EARSHOT_OUT', '~/Music/earshot')).expanduser()
MAX_SECONDS = float(os.environ.get('EARSHOT_MAX_SECONDS', '600'))
if not math.isfinite(MAX_SECONDS) or MAX_SECONDS <= 0:
    raise ValueError('EARSHOT_MAX_SECONDS: expected a positive finite number')
WAIT = 40
JOBS = {}
PULL_LOCK = threading.Lock()
mcp = Server('earshot', instructions='''You can write notes but you cannot hear them. Real recorded instruments and a way to check the result.
Loop: scene (a recipe) -> find_instruments / instrument (true ranges, silent keys, pitfalls) -> download -> play -> read the report it returns -> fix and play again.
Stop when melody heard >= 90 %, melody in front on a phone >= 80 % and there is no warning, then ask the person to listen: the numbers say the notes are audible, not that the music is good.
Give the person the file path. Instruments under CC BY need their `credit` line in the finished work.
Balance: one lead at a time (`role: lead` for wind, brass, bowed; `role: melody` for plucked and struck). Relative to the lead: chords -4 to -7 dB, bass -12, brushes -13 to -15. Leave space, vary velocity 0.35-0.85. Unpitched percussion is not counted by the ear: do not turn it up because of the report.''')
def tool(f):                                         # 出了错要把原因说给模型听；底下的代码想退出，也不能把整个服务带走
    @functools.wraps(f)
    async def g(*a, **k):
        try: return await f(*a, **k) if inspect.iscoroutinefunction(f) else f(*a, **k)
        except ToolError: raise
        except (Exception, SystemExit) as e: raise ToolError(f'{type(e).__name__}: {e}') from e
    return mcp.tool()(g)
def have(id):
    try: return bool(crate.path(id))
    except FileNotFoundError: return False
def need(ids):                                       # 同一个仓库、同样的文件夹只算一次
    S = {i: crate.shelf()[i] for i in ids if not have(i)}; return {(s['repo'], tuple(s['folders'])): s.get('mb', 0) for s in S.values()}, list(S)
def check(ids):
    if not ids:
        raise ToolError('至少选一件乐器 / select at least one instrument')
    bad = [i for i in ids if i not in crate.shelf()]
    if bad: raise ToolError(f"没有这件乐器 / unknown instrument: {', '.join(bad)}. Use find_instruments.")
@tool
def find_instruments(text: str = '', family: str = '') -> str:
    """Search the shelf by scene, name or family (e.g. "rain", "雨", "sax"). Empty text lists everything. One instrument per line: id, name, range (MIDI), download size, installed or not, what it is good for."""
    L = crate.find(text, family or None)
    if not L: return 'Nothing matches. Families: ' + ', '.join(sorted({s['family'] for s in crate.shelf().values()}))
    return '\n'.join(f"{s['id']} | {s['zh']} {s['en']} | {s['family']} | {'-'.join(map(str, s['range'])) if s.get('range') else '?'} | {s.get('mb', '?')} MB{', installed' if have(s['id']) else ''} | {s['scene']} / {s['scene_en']}" for s in L)
@tool
def scene(text: str = '') -> str:
    """Get a ready recipe for a mood or place ("rainy night", "雨"): who leads, who supports, tempo, where to leave space. Empty text returns all recipes."""
    return json.dumps(crate.scene(text), ensure_ascii=False) if crate.scene(text) else 'No recipe for that. Try find_instruments, or an empty text to see all recipes.'
@tool
def instrument(id: str) -> str:
    """Everything known about one instrument: true range, silent keys, tuning, drum key map, pitfalls, licence and the credit line to use."""
    check([id]); return json.dumps({**crate.shelf()[id], 'installed': have(id)}, ensure_ascii=False)
def _pull(ids, job):
    try:
        # 同一仓库可能包含多件乐器，不能并发修改 git 的索引。
        with PULL_LOCK:
            crate.get(*ids, log=job['log'].append)
    except (Exception, SystemExit) as e:
        job['error'] = str(e)
    finally:
        job['done'] = True
@tool
async def download(ids: list[str], approved_mb: float = 0) -> str:
    """Download instruments from their original authors. Sizes run from 1 MB to 1.7 GB, so nothing is fetched until approved_mb covers the total: call once without it to get the total, tell the person, and pass the number after they agree. Long downloads keep running in the background; call again with the same arguments to check."""
    if not math.isfinite(approved_mb) or approved_mb < 0:
        raise ToolError('approved_mb: expected a finite non-negative number')
    ids = list(dict.fromkeys(ids))
    check(ids); N, L = need(ids); mb = math.ceil(sum(N.values())); key = ','.join(sorted(ids)); job = JOBS.get(key)
    if not L: JOBS.pop(key, None); return '都装好了 / all installed: ' + ', '.join(ids)
    if not job or job.get('error'):
        if approved_mb < mb: return f"还没下载。要先问过人：{', '.join(L)} 一共约 {mb:.0f} MB，存到 {crate.HOME}。\nNot downloaded yet. Ask the person first: about {mb:.0f} MB into {crate.HOME}. Then call again with approved_mb={mb:.0f}."
        if not shutil.which('git'): raise ToolError('这台电脑没有 git，下载靠它 / git is required for downloads: https://git-scm.com')
        job = JOBS[key] = dict(log=[], done=False, start=time.time()); threading.Thread(target=_pull, args=(L, job), daemon=True).start()
    t = time.time()
    while not job['done'] and time.time() - t < WAIT: await anyio.sleep(.5)
    if job.get('error'): raise ToolError(f"没下成 / failed: {job['error']}\nCall again to retry.")
    if not job['done']: return f"还在下，已经 {time.time() - job['start']:.0f} 秒，约 {mb:.0f} MB。过一会儿用同样的参数再问一次。\nStill downloading. Call again with the same arguments."
    JOBS.pop(key, None); return '\n'.join(job['log'])
async def warming():                                 # 加载没完就先回一句，别让聊天软件干等到超时；也免得两个线程抢着加载同一批包
    t = time.time()
    while WARM.is_alive() and time.time() - t < WAIT: await anyio.sleep(.2)
    if WARM.is_alive():
        import traceback
        frame = sys._current_frames().get(WARM.ident)
        if frame:
            stack = traceback.extract_stack(frame)
            print('earshot warmup timeout:', ' -> '.join(
                f'{Path(row.filename).name}:{row.lineno} {row.name}' for row in stack[-10:]), file=sys.stderr)
        return ['还在加载演奏和听音要用的包，刚装好时会慢。用同样的参数再叫一次。\nStill loading libraries (slow right after install). Call again with the same arguments.']
@contextmanager
def _output(name, suffixes):
    """同名调用先独占整组文件名，成功后才把临时文件移到输出目录。"""
    OUT.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[\\/:*?"<>|.\s\x00-\x1f]+', '-', name).strip('-')[:80] or 'piece'
    if re.fullmatch(r'(?i:con|prn|aux|nul|com[1-9]|lpt[1-9])', name):
        name = '_' + name
    for index in count(1):
        stem = OUT / (name if index == 1 else f'{name}-{index}')
        lock = stem.with_suffix('.earshot.lock')
        try:
            lock.touch(exist_ok=False)
        except FileExistsError:
            continue
        try:
            if any(os.path.lexists(stem.with_suffix(ext)) for ext in suffixes):
                continue
            with tempfile.TemporaryDirectory(dir=OUT) as folder:
                temp = Path(folder) / stem.name
                yield temp
                for ext in suffixes:
                    temp.with_suffix(ext).rename(stem.with_suffix(ext))
            return
        finally:
            lock.unlink(missing_ok=True)


def _hear(audio, against, png, score_bpm=None):
    from . import ear
    report = ear.report(ear.listen(str(audio), against, str(png)))
    if score_bpm is not None:
        report = f'原谱 / score: {score_bpm} BPM（下方为音频实测 / audio estimate below）\n' + report
    return report
def _open(f):
    if sys.platform == 'win32': os.startfile(f)
    else: subprocess.Popen(['open' if sys.platform == 'darwin' else 'xdg-open', str(f)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
@tool
async def play(score: dict, name: str = 'piece', open_player: bool = False, diagnose: bool = False) -> list:
    """Render a score with real instruments, then listen to the result. Returns the file path, a listening report and a piano-roll picture (grey = heard, green ring = your note was heard, red ring = it was lost).
    Score: {"bpm": 76, "swing": 0.5, "room": 1.5, "parts": {"tune": {"instrument": "sax-alto", "role": "lead", "db": 0, "pan": 0, "reverb": 0.3, "notes": [[0, "B4", 1.5, 0.7], [1.5, "D5", 0.5, 0.6]]}, "keys": {"instrument": "rhodes", "db": -6, "pedal": [[0, 4]], "notes": [[0, ["G3", "B3", "D4"], 4, 0.45]]}}}
    Each note is [beat, pitch, length in beats, velocity 0-1]; pitch is what should sound ("F#4" or MIDI 66), a list of pitches is a chord. role "lead" adds scoops, slurs and late vibrato (wind, brass, bowed); "melody" for plucked and struck tunes. db is loudness by ear relative to the lead. Optional per part: tone (low-pass Hz), roll, scoop, vibrato, cc.
    Set diagnose=true to compare missed notes against their isolated parts from the same render. Solo evidence never adds to the mix score. This uses temporary disk space and extra listening time.
    open_player opens the result in the person's default player; use it only if they want to hear it now."""
    ids = validate(score, allow_sfz=False, max_seconds=MAX_SECONDS)
    N, L = need(ids)
    if L:
        raise ToolError(f"还缺乐器 / not installed: {', '.join(L)} (about {sum(N.values()):.0f} MB). Ask the person, then use download.")
    w = await warming()
    if w: return w
    def work():
        from .score import perform
        with _output(name, ('.notes.json', '.json', '.png', '.wav')) as stem:
            wav = stem.with_suffix('.wav')
            if diagnose:
                from . import diagnosis, ear
                mix, rows = diagnosis.play(score, wav, png=stem.with_suffix('.png'))
                report = f'原谱 / score: {score["bpm"]} BPM（下方为音频实测 / audio estimate below）\n'
                report += ear.report(mix) + '\n\n' + diagnosis.report(rows)
            else:
                perform(score, wav, log=lambda *_: None)
                report = _hear(wav, stem.with_suffix('.notes.json'), stem.with_suffix('.png'), score['bpm'])
            stem.with_suffix('.json').write_text(json.dumps(score, ensure_ascii=False), encoding='utf-8')
        g = OUT / wav.name
        if open_player:
            _open(g)
        credit = sorted({crate.shelf()[i]['credit'] for i in ids if 'BY' in crate.shelf()[i]['license']})
        return [f"{g}\n\n{report}" + (f"\n\n要署名 / credit: {'; '.join(credit)}" if credit else ''), Image(path=str(g.with_suffix('.png')))]
    return await anyio.to_thread.run_sync(work)
@tool
async def hear(audio: str, against: str = '') -> list:
    """Listen to any audio or video file on this computer: notes, tempo, key, chords, loudness per second, warnings, and a piano-roll picture. `against` is an optional .notes.json written by play, to check note by note."""
    f = Path(audio).expanduser()
    if not f.is_file(): raise ToolError(f'没有这个文件 / no such file: {f}')
    w = await warming()
    if w: return w
    def work():
        with _output(f.stem, ('.png',)) as stem:
            png = stem.with_suffix('.png')
            report = _hear(f, Path(against).expanduser() if against else None, png)
        return [report, Image(path=str(OUT / png.name))]
    return await anyio.to_thread.run_sync(work)
def _warm():                                         # 演奏和听音的大包头一回加载很慢，服务先应声，这里在后台热着
    try: from . import ear, score
    except (Exception, SystemExit): pass
WARM = threading.Thread(target=_warm, daemon=True)
def run():
    # Windows 的 NumPy、SciPy 原生扩展在后台线程导入时可能卡住。
    if sys.platform == 'win32':
        _warm()
        import onnxruntime, pysfizz
    else:
        WARM.start()
    mcp.run()
if __name__ == '__main__': run()
