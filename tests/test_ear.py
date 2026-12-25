import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from earshot import ear
from earshot.band import SR, write


class TempoTests(unittest.TestCase):
    def test_click_track(self):
        for bpm in (50, 55, 66, 88, 112, 132, 158, 180, 190):
            with self.subTest(bpm=bpm):
                x = np.zeros((SR * 16, 2))
                clicks = np.arange(.25 * SR, len(x), SR * 60 / bpm)
                x[clicks.astype(int)] = 1
                tempo, grid, steady = ear.beats(x)
                self.assertTrue(steady)
                self.assertAlmostEqual(tempo, bpm, delta=.6)
                self.assertTrue(np.all(np.diff(grid) > 0))
                self.assertAlmostEqual(np.mean(np.diff(grid)), 60 / bpm, delta=.012)

    def test_no_pulse(self):
        rng = np.random.default_rng(7)
        for x in (np.zeros((SR * 5, 2)), rng.normal(size=(12 * SR, 2))):
            self.assertFalse(ear.beats(x)[2])

    def test_reference_clips(self):
        clips = Path(__file__).resolve().parents[1] / 'docs' / 'clips'
        for name, expected in [('line', 96), ('lake', 72), ('rain', 76), ('eatery', 74)]:
            with self.subTest(name=name):
                tempo, _, steady = ear.beats(ear.load(clips / f'_{name}.mp3'))
                self.assertTrue(steady)
                self.assertAlmostEqual(tempo, expected, delta=1)
        # Sparse playing can leave the metrical level ambiguous.
        tempo, _, steady = ear.beats(ear.load(clips / '_river.mp3'))
        if steady:
            self.assertAlmostEqual(tempo, 66, delta=2)


class ListeningTests(unittest.TestCase):
    def test_last_note_after_long_silence(self):
        clip = Path(__file__).resolve().parents[1] / 'docs' / 'clips' / 'piano.mp3'
        x = ear.load(clip)
        start = np.argmax(np.abs(x).max(axis=1))
        tail = x[start:start + int(.45 * SR)]
        signal = np.zeros((100 * SR, 2))
        signal[-len(tail):] = tail
        events = ear.notes(signal)
        self.assertTrue(any(99.4 < a < b <= 100 for a, b, _, _ in events))

    def test_short_and_silent(self):
        with tempfile.TemporaryDirectory() as folder:
            wav = Path(folder) / 'test.wav'
            for samples in (1, SR // 20, SR // 5, SR, 5 * SR):
                with self.subTest(samples=samples):
                    write(wav, np.zeros((samples, 2)))
                    r = ear.listen(wav, [[0, 60, .15, 'melody']], wav.with_suffix('.png'))
                    json.dumps(r, allow_nan=False)
                    self.assertIsNone(r['tempo'])
                    self.assertEqual(r['heard']['melody'], [0, 1])
                    self.assertEqual(r.get('melody_on_phone', [0])[0], 0)
                    self.assertIn('silent audio', ear.report(r))
                    self.assertNotIn('bass masks', ear.report(r))
                    self.assertTrue(wav.with_suffix('.png').is_file())

    @patch('earshot.transcribe.transcribe')
    def test_no_extra_inference_for_mono_complete_or_percussion(self, model):
        mono = np.ones((SR, 2))
        stereo = mono * [.3, .6]
        score = [[0, 64, 1, 'keys']]
        self.assertEqual(ear._check_score(mono, [], score), ([False], {}))
        self.assertEqual(ear._check_score(stereo, [(0, 1, 64, .5)], score), ([True], {}))
        self.assertEqual(ear._check_score(stereo, [], [[0, 64, 1, 'kit*']]), ([False], {}))
        model.assert_not_called()

    @patch('earshot.transcribe.transcribe')
    def test_only_clear_side_onsets_count(self, model):
        x = np.ones((SR, 2)) * [.4, .2]
        score = [[.4, p, .5, 'keys'] for p in range(60, 66)]
        heard = [(.4, .8, 60, .65)]
        model.return_value = [
            (.4, .8, 61, .6), (.4, .8, 62, .32), (.4, .42, 63, .8),
            (.1, .9, 64, .8), (.7, .95, 65, .9),
        ]
        hit, extra = ear._check_score(x, heard, score)
        self.assertEqual(hit, [True, True, False, False, False, False])
        self.assertEqual(extra, {'keys': 1})
        self.assertEqual(len(heard), 1)


if __name__ == '__main__':
    unittest.main()
