"""Tajweed of the whole mushaf, riwaya of Warsh by the way of al-Azraq.

Rules follow the reference book « المغني المفيد في علم التجويد برواية ورش عن
نافع من طريق الأزرق ». Words are read by lafz.parse; every rule looks at what is
pronounced before and after, not at the letters alone.

Modes: 'both' inside the verse; 'wasl' when joined to a neighbouring verse;
'waqf' when stopping at the end of the verse. A word inside a verse is always
read joined to the next one.
"""
import collections
import json
import re
from pathlib import Path
from lafz import parse, bases, groups, IGNORED, ALLAH, TAN, IQLAB

IBDAL = json.loads((Path(__file__).parent/'ibdal.json').read_text(encoding='utf-8'))
HEAVY = 'خصضغطقظ'
QALQALA = 'قطبجد'
THROAT = 'ءهعحغخ'
HIDE = 'تثجدذزسشصضطظفقك'
KINDRED = {'تد', 'دت', 'تط', 'ذظ'}
NEAR = {'قك', 'تظ', 'دض', 'دظ', 'ذت', 'لر'}
# Surahs whose verse ends have taqlil by agreement (p. 187).
TAQLIL_ENDS = {20, 53, 70, 75, 79, 80, 87, 91, 92, 93, 96}
LETTERS = {2, 3, 7, 10, 11, 12, 13, 14, 15, 19, 20, 26, 27, 28, 29, 30, 31, 32, 36, 38,
           40, 41, 42, 43, 44, 45, 46, 50, 68}
FOREIGN = re.compile('إسر[اآ]?ءيل|[إا]بر[ا]?هيم|عمر[ا]?ن$|^[إا]رم$')
# Ra of the pattern سِتْراً, heavy on the well-known reading (p. 116).
SITRA = re.compile('^[وف]?(?:ذكرا|سترا|حجرا|إ?ا?مرا|صهرا|وزرا)$')
TWO_LAMS = re.compile('^[وفبل]*(?:فصالا|مصلى)$')
LONG_LAMS = re.compile('^[أاوف]*(?:طال|فصلا|فصله|يصلحا)$')


class Item:
    """A pronounced unit, with its place."""
    __slots__ = ('w', 'u', 'i', 'next_verse')

    def __init__(self, w, u, i, next_verse=False):
        self.w, self.u, self.i, self.next_verse = w, u, i, next_verse


def sounds(units):
    return [u for u in units if u.t in 'CV']


def read_verse(words, hamza_before=None):
    """Units of each word; a word needs to know whether the last one ends in a hamza."""
    out, last = [], hamza_before
    for word in words:
        units = parse(word, last)
        spoken = sounds(units)
        if spoken:
            end = spoken[-1]
            last = end.v if end.t == 'C' and end.hz and end.v else None
        out.append(units)
    return out


def last_hamza(units_by_word):
    for units in reversed(units_by_word):
        spoken = sounds(units)
        if spoken:
            return spoken[-1].v if spoken[-1].t == 'C' and spoken[-1].hz else None
    return None


def ra_rule(word, units, i, waqf=False):
    """'thin' | 'heavy' | 'thin-two' | 'heavy-two' for the ra units[i] (pp. 112-119)."""
    u, before, after = units[i], units[:i], units[i+1:]
    name = bases(word)
    vowel = None if waqf else (u.v or u.tan)
    if name == 'بشرر':
        return 'thin'
    if vowel == 'i' or (u.im and not waqf):
        return 'thin'
    if name.endswith('فرق') and not u.v and not waqf:
        return 'thin-two'                                    # 26:63
    if FOREIGN.search(name):
        return 'heavy'
    if name.endswith('حيران') or name.endswith('اشراق'):
        return 'heavy-two'
    if re.search('ضرار|مدرار|إسرار|فرار', name) or (u.tan == 'a' and SITRA.match(name)):
        return 'heavy'
    follow = [x for x in after if x.t in 'CV']
    if follow and follow[0].t == 'V' and follow[0].v == 'a' and len(follow) > 1:
        follow = follow[1:]
        if follow[0].c in HEAVY:
            return 'heavy'                                   # الصراط , فراق
    elif u.sakin and follow and follow[0].c in HEAVY:
        return 'heavy'                                       # قرطاس , مرصادا
    prior = [x for x in before if x.t in 'CVW']
    if not prior or prior[-1].t == 'W':
        return 'heavy'
    p = prior[-1]
    if p.t == 'V':
        return 'thin' if p.v == 'i' or (waqf and p.im) else 'heavy'
    if p.v == 'i':
        prefix = p.c in 'بل' and all(x.c in 'وفء' and x.v == 'a' for x in prior[:-1])
        return 'heavy' if prefix else 'thin'                 # بِرَبِّ : attached kasra
    if p.v or p.tan or (p.c == 'ل' and u.sh):               # لِلرَّسُولِ : lam of the article
        return 'heavy'
    if p.c == 'ي':
        return 'thin'
    if not p.sh and len(prior) > 1 and prior[-2].t == 'C' and prior[-2].v == 'i':
        return 'heavy' if p.c in 'صضطظغق' else 'thin'
    return 'heavy'


class Verse:
    def __init__(self, sura, aya, words, before=None, after=None):
        self.sura, self.aya, self.words = sura, aya, words
        self.units = read_verse(words, last_hamza(before) if before else None)
        self.before, self.after = before, None
        if after:
            self.after = read_verse(after, last_hamza(self.units))
            self.after_words = after
        self.cards = collections.OrderedDict()
        self.first = next(i for i, x in enumerate(self.units) if x)
        self.last = max(i for i, x in enumerate(self.units) if x)

    # ------------------------------------------------------------- helpers
    def add(self, kind, w, ci, when='both', context=None):
        key = (kind, when, bool(context and context.get('next_verse')))
        card = self.cards.setdefault(key, {'kind': kind, 'when': when, 'targets': [], 'contexts': []})
        if [w, ci] not in card['targets']:
            card['targets'].append([w, ci])
        if context and context not in card['contexts']:
            card['contexts'].append(context)

    def join(self, w, ci, target, type_):
        """Context of a rule that lives between two words."""
        c = {'receiver_word': w, 'receiver_letter': ci, 'hamza_word': target.w, 'type': type_}
        if target.next_verse:
            c.update(next_verse=True, type='boundary', receiver_type=type_)
        return c

    def line(self):
        """Pronounced units of the verse and of the start of the next one."""
        items = []
        for w, units in enumerate(self.units):
            items += [Item(w, u, i) for i, u in enumerate(units) if u.t in 'CVW']
        self.length = len(items)
        for w, units in enumerate(self.after or []):
            if units:
                items += [Item(w, u, i, True) for i, u in enumerate(units) if u.t in 'CVW']
                break
        return items

    # --------------------------------------------------------------- rules
    def compile(self):
        self.opening = self.sura in LETTERS and self.aya == 1
        if self.opening:
            from muqattaat import opening
            opening(self)
        items = self.line()
        self.end = self.final_letter()[-1]
        for k in range(self.length):
            item = items[k]
            if self.opening and item.w == self.first and not item.next_verse:
                continue
            if self.sura == 42 and self.aya == 1 and item.w == self.first+1:
                continue
            self.letter(items, k)
        for w, units in enumerate(self.units):
            if units and not (self.opening and w == self.first) and not (self.sura == 42 and self.aya == 1 and w == 1):
                self.word(w, units)
        self.stop()
        return self.result()

    def letter(self, items, k):
        item = items[k]
        w, u, ci = item.w, item.u, item.u.ci
        word, units = self.words[w], self.units[w]
        first_word = w == self.first
        n = items[k+1] if k+1 < len(items) else None
        same = n is not None and n.w == w and not n.next_verse
        p = items[k-1] if k and items[k-1].w == w else None
        name = bases(word)
        when = 'wasl' if n is not None and n.next_verse else 'both'

        if u.t == 'W':
            self.add('wasl', w, ci, 'wasl' if first_word and ci == 0 else 'both')
            self.article(w, units, item.i)
            return
        if u.t == 'V':
            self.madd(items, k, n, same, when)
            return
        # ---------------------------------------------------- consonants
        c = u.c
        if c in HEAVY:
            self.add('heavy', w, ci)
        if c in 'نم' and u.sh:
            self.add('ghunna', w, ci)
        if u.sakin and c == 'ط' and n and n.u.c == 'ت' and n.u.sh:
            self.add('idgham-partial', w, ci)
        elif c in QALQALA and u.suk:
            self.add('qalqala', w, ci)
        if c == 'ل':
            self.lam(w, units, item.i, name)
        if c == 'ر' and u is not self.end:
            self.ra(w, word, units, item.i)
        if u.ishmam:
            self.add('ishmam', w, ci)
        if u.im and same and n.u.t != 'V':
            self.add('taqlil-agreed', w, ci)                 # رَء۪ا : the ra follows the hamza
        if u.ibdal:
            self.add('ibdal-waw' if c == 'و' else 'ibdal-ya', w, ci)
        if u.eased and not u.pair and not (same and n.u.t == 'V'):
            self.add('allai' if re.search('ال?[يے]$', name) and u.c == 'ء' and 'ء' not in name and 'ئ' not in name and name.endswith('الي')
                     else 'hamza-one-'+u.v, w, ci)
        elif u.eased and not u.pair:
            self.add('hamza-three', w, ci)
        if u.drop and item.i == 0 and not (same and n.u.t == 'V' and n.u.ci == ci):
            self.add('silent', w, ci, 'wasl' if first_word else 'both')
        if u.drop and item.i == 0 or u.pair:
            self.between_words(items, k)
        # ------------------------------------------------------- merging
        following = n
        if n is None or n.u.t != 'C':
            return
        f = n.u
        if u.sakin and c not in 'نم' and not u.suk and f.sh:
            article = p is not None and p.u.t == 'W' and c == 'ل' or (c == 'ل' and p and p.u.c == 'ل')
            pair = c+f.c
            if re.match('ء?ال(?:ذكرين|له$)', name):         # ءَآلذَّكَرَيْنِ , ءَآللَّهُ
                article = True
                if f.c != 'ل':
                    self.add('sun', w, ci)
            if not article:
                family = 'same' if c == f.c else 'kindred' if pair in KINDRED else 'near' if pair in NEAR else None
                if name == 'ماليه':                          # 69:28, the book prefers the other reading
                    self.add('ha-sakt-merged', w, ci, when, self.join(w, ci, n, 'idgham') if n.next_verse else None)
                elif family:
                    self.add('idgham-'+family, w, ci, when)
                elif pair != 'طت':
                    raise ValueError((self.sura, self.aya, word, pair))
        if u.tan or (c == 'ن' and u.sakin):
            self.nun(item, following, same, when, units)
        if c == 'م' and u.sakin:
            if not f.drop:
                kind = 'mim-hide' if f.c == 'ب' else 'mim-merge' if f.c == 'م' else 'mim-show'
                if following.next_verse and f.hz and re.search('(?:ه|ك|ت)م$', name):
                    # Before a hamza the plural mim is joined with a waw (صلة).
                    self.add('plural-sila', w, ci, 'wasl', self.join(w, ci, following, 'sila'))
                else:
                    context = self.join(w, ci, following, 'mim') if following.next_verse else None
                    self.add(kind, w, ci, when, context)

    def article(self, w, units, i):
        """Lam of the article after a hamzat al-wasl (pp. 128-131)."""
        name = bases(self.words[w])
        rest = [x for x in units[i+1:] if x.t in 'CV']
        if not rest or rest[0].c != 'ل' or ALLAH.match(name):
            return
        self.article_lam(w, rest, name)

    def article_lam(self, w, rest, name):
        lam, nxt = rest[0], rest[1] if len(rest) > 1 else None
        if lam.sh:
            if 'اول' in name or name.endswith('الي'):
                self.add('moon' if 'اول' in name else 'sun-lam', w, lam.ci)
            else:
                self.add('sun-lam', w, lam.ci)
        elif lam.sakin and nxt is not None and nxt.sh and not lam.suk:
            self.add('sun', w, lam.ci)
        elif lam.suk and not (nxt.c == 'ت' or name.endswith('الغوا')):
            self.add('moon', w, lam.ci)
        elif lam.v:
            self.add('moon', w, lam.ci)

    def lam(self, w, units, i, name):
        u, ci = units[i], units[i].ci
        prior = [x for x in units[:i] if x.t in 'CVW']
        if ALLAH.match(name) and u.sh:
            vowel = None
            wasl = next((x for x in units if x.t == 'W'), None)
            if not wasl:
                vowel = 'i' if units[i-1].v == 'i' else 'a'
            elif len([x for x in units[:i] if x.t == 'C']) > 1:
                vowel = [x for x in units[:units.index(wasl)] if x.t == 'C'][-1].v
            elif w == self.first:
                self.add('god-heavy', w, ci, 'waqf')
                before = [x for ws in (self.before or [])[-1:] for x in sounds(ws)]
                thin = bool(before) and (before[-1].v == 'i' or before[-1].tan or before[-1].sakin)
                self.add('god-thin' if thin else 'god-heavy', w, ci, 'wasl')
                return
            else:
                vowel = wasl.v
            self.add('god-thin' if vowel == 'i' else 'god-heavy', w, ci)
            return
        if prior and prior[-1].c == 'ل' and prior[-1].v and not prior[:-1] or (
                len(prior) > 1 and prior[-1].c == 'ل' and prior[-1].v and all(x.c in 'وف' and x.t == 'C' for x in prior[:-1])):
            rest = [x for x in units[i:] if x.t in 'CV']
            if u.sh and len(rest) > 1 and rest[1].c in 'ذت' and not rest[1].sh:
                self.add('sun-lam', w, ci)                   # لِلذِينَ
            elif (u.sakin or u.v) and 'ا' in groups(self.words[w])[ci+1][0] and u.v:
                self.add('moon', w, ci)                      # لِلِايمَٰنِ
            elif u.sakin and len(rest) > 1 and not (rest[1].c == 'ت' and u.suk):
                self.article_lam(w, rest, name)
        if u.v != 'a' and u.tan != 'a' or u.im:
            return
        spoken = [x for x in prior if x.t != 'W']
        p = spoken[-1] if spoken else None
        if TWO_LAMS.match(name) and p is not None and (p.c == 'ص' or p.t == 'V'):
            self.add('lam-two-ways', w, ci)
        elif LONG_LAMS.match(name) and p is not None and p.t == 'V' and spoken[-2].c in 'صطظ':
            self.add('lam-two-ways', w, ci)
        elif p is not None and p.t == 'C' and p.c in 'صطظ' and (p.v == 'a' or p.sakin):
            self.add('lam-heavy', w, ci)

    def ra(self, w, word, units, i):
        rule = ra_rule(word, units, i)
        self.add({'thin': 'ra-thin', 'heavy': 'ra-heavy', 'thin-two': 'ra-thin-two', 'heavy-two': 'ra-heavy-two'}[rule],
                 w, units[i].ci)

    def seat(self, units, u):
        """The letter that carries the tanwin sign."""
        i = units.index(u)
        if i+1 < len(units) and units[i+1].seat:
            return units[i+1].ci
        return u.ci

    def nun(self, item, following, same, when, units):
        u, f, w = item.u, following.u, item.w
        ci = self.seat(units, u) if u.tan else u.ci
        c = 'ء' if f.hz else f.c
        if f.drop or f.t != 'C' or f.pair:
            return
        if c in THROAT:
            kind = 'nun-show'
        elif c == 'ب':
            kind = 'nun-change'
        elif c in 'لر' and not same:
            kind = 'nun-plain-tanwin' if u.tan else 'nun-plain'
        elif c in 'ينمو' and not same:
            kind = 'nun-merge'
        elif c in 'يو':
            kind = 'nun-clear'
        elif c in HIDE:
            kind = 'nun-hide'
        else:
            return
        self.add(kind, w, ci, when, self.join(w, ci, following, 'nun') if following.next_verse else None)

    # ------------------------------------------------- meeting of two words
    def between_words(self, items, k):
        """Naql to the word before, or second of two hamzas; also seen from the verse before."""
        item = items[k]
        w = item.w
        prev = next((i for i in range(w-1, -1, -1) if sounds(self.units[i])), None)
        if prev is None:
            return
        self.meet(prev, self.units[prev], Item(w, item.u, item.i), self.units[w])

    def meet(self, w, units, item, next_units):
        u, spoken = item.u, sounds(units)
        end = spoken[-1]
        if u.pair:
            follow = [x for x in next_units if x.t in 'CV']
            pair = end.v+(u.v or end.v)
            f = follow[1] if len(follow) > 1 else None
            if f is not None and f.t == 'V' and f.ci == u.ci:
                kind = 'aal' if pair == 'aa' else pair
            elif pair in ('aa', 'ii', 'uu'):
                kind = f'{pair}-{6 if f is not None and (f.sakin or f.sh) else 2}'
                if bases(self.words[item.w] if not item.next_verse else '') in ('ان',) and pair == 'ii' and \
                        bases(self.words[w]) in ('هؤلاء', 'البغاء'):
                    kind = 'ii'                              # 2:30, 24:33
                if (self.sura, self.aya) in ((33, 32), (33, 50)):
                    kind = 'ii-free'
            else:
                kind = pair
            target = (item.w, u.ci) if not item.next_verse else (w, end.ci)
            context = {'receiver_word': w, 'receiver_letter': end.ci, 'hamza_word': item.w, 'type': 'hamza-'+kind}
            if item.next_verse:
                context.update(next_verse=True, type='boundary', receiver_type='hamza-'+kind)
            self.add('hamza-'+kind, *target, 'wasl' if item.next_verse else 'both', context)
            return
        if end.t == 'V':
            raise ValueError((self.sura, self.aya, 'naql after a long vowel', self.words[w]))
        kind = 'tanwin' if end.tan else 'between'
        ci = self.seat(units, end) if end.tan else end.ci
        context = self.join(w, ci, item, kind)
        self.add('naql-boundary' if item.next_verse else 'naql-'+kind, w, ci, 'wasl' if item.next_verse else 'both', context)

    # ----------------------------------------------------------- long vowels
    def madd(self, items, k, n, same, when):
        item = items[k]
        w, u, ci = item.w, item.u, item.u.ci
        word, units = self.words[w], self.units[w]
        name = bases(word)
        p = items[k-1].u if k and items[k-1].w == w else None
        n_u = n.u if n is not None else None
        end = w == self.last and not same
        mine = [x for x in units if x.t in 'CV']
        at = mine.index(u)
        zaida = u.small and u.v == 'i' and not same and p.c not in 'هي'
        sila = u.small and not same and u.v in 'ui' and p.c in 'هم'
        self.taqlil(items, k, n, same, end, name, p)
        if zaida:
            self.add('zawaid', w, ci)
        # Elided before a hamzat al-wasl.
        if not same and n_u is not None and n_u.t == 'W':
            if n.next_verse and not zaida and not sila:
                self.add('natural', w, ci, 'waqf')
            return
        if u.ibdal or IBDAL.get(IGNORED.sub('', word), [None])[0] == ci:
            self.add('ibdal-'+self.ibdal_kind(word), w, ci)
        if name in ('أنا', 'وأنا', 'فأنا', 'انا', 'أفأنا') and not u.madd and not units[at-1].sh or name == 'لكنا' and self.sura == 18:
            self.add('alif-wasl', w, ci, 'wasl' if end else 'both')
            if end:
                self.add('natural', w, ci, 'waqf')
            return
        if same:
            if n_u.eased and name.endswith('الي'):
                return                                       # اللاي has its own card
            if n_u.hz and not n_u.drop:
                prefix = re.match('[أوف]*(?:ي|ه)$', name[:ci+1]) and u.small
                self.add('separated' if prefix else 'connected', w, ci)
                return
            if n_u.sakin or n_u.sh:
                if u.v == 'a' and p.hz and at == 1 and not name.startswith('ءامين'):
                    self.add('farq' if n_u.c == 'ل' else 'hamza-substitution', w, ci)
                elif re.match('[أاف]*ريت', name) and p.c == 'ر':
                    self.add('arayta', w, ci)
                elif name.startswith('هانتم'):
                    self.add('hantum', w, ci)
                else:
                    self.add('required', w, ci)
                return
            if (self.sura, name) in ((11, 'ءالد'), (67, 'ءامنتم')) and at == 1:
                self.add('hamza-one-2', w, ci)
                return
            if self.sura == 10 and name == 'ءالن':
                self.add('alan' if at == 1 else 'natural', w, ci)
                return
        elif n_u is not None and n_u.hz and not n_u.drop:
            kind = 'major-sila' if u.small and p.c == 'ه' and u.v != 'a' else 'plural-sila' if u.small and p.c == 'م' and u.v == 'u' else 'separated'
            self.add(kind, w, ci, when, self.join(w, ci, n, 'madd') if n.next_verse else None)
            if n.next_verse and not zaida and not sila:
                self.badal_or_natural(w, ci, u, p, mine, at, name, 'waqf')
            return
        if end and sila and u.madd and n is None:            # joined to the next surah (47:39, 98:8)
            self.add('plural-sila' if p.c == 'م' else 'major-sila', w, ci, 'wasl')
            return
        stops = 'wasl' if end and (zaida or sila) else 'both'
        self.badal_or_natural(w, ci, u, p, mine, at, name, stops)

    def badal_or_natural(self, w, ci, u, p, mine, at, name, when):
        badal = p is not None and p.hz and not u.ibdal
        if badal:
            q = mine[at-2] if at > 1 else None
            sound_sakin = q is not None and q.sakin and q.c not in 'وي'
            if 'سرآءيل' in self.words[w] or 'إسراءيل' in name or sound_sakin:
                badal = False                                # القرءان , مسئولا , إسراءيل
        elif p is not None and p.c == 'ل' and self.after_article(w, u):
            badal = not (self.sura == 53 and self.aya == 49)
        self.add('badal' if badal else 'natural', w, ci, when)

    def after_article(self, w, u):
        """Madd of a hamza dropped after the article: اِ۬لَاخِرَةِ , بِالِايمَٰنِ , اُ۬لَٰنَ."""
        letters = groups(self.words[w])
        units = self.units[w]
        lam = units[units.index(u)-1] if units[units.index(u)-1].t == 'C' else units[units.index(u)-2]
        prior = units[units.index(lam)-1] if units.index(lam) else None
        if lam.sh or prior is None or not (prior.t == 'W' or prior.c == 'ل' and prior.v):
            return False
        if u.ci == lam.ci:
            return len(letters) == lam.ci+2                  # الَٰنَ
        return letters[lam.ci+1][0] == 'ا'

    def ibdal_kind(self, word):
        found = IBDAL.get(IGNORED.sub('', word))
        if not found:
            return 'fa'
        if found[1] == 'ayn':
            return 'ayn' if 'بيس' in bases(word) else 'ayn-other'
        return 'fa'

    def taqlil(self, items, k, n, same, end, name, p):
        u, w = items[k].u, items[k].w
        if not u.im:
            if w == self.last and same and n.u.c == 'ه' and self.sura in (79, 91) and name.endswith('يها'):
                self.add('fath-preferred', w, u.ci)
            return
        if n is not None and n.u.t == 'W' and not same and not n.next_verse:
            return
        rest = [x for x in self.units[w][self.units[w].index(u)+1:] if x.t in 'CV']
        before_ra = bool(rest) and rest[0].c == 'ر' and 'i' in (rest[0].v, rest[0].tan) and rest[0].t == 'C'
        tail = ''.join(c for c, _ in groups(self.words[w])[rest[0].ci+1:]) if before_ra else ''
        agreed = (p.c == 'ر' or p.hz and len(self.units[w]) > 1 and any(x.im and x.c == 'ر' for x in self.units[w])
                  or before_ra and re.fullmatch('|ي|ه|هم|هن|ها|كم|هما|نا|ك', tail)
                  or 'كفرين' in name
                  or (end and self.sura in TAQLIL_ENDS and not name.endswith('ها')))
        if name in ('أريكهم', 'اريكهم', 'جبارين', 'والجار'):
            agreed = False
        if IMALA_SIGN not in self.words[w]:
            self.add('taqlil-unmarked', w, u.ci)
        else:
            self.add('taqlil-agreed' if agreed else 'taqlil-preferred', w, u.ci)

    # ------------------------------------------------------- word by word
    def word(self, w, units):
        word, name = self.words[w], bases(self.words[w])
        clean = IGNORED.sub('', word)
        first = w == self.first
        spoken = sounds(units)
        for u in units:
            if u.t == '-' and not u.seat:
                self.add('silent', w, u.ci)
        # Article whose lam received the vowel of a hamza (naql, pp. 157-159).
        letters = groups(word)
        for i, u in enumerate(units):
            if u.c != 'ل' or u.t != 'C' or not u.v or u.ci+1 >= len(letters):
                continue
            prior = units[:i]
            opened = any(x.t == 'W' for x in prior) or (prior and all(x.t == 'C' and x.c in 'ولف' for x in prior) and prior[-1].c == 'ل')
            carrier = letters[u.ci+1][0] == 'ا' and u.ci+2 < len(letters) and (
                i+1 < len(units) and (units[i+1].t == '-' or (units[i+1].t == 'V' and units[i+1].ci == u.ci+1)
                                      or units[i+1].ci > u.ci+1))
            alan = name in ('الن', 'فالن', 'ءالن') and u.ci+2 == len(letters)
            if (opened and carrier) or alan:
                if carrier and opened and ALLAH.match(name):
                    continue
                if 'ۦ' in letters[u.ci][1]:
                    continue
                self.add('naql-article', w, u.ci, 'both',
                         {'receiver_word': w, 'receiver_letter': u.ci, 'hamza_word': w, 'type': 'article'})
                break
        if clean.startswith('أَوَاَمِنَ'):
            self.add('naql-between', w, 1, 'both', {'receiver_word': w, 'receiver_letter': 1, 'hamza_word': w, 'type': 'between'})
        # Lin before a hamza (p. 147).
        for i, u in enumerate(units):
            if u.t != 'C' or not u.suk or u.c not in 'وي' or i+1 >= len(units):
                continue
            h, p = units[i+1], next((x for x in reversed(units[:i]) if x.t == 'C'), None)
            if h.t != 'C' or not h.hz or p is None or p.v != 'a' or any(x.t == 'V' for x in units[:i] if x.ci > p.ci):
                continue
            if re.fullmatch('[وفبكل]*موئلا|[وفبكل]*الموءو?دة', name):
                continue
            self.lin(w, u.ci, h.ci, h is spoken[-1] and h.tan != 'a', name)
        # Words with a rule of their own.
        if name == 'سال' and self.sura == 70:
            self.add('ibdal-saal', w, 1)
        if name == 'النسي':
            self.add('ibdal-nasi', w, len(letters)-1)
        if name == 'منساته':
            self.add('ibdal-lam', w, 3)
        if re.search('الصبون|الصبين', name):
            self.add('ibdal-lam', w, name.index('ب'))
        if name == 'يضهون':
            self.add('ibdal-lam', w, 2)
        if name == 'ردا' and self.sura == 28:
            self.add('naql-word', w, 1)
        if name == 'تامنا':
            self.add('idgham-kabir', w, 3)
        if word.endswith('ِۦَ'):                             # ءَات۪يٰنِۦَ , 27:37
            self.add('zawaid', w, len(letters)-1)
        if name == 'مكني':
            self.add('idgham-kabir', w, 2)
        if self.sura == 69 and w == self.last and name == 'كتبيه' and clean.endswith('هْ') and self.aya == 18:
            self.add('ha-sakt', w, len(letters)-1, 'wasl')

    def lin(self, w, ci, hamza, final, name):
        end = final and w == self.last
        sawat = bool(re.fullmatch('[وفبكل]*سوءت.*', name))
        context = {'word': w, 'lin_letter': ci, 'hamza_letter': hamza,
                   'type': 'sawat' if sawat else 'terminal' if final else 'internal'}
        kind = 'lin-sawat' if sawat else 'lin-final' if final else 'lin-inside'
        self.add(kind, w, ci, 'wasl' if end else 'both', context)
        if end:
            self.add('lin-waqf', w, ci, 'waqf', context)

    # ------------------------------------------------ stopping at the verse end
    def final_letter(self):
        """Units of the last word when stopping: a ya zaida or the waw / ya of a
        pronoun is not read (pp. 140, 202)."""
        spoken = sounds(self.units[self.last])
        if len(spoken) > 1 and spoken[-1].t == 'V' and spoken[-1].small and spoken[-1].v in 'ui' and spoken[-2].c != 'ي':
            spoken = spoken[:-1]
        return spoken

    def stop(self):
        w = self.last
        if self.opening and w == self.first:
            return
        word, units, name = self.words[w], self.units[w], bases(self.words[w])
        spoken = self.final_letter()
        end = spoken[-1]
        if end.c == 'ر' and end.t == 'C':
            i = units.index(end)
            joined, stopped = ra_rule(word, units, i), ra_rule(word, units, i, waqf=True)
            if end.tan == 'a':
                stopped = joined
            simple = {'thin': 'ra-thin', 'heavy': 'ra-heavy', 'thin-two': 'ra-thin-two', 'heavy-two': 'ra-heavy-two'}
            if joined == stopped:
                self.add(simple[joined], w, end.ci)
            else:
                self.add(simple[joined], w, end.ci, 'wasl')
                self.add('ra-thin-waqf' if stopped.startswith('thin') else 'ra-heavy-waqf', w, end.ci, 'waqf')
        if end.t == 'V':
            return
        p = spoken[-2] if len(spoken) > 1 else None
        if end.tan == 'a' and end.c != 'ة':
            seat = self.seat(units, end)
            if 'ى' in word[-4:] or groups(word)[-1][0] == 'ى':
                self.add('natural', w, seat, 'waqf')
                self.add('taqlil-waqf', w, seat, 'waqf')
            else:
                self.add('iwad', w, seat, 'waqf')
            return
        if end.c in QALQALA and not end.suk:
            self.add('qalqala', w, end.ci, 'waqf')
        if p is None:
            return
        if end.c in 'وي' and p.t == 'C' and p.v == {'و': 'u', 'ي': 'i'}[end.c] and not end.sh and not end.sakin:
            self.add('natural-waqf', w, end.ci, 'waqf')
        if p.t == 'V' and not end.hz and not end.sh:
            natural = self.cards.get(('natural', 'both', False))
            if end.c == 'ة' or (natural and [w, p.ci] in natural['targets']):
                if natural and [w, p.ci] in natural['targets']:
                    natural['targets'].remove([w, p.ci])
                    self.add('natural', w, p.ci, 'wasl')
                self.add('stop-ta' if end.c == 'ة' else 'stop', w, p.ci, 'waqf')
        if p.t == 'C' and p.sakin and p.c in 'وي' and not end.hz and not p.sh:
            q = spoken[-3] if len(spoken) > 2 else None
            if q is not None and q.t == 'C' and q.v == 'a':
                self.add('lin-stop', w, p.ci, 'waqf')

    # --------------------------------------------------------------- output
    def result(self):
        # Rules between this verse and the next one, seen from here.
        if self.after:
            w2 = next(i for i, x in enumerate(self.after) if x)
            u2 = sounds(self.after[w2])
            head = self.after[w2][0]
            if head.t == 'C' and (head.drop or head.pair):
                self.meet(self.last, self.units[self.last], Item(w2, head, 0, True), self.after[w2])
        cards = []
        for card in self.cards.values():
            if card['targets']:
                card['targets'].sort()
                cards.append(card)
        return cards


IMALA_SIGN = '۪'


def compile_surah(sura, verses):
    """[[card, ...], ...] for the verses (lists of words) of one surah."""
    parsed, out = [], []
    for i, words in enumerate(verses):
        verse = Verse(sura, i+1, words, parsed[-1] if parsed else None,
                      verses[i+1] if i+1 < len(verses) else None)
        parsed.append(verse.units)
        out.append(verse.compile())
    return out
