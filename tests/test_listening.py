import unittest

from tools.listening import cases, compare, negatives, onset_matches


class BenchmarkTests(unittest.TestCase):
    def test_corpus_groups(self):
        from collections import Counter
        self.assertEqual(Counter(group for _, group, _ in cases()), {
            'examples': 5, 'piano': 20, 'mixed': 20, 'solo': 5, 'kit': 5, 'control': 5,
        })

    def test_negatives_exclude_sustained_notes_and_duplicates(self):
        score = [[0, 63, 3, 'melody'], [1, 60, .5, 'keys'], [1, 60, .5, 'keys'],
                 [1.2, 62, .5, 'bass'], [1, 61, .5, 'kit*']]
        wrong = list(negatives(score))
        self.assertEqual([p for _, p, _, _ in wrong], [58, 59, 61, 65, 72])

    def test_onset_matching_never_reuses_a_sustain(self):
        score = [[0, 60, .1, 'melody'], [.15, 60, .1, 'melody'], [.2, 64, .1, 'kit*']]
        self.assertEqual(onset_matches([[.07, 60, .5, .8]], score), 1)
        self.assertEqual(onset_matches([[.07, 60, .5, .8], [.15, 60, .2, .3]], score), 2)

    def test_comparison_requires_the_same_audio(self):
        a = dict(name='sample', group='piano', target=88, digest='abc')
        with self.assertRaises(ValueError):
            compare([a], [dict(a, digest='def')])


if __name__ == '__main__':
    unittest.main()
