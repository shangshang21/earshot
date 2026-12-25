import argparse, json, subprocess, sys, tempfile
from pathlib import Path


def _check_mcp():
    from . import crate, ear, mcp_server
    from .transcribe import _run
    from PIL import Image
    from pysfizz import _sfizz
    import numpy as np

    for command, option in [('git', '--version'), (ear.ffmpeg(), '-version')]:
        try:
            subprocess.run([command, option], check=True, stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f'{command}: 无法运行 / cannot run: {exc}') from exc
    for directory in (crate.HOME, mcp_server.OUT):
        directory.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=directory):
            pass
    _sfizz.Synth(44100, 64)
    Image.new('RGB', (1, 1))
    _run(np.zeros(22050, np.float32))
    print(f'样本 / samples: {crate.HOME}\n输出 / output: {mcp_server.OUT}')
    print('好了，可以接到聊天软件里了 / ready')


def main():
    ap = argparse.ArgumentParser(prog='earshot', description='给听不见的模型用的一箱真乐器，和一只耳朵 / real instruments and an ear for models that cannot hear'); sp = ap.add_subparsers(dest='c', required=True)
    a = sp.add_parser('list', help='列出乐器，可以按场景找：earshot list 雨'); a.add_argument('text', nargs='?', default=''); a.add_argument('--family'); a.add_argument('--json', action='store_true')
    a = sp.add_parser('scene', help='按场景要一份配方：earshot scene 雨'); a.add_argument('text', nargs='?', default=''); a.add_argument('--json', action='store_true')
    a = sp.add_parser('info', help='一件乐器的全部说明'); a.add_argument('id')
    a = sp.add_parser('get', help='下载乐器：earshot get rhodes sax-alto'); a.add_argument('ids', nargs='+')
    a = sp.add_parser('check', help='离线验谱，列出需要的乐器 / validate a score offline'); a.add_argument('score')
    a = sp.add_parser('play', help='弹一份 JSON 谱子'); a.add_argument('score'); a.add_argument('-o', default='out.wav'); a.add_argument('--get', action='store_true', help='缺的乐器自动下载')
    mode = a.add_mutually_exclusive_group()
    mode.add_argument('--part', help='按声部名独奏，保留原时间轴 / solo a named part on the original timeline')
    mode.add_argument('--diagnose', action='store_true', help='复听混音漏音的声部 / compare missed notes against solo parts')
    a.add_argument('--json', action='store_true', help='与 --diagnose 一起输出 JSON / JSON report with --diagnose')
    a = sp.add_parser('hear', help='听一段音频或视频，拆成音、和弦、速度、响度'); a.add_argument('audio'); a.add_argument('--against', metavar='谱子.json'); a.add_argument('--png'); a.add_argument('--midi'); a.add_argument('--json', action='store_true'); a.add_argument('--stems', metavar='文件夹')
    a = sp.add_parser('mcp', help='给聊天软件用的 MCP 服务，由软件自己启动 / MCP server over stdio'); a.add_argument('--check', action='store_true', help='只检查：把要用的包都加载一遍就退出 / load everything once and exit')
    A = ap.parse_args()
    try:
        _run_command(A)
    except (OSError, ValueError, RuntimeError, ImportError, subprocess.SubprocessError) as exc:
        ap.exit(1, f'earshot: {exc}\n')


def _run_command(A):
    from .crate import find, get, scene, shelf
    if A.c == 'list':
        L = find(A.text, A.family)
        if A.json: print(json.dumps(L, ensure_ascii=False)); return
        for s in L: r = s.get('range'); print(f"{s['id']:18}{s['zh']}　{s['en']}　{str(r[0]) + '–' + str(r[1]) if r else ''}　{s['scene']}")
    elif A.c == 'scene':
        C = scene(A.text)
        if A.json: print(json.dumps(C, ensure_ascii=False)); return
        for c in C: print(f"{c['zh']} / {c['en']}　每分钟 {c['bpm'][0]}–{c['bpm'][1]} 拍\n  乐器：{'，'.join(shelf()[i]['zh'] + ' ' + i for i in c['cast'])}\n  {c['how']}\n  {c['how_en']}")
        if not C: print('没有现成的配方，试试 earshot list ' + A.text)
    elif A.c == 'mcp':
        try:
            from .mcp_server import run
        except ImportError as exc:
            raise ImportError(f'请安装 / install: pip install ".[mcp]" ({exc})') from exc
        if A.check:
            _check_mcp()
            return
        run()
    elif A.c == 'info':
        if A.id not in shelf():
            raise ValueError(f'未知乐器 / unknown instrument: {A.id}. Use earshot list.')
        print(json.dumps(shelf()[A.id], ensure_ascii=False, indent=1))
    elif A.c == 'get': get(*A.ids)
    elif A.c == 'check':
        from .validation import validate
        ids = validate(A.score)
        print('谱子通过 / score OK: ' + (', '.join(ids) or 'SFZ'))
    elif A.c == 'play':
        if A.json and not A.diagnose:
            raise ValueError('--json requires --diagnose')
        if A.diagnose:
            from . import diagnosis, ear
            mix, rows = diagnosis.play(A.score, A.o, download=A.get,
                                       log=lambda message: print(message, file=sys.stderr))
            if A.json:
                print(json.dumps({'mix': mix, 'diagnosis': rows}, ensure_ascii=False))
            else:
                print(A.o, ear.report(mix), diagnosis.report(rows), sep='\n')
            return
        from .score import perform
        perform(A.score, A.o, download=A.get, part=A.part)
        print(A.o)
    else:
        from . import ear
        if not Path(A.audio).is_file():
            raise FileNotFoundError(f'没有这个文件 / no such file: {A.audio}')
        inputs = [Path(p).resolve() for p in (A.audio, A.against) if p]
        outputs = [Path(p).resolve() for p in (A.png, A.midi) if p]
        if len(set(outputs)) != len(outputs) or set(inputs).intersection(outputs):
            raise ValueError('输入和输出请用不同文件名 / use distinct input and output paths')
        if A.png is not None and Path(A.png).suffix.lower() != '.png':
            raise ValueError('--png: expected a .png output')
        if A.midi is not None and not A.midi.strip():
            raise ValueError('--midi: expected an output path')
        if A.stems: ear.stems(A.audio, A.stems)
        R = ear.listen(A.audio, A.against, A.png, A.midi); print(json.dumps(R, ensure_ascii=False) if A.json else ear.report(R))
if __name__ == '__main__': main()
