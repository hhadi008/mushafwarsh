"""Letters that open 29 surahs, read by their names (pp. 149-152)."""
from lafz import groups, IGNORED

SIX, TWO = 'نقصسلكم', 'حيطهر'
ENDS = {'ل': 'م', 'م': 'م', 'س': 'ن', 'ع': 'ن', 'ن': 'ن', 'ص': 'د', 'ق': 'ف', 'ك': 'ف'}
FIRST = {'م': 'م'}


def opening(verse):
    words = [verse.first]
    if verse.sura == 42:
        words.append(verse.first+1)                          # ح۪مِٓ عَٓسِٓقَٓ
    row = []
    for w in words:
        for ci, (char, marks) in enumerate(groups(IGNORED.sub('', verse.words[w]))):
            char = 'ا' if char in 'أاإ' else 'ي' if char in 'يى' else char
            row.append((w, ci, char, marks))
    for k, (w, ci, char, marks) in enumerate(row):
        nxt = row[k+1] if k+1 < len(row) else None
        if char in 'صقط':
            verse.add('heavy', w, ci)
        if char == 'ع':
            verse.add('letters-ayn', w, ci)
        elif char == 'م' and verse.sura in (3, 29):
            verse.add('letters-mim-free', w, ci)
        elif char in SIX:
            verse.add('letters-six', w, ci)
        elif char in TWO:
            verse.add('letters-two', w, ci)
            if verse.sura == 20 and char == 'ه':
                verse.add('imala', w, ci)
            elif '۪' in marks:
                verse.add('letters-taqlil', w, ci)
            if char == 'ر':
                verse.add('ra-thin' if '۪' in marks else 'ra-heavy', w, ci)
        if nxt:
            end = ENDS.get(char)
            if end in ('م', 'ن') and nxt[2] == 'م':
                verse.add('letters-merge', w, ci)
            elif end == 'ن' and nxt[2] in 'صسق':
                verse.add('letters-hide', w, ci)
    w, ci, char, marks = row[-1]
    if verse.sura == 36:
        verse.add('letters-yasin', w, ci)
    elif verse.sura == 68:
        verse.add('letters-show', w, ci)
    elif verse.sura == 27:
        verse.add('letters-hide', w, ci)                     # طَسِٓ تِلْكَ
