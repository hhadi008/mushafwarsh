"""Reading units of the vocalized Warsh source (KFGQPC Warsh v10).

`parse` turns a written word into what is pronounced: consonants with their
vowel, long vowels, silent letters and hamzat al-wasl. Every unit keeps `ci`,
the index of the base letter it is drawn on, so that a rule can point at it.
The displayed text is never rewritten.
"""
import re

LETTERS = '\u0621-\u063a\u0641-\u064a\u0671\u06d2\u06d3'
BASE = re.compile('['+LETTERS+']')
FATHA, DAMMA, KASRA, SUKUN, SHADDA = '\u064e', '\u064f', '\u0650', '\u0652', '\u0651'
SHORT = {FATHA: 'a', DAMMA: 'u', KASRA: 'i'}
TAN = {'ً': 'a', 'ٗ': 'a', 'ٌ': 'u', 'ٞ': 'u', 'ٍ': 'i', 'ٖ': 'i'}
IMALA, DOT, ZERO, MADDA, DAGGER, IQLAB = '۪', '۬', '۟', 'ٓ', 'ٰ', 'ۢ'
HAMZA = 'ءأإؤئ'
SMALL = {'ٰ': 'a', 'ۥ': 'u', 'ۦ': 'i', 'ۧ': 'i'}
IGNORED = re.compile('[\u200f\u06d6\u06de\u06e9]')

# Lexical spellings that the signs alone do not settle.
SECOND_HAMZA = ('اَ۟نزِلَ', 'اَ۟لْقِيَ', 'اَ۟شْهِدُواْ')      # 38:7, 54:25, 43:18
# Signs missing in the source; used to read the word, never to display it.
MISSING_SIGN = {'فنَجْعَل': 'فَنَجْعَل', '\u0623\u064e\u0646\u0651\u064e\u0647\u0645': '\u0623\u064e\u0646\u0651\u064e\u0647\u064f\u0645', 'بُرهَٰنَكُمُۥٓ': 'بُرْهَٰنَكُمُۥٓ', 'أَو': 'أَوْ',
                'لِيَسُـُٔواْ': 'لِيَسُۥٓـُٔواْ', 'أَيَيْدٖ': 'أَيْدٖ'}
# After the article, the written alif is long only in these words (hamza followed by a madd).
BADAL_ARTICLE = re.compile(
    'ل(?:اخر|ايت|اية|اثمين|افلين|اصال|امرون|امنين|الهة|ازفة|افاق|ان$)')
# The name of Allah, not اللهب , اللهو , للهدى.
ALLAH = re.compile('^[أوفبت]*(?:الله(?:م)?|لله)$')


class Unit:
    """t: 'C' consonant, 'V' long vowel, '-' silent letter, 'W' hamzat al-wasl."""
    __slots__ = ('t', 'ci', 'c', 'v', 'tan', 'sh', 'suk', 'im', 'hz', 'madd', 'small', 'drop',
                 'eased', 'pair', 'ibdal', 'iqlab', 'ishmam', 'seat', 'marks', 'start')

    def __init__(self, t, ci, c='', **kw):
        for name in self.__slots__:
            setattr(self, name, None)
        self.t, self.ci, self.c, self.marks = t, ci, c, ''
        for key, value in kw.items():
            setattr(self, key, value)

    @property
    def sakin(self):
        return self.t == 'C' and not self.v and not self.tan and not self.sh

    def __repr__(self):
        flags = ''.join(n[0].upper() for n in ('sh', 'suk', 'im', 'hz', 'madd', 'drop', 'eased', 'pair', 'ibdal') if getattr(self, n))
        return f'{self.t}{self.ci}{self.c}{self.v or ""}{"N"+self.tan if self.tan else ""}{"."+flags if flags else ""}'


def groups(word):
    starts = [m.start() for m in BASE.finditer(word)]
    return [(word[s], word[s+1:starts[i+1] if i+1 < len(starts) else len(word)])
            for i, s in enumerate(starts)]


def bases(word):
    return ''.join(BASE.findall(word)).replace('ے', 'ي').replace('ۓ', 'ي')


def _raw(word):
    """[(ci, char, marks)], the hamza written on a tatweel being its own entry."""
    out, ci = [], -1
    word = IGNORED.sub('', word)
    i = 0
    while i < len(word):
        char = word[i]
        j = i+1
        while j < len(word) and not BASE.match(word[j]) and word[j] != 'ـ':
            j += 1
        marks = word[i+1:j]
        if BASE.match(char):
            ci += 1
            out.append([ci, char, marks])
        elif char == 'ـ':
            if any(h in marks for h in 'ٕٔ'):
                out.append([max(ci, 0), 'ء', marks])
            elif any(v in marks for v in SHORT):            # نُحْـِۧيَ : the first ya of يُحْيِيَ
                out.append([ci, 'ي', marks.replace('ۧ', '')])
            elif out:
                out[-1][2] += marks
        elif out:
            out[-1][2] += word[i:j]
        i = j
    return out


def _vowel(marks):
    return next((SHORT[m] for m in marks if m in SHORT), None)


def article_lam(raw, k):
    """True when raw[k] is an article lam bearing the vowel of a dropped hamza."""
    return (raw[k][1] == 'ل' and k+1 < len(raw) and SHADDA not in raw[k][2]
            and _vowel(raw[k][2]) is not None
            and ((raw[k+1][1] == 'ا' and k+2 < len(raw))
                 or (DAGGER in raw[k][2] and raw[k+1][1] == 'ن' and k+2 == len(raw))))


def parse(word, after_hamza=False):
    """Units of one word. `after_hamza`: the word before ends with a vowelled hamza."""
    word = IGNORED.sub('', word)
    word = MISSING_SIGN.get(word, word)
    raw, out = _raw(word), []

    def before():
        return next((u for u in reversed(out) if u.t in 'CV'), None)

    for k, (ci, char, marks) in enumerate(raw):
        c = char.replace('ے', 'ي').replace('ۓ', 'ي').replace('ى', 'ا')
        nxt = raw[k+1] if k+1 < len(raw) else None
        v = _vowel(marks)
        tan = next((TAN[m] for m in marks if m in TAN), None)
        sh, suk, madd = SHADDA in marks, SUKUN in marks, MADDA in marks
        im = IMALA in marks
        small = [SMALL[m] for m in marks if m in SMALL]
        hz = char in HAMZA or any(h in marks for h in 'ٕٔ')
        p = before()

        article = k and char in 'اى' and article_lam(raw, k-1) and len(out) > 1 and (
            out[-2].t == 'W' or out[-2].c == 'ل' and out[-2].v)

        def unit(t, **kw):
            u = Unit(t, ci, c, **kw)
            u.marks = marks
            out.append(u)
            return u

        def longs(target_im=None):
            for s in small:
                unit('V', v=s, madd=madd, small=True, im=target_im)

        if char == 'ا' and k == 0:
            _initial(raw, marks, v, small, madd, after_hamza, unit, word)
            continue
        if char in 'اى':
            if article:                                     # بِالِاثْمِ , اِ۬لَاخِرِ
                if out[-1].v == 'a' and BADAL_ARTICLE.search(bases(word)):
                    unit('V', v='a', madd=madd)
                else:
                    unit('-')
            elif tan or (IQLAB in marks and v == 'a') or (v == 'a' and k == len(raw)-1):
                p.tan, p.v = 'a', None
                p.iqlab = IQLAB in marks
                unit('-', seat=True)
            elif DOT in marks and small:                    # ءَاٰ۬مَنتُم : eased hamza, then its madd
                unit('C', v='a', hz=True, eased=True)
                longs()
            elif v and DOT in marks:                        # وَاَ۬للَّهُ
                unit('W')
            elif v:                                         # أَوَاَمِنَ , لِاَهَبَ
                unit('C', v=v, hz=True, drop=p.v == 'a', ibdal=p.v != 'a')
            elif suk or ZERO in marks:
                unit('-')
            elif small:
                unit('V', v='a', madd=madd, im=p.im if p else None)
            elif raw[k-1][1] == 'ل' and out[-1].v == 'u' and nxt:   # اَ۬لُّاول۪ىٰ
                unit('-')
            elif (char == 'ا' and nxt and not madd and _internal_wasl(raw, k)):
                unit('W')
            elif p and p.t == 'C' and p.v == 'a':
                unit('V', v='a', madd=madd, im=p.im)
            elif p and p.t == 'V' and p.v == 'u' and not nxt:
                unit('-')                                   # تَرِثُوا
            else:
                unit('?')
            continue
        if c == 'ي' and hz and suk and marks.index(SUKUN) < min(marks.index(h) for h in 'ٕٔ' if h in marks):
            unit('C', suk=True)                             # شَئْاٗ : lin, then hamza
            c = 'ء'
            unit('C', hz=True, v=v, tan=tan)
            continue
        if c == 'ي' and hz and madd:                        # خَطِيَٓٔتِے
            unit('V', v='i', madd=True)
            c = 'ء'
            unit('C', hz=True, v=v, tan=tan)
            longs()
            continue
        if c in 'وي' and not hz and not sh and not v and not tan and not im:
            glide = {'و': 'u', 'ي': 'i'}[c]
            if small and p and p.v == 'a':                  # هَد۪يٰكُمْ , اَ۬لصَّلَوٰةَ
                unit('V', v='a', madd=madd, im=p.im)
                continue
            if nxt and BASE.match(nxt[1]) and nxt[1] in 'اى' and any(m in TAN or m == IQLAB or m in SHORT for m in nxt[2]):
                unit('C')                                   # لَهْواٗ : tanwin written on the alif
                continue
            if p and (p.v == glide or p.t == 'W') and p.t in 'CW' and not (p.t == 'C' and p.v != glide):
                if suk:
                    unit('-')
                else:
                    unit('V', v=glide, madd=madd)
                continue
            if out and out[-1].t == 'W':                    # اَ۪يتِنَا : radical hamza after hamzat al-wasl
                unit('V', v=glide, madd=madd, ibdal=True)
                continue
            if c == 'ي' and p and p.v == 'a' and p.t == 'C' and not suk and (not nxt or nxt[1] == 'ي'):
                if nxt:
                    unit('-')                               # بِأَييَّٰمِ
                else:
                    unit('V', v='a', im=True)               # اَ۬لَاعْلَي
                continue
            if k == 0:                                      # وأَغْرَقْنَآ : vowel missing in the source
                unit('C', v='a')
                continue
        if char not in HAMZA+'اىويےۓ' and hz:               # فَادَّٰرَٰٔتُمْ : a sakin hamza after the ra
            unit('C', v=v)
            c = 'ء'
            unit('C', hz=True, suk=True)
            continue
        if c == 'و' and suk and ZERO in marks:              # اَوْ۟نَبِّئُكُم
            c = 'ء'
            unit('C', v='u', hz=True, eased=True)
            continue
        if c == 'ن' and marks.endswith('ِۦَ'):              # ءَات۪يٰنِۦَ
            unit('C', v='i')
            c = 'ي'
            unit('C', v='a', small=True)
            continue
        if char == 'أ' and madd and not v:                  # لَأٓيَٰتٖ
            unit('C', hz=True, v='a')
            unit('V', v='a')
            continue
        if c == 'ل' and not marks and nxt and nxt[1] == 'ه' and out and (out[-1].c == 'ل') and re.fullmatch('[وفا]*لله', bases(word)):
            unit('C', v='a', sh=True)                       # لِلهِ
            unit('V', v='a')
            continue
        if c == 'ل' and out and (out[-1].t == 'W' or (out[-1].c == 'ل' and out[-1].v)) and nxt and not marks and SHADDA not in nxt[2]:
            if nxt[1] in 'ذت' or (nxt[1] == 'ي' and SUKUN in nxt[2]):
                unit('C', v='a', sh=True)                   # one written lam for two: الذِي , اليْلِ
                continue
        if IMALA in marks and c == 'ل' and nxt and nxt[1] == 'ے' and SUKUN in nxt[2]:
            unit('C', v='a', sh=True)                       # اَ۬ل۪ےْ : allāʾi with an eased hamza
            unit('V', v='a')
            out.append(Unit('C', nxt[0], 'ء', v='i', hz=True, eased=True))
            break
        u = Unit('C', ci, 'ء' if hz else c, v=v, tan=tan, sh=sh, suk=suk, hz=hz, iqlab=IQLAB in marks)
        u.marks = marks
        if v and IQLAB in marks and k == len(raw)-1:
            u.tan, u.v = v, None
        if im and c == 'ي' and p and p.hz and nxt and SHADDA in nxt[2]:
            u.c, u.hz, u.v, u.eased = 'ء', True, 'i', True  # أَي۪مَّةَ : the sign marks the easing
            im = False
        if DOT in marks and not v and c == 'س':
            u.v, u.ishmam = 'i', True
        if im and not v:
            u.v, u.im = 'a', True
        if DOT in marks and v == 'a' and c in 'وي':
            u.ibdal = True
        if char == 'أ' and ZERO in marks:                   # أَ۟ذَا : two hamzas on one alif
            out.append(u)
            out.append(Unit('C', ci, 'ء', v='i', hz=True, eased=True))
            continue
        out.append(u)
        c = u.c
        longs(u.im)
        if c == 'ل' and sh and v == 'a' and not small and nxt and nxt[1] == 'ه' and ALLAH.search(bases(word)):
            unit('V', v='a')                                # the unwritten alif of the name
        if 'ۨ' in marks:
            out.append(Unit('C', ci, 'ن'))
    for i, u in enumerate(out):                             # أَئِنَّكُمْ
        if i and u.hz and u.v == 'i' and out[i-1].hz and out[i-1].v == 'a':
            u.eased = True
    return out


def _internal_wasl(raw, k):
    """Alif after a prefix that is not pronounced: وَالذِينَ , فَاتَّقُواْ , لَافْتَدَوْاْ."""
    if any(MADDA in m or DAGGER in m for _, _, m in raw[:k]):
        return False
    if not re.fullmatch('[أا]?[وف]?ل?[بكلتو]?', ''.join(c for _, c, _ in raw[:k])):
        return False
    if any(_vowel(m) is None for _, _, m in raw[:k]):
        return False
    _, char, marks = raw[k+1]
    if article_lam(raw, k+1):
        return True
    if char == 'ل' and IMALA in marks and raw[k+2][1:] == ['ے', SUKUN]:
        return True                                         # وَال۪ےْ
    if (IMALA in marks or DAGGER in marks) and SHADDA not in marks:
        return False
    bare = _vowel(marks) is None and not any(m in TAN for m in marks)
    if not bare:
        return SHADDA in marks
    return not (k+2 < len(raw) and raw[k+2][1] in 'اى' and any(m in TAN or m == IQLAB for m in raw[k+2][2]))


def _initial(raw, marks, v, small, madd, after_hamza, unit, word):
    """The alif that opens a word: wasl, dropped, eased or replaced hamza."""
    first = next((m for m in marks if m in DOT+IMALA+ZERO+FATHA+DAMMA+KASRA), None)
    sign = any(m in marks for m in DOT+IMALA+ZERO)
    follow = raw[1] if len(raw) > 1 else None
    if after_hamza and bases(word) in ('ال', 'الهة', 'اية') and '۟' in marks:
        unit('C', v='a', hz=True, pair=True, eased=True)    # جَآءَ ا۟لَ : the madd is not written
        unit('V', v='a')
    elif small:                                             # اٰمَنَ ; آٰنتُمُۥٓ
        unit('C', v='a', hz=True, drop=True)
        unit('V', v='a', madd=madd)
    elif word in SECOND_HAMZA:
        unit('C', v='a', hz=True, drop=True)
        unit('C', v='u', hz=True, eased=True)
    elif sign and first in DOT+IMALA+ZERO:
        # The sign comes first: second of two hamzas, or damma dropped by naql.
        if first == ZERO and not after_hamza:
            unit('C', v=v or 'u', hz=True, drop=True)
        else:
            unit('C', v=v or ('i' if first == IMALA else after_hamza), hz=True, pair=True, eased=True)
    elif sign:
        if (first and ZERO in marks and follow and _vowel(follow[2]) is not None and SHADDA not in follow[2]
                and not article_lam(raw, 1)) and v == 'a':
            unit('C', v='a', hz=True, drop=True)            # اَ۟ذَا : naql, then the eased hamza
            unit('C', v='i', hz=True, eased=True)
        elif after_hamza and word.startswith('اُ۟مَّةٗ'):
            unit('C', v=v, hz=True, pair=True, eased=True)
        else:
            unit('W', v=v)
    elif v is None:
        unit('C', v=after_hamza or None, hz=True, pair=True, eased=True)
    else:
        unit('C', v=v, hz=True, drop=True)
