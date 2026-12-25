"""Solo review checks. The offline fixtures never fetch samples."""
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import numpy as np

from earshot import crate, diagnosis, ear
from earshot.__main__ import main
from earshot.band import Band, SR
from earshot.score import perform


def score():
    return {'bpm': 90, 'room': 0, 'parts': {
        'front': {'instrument': 'kalimba', 'role': 'melody', 'notes': [[0, 65, 1]]},
        'back/2': {'instrument': 'kalimba', 'role': 'melody', 'notes': [[0, 65, 1]]},
        'kit': {'instrument': 'brush-kit', 'notes': [[0, 36, 1]]},
    }}


class DiagnosisTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.wav = self.folder / 'out.wav'
        self.reference = self.wav.with_suffix('.notes.json')
        self.source = self.folder / 'score.json'
        self.source.write_text(json.dumps(score()), encoding='utf-8')

    def test_identical_notes_and_roles(self):
        note = [0, 65, .6, 'melody']
        events = [(note, 'front'), (note, 'back/2'), ([0, 36, .6, 'kit*'], 'kit')]
        missed = [dict(index=i, note='F4', reason='unclear') for i in (0, 1)]
        stems = {'front': self.folder / 'a.npy', 'back/2': self.folder / 'b.npy'}
        for path in stems.values():
            np.save(path, np.ones((SR, 2)))
        with patch.object(ear, 'notes', side_effect=[[(0, .6, 65, .7)], []]):
            rows = diagnosis._compare(missed, events, stems)
        self.assertEqual([r['part'] for r in rows], ['front', 'back/2'])
        self.assertEqual([r['status'] for r in rows], ['solo_only', 'uncertain'])
        self.assertEqual(rows[0]['unison'], ['back/2'])
        self.assertEqual(rows[1]['unison'], ['front'])
        self.assertIn('kit', rows[0]['overlap'])
        self.assertIn('同音', diagnosis.report(rows))

    def test_real_render_path_and_no_misses(self):
        x = np.zeros((4 * SR, 2))
        x[500:1000] = .1
        plain = self.folder / 'plain.wav'
        with patch('earshot.band.path', return_value='mock.sfz'), \
                patch.object(Band, 'render', return_value=x), patch.object(ear, 'notes') as notes, \
                patch.object(ear, 'listen', return_value={'missed_notes': []}):
            perform(score(), plain, log=lambda *_: None)
            mix, rows = diagnosis.play(self.source, self.wav)
            notes.assert_not_called()
        self.assertEqual(mix, {'missed_notes': []})
        self.assertEqual(rows, [])
        self.assertEqual(plain.read_bytes(), self.wav.read_bytes())
        self.assertEqual(plain.with_suffix('.notes.json').read_bytes(), self.reference.read_bytes())
        self.assertEqual(len(list(self.folder.iterdir())), 5)

    def test_only_missed_part_is_analysed(self):
        x = np.zeros((4 * SR, 2))
        x[500:1000] = .1
        mix = {'heard': {'melody': [1, 2]}, 'missed_notes': [
            dict(index=0, note='F4', reason='weak')]}
        with patch('earshot.band.path', return_value='mock.sfz'), \
                patch.object(Band, 'render', return_value=x), \
                patch.object(ear, 'listen', return_value=mix), \
                patch.object(ear, 'notes', return_value=[(0, .6, 65, .7)]) as notes:
            report, rows = diagnosis.play(score(), self.wav)
        notes.assert_called_once()
        self.assertEqual(report['heard'], {'melody': [1, 2]})
        self.assertEqual(rows[0]['status'], 'solo_only')
        self.assertEqual(rows[0]['part'], 'front')
        self.assertEqual(rows[0]['label'], 'melody')
        self.assertEqual(rows[0]['mix_reason'], 'weak')

    def test_conflicts_and_missing_samples(self):
        for path in (self.wav, self.reference):
            path.write_bytes(b'keep')
            with patch.object(crate, 'get') as get, self.assertRaises(FileExistsError):
                diagnosis.play(score(), self.wav, download=True)
            get.assert_not_called()
            self.assertEqual(path.read_bytes(), b'keep')
            path.unlink()
            self.assertEqual(list(self.folder.iterdir()), [self.source])
        with patch.object(crate, 'HOME', self.folder), self.assertRaisesRegex(FileNotFoundError, 'kalimba'):
            diagnosis.play(score(), self.wav)
        self.assertEqual(list(self.folder.iterdir()), [self.source])

    def test_cli_modes(self):
        args = ['earshot', 'play', str(self.source), '-o', str(self.wav)]
        for extra in (['--diagnose', '--part', 'front'], ['--json']):
            with patch('sys.argv', args + extra), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main()
        mix = {'missed_notes': [], 'heard': {}}
        with patch('sys.argv', args + ['--diagnose', '--json']), redirect_stdout(io.StringIO()) as out, \
                patch.object(diagnosis, 'play', return_value=(mix, [])):
            main()
        self.assertEqual(json.loads(out.getvalue()), {'mix': mix, 'diagnosis': []})
