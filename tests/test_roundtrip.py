"""Optional integration checks. Use installed samples only, never download in tests."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from earshot import crate, ear
from earshot.score import perform


def installed(name):
    try:
        return bool(crate.path(name))
    except FileNotFoundError:
        return False


def dotted_study(bpm=88):
    """16 bars. Dotted eighth notes compete with a quieter two-beat bass."""
    tune = [74, 78, 76, 81, 79, 83, 78]
    chords = [[54, 57, 62], [55, 59, 62], [52, 55, 59], [52, 57, 61]]
    roots = [38, 43, 40, 45]
    return dict(bpm=bpm, parts={
        'melody': dict(instrument='piano', role='melody',
                       notes=[[i * .75, tune[i % 7], .6375, .72] for i in range(85)]),
        'harmony': dict(instrument='piano', db=-12,
                        notes=[[i * 4, chords[i % 4], 3.6, .48] for i in range(16)]),
        'bass': dict(instrument='piano', db=-18,
                     notes=[[i * 2, roots[i // 2 % 4], 1.65, .55] for i in range(32)]),
    })


class RoundTrip(unittest.TestCase):
    @unittest.skipUnless(installed('piano'), 'piano samples not installed')
    def test_dotted_piano(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = Path(folder) / 'dotted.wav'
            perform(dotted_study(), wav, log=lambda *_: None)
            score = json.loads(wav.with_suffix('.notes.json').read_text())
            # Deliberately absent notes. Include them in the same pass as real ones.
            wrong = [[i * 4 * 60 / 88, 58, 2, 'absent'] for i in range(16)]
            r = ear.listen(wav, score + wrong)
            self.assertAlmostEqual(r['tempo'], 88, delta=1)
            self.assertGreaterEqual(r['heard']['harmony'][0], 44)
            self.assertGreaterEqual(r['heard']['melody'][0], 80)
            self.assertLessEqual(r['stereo_hits'].get('absent', 0), 1)


class MCPTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        try:
            from mcp import ClientSession, StdioServerParameters, stdio_client
        except ImportError:
            self.skipTest('MCP not installed')
        score = dict(bpm=88, parts={'melody': dict(
            instrument='kalimba', role='melody',
            notes=[[i, 65 + i % 4, .7, .7] for i in range(12)])})
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, EARSHOT_OUT=folder, EARSHOT_HOME=str(crate.HOME),
                       EARSHOT_MAX_SECONDS='600')
            server = StdioServerParameters(command=sys.executable, args=['-m', 'earshot', 'mcp'], env=env)
            async with stdio_client(server) as (reader, writer):
                async with ClientSession(reader, writer) as client:
                    await client.initialize()
                    tools = await client.list_tools()
                    self.assertEqual({'play', 'hear', 'scene', 'find_instruments', 'instrument', 'download'},
                                     {tool.name for tool in tools.tools})
                    errors = [
                        ('download', {'ids': []}, 'select at least one'),
                        ('download', {'ids': ['kalimba'], 'approved_mb': -1}, 'approved_mb'),
                        ('instrument', {'id': 'absent'}, 'absent'),
                        ('play', {'score': {**score, 'bpm': 0}}, 'bpm'),
                        ('play', {'score': {**score, 'seconds': 900}}, 'seconds'),
                        ('play', {'score': score, 'diagnose': 'invalid'}, 'diagnose'),
                        ('hear', {'audio': str(Path(folder) / 'missing.wav')}, 'missing.wav'),
                    ]
                    for name, args, detail in errors:
                        with self.subTest(name=name, args=args):
                            result = await client.call_tool(name, args)
                            self.assertTrue(result.model_dump(by_alias=True).get('isError'))
                            self.assertIn(detail, result.content[0].text)
                    self.assertFalse(list(Path(folder).iterdir()))
                    info = await client.call_tool('instrument', {'id': 'kalimba'})
                    self.assertIn('kalimba', info.content[0].text)
                    if not installed('kalimba'):
                        result = await client.call_tool('play', {'name': 'test', 'score': score, 'diagnose': True})
                        self.assertTrue(result.model_dump(by_alias=True).get('isError'))
                        self.assertIn('kalimba', result.content[0].text)
                        clip = Path(__file__).resolve().parents[1] / 'docs' / 'clips' / 'kalimba.mp3'
                        result = await client.call_tool('hear', {'audio': str(clip)})
                        self.assertFalse(result.model_dump(by_alias=True).get('isError'), str(result.content[0])[:200])
                        self.assertIn(clip.name, result.content[0].text)
                        self.assertEqual(result.content[1].type, 'image')
                        return
                    played = await client.call_tool('play', {'name': 'test', 'score': score})
                    self.assertFalse(played.model_dump(by_alias=True).get("isError"), str(played.content[0])[:200])
                    self.assertIn('88 BPM', played.content[0].text)
                    self.assertEqual(played.content[1].type, 'image')
                    wav = Path(folder) / 'test.wav'
                    self.assertEqual(json.loads(wav.with_suffix('.json').read_text(encoding='utf-8')), score)
                    png = wav.with_suffix('.png')
                    image = png.read_bytes()
                    result = await client.call_tool('hear', {
                        'audio': str(wav), 'against': str(wav.with_suffix('.notes.json'))})
                    self.assertFalse(result.model_dump(by_alias=True).get("isError"), str(result.content[0])[:200])
                    self.assertIn('melody', result.content[0].text)
                    self.assertEqual(result.content[1].type, 'image')
                    self.assertEqual(png.read_bytes(), image)
                    self.assertTrue((Path(folder) / 'test-2.png').is_file())
                    reviewed = await client.call_tool('play', {'name': 'test', 'score': score, 'diagnose': True})
                    self.assertFalse(reviewed.model_dump(by_alias=True).get('isError'), str(reviewed.content[0])[:200])
                    self.assertIn('声部复听', reviewed.content[0].text)
                    self.assertEqual(reviewed.content[1].type, 'image')
                    self.assertTrue((Path(folder) / 'test-3.wav').is_file())
                    self.assertEqual(png.read_bytes(), image)
