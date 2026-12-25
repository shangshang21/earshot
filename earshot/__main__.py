import argparse, json, sys
from pathlib import Path
def main():
    ap = argparse.ArgumentParser(prog='earshot', description='给听不见的模型用的一箱真乐器，和一只耳朵 / real instruments and an ear for models that cannot hear'); sp = ap.add_subparsers(dest='c', required=True)
    a = sp.add_parser('list', help='列出乐器，可以按场景找：earshot list 雨'); a.add_argument('text', nargs='?', default=''); a.add_argument('--family'); a.add_argument('--json', action='store_true')
    a = sp.add_parser('scene', help='按场景要一份配方：earshot scene 雨'); a.add_argument('text', nargs='?', default=''); a.add_argument('--json', action='store_true')
    a = sp.add_parser('info', help='一件乐器的全部说明'); a.add_argument('id')
    a = sp.add_parser('get', help='下载乐器：earshot get rhodes sax-alto'); a.add_argument('ids', nargs='+')
    a = sp.add_parser('play', help='弹一份 JSON 谱子'); a.add_argument('score'); a.add_argument('-o', default='out.wav'); a.add_argument('--get', action='store_true', help='缺的乐器自动下载')
    a = sp.add_parser('hear', help='听一段音频或视频，拆成音、和弦、速度、响度'); a.add_argument('audio'); a.add_argument('--against', metavar='谱子.json'); a.add_argument('--png'); a.add_argument('--midi'); a.add_argument('--json', action='store_true'); a.add_argument('--stems', metavar='文件夹')
    a = sp.add_parser('mcp', help='给聊天软件用的 MCP 服务，由软件自己启动 / MCP server over stdio'); a.add_argument('--check', action='store_true', help='只检查：把要用的包都加载一遍就退出 / load everything once and exit')
    A = ap.parse_args(); from .crate import find, get, scene, shelf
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
        try: from .mcp_server import run
        except ImportError as e: raise SystemExit(f'还差一个包 / missing: pip install "mcp>=1.10"　（{e}）')
        if A.check:
            import shutil; from . import ear, score; ear.ffmpeg(); from .transcribe import _run; import numpy as np; _run(np.zeros(22050 * 3, np.float32))
            print('好了，可以接到聊天软件里了 / ready' if shutil.which('git') else '还差 git，下载乐器要用 / git is missing: https://git-scm.com'); return
        run()
    elif A.c == 'info': print(json.dumps(shelf()[A.id], ensure_ascii=False, indent=1))
    elif A.c == 'get': get(*A.ids)
    elif A.c == 'play':
        from .score import perform
        if A.get: get(*dict.fromkeys(p['instrument'] for p in json.loads(Path(A.score).read_text(encoding='utf-8'))['parts'].values() if not p['instrument'].endswith('.sfz')))
        perform(A.score, A.o); print(A.o)
    else:
        from . import ear
        if A.stems: ear.stems(A.audio, A.stems)
        R = ear.listen(A.audio, A.against, A.png, A.midi); print(json.dumps(R, ensure_ascii=False) if A.json else ear.report(R))
if __name__ == '__main__': main()
