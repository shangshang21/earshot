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
    def test_merge_faint_release_but_keep_new_attack(self):
        from earshot.transcribe import LOW, RATE, STEP, FRAMES, _merge_releases
        onsets = np.zeros((100, 88))
        events = [(0., .3, 60, .7), (.31, .55, 60, .4), (.58, .9, 60, .8)]
        frame = round(.58 * RATE * FRAMES / STEP)
        onsets[frame, 60 - LOW] = .8
        self.assertEqual(_merge_releases(events, onsets), [(0., .55, 60, .7), events[2]])

    def test_recheck_requires_pitch_growth_and_rejects_bass_overtone(self):
        from earshot.transcribe import LOW, RATE, corroborate
        t = np.arange(RATE) / RATE
        tone = np.sin(2 * np.pi * 440 * t)
        attack = tone.copy()
        attack[:RATE // 2] = 0
        frames = np.zeros((86, 88))
        onsets = frames.copy()
        frames[41:60, 69 - LOW] = .2
        onsets[43, 69 - LOW] = .5
        evidence = (attack, frames, onsets)
        self.assertTrue(corroborate(evidence, .5, 69, []))
        self.assertFalse(corroborate((tone, frames, onsets), .5, 69, []))
        self.assertFalse(corroborate(evidence, .5, 69, [(.4, 1., 57, .8)]))
        self.assertFalse(corroborate((attack, frames, onsets * 0), .5, 69, []))

    @patch('earshot.transcribe.transcribe')
    def test_filtered_hit_only_in_score_review(self, model):
        from earshot.transcribe import LOW, RATE
        y = np.sin(2 * np.pi * 440 * np.arange(RATE) / RATE)
        y[:RATE // 2] = 0
        x = np.repeat(np.column_stack([y, y]), 2, axis=0)
        frames = np.zeros((86, 88))
        onsets = frames.copy()
        frames[41:60, 69 - LOW] = .2
        onsets[43, 69 - LOW] = .5
        model.return_value = [(.5, .8, 69, .36)]
        report = {}
        score = [[.5, 69, .3, 'keys'], [.5, 70, .3, 'keys']]
        heard = []
        ear._compare(report, x, heard, score, (y, frames, onsets))
        self.assertEqual(report['heard'], {'keys': [1, 2]})
        self.assertEqual(report['filtered_hits'], {'keys': 1})
        self.assertEqual(report['stereo_hits'], {})
        self.assertEqual(report['missed_notes'][0]['index'], 1)
        self.assertEqual(heard, [])

    def test_bad_reference_rows(self):
        for row in (None, [0, 64], [-1, 64, 1, 'keys'], [0, 128, 1, 'keys'],
                    [0, 64.5, 1, 'keys'], [0, True, 1, 'keys'], [0, 64, float('nan'), 'keys'],
                    [0, 64, -1, 'keys'], [0, 64, 1, '']):
            with self.subTest(row=row), self.assertRaisesRegex(ValueError, 'invalid note 1'):
                ear.listen('unused.wav', [row])
        with self.assertRaisesRegex(ValueError, 'array of notes'):
            ear.listen('unused.wav', {})

    def test_diagnosis_distinguishes_silence_and_out_of_range(self):
        signal = np.zeros((SR, 2))
        signal[:SR // 4] = .2
        score = [[0, 64, .1, 'keys'], [.3, 65, .1, 'melody'],
                 [.7, 66, .1, 'kit*'], [1.2, 67, .1, 'bass']]
        report = {}
        ear._compare(report, signal, [], score)
        self.assertEqual(report['missed_notes'], [
            dict(index=0, time=0, pitch=64, note='E4', part='keys', reason='unclear'),
            dict(index=1, time=.3, pitch=65, note='F4', part='melody', reason='quiet'),
            dict(index=3, time=1.2, pitch=67, note='G4', part='bass', reason='outside_audio'),
        ])

    def test_weak_recheck_requires_audio_and_activation(self):
        from earshot.transcribe import LOW, RATE, verify_weak
        samples = np.arange(RATE) / RATE
        tone = np.sin(2 * np.pi * 440 * samples) + np.sin(2 * np.pi * 880 * samples)
        tone[:RATE // 2] = 0
        frames = np.zeros((86, 88))
        onsets = frames.copy()
        frames[41:60, 69 - LOW] = .2
        onsets[43, 69 - LOW] = .5
        self.assertTrue(verify_weak((tone, frames, onsets), .5, 69, .3))
        self.assertFalse(verify_weak((tone, frames, onsets), .5, 70, .3))
        self.assertFalse(verify_weak((tone, frames, onsets * 0), .5, 69, .3))
        self.assertFalse(verify_weak((tone * 0, frames, onsets), .5, 69, .3))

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
