"""Source-specific naql checks and counterexamples; no third-party packages."""
from pathlib import Path
import hashlib
import json
import unittest
from naql import naql_cards

ROOT = Path(__file__).resolve().parents[1]


class NaqlTests(unittest.TestCase):
    def context(self, words, kind, target):
        cards = naql_cards(words)
        matching = [r for r in cards if any(c['type'] == kind for c in r['contexts'])]
        self.assertEqual(len(matching), 1)
        self.assertIn(target, matching[0]['targets'])
        self.assertEqual(matching[0]['when'], 'both')

    def test_book_consonant_examples(self):
        self.context(['مَنَ', 'اٰمَنَ'], 'between', [0, 1])
        self.context(['خَلَوِاْ', 'اِلَىٰ'], 'between', [0, 2])
        self.context(['قُلِ', 'اِنَّ'], 'between', [0, 1])

    def test_tanwin_is_the_receiver_even_on_shadda_or_hamza(self):
        self.context(['عَذَابٌ', 'اَلِيمٌ'], 'tanwin', [0, 3])
        self.context(['كُلٌّ', 'اٰمَنَ'], 'tanwin', [0, 1])
        self.context(['وَأَدَآءٌ', 'اِلَيْهِ'], 'tanwin', [0, 4])
        self.context(['سَفِيهاً', 'اَوْ'], 'tanwin', [0, 4])

    def test_article_lam_and_attached_prefixes(self):
        self.context(['اِ۬لَارْضِ'], 'article', [0, 1])
        self.context(['وَبِالَاخِرَةِ'], 'article', [0, 3])
        self.context(['لِلَاخِرَةِ'], 'article', [0, 1])
        self.context(['اُ۬لَٰنَ'], 'article', [0, 1])

    def test_no_confusion_with_wasl_or_two_hamzas(self):
        for words in [['قُلِ', 'اِ۪جْعَلْ'], ['فَمَنُ', 'اُ۟ضْطُرَّ'],
                      ['مَثَلُ', 'اَ۬لذِينَ'], ['هَٰٓؤُلَآءِ', 'ان'],
                      ['يَّشَآءُ', 'اِ۪لَىٰ'], ['اَ۬لَآ'], ['اَمْ']]:
            with self.subTest(words=words):
                self.assertEqual(naql_cards(words), [])

    def test_not_madd_not_single_word_not_unmodified_hamza(self):
        for words in [['فِے', 'اَنفُسِهِمْ'], ['قَالُواْ', 'اَنفُسِهِمْ'],
                      ['مَنْ', 'ءَامَنَ'], ['رِدْءًا']]:
            with self.subTest(words=words):
                self.assertEqual(naql_cards(words), [])

    def test_boundary_is_wasl_only(self):
        self.assertEqual(naql_cards(['قَدِيرٌۖ']), [])
        cards = naql_cards(['قَدِيرٌۖ'], ['اَلَمْ'])
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]['when'], 'wasl')
        self.assertTrue(cards[0]['contexts'][0]['next_verse'])
        self.assertEqual(cards[0]['targets'], [[0, 3]])

    def test_delivered_corpus_and_existing_rules(self):
        verses = json.loads((ROOT/'data/baqara.json').read_text(encoding='utf8'))
        annotations = json.loads((ROOT/'data/baqara-annotations.json').read_text(encoding='utf8'))
        baseline = json.loads((ROOT/'scripts/fixtures/naql-baseline-v17.json').read_text(encoding='utf8'))
        counts = {}
        for i, (v, row) in enumerate(zip(verses, annotations)):
            naql = [r for r in row['rules'] if r['kind'] == 'naql']
            self.assertEqual(naql, naql_cards(v['words'], verses[i+1]['words'] if i+1<len(verses) else None))
            old = [r for r in row['rules'] if r['kind'] not in ('naql', 'lin-mahmuz')]
            digest = hashlib.sha256(json.dumps(old, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            self.assertEqual(digest, baseline[str(v['aya_no'])], 'Non-naql rules changed')
            for rule in naql:
                for c in rule['contexts']:
                    counts[c['type']] = counts.get(c['type'], 0)+1
        self.assertEqual(counts, {'article': 73, 'between': 78, 'tanwin': 52, 'boundary': 11})


if __name__ == '__main__':
    unittest.main()
