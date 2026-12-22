"""Warsh rules (tariq al-Azraq) decided word by word, per the reference book.

Reference: « المغني المفيد في علم التجويد برواية ورش عن نافع من طريق الأزرق ».
Page numbers are the printed ones. Every function reads the vocalized Warsh
text as it is written and never rewrites it. Letters are (char, marks) tuples,
indexed over base letters only, like the glyph anchors.
"""
import re
from naql import groups, article_receiver, transfer_initial, HAMZA, TANWIN

HARAKAT = 'َُِ' + TANWIN
VOCAL = HARAKAT + 'ّٰ۪'          # a letter carrying one of these is not sakin
WASL_MARKS = '۪۬۟'
ISTILA = 'خصضغطقظ'


def has(marks, wanted):
    return any(m in marks for m in wanted)


def bases(letters):
    return ''.join(c for c, _ in letters).replace('ے', 'ي')


def ref(pages):
    return 'المغني المفيد في علم التجويد · ص ' + pages


def is_hamza(letter):
    return letter[0] in HAMZA or has(letter[1], 'ٕٔ')


# ---------------------------------------------------------------- همزة الوصل
def wasl_alif(letters):
    """Index of a hamzat al-wasl, bare or after و ف ب ك (pp. 168-173), or None.

    « ان » and « اذ » carry the same signs when they are the second of two
    hamzas; their alif is a real (eased) hamza, not a hamzat al-wasl.
    """
    if bases(letters) in ('ان', 'اذ'):
        return None
    for i in range(min(3, len(letters)-1)):
        char, marks = letters[i]
        if char == 'ا' and 'ٓ' not in marks:
            if i == 0 and not has(marks, WASL_MARKS):
                return None
            # ۟ without a vowel is a hamzat al-qat' dropped by naql: ا۟وْلَٰٓئِكَ
            if '۟' in marks and not has(marks, 'َُِ'):
                return None
            following = letters[i+1][1]
            if not has(following, VOCAL) or 'ّ' in following:
                return i
            # The article whose lam received the vowel of a hamza (naql), and
            # اوتمن whose radical hamza became a long waw.
            return i if article_receiver(letters) == i+1 else None
        if char not in 'وفبك' or has(marks, 'ّٰ'):
            return None
    return None


def article_kind(letters, i):
    """Rule of the article lam at index i (pp. 128-131)."""
    char, marks = letters[i+1]
    if has(letters[i][1], 'َُِ'):
        return 'moon'                                   # vowel of a dropped hamza: الٰن
    # الذي، التي، اليل: one written lam stands for two.
    if (char in 'ذت' and 'ّ' not in marks) or re.match('يل$', bases(letters)[i+1:]):
        return 'sun-lam'
    return 'sun' if char in 'تثدذرزسشصضطظلن' else 'moon'


# ------------------------------------------------------------------- الراءات
def ra_rule(letters, i):
    """'thin' or 'heavy' for the ra at index i, in connected reading (pp. 112-118)."""
    marks = letters[i][1]
    after = letters[i+1:]
    if has(marks, 'ٍِٖ۪'):
        return 'thin'
    word = bases(letters)
    if 'إبرهيم' in word or 'ابرهيم' in word or 'إسرآءيل' in word or 'إسراءيل' in word or 'عمرن' in word:
        return 'heavy'                                  # foreign names, p.116
    if after and after[0][0] in ISTILA and ('ْ' in marks or 'ٰ' in marks):
        return 'heavy'                                  # قرطاس، صراط
    if len(after) > 1 and after[0][0] == 'ا' and after[1][0] in ISTILA:
        return 'heavy'                                  # فراق
    if 'ضرار' in word or word.startswith('ذكرا'):
        return 'heavy'                                  # repeated ra; ذكرا and its class
    if not i:
        return 'heavy'
    before, bmarks = letters[i-1]
    if 'ِ' in bmarks:                                   # not an attached بـ / لـ
        return 'heavy' if i == 1 and before in 'بل' else 'thin'
    if before in 'يے' and not has(bmarks, VOCAL):
        return 'thin'
    if 'ْ' in bmarks and i > 1 and 'ِ' in letters[i-2][1]:
        return 'heavy' if before in 'صضغطقظ' else 'thin'
    return 'heavy'


# ------------------------------------------------------- مد البدل بعد النقل
# Hamza dropped by naql stays the cause of the badal (المغيّر بالنقل, pp. 143-144).
# After the article the written alif is long only in these words.
BADAL_ARTICLE = re.compile('^[وفبك]*(?:ا|ل)?ل(?:اخر|ايت|ايمن)')


def badal_after_naql(letters):
    """Indexes of the madd letter of a badal whose hamza was dropped or moved."""
    receiver = article_receiver(letters)
    if receiver is not None:
        if 'ٰ' in letters[receiver][1]:                 # الٰن
            return [receiver]
        return [receiver+1] if BADAL_ARTICLE.match(bases(letters)) else []
    if transfer_initial(letters):
        if 'ٓ' in letters[0][1]:                        # قل اٰ۬نتم: alif before a sukun, 6 counts
            return []
        if 'ٰ' in letters[0][1]:                        # اٰمن
            return [0]
        if len(letters) > 2 and letters[1][0] in 'وي' and not has(letters[1][1], VOCAL+'ْ'):
            return [1]                                  # اوتوا، ايمان
    return []


def silent_hamza_alif(letters):
    """Index of the alif left by a hamza whose vowel moved to the article (الَارْض)."""
    receiver = article_receiver(letters)
    if receiver is None or badal_after_naql(letters):
        return None
    return receiver+1 if letters[receiver+1][0] == 'ا' else None


# ------------------------------------------------------------------- التقليل
def taqlil(letters):
    """[(alif index, 'agreed' | 'preferred')] for the written sign of taqlil.

    Agreed: alif after ra, alif before a final kasra-bearing ra, and الكافرين.
    The other dhawat al-ya have fath and taqlil; the book puts taqlil first,
    which also goes with the tawassut of the badal shown here (pp. 183-191).
    """
    found = []
    for i, (char, marks) in enumerate(letters):
        if '۪' not in marks or (char == 'ا' and i == 0):
            continue
        if 'ٰ' in marks:                               # dagger alif on the letter
            target = i
        elif i+1 < len(letters) and letters[i+1][0] in 'اىيے':
            target = i+1
        else:
            continue
        after = letters[target+1:]
        agreed = (char == 'ر' or (after and after[0][0] == 'ر' and has(after[0][1], 'ٍِٖ')
                                  and len(after) <= 3)
                  or 'كفرين' in bases(letters))
        found.append((target, 'agreed' if agreed else 'preferred'))
    return found


# ---------------------------------------------------- إبدال الهمزة المفردة
# Words of the corpus whose first radical is a sakin hamza (pp. 154-155).
# « موتوا » and « فتاب » look alike but have no hamza.
# Matched on the base letters because the text already writes the madd letter.
IBDAL_FA = re.compile(
    '^(?:ا[وي]تمن'
    '|[أوفبل]*(?:ال|ل)?(?:[يتنم]و(?:من|خذ|مر|لون)|[يتن]وت(?:$|[يو]))'
    '|[أوفل]*[يتن]ا(?:ت(?:$|[يو]|ك)|مر|كل|خذ)|ياب$'
    '|[وف]ات(?:$|و)|فاذنوا)')
IBDAL_AYN = re.compile('^[ولف]*بيس(?:ما)?$')               # بئس, p.156


def ibdal(letters):
    """(index, 'fa' | 'ayn' | 'waw' | 'ya') for a single hamza turned into a madd
    letter, or into a vowelled waw / ya; None otherwise."""
    for i, (char, marks) in enumerate(letters):
        if i and '۬' in marks and 'َ' in marks:
            if char == 'و' and 'ُ' in letters[i-1][1]:
                return i, 'waw'                        # يواخذ، يودّ
            if char in 'يے' and 'ِ' in letters[i-1][1]:
                return i, 'ya'                         # ليلا
    word = bases(letters)
    if IBDAL_AYN.match(word):
        return word.index('ي'), 'ayn'
    if not IBDAL_FA.match(word):
        return None
    for i, (char, marks) in enumerate(letters):
        if i and char in 'اوي' and not has(marks, VOCAL+'ْ'):
            before = letters[i-1]
            if is_hamza(before) or i+1 >= len(letters) or 'ّ' in letters[i+1][1]:
                return None
            return i, 'fa'
    return None


# --------------------------------------------------------- الإدغام الصغير
MUTAJANIS = {'تد', 'دت', 'تط', 'طت', 'ذظ'}
MUTAQARIB = {'قك', 'تظ', 'دض', 'دظ', 'ذت', 'لر'}


def small_idgham(word, next_word):
    """[(index, family)] for a sakin letter merged in the next one (pp. 131-133, 177-182).

    Nun, tanwin, mim and the article have their own cards."""
    found = []
    article = wasl_alif(word)
    for i, (char, marks) in enumerate(word):
        if char not in 'بتدذطظقكل' or has(marks, VOCAL+'ْ'):
            continue
        if char == 'ل' and i+1 < len(word):             # article lam, lafz al-jalala
            continue
        following = word[i+1] if i+1 < len(word) else next_word[0] if next_word else None
        if not following or 'ّ' not in following[1] or (article is not None and i <= article):
            continue
        pair = char + following[0]
        family = ('same' if pair[0] == pair[1] else 'kindred' if pair in MUTAJANIS
                  else 'near' if pair in MUTAQARIB else None)
        if family:
            found.append((i, family))
    return found


# ------------------------------------------------------ الهمزتان من كلمتين
def two_hamzas(word, next_word):
    """Vowel pair of two hamzas meeting across two words (pp. 160-165), or None."""
    if not word or not next_word or word[-1][0] not in HAMZA:
        return None
    if next_word[0][0] != 'ا' or wasl_alif(next_word) is not None:
        return None
    first = next((v for v in 'َُِ' if v in word[-1][1]), None)
    if first is None:
        return None
    # « ان » of v.31 and « ا۪ذ » of v.133 write no vowel on the eased hamza.
    second = next((v for v in 'َُِ' if v in next_word[0][1]), 'ِ')
    name = {'َ': 'a', 'ُ': 'u', 'ِ': 'i'}
    return name[first] + name[second]


# ---------------------------------------------------------- ياءات الزوائد
def zawaid(letters):
    """Index of the letter carrying a small ya kept in wasl only (pp. 202-203)."""
    char, marks = letters[-1]
    return len(letters)-1 if 'ۦ' in marks and char not in 'هيے' else None


# -------------------------------------------------------------- اللامات
def lam_two_ways(letters):
    """Lam with two reported readings, taghliz preferred (pp. 123, 125)."""
    word = bases(letters)
    if re.match('^[وفبل]*(?:فصالا|مصلى)$', word):
        return word.rindex('ل')
    return None
