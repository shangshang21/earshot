"""Offline score, CLI and MCP checks. No sample downloads."""
import io
import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import numpy as np

from earshot import crate
from earshot.__main__ import main
from earshot.band import Band, master, pitch, ride
from earshot.score import perform, validate

try:
    import mcp
except ImportError:
    mcp = None


def score():
    return {'bpm': 90, 'parts': {'tune': {'instrument': 'kalimba', 'notes': [[0, 'C4', 1]]}}}


class ScoreTests(unittest.TestCase):
    def test_examples(self):
        examples = Path(__file__).resolve().parents[1] / 'examples'
        for path in examples.glob('*.json'):
            with self.subTest(path=path):
                self.assertTrue(validate(path))
        self.assertEqual(pitch('Bb3'), 58)
        self.assertEqual(pitch('F#4'), 66)

    def test_invalid_fields(self):
        for field, value in [('bpm', 0), ('bpm', True), ('bpm', float('nan')), ('seed', -1),
                             ('swing', 1), ('seconds', .1), ('seconds', float('inf')),
                             ('room', -1), ('parts', []), ('parts', {})]:
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, field):
                validate({**score(), field: value})
        for field, value in [('instrument', 'absent'), ('notes', None), ('role', 2),
                             ('tone', 22050), ('pan', -2), ('reverb', 1.1), ('cc', {'128': 0}),
                             ('cc', {'1': -1}), ('pedal', [[1, 0]]), ('roll', -1)]:
            s = score()
            s['parts']['tune'][field] = value
            with self.subTest(field=field, value=value), self.assertRaisesRegex(ValueError, f'parts.tune.{field}'):
                validate(s)
        for note in [[], [0, 'C4'], [0, 'C4', 1, 1, 1], [-1, 60, 1], [0, 60, 0], [0, 60, 1, 1.1],
                     [0, [], 1], [0, [60, 'H4'], 1], [0, True, 1], [0, 60.3, 1], [0, 128, 1],
                     [0, 'C4\n', 1], [0, 0, 1]]:
            s = score()
            s['parts']['tune']['notes'].append(note)
            with self.subTest(note=note), self.assertRaisesRegex(ValueError, r'parts.tune.notes\[1\]'):
                validate(s)

    def test_preflight_before_download(self):
        s = score()
        s['parts']['guitar'] = {'instrument': 'guitar', 'notes': [[0, [60, 90], 1]]}
        with patch.object(crate, 'get') as get, self.assertRaisesRegex(ValueError, r'notes\[0\]\[1\]\[1\]'):
            perform(s, download=True)
        get.assert_not_called()
        s['parts']['guitar'].update(role='lead', notes=[[0, [60, 64], 1]])
        with self.assertRaisesRegex(ValueError, 'lead'):
            validate(s)
        with patch.object(crate, '_git') as git, self.assertRaisesRegex(ValueError, 'absent'):
            crate.get('kalimba', 'absent')
        git.assert_not_called()

    def test_empty_parts_and_length(self):
        s = score()
        s['parts']['rest'] = {'instrument': 'piano', 'notes': []}
        self.assertEqual(validate(s), ['kalimba'])
        s['parts']['tune']['notes'] = []
        with self.assertRaisesRegex(ValueError, 'no notes'):
            validate(s)
        s = score()
        s['seconds'] = 900
        self.assertEqual(validate(s), ['kalimba'])
        with self.assertRaisesRegex(ValueError, 'seconds'):
            validate(s, max_seconds=600)

    def test_local_sfz(self):
        with tempfile.TemporaryDirectory() as folder:
            sfz = Path(folder) / 'local.sfz'
            sfz.touch()
            s = score()
            s['parts']['tune']['instrument'] = str(sfz)
            self.assertEqual(validate(s), [])
            with self.assertRaisesRegex(ValueError, 'instrument'):
                validate(s, allow_sfz=False)

    def test_solo_download_and_timeline(self):
        s = score()
        s['parts']['other'] = {'instrument': 'piano', 'notes': [[1, 62, 2]]}
        x = np.zeros((5 * 44100, 2))
        x[500:1000] = .1
        with patch.object(crate, 'get') as get, patch.object(crate, 'path', return_value='mock.sfz'), \
                patch.object(Band, 'render', return_value=x) as render:
            with self.assertRaisesRegex(ValueError, 'missing'):
                perform(s, part='absent', download=True)
            get.assert_not_called()
            solo = perform(s, part='tune', download=True, log=lambda *_: None)
            get.assert_called_once_with('kalimba', log=unittest.mock.ANY)
            render.assert_called_once_with('tune')
            self.assertEqual(len(solo), 4 * 44100)

    def test_render_edges(self):
        x = np.zeros((44100, 2))
        self.assertIs(ride(x, [(0, 60, .0001, .7)]), x)
        with self.assertRaisesRegex(ValueError, 'silent'):
            master(x)
        with patch.object(Band, 'render', return_value=x):
            with tempfile.TemporaryDirectory() as folder:
                sfz = Path(folder) / 'test.sfz'
                sfz.touch()
                s = score()
                s.update(room=0)
                s['parts']['tune'].update(instrument=str(sfz))
                with self.assertRaisesRegex(ValueError, 'tune'):
                    perform(s)
                x[500:1000] = .1
                self.assertTrue(np.isfinite(perform(s, log=lambda *_: None)).all())

    def test_cli_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'bad.json'
            source.write_text(json.dumps({**score(), 'bpm': 0}), encoding='utf-8')
            cases = [
                (['play', str(source), '--get'], 'bpm'),
                (['info', 'absent'], 'absent'),
                (['hear', str(source), '--png', str(source)], 'distinct'),
                (['check', str(source)], 'bpm'),
            ]
            for args, field in cases:
                with self.subTest(args=args), patch('sys.argv', ['earshot', *args]), \
                        patch.object(crate, 'get') as get, redirect_stderr(io.StringIO()) as err:
                    with self.assertRaises(SystemExit) as exit_status:
                        main()
                    self.assertEqual(exit_status.exception.code, 1)
                    self.assertIn(field, err.getvalue())
                    self.assertNotIn('Traceback', err.getvalue())
                    get.assert_not_called()


@unittest.skipUnless(mcp, 'MCP not installed')
class MCPOutputTests(unittest.TestCase):
    def test_same_name_and_cleanup(self):
        from earshot import mcp_server
        with tempfile.TemporaryDirectory() as folder, patch.object(mcp_server, 'OUT', Path(folder)):
            out = Path(folder)
            (out / 'piece.png').write_bytes(b'keep')
            barrier = Barrier(2)
            suffixes = ('.json', '.notes.json', '.png', '.wav')

            def render(index):
                with mcp_server._output('piece', suffixes) as stem:
                    barrier.wait(timeout=5)
                    for ext in suffixes:
                        stem.with_suffix(ext).write_bytes(bytes([index]))
                return stem.name

            with ThreadPoolExecutor(2) as pool:
                names = list(pool.map(render, [1, 2]))
            self.assertEqual(set(names), {'piece-2', 'piece-3'})
            for index, name in enumerate(names, 1):
                for ext in suffixes:
                    self.assertEqual((out / (name + ext)).read_bytes(), bytes([index]))
            self.assertEqual((out / 'piece.png').read_bytes(), b'keep')
            with self.assertRaisesRegex(ValueError, 'failure'):
                with mcp_server._output('broken', suffixes) as stem:
                    stem.with_suffix('.wav').touch()
                    raise ValueError('failure')
            self.assertEqual(len(list(out.iterdir())), 9)

    def test_broken_ffmpeg(self):
        from earshot import mcp_server
        with tempfile.TemporaryDirectory() as folder, patch.object(mcp_server, 'OUT', Path(folder)), \
                patch.dict(os.environ, FFMPEG=str(Path(folder) / 'missing-ffmpeg')), \
                patch('sys.argv', ['earshot', 'mcp', '--check']), redirect_stderr(io.StringIO()) as err:
            with self.assertRaises(SystemExit) as exit_status:
                main()
            self.assertEqual(exit_status.exception.code, 1)
            self.assertIn('missing-ffmpeg', err.getvalue())
