"""Book examples, counterexamples and whole-Quran checks for the rules of tajwid.py."""
import collections
import json
import re
import unittest
from pathlib import Path

from build_surahs import load_source
from cards import DEFS, PAGES
from lafz import TAN, groups
from tajwid import compile_surah

ROOT = Path(__file__).resolve().parents[1]
SOURCE = load_source()
WORDS = {s: [v['words'] for v in verses] for s, verses in SOURCE.items() if s != 1}
CARDS = {s: compile_surah(s, verses) for s, verses in WORDS.items()}
VOWEL = '[ًٌٍَُِٖٗٞۥۦٰ۪]'


def kinds_at(cards):
    found = collections.defaultdict(set)
    for card in cards:
        for w, ci in card['targets']:
            found[w, ci].add((card['kind'], card['when']))
    return found


FOUND = {(s, i+1): kinds_at(cards) for s, verses in CARDS.items() for i, cards in enumerate(verses)}


def each_letter():
    for (s, aya), found in FOUND.items():
        for w, word in enumerate(WORDS[s][aya-1]):
            for ci, (char, marks) in enumerate(groups(word)):
                yield (s, aya, w, ci), word, char, marks, {k for k, _ in found[w, ci]}


def total(pattern):
    return sum(len(c['targets']) for verses in CARDS.values() for cards in verses for c in cards
               if re.fullmatch(pattern, c['kind']))


class BookExamples(unittest.TestCase):
    def kinds(self, words, w, ci, after=None):
        """Rules of one letter; the words are placed in the middle of an ordinary verse."""
        verses = [['قُلْ', *words, 'قَالَ']] if after is None else [['قُلْ', *words], after]
        return {k for k, _ in kinds_at(compile_surah(3, verses)[0])[w+1, ci]}

    def test_ra(self):
        for word, ci, kind in [('إِسْرَآءِيلَ', 2, 'heavy'), ('إِخْرَاجٖۖ', 2, 'thin'), ('إِكْرَاهَ', 2, 'thin'),
                               ('صِرَٰطَ', 1, 'heavy'), ('ضِرَاراٗ', 1, 'heavy'), ('ذِكْراٗۖ', 2, 'heavy'),
                               ('نَر۪ىٰ', 1, 'thin'), ('خَيْرٌ', 2, 'thin'), ('سَفَرٖ', 2, 'thin'),
                               ('مِصْراٗ', 2, 'heavy'), ('اِ۬لرَّفَثُ', 2, 'heavy'), ('بِرَبِّ', 1, 'heavy'),
                               ('فِرْعَوْنَ', 1, 'thin'), ('فِرَٰشاٗ', 1, 'thin')]:
            found = self.kinds([word], 0, ci)
            self.assertEqual({k for k in found if k.startswith('ra-')}, {'ra-'+kind}, word)

    def test_naql(self):
        for words, w, ci, kind in [(['مَنَ', 'اٰمَنَ'], 0, 1, 'between'), (['خَلَوِاْ', 'اِلَىٰ'], 0, 2, 'between'),
                                   (['قُلِ', 'اِنَّ'], 0, 1, 'between'), (['عَذَابٌ', 'اَلِيمٌ'], 0, 3, 'tanwin'),
                                   (['كُلٌّ', 'اٰمَنَ'], 0, 1, 'tanwin'), (['سَفِيهاً', 'اَوْ'], 0, 4, 'tanwin'),
                                   (['اِ۬لَارْضِ'], 0, 1, 'article'), (['وَبِالَاخِرَةِ'], 0, 3, 'article'),
                                   (['لِلَاخِرَةِ'], 0, 1, 'article'), (['اُ۬لَٰنَ'], 0, 1, 'article')]:
            self.assertIn('naql-'+kind, self.kinds(words, w, ci), words)

    def test_no_naql(self):
        for words in [['قُلِ', 'اِ۪جْعَلْ'], ['مَثَلُ', 'اَ۬لذِينَ'], ['يَّشَآءُ', 'اِ۪لَىٰ'], ['فِے', 'أَنفُسِهِمْ']]:
            cards = compile_surah(3, [['قَالَ', *words, 'قَالَ']])[0]
            self.assertFalse([c for c in cards if c['kind'].startswith('naql')], words)

    def test_naql_between_verses_is_wasl_only(self):
        cards = compile_surah(3, [['قَالَ', 'قَدِيرٌۖ'], ['اَلَمْ', 'تَرَ']])[0]
        card = next(c for c in cards if c['kind'] == 'naql-boundary')
        self.assertEqual((card['when'], card['targets']), ('wasl', [[1, 3]]))
        self.assertTrue(card['contexts'][0]['next_verse'])

    def test_lin_before_hamza(self):
        for word, ci, kind in [('كَهَيْـَٔةِ', 2, 'lin-inside'), ('سَوْءَةَ', 1, 'lin-inside'),
                               ('شَےْءٖ', 1, 'lin-final'), ('سَوْءَٰتِهِمَا', 1, 'lin-sawat')]:
            self.assertIn(kind, self.kinds([word], 0, ci), word)
        for word in ['مَوْئِلاٗ', 'اَ۬لْمَوْءُۥدَةُ', 'قَوْلٌ', 'رَيْبَ']:
            cards = compile_surah(3, [['قَالَ', word, 'قَالَ']])[0]
            self.assertFalse([c for c in cards if c['kind'].startswith('lin-')], word)

    def test_small_idgham(self):
        for words, ci, kind in [(['قَد', 'تَّبَيَّنَ'], 1, 'idgham-kindred'), (['فَقَد', 'ضَّلَّ'], 2, 'idgham-near'),
                                (['اَ۪ضْرِب', 'بِّعَصَاكَ'], 3, 'idgham-same')]:
            self.assertIn(kind, self.kinds(words, 0, ci), words)


class WholeQuran(unittest.TestCase):
    def test_totals_given_by_the_book(self):
        self.assertEqual(total('zawaid'), 47)
        self.assertEqual(total('farq'), 4)
        self.assertEqual(sum(1 for (s, a) in FOUND if any(
            k.startswith('letters-') for x in FOUND[s, a].values() for k, _ in x)), 29)

    def test_every_case_of_the_v16_audit(self):
        cases = json.loads((ROOT/'scripts/fixtures/audit-v16.json').read_text(encoding='utf8'))['cases']
        self.assertEqual(len(cases), 553)
        wrong = []
        for c in cases:
            # The audit pointed at the letter bearing the taqlil sign; the card, at its alif.
            near = (c['letter'], c['letter']+1) if c['kind'] == 'taqlil' else (c['letter'],)
            hits = [kind for (w, ci), kinds in FOUND[2, c['ayah']].items()
                    if w == c['word'] and (c['letter'] is None or ci in near)
                    for kind, when in kinds
                    if re.match(c['kind'], kind) and kind != 'hamza-substitution' and kind != 'natural-waqf'
                    and (when != 'waqf' or not c['wasl_only'])]
            if bool(hits) != (c['expect'] == 'present'):
                wrong.append((c, WORDS[2][c['ayah']-1][c['word']], hits))
        self.assertEqual(wrong, [])

    def test_tanwin_and_nun_signs_agree_with_the_cards(self):
        """The source writes iẓhār, ikhfāʾ/idghām and iqlāb with different signs."""
        shown = {'nun-show', 'nun-clear', 'naql-tanwin', 'naql-boundary'}
        wrong = collections.Counter()
        for place, word, char, marks, kinds in each_letter():
            tan = [x for x in marks if x in TAN]
            nun = {k for k in kinds if k.startswith('nun-')} | kinds & shown
            if not tan or not nun or char == 'ا':
                continue
            card = 'iqlab' if 'nun-change' in nun else 'show' if nun & shown else 'hide'
            sign = 'iqlab' if 'ۢ' in marks else 'show' if any(x in 'ًٌٍ' for x in tan) else 'hide'
            if card != sign:
                wrong[place] += 1
        self.assertEqual(dict(wrong), {})

    def test_long_madd_wherever_the_source_writes_a_maddah(self):
        long = {'separated', 'connected', 'required', 'hamza-substitution', 'major-sila', 'plural-sila'}
        missing, extra = [], []
        for place, word, char, marks, kinds in each_letter():
            is_long = bool(kinds & long)
            if 'ٓ' in marks and not kinds & (long | {'allai'}) and not any(
                    re.match('letters|hamza|hantum|alan|arayta|farq|ibdal|separated|badal|nun', k) for k in kinds):
                missing.append((place, word))
            if is_long and 'ٓ' not in word:
                extra.append((place, word))
        self.assertEqual(missing, [])
        # 6:70: the source omits the sign before « أُوْلَٰٓئِكَ ».
        self.assertEqual(extra, [((6, 70, 31, 3), 'مِنْهَاۖ')])

    def test_stopping_at_the_verse_end(self):
        for s, aya, ci, kind in [(2, 167, 3, 'stop'), (114, 1, 3, 'stop'), (106, 1, 2, 'lin-stop'),
                                 (112, 1, 2, 'qalqala'), (110, 2, 5, 'iwad')]:
            found = FOUND[s, aya][len(WORDS[s][aya-1])-1, ci]
            self.assertIn((kind, 'waqf'), found, WORDS[s][aya-1][-1])
        self.assertGreater(total('stop'), 3500)

    def test_ra_is_thin_or_heavy_and_only_ra(self):
        for place, word, char, marks, kinds in each_letter():
            state = {('thin' if 'thin' in k else 'heavy') for k in kinds if re.fullmatch('ra-(thin|heavy)(-two)?', k)}
            if char != 'ر':
                self.assertFalse(state, (place, word))
            elif not any(k.startswith('letters-') for k in kinds) and not any(k.startswith('ra-') for k in kinds):
                self.fail((place, word))
            self.assertLessEqual(len(state), 1, (place, word))

    def test_natural_madd_is_never_before_a_shadda(self):
        for place, word, char, marks, kinds in each_letter():
            if 'natural' in kinds:
                rest = groups(word)[place[3]+1:]
                if rest:
                    self.assertNotIn('ّ', rest[0][1], (place, word))

    def test_no_card_on_a_missing_letter_and_every_card_has_its_text(self):
        for (s, aya), found in FOUND.items():
            verse = WORDS[s][aya-1]
            self.assertTrue(found, (s, aya))
            for (w, ci), kinds in found.items():
                self.assertLess(ci, len(groups(verse[w])), (s, aya, verse[w]))
                for kind, _ in kinds:
                    self.assertIn(kind, DEFS)
                    if re.match('taqlil|ibdal|idgham|hamza-(?!sub)|zawaid|nun-clear|lam-two|naql|lin', kind):
                        self.assertIn(kind, PAGES)


if __name__ == '__main__':
    unittest.main()
