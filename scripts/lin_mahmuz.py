"""Lin before hamza, for the vocalized Warsh corpus (no text rewriting).

Reference: al-Mughni al-mufid, printed p.147 / PDF p.148.
The book's tawassut presentation is explicit, not a free 4/6 selector.
Waqf mode means stopping at the verse end, not at every internal word.
"""
import re
from naql import groups

REFERENCE = 'المغني المفيد في علم التجويد · ص ١٤٧'
VOWELS = 'ًٌٍَُِٖٗٞ'


def lin_mahmuz_cards(words):
    cards = []
    for wi, word in enumerate(words):
        letters = groups(word)
        bases = ''.join(c for c, _ in letters).replace('ے', 'ي')
        # Explicit lexical exceptions from the book, including attached prefixes.
        if re.fullmatch('[وفبكل]*موئلا', bases) or re.fullmatch('[وفبكل]*الموءودة', bases):
            continue
        for ci, (char, marks) in enumerate(letters):
            if char not in 'ويے' or ci == 0 or ci+1 >= len(letters):
                continue
            # Require the source's explicit sukun; do not infer missing vowels.
            if 'ْ' not in marks or any(v in marks for v in VOWELS+'ّ'):
                continue
            if 'َ' not in letters[ci-1][1]:
                continue
            hc, hm = letters[ci+1]
            if hc not in 'ءأإؤئ' and not any(h in hm for h in 'ٕٔ'):
                continue
            final_hamza = ci+1 == len(letters)-1
            sawat = bool(re.fullmatch('[وفبكل]*سوءات.*', bases))
            common = {
                'kind': 'lin-mahmuz', 'title': 'مد اللين المهموز',
                'color': 'lin', 'source': '', 'reference': REFERENCE,
                'targets': [[wi, ci]], 'words': [wi],
                'contexts': [{'word': wi, 'lin_letter': ci, 'hamza_letter': ci+1,
                              'type': 'sawat' if sawat else 'terminal' if final_hamza else 'internal'}],
            }
            if sawat:
                cards.append({**common, 'when': 'both',
                    'hint': 'سَوْءَات: أوجه مرتبطة بمد البدل',
                    'explain': 'كلمة سوءات مستثناة من الطول. يذكر المرجع قصر اللين مع قصر البدل أو توسطه أو إشباعه، وتوسط اللين مع توسط البدل. لا يُختار وجه اللين هنا بمعزل عن البدل.'})
                continue
            explanation = 'واو أو ياء ساكنة قبلها فتح وبعدها همز في الكلمة نفسها. الوجه المعروض بحسب المرجع هو التوسط: أربع حركات.'
            if final_hamza:
                explanation += ' الهمزة في آخر الكلمة: عند الوقف على هذه الكلمة يجوز التوسط أو الإشباع (٤ أو ٦). وضع الوقف في التطبيق يخص نهاية الآية؛ الكلمات الداخلية تبقى موصولة.'
            else:
                explanation += ' الهمزة داخل الكلمة؛ يقرأ هذا الموضع بالتوسط وصلاً ووقفًا على الوجه المعروض.'
            at_verse_end = final_hamza and wi == len(words)-1
            cards.append({**common, 'when': 'wasl' if at_verse_end else 'both',
                          'hint': '٤ حركات عند وصل الكلمة' if final_hamza else '٤ حركات وصلاً ووقفًا',
                          'explain': explanation})
            if at_verse_end:
                cards.append({**common, 'when': 'waqf', 'hint': 'عند الوقف: ٤ أو ٦ حركات',
                    'explain': 'الهمزة متطرفة بعد حرف اللين. عند الوقف على آخر الآية يجوز التوسط أو الإشباع (٤ أو ٦ حركات) للسكون العارض، بحسب المرجع.'})
    return cards
