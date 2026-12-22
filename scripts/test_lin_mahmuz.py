"""Reference cases, exclusions, verse-end behavior and frozen v15 rules."""
from pathlib import Path
import hashlib
import json
import unittest
from lin_mahmuz import lin_mahmuz_cards

ROOT=Path(__file__).resolve().parents[1]


class LinTests(unittest.TestCase):
    def test_internal_book_examples(self):
        for word, ci in [('كَهَيْئَةِ', 2), ('سَوْءَةَ', 1), ('تَيْأَسُوا', 1)]:
            with self.subTest(word=word):
                r=lin_mahmuz_cards([word])[0]
                self.assertEqual(r['targets'], [[0, ci]])
                self.assertEqual(r['when'], 'both')
                self.assertEqual(r['hint'], '٤ حركات وصلاً ووقفًا')

    def test_terminal_hamza_and_source_yeh(self):
        cards=lin_mahmuz_cards(['شَےْءٖ', 'قَدِيرٌ'])
        self.assertEqual(len(cards), 1)
        self.assertEqual(cards[0]['when'], 'both')
        self.assertEqual(cards[0]['targets'], [[0, 1]])
        self.assertIn('٤ أو ٦', cards[0]['explain'])
        for word in ['سَوْءٌ', 'شَيْءٍ']:
            cards=lin_mahmuz_cards([word])
            self.assertEqual([r['when'] for r in cards], ['wasl', 'waqf'])
            self.assertEqual(cards[1]['hint'], 'عند الوقف: ٤ أو ٦ حركات')

    def test_exceptions_and_badal_dependency(self):
        for w in ['مَوْئِلًا', 'وَمَوْئِلًا', 'الْمَوْءُودَةُ', 'وَالْمَوْءُودَةُ']:
            self.assertEqual(lin_mahmuz_cards([w]), [], w)
        r=lin_mahmuz_cards(['سَوْءَاتِهِمَا'])[0]
        self.assertEqual(r['contexts'][0]['type'], 'sawat')
        self.assertIn('البدل', r['hint'])
        self.assertNotIn('٦', r['hint'])

    def test_not_madd_not_ordinary_lin_not_between_words(self):
        for words in [['سُوٓءٌ'], ['جَآءَ'], ['قَوْلٌ'], ['رَيْبَ'], ['فِي', 'أَنْفُسِكُمْ'],
                      ['خَوْفٌ', 'أَلِيمٌ'], ['شَيَّءٌ']]:
            self.assertEqual(lin_mahmuz_cards(words), [], words)

    def test_corpus_and_v15_preservation(self):
        verses=json.loads((ROOT/'data/baqara.json').read_text(encoding='utf8'))
        rows=json.loads((ROOT/'data/baqara-annotations.json').read_text(encoding='utf8'))
        baseline=json.loads((ROOT/'scripts/fixtures/lin-baseline-v17.json').read_text(encoding='utf8'))
        actual=[]
        for v,row in zip(verses,rows):
            lin=[r for r in row['rules'] if r['kind']=='lin-mahmuz']
            self.assertEqual(lin,lin_mahmuz_cards(v['words']))
            old=[r for r in row['rules'] if r['kind']!='lin-mahmuz']
            digest=hashlib.sha256(json.dumps(old,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            self.assertEqual(digest,baseline[str(v['aya_no'])])
            for r in lin:
                self.assertEqual(r['when'],'both')
                actual.extend((v['aya_no'],wi,ci) for wi,ci in r['targets'])
        self.assertEqual(actual,[(20,23,1),(29,17,1),(106,18,1),(109,31,1),(113,5,1),(113,11,1),(148,18,1),(155,1,2),(178,19,1),(231,43,1),(255,34,2),(259,65,1),(264,30,1),(282,126,1),(284,26,1)])
        fatiha=json.loads((ROOT/'data/warsh.json').read_text(encoding='utf8'))
        self.assertTrue(all(not lin_mahmuz_cards(v['aya_text'].split()) for v in fatiha))


if __name__=='__main__':
    unittest.main()
