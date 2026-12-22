"""Book examples, counterexamples, and corpus checks for the rules of usul.py."""
from pathlib import Path
import json
import re
import unittest
from naql import groups
import usul

ROOT = Path(__file__).resolve().parents[1]
VERSES = json.loads((ROOT/'data/baqara.json').read_text(encoding='utf8'))
ROWS = json.loads((ROOT/'data/baqara-annotations.json').read_text(encoding='utf8'))
MADD = {'natural', 'badal', 'separated', 'connected', 'required', 'hamza-substitution',
        'major-sila', 'plural-sila'}


def letter(fn, word, *rest):
    return fn(groups(word), *rest)


def targets():
    """{(ayah, word, letter): {(kind, when)}}"""
    found = {}
    for row in ROWS:
        for rule in row['rules']:
            for wi, ci in rule['targets']:
                found.setdefault((row['aya_no'], wi, ci), set()).add((rule['kind'], rule['when']))
    return found


class WordRules(unittest.TestCase):
    def test_hamzat_wasl(self):
        for word, i in [('وَالذِينَ', 1), ('وَاسْتَعِينُواْ', 1), ('بِاللَّهِ', 1), ('اَ۬للَّهُ', 0),
                        ('اُ۟عْبُدُواْ', 0), ('اِ۬لَارْضِ', 0), ('وَادْعُواْ', 1)]:
            self.assertEqual(letter(usul.wasl_alif, word), i, word)
        for word in ['اِ۪لَىٰ', 'اَ۬لَآ', 'ا۪ذْ', 'ان', 'اَ۬ن', 'اٰمَنَ', 'ا۟وْلَٰٓئِكَ', 'وَلَا', 'كُفَّاراًۖ', 'فَاتُواْ']:
            self.assertIsNone(letter(usul.wasl_alif, word), word)

    def test_article(self):
        for word, i, kind in [('اِ۬لْحَمْدُ', 1, 'moon'), ('اِ۬لدِّينِۖ', 1, 'sun'), ('اَ۬لذِينَ', 1, 'sun-lam'),
                              ('بِاليْلِ', 2, 'sun-lam'), ('اُ۬لَٰنَ', 1, 'moon')]:
            self.assertEqual(letter(usul.article_kind, word, i), kind, word)

    def test_ra(self):
        for word, i, rule in [('إِسْرَآءِيلَ', 2, 'heavy'), ('إِخْرَاجٖۖ', 2, 'thin'), ('إِكْرَاهَ', 2, 'thin'),
                              ('صِرَٰطَ', 1, 'heavy'), ('ضِرَاراٗ', 1, 'heavy'), ('ذِكْراٗۖ', 2, 'heavy'),
                              ('نَر۪ىٰ', 1, 'thin'), ('خَيْرٌ', 2, 'thin'), ('سَفَرٖ', 2, 'thin'),
                              ('مِصْراٗ', 2, 'heavy'), ('اِ۬لرَّفَثُ', 2, 'heavy'), ('بِرَبِّ', 1, 'heavy'),
                              ('فِرْعَوْنَ', 1, 'thin'), ('فِرَٰشاٗ', 1, 'thin')]:
            self.assertEqual(letter(usul.ra_rule, word, i), rule, word)

    def test_badal_after_naql(self):
        for word, found in [('اٰمَنَ', [0]), ('اِ۬لَاخِرِ', [2]), ('بِالِايمَٰنِ', [3]), ('فَالَٰنَ', [2]),
                            ('ا۟وتِيَ', [1]), ('اِ۬لَارْضِ', []), ('وَالَاذ۪ىٰ', []), ('آٰنتُمُۥٓ', [])]:
            self.assertEqual(letter(usul.badal_after_naql, word), found, word)
        self.assertEqual(letter(usul.silent_hamza_alif, 'اِ۬لَارْضِ'), 2)
        self.assertIsNone(letter(usul.silent_hamza_alif, 'اِ۬لَاخِرِ'))

    def test_taqlil(self):
        for word, found in [('مُوس۪ىٰ', [(3, 'preferred')]), ('اُ۬لنّ۪ارِ', [(3, 'agreed')]),
                            ('نَصَٰر۪ىٰۖ', [(3, 'agreed')]), ('لِلْكٰ۪فِرِينَۖ', [(2, 'agreed')]),
                            ('هَد۪يٰكُمْ', [(2, 'preferred')]), ('اِ۪ذَا', [])]:
            self.assertEqual(letter(usul.taqlil, word), found, word)

    def test_ibdal(self):
        for word, found in [('يُومِنُونَ', (1, 'fa')), ('وَاتُواْ', (1, 'fa')), ('يُولُونَ', (1, 'fa')),
                            ('بِيسَمَا', (1, 'ayn')), ('لِيَ۬لَّا', (1, 'ya')), ('يُوَ۬اخِذُكُمُ', (1, 'waw'))]:
            self.assertEqual(letter(usul.ibdal, word), found, word)
        for word in ['يُوقِنُونَۖ', 'فَتَابَ', 'مُوتُواْ', 'وَءَاتُواْ', 'وَاتَّقُواْ', 'يُولِجُ', 'اِ۬لْبُيُوتَ', 'أُوتُواْ']:
            self.assertIsNone(letter(usul.ibdal, word), word)

    def test_small_idgham(self):
        for a, b, found in [('اَ۪ضْرِب', 'بِّعَصَاكَ', [(3, 'same')]), ('قَد', 'تَّبَيَّنَ', [(1, 'kindred')]),
                            ('فَقَد', 'ضَّلَّ', [(2, 'near')]), ('اَتَّخَذتُّمْ', 'عِندَ', [(3, 'near')]),
                            ('وَيُعَذِّبْ', 'مَنْ', []), ('اِ۬لدِّينِ', 'لَا', [])]:
            self.assertEqual(usul.small_idgham(groups(a), groups(b)), found, a)

    def test_two_hamzas(self):
        for a, b, pair in [('اَ۬لسُّفَهَآءُۖ', 'اَ۬لَآ', 'ua'), ('هَٰٓؤُلَآءِ', 'ان', 'ii'), ('شُهَدَآءَ', 'ا۪ذْ', 'ai'),
                           ('يَّشَآءُ', 'اِ۪لَىٰ', 'ui'), ('اِ۬لنِّسَآءِ', 'اَ۬وَ', 'ia'),
                           ('اَ۬لسَّمَآءَ', 'اَ۬لدُّنْي۪ا', None), ('يَشَآءُ', 'اُ۬للَّهُ', None)]:
            self.assertEqual(usul.two_hamzas(groups(a), groups(b)), pair, a)


class Corpus(unittest.TestCase):
    def test_every_case_of_the_v16_audit(self):
        found = targets()
        cases = json.loads((ROOT/'scripts/fixtures/audit-v16.json').read_text(encoding='utf8'))['cases']
        self.assertEqual(len(cases), 553)
        for c in cases:
            # The audit pointed at the letter bearing the taqlil sign; the card, at its alif.
            near = (c['letter'], c['letter']+1) if c['kind'] == 'taqlil' else (c['letter'],)
            hits = [kind for (ayah, word, ci), kinds in found.items()
                    if (ayah, word) == (c['ayah'], c['word']) and (c['letter'] is None or ci in near)
                    for kind, when in kinds
                    if re.match(c['kind'], kind) and kind != 'hamza-substitution'
                    and (when == 'wasl' or not c['wasl_only'])]
            self.assertEqual(bool(hits), c['expect'] == 'present', c)

    def test_no_contradiction_on_a_letter(self):
        found = targets()
        for verse in VERSES:
            for wi, word in enumerate(verse['words']):
                letters = groups(word)
                for ci, (char, _) in enumerate(letters):
                    key = (verse['aya_no'], wi, ci)
                    kinds = {k for k, _ in found.get(key, ())}
                    self.assertEqual(len(kinds & {'ra-thin', 'ra-heavy'}), char == 'ر', (key, word))
                    self.assertLessEqual(len(kinds & MADD), 1, (key, word))
                    if kinds & MADD:
                        self.assertFalse(kinds & {'wasl', 'silent'}, (key, word))

    def test_natural_madd_is_never_before_a_sukun(self):
        for (ayah, wi, ci), kinds in targets().items():
            if not any(k == 'natural' for k, _ in kinds):
                continue
            words = VERSES[ayah-1]['words']
            letters = groups(words[wi])
            after = letters[ci+1:]
            if after and not (after[0][0] == 'ا' and 'ْ' in after[0][1]):
                accusative = len(after) > 1 and after[1][0] == 'ا' and re.search('[ًٗ]|َۢ', after[1][1])
                self.assertTrue(accusative or re.search('[ًٌٍَُِٖٗٞۥۦٰ۪]', after[0][1]), (ayah, words[wi]))
                self.assertNotIn('ّ', after[0][1], (ayah, words[wi]))
            elif wi+1 < len(words):
                self.assertNotEqual(usul.wasl_alif(groups(words[wi+1])), 0, (ayah, words[wi]))

    def test_book_page_on_new_cards(self):
        for row in ROWS:
            for rule in row['rules']:
                if re.match('taqlil|ibdal|idgham|hamza-(?!sub)|zawaid|nun-clear|lam-two', rule['kind']):
                    self.assertTrue(rule.get('reference'), rule['kind'])


if __name__ == '__main__':
    unittest.main()
