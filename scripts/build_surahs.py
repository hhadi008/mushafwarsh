"""Compile the verses, word outlines and tajweed cards of surahs 2 to 114.

    python3 scripts/build_surahs.py [--cards-only]
    node scripts/build_damma.cjs

Sources: scripts/source/warsh-v10.json (KFGQPC Warsh v10, words never rewritten;
Al-Baqara keeps the application's 286-verse division) and fonts/warsh-source.ttf.

Output
  data/surahs.js          const SURAHS=[[number, name, verses], ...]
  data/cards.json         texts of the cards, once for the whole Quran
  data/outlines.json      every glyph outline, once, drawn at the origin
  data/surahs/NNN.json    verses, words (glyph, x, y, letters) and cards of a surah

The cards are deterministic rule selections, not a certification or a complete
enumeration of all Warsh reading combinations.
"""
import argparse
import collections
import json
from pathlib import Path

from cards import BOUNDARY, DEFS, PAGES, SOURCES, ref
from lafz import BASE
from tajwid import compile_surah

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT/'data'
NAMES = '''الفاتحة البقرة آل_عمران النساء المائدة الأنعام الأعراف الأنفال التوبة يونس هود يوسف الرعد إبراهيم
الحجر النحل الإسراء الكهف مريم طه الأنبياء الحج المؤمنون النور الفرقان الشعراء النمل القصص العنكبوت الروم
لقمان السجدة الأحزاب سبأ فاطر يس الصافات ص الزمر غافر فصلت الشورى الزخرف الدخان الجاثية الأحقاف محمد
الفتح الحجرات ق الذاريات الطور النجم القمر الرحمن الواقعة الحديد المجادلة الحشر الممتحنة الصف الجمعة
المنافقون التغابن الطلاق التحريم الملك القلم الحاقة المعارج نوح الجن المزمل المدثر القيامة الإنسان
المرسلات النبأ النازعات عبس التكوير الانفطار المطففين الانشقاق البروج الطارق الأعلى الغاشية الفجر البلد
الشمس الليل الضحى الشرح التين العلق القدر البينة الزلزلة العاديات القارعة التكاثر العصر الهمزة الفيل قريش
الماعون الكوثر الكافرون النصر المسد الإخلاص الفلق الناس'''.split()
WHEN = ['both', 'wasl', 'waqf']


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def load_source():
    surahs = collections.OrderedDict()
    for surah, aya, page, juz, text in json.loads((ROOT/'scripts/source/warsh-v10.json').read_text(encoding='utf-8')):
        surahs.setdefault(surah, []).append({'aya_no': aya, 'page': page, 'jozz': juz, 'words': text.split()})
    return surahs


def number(x):
    return int(x) if x == int(x) else round(x, 3)


class Shaper:
    """Words shaped once with HarfBuzz; the outlines are shared between words."""

    def __init__(self, font_path):
        import uharfbuzz as hb
        from fontTools.ttLib import TTFont
        self.hb, self.tt = hb, TTFont(font_path)
        self.order, self.glyphs = self.tt.getGlyphOrder(), self.tt.getGlyphSet()
        self.font = hb.Font(hb.Face(font_path.read_bytes()))
        hb.ot_font_set_funcs(self.font)
        self.outlines, self.ids, self.cache = [], {}, {}

    def outline(self, name):
        """Index of the outline of a glyph, None when it draws nothing."""
        if name not in self.ids:
            from fontTools.pens.boundsPen import BoundsPen
            from fontTools.pens.svgPathPen import SVGPathPen
            from fontTools.pens.transformPen import TransformPen
            flip, pen, bounds = (1, 0, 0, -1, 0, 0), SVGPathPen(self.glyphs), BoundsPen(self.glyphs)
            self.glyphs[name].draw(TransformPen(pen, flip))
            self.glyphs[name].draw(TransformPen(bounds, flip))
            self.ids[name] = None
            if pen.getCommands():
                self.ids[name] = len(self.outlines)
                self.outlines.append({'d': pen.getCommands(), 'box': [number(x) for x in bounds.bounds]})
        return self.ids[name]

    def word(self, text):
        """[text, advance, [[outline, x, y, letters, damma?], ...]]"""
        if text in self.cache:
            return self.cache[text]
        starts = [m.start() for m in BASE.finditer(text)]
        ends = starts[1:]+[len(text)]
        buffer = self.hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        self.hb.shape(self.font, buffer)
        infos = buffer.glyph_infos
        assert all(info.codepoint for info in infos), ('Missing glyph', text)
        clusters = sorted({info.cluster for info in infos})
        cluster_end = dict(zip(clusters, clusters[1:]+[len(text)]))
        x, placed = 0, []
        for info, pos in zip(infos, buffer.glyph_positions):
            letters = [i for i, s in enumerate(starts) if info.cluster <= s < cluster_end[info.cluster]]
            if not letters:
                letters = [i for i, s in enumerate(starts) if s <= info.cluster < ends[i]]
            outline = self.outline(self.order[info.codepoint])
            if outline is not None:
                entry = [outline, x+pos.x_offset, -pos.y_offset, letters]
                if any('ُ' in text[starts[i]:ends[i]] for i in letters) or (not letters and 'ُ' in text):
                    entry.append(1)
                placed.append(entry)
            x += pos.x_advance
        self.cache[text] = [text, x, placed]
        return self.cache[text]

    def meta(self):
        head, hhea = self.tt['head'], self.tt['hhea']
        return {'upem': head.unitsPerEm, 'ascent': hhea.ascent, 'descent': -hhea.descent}


def card_texts(used):
    """Card definitions: number -> texts shown by the application."""
    cards = []
    for kind in used:
        title, hint, explain, color, source = DEFS[kind]
        card = {'kind': kind, 'title': title, 'hint': hint, 'explain': explain, 'color': color,
                'source': SOURCES.get(source, '')}
        if kind in PAGES:
            card['reference'] = ref(PAGES[kind])
        cards.append(card)
    return {'boundary': BOUNDARY, 'cards': cards}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--cards-only', action='store_true', help='keep the words and outlines already compiled')
    only = parser.parse_args().cards_only
    source = load_source()
    assert len(NAMES) == len(source) == 114
    compiled = {s: compile_surah(s, [v['words'] for v in verses]) for s, verses in source.items() if s != 1}
    count = collections.Counter()
    for verses in compiled.values():
        for i, cards in enumerate(verses):
            assert cards, ('No card', i+1)
            for card in cards:
                count[card['kind']] += len(card['targets'])
    used = [kind for kind in DEFS if kind in count]
    index = {kind: i for i, kind in enumerate(used)}
    dump(DATA/'cards.json', card_texts(used))
    names = [[s, NAMES[s-1].replace('_', ' '), len(v)] for s, v in source.items()]
    (DATA/'surahs.js').write_text('const SURAHS='+json.dumps(names, ensure_ascii=False, separators=(',', ':'))+';\n',
                                  encoding='utf-8')
    (DATA/'surahs').mkdir(exist_ok=True)
    shaper = None if only else Shaper(ROOT/'fonts/warsh-source.ttf')
    for s, cards in compiled.items():
        path = DATA/f'surahs/{s:03}.json'
        if only:
            data = json.loads(path.read_text(encoding='utf-8'))
        else:
            words = list(dict.fromkeys(w for v in source[s] for w in v['words']))
            place = {w: i for i, w in enumerate(words)}
            data = {'surah': s, 'words': [shaper.word(w) for w in words],
                    'verses': [[v['page'], v['jozz'], [place[w] for w in v['words']]] for v in source[s]]}
        data['cards'] = [[[index[c['kind']], WHEN.index(c['when']), c['targets'], *([c['contexts']] if c['contexts'] else [])]
                          for c in verse] for verse in cards]
        dump(path, data)
    if shaper:
        dump(DATA/'outlines.json', {**shaper.meta(), 'outlines': shaper.outlines})
        print(len(shaper.cache), 'distinct words,', len(shaper.outlines), 'outlines')
    print(sum(map(len, compiled.values())), 'verses,', len(used), 'cards,', sum(count.values()), 'marked letters')


if __name__ == '__main__':
    main()
