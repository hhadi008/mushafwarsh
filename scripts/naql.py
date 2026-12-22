"""Naql annotations for the bundled, already vocalized Warsh source.

Recognize its written transfer, never infer a new reading from arbitrary Arabic.
Reference: al-Mughni al-mufid, printed pp. 157-159 (PDF pp. 158-160).
Verse-boundary transfers are explicitly restricted to wasl mode.
"""
import re

BASE = re.compile('[\u0621-\u063a\u0641-\u064a\u0671\u06d2]')
VOWELS = 'َُِ'
TANWIN = 'ًٌٍٖٗٞ'
HAMZA = 'ءأإآؤئ'
REFERENCE = 'المغني المفيد في علم التجويد · ص ١٥٧–١٥٩'


def groups(word):
    starts = [m.start() for m in BASE.finditer(word)]
    return [(word[start], word[start+1:starts[i+1] if i+1<len(starts) else len(word)])
            for i, start in enumerate(starts)]


def article_receiver(letters):
    """A vocalized article lam before the source's elided hamza carrier."""
    for i, (char, marks) in enumerate(letters):
        if char != 'ل' or 'ّ' in marks or not any(v in marks for v in VOWELS):
            continue
        before = ''.join(c for c, _ in letters[:i])
        # Ordinary article, including attached conjunction/preposition prefixes;
        # and the contracted li + al article (للـ).
        if not (re.fullmatch('[وفبك]*ا', before) or re.fullmatch('[وف]*ل', before)):
            continue
        following = letters[i+1:]
        # Excludes standalone ألا (also encoded with a bare alif after two hamzas).
        if len(following) >= 2 and following[0][0] == 'ا':
            return i
        # الآن in this source has its long alif on the lam as a dagger alif.
        if len(following) == 1 and following[0][0] == 'ن' and 'ٰ' in marks:
            return i
    return None


def previous_receiver(letters):
    if not letters:
        return None
    i = len(letters)-1
    # Ignore the written, unpronounced plural alif, as in خلوا إلى.
    if i and letters[i][0] == 'ا' and letters[i-1][0] == 'و' and any(m in letters[i][1] for m in 'ْ۟'):
        i -= 1
    # Accusative tanwin can be on the letter before its written alif.
    if i and letters[i][0] == 'ا' and any(m in letters[i-1][1] for m in 'ًٗ'):
        i -= 1
    char, marks = letters[i]
    if any(m in marks for m in TANWIN):
        return i, 'tanwin'
    if char in HAMZA or any(m in marks for m in 'ّٕٔ'):
        return None
    # A transferred vowel is explicit in this vocalized source. A plain sukun
    # without that written change is insufficient to assert naql.
    if not any(v in marks for v in VOWELS):
        return None
    if char in 'اى':
        return None
    if i and ((char == 'و' and 'ُ' in letters[i-1][1]) or
              (char in 'يے' and 'ِ' in letters[i-1][1])):
        return None  # Madd letter, unlike a consonantal/layyin waw or ya.
    return i, 'between'


def transfer_initial(letters):
    if not letters or letters[0][0] != 'ا':
        return False
    marks = letters[0][1]
    if '۬' in marks or '۪' in marks:
        return False
    return not ('۟' in marks and any(v in marks for v in VOWELS))


def naql_cards(words, next_words=None):
    parsed = [groups(w) for w in words]
    found = {'article': [], 'between': [], 'tanwin': [], 'boundary': []}
    contexts = {'article': [], 'between': [], 'tanwin': [], 'boundary': []}
    for wi, letters in enumerate(parsed):
        receiver = article_receiver(letters)
        if receiver is not None:
            found['article'].append([wi, receiver])
            contexts['article'].append({'receiver_word': wi, 'receiver_letter': receiver,
                                        'hamza_word': wi, 'type': 'article'})
            continue
        if wi == 0 or not transfer_initial(letters):
            continue
        previous = previous_receiver(parsed[wi-1])
        if previous is None:
            continue
        ci, context = previous
        found[context].append([wi-1, ci])
        contexts[context].append({'receiver_word': wi-1, 'receiver_letter': ci,
                                  'hamza_word': wi, 'type': context})
    if next_words and parsed:
        first = next((i for i, w in enumerate(next_words) if groups(w)), None)
        previous = previous_receiver(parsed[-1])
        if first is not None and previous and transfer_initial(groups(next_words[first])):
            ci, receiver_type = previous
            found['boundary'].append([len(words)-1, ci])
            contexts['boundary'].append({'receiver_word': len(words)-1, 'receiver_letter': ci,
                                         'hamza_word': first, 'next_verse': True,
                                         'receiver_type': receiver_type, 'type': 'boundary'})
    descriptions = {
        'article': ('النقل إلى لام التعريف',
                    'نقلت حركة همزة القطع إلى لام التعريف الساكنة، وحذفت الهمزة لفظًا. '
                    'السهم يشير إلى اللام التي تلقت الحركة. همزة الوصل في أول «الـ» لها حكم مستقل.'),
        'between': ('النقل بين كلمتين',
                    'عند وصل الكلمتين تنقل حركة همزة القطع إلى الحرف الساكن الصحيح قبلها، '
                    'وتحذف الهمزة لفظًا. السهم يشير إلى الحرف الذي تلقى الحركة. '
                    'إذا ابتدئ بالكلمة الثانية فلا ينقل الصوت إلى الكلمة السابقة.'),
        'tanwin': ('النقل بعد التنوين',
                   'عند وصل الكلمتين تنقل حركة همزة القطع إلى النون الملفوظة في التنوين، '
                   'وتحذف الهمزة لفظًا. السهم يشير إلى موضع التنوين في آخر الكلمة الأولى. '
                   'لا يطبق هذا الوصل عند الوقف على الكلمة الأولى.'),
        'boundary': ('النقل عند وصل آيتين',
                     'عند وصل هذه الآية بالتي تليها تنقل حركة همزة القطع في أول الآية التالية '
                     'إلى الساكن الصحيح أو نون التنوين في آخر هذه الآية، وتحذف الهمزة لفظًا. '
                     'السهم يشير إلى موضع النقل. عند الوقف على رأس الآية لا يطبق هذا النقل.')
    }
    cards = []
    for context, targets in found.items():
        if not targets:
            continue
        hint, explain = descriptions[context]
        cards.append({'kind': 'naql', 'title': 'نقل حركة الهمزة', 'hint': hint,
                      'explain': explain, 'when': 'wasl' if context == 'boundary' else 'both', 'color': 'naql', 'source': '',
                      'reference': REFERENCE, 'targets': targets,
                      'words': sorted(set(wi for wi, _ in targets)),
                      'contexts': contexts[context]})
    return cards
