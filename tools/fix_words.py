"""Cleans up lyric text the converter joined by mistake. Run after convert_hymnal.py.
1. Words stuck together with a capital in the middle ("elRey" -> "el Rey").
2. A short list of joins and letter slips checked against the book.
Chords ([G], [Bm]...) are kept where they were, even when they sit inside a fixed word.
Writes songbook/glued-words.txt: rare words that still look joined, for a person to check."""
import json, re, sys, collections
PATH = sys.argv[1] if len(sys.argv) > 1 else 'songbook/himnario.json'
FIXES = [  # (wrong, right) checked against the book
    ('vountad', 'voluntad'), ('sielncio', 'silencio'), ('Cuandome', 'Cuando me'), ('aJesússoy', 'a Jesús soy'),
    ('Jesússoy', 'Jesús soy'), ('quierose', 'quiero'), ('guirsus', 'seguir sus'), ('élmurióen', 'él murió en'),
    ('caminosde', 'caminos de'), ('lacruz', 'la cruz'), ('ypureza', 'y pureza'), ('acada', 'a cada'),
    ('escuhado', 'escuchado'), ('amoro so', 'amoroso'), ('Diosque', 'Dios que'), ('Yoquiero', 'Yo quiero'),
    ('Sóloquiero', 'Sólo quiero'), ('Seguiremosluchando', 'Seguiremos luchando'), ('Heleído', 'He leído'),
    ('Diosme', 'Dios me'), ('amormi', 'amor mi'), ('amorque', 'amor que'), ('Hoycon', 'Hoy con'), ('Lavame', 'Lava me'),
    ('Llevame', 'Lleva me'), ('Quepor', 'Que por'), ('Sólotu', 'Sólo tu'), ('Solotú', 'Solo tú'), ('Somoslos', 'Somos los'),
    ('Puesnos', 'Pues nos'), ('Lasnuevas', 'Las nuevas'), ('Ennuestras', 'En nuestras'), ('Aunquepequeño', 'Aunque pequeño'),
    ('Diosesté', 'Dios esté'), ('Hazque', 'Haz que'), ('Diciendome', 'Diciendo me'), 
]
CH = re.compile(r'((?:\[[^\]\n]*\])*)([^\[\n])|((?:\[[^\]\n]*\])+)|(\n)')
def fix_line(line):
    # Split into (chords-before, char) pairs; the plain text is the letters only.
    cells = []
    for m in CH.finditer(line):
        if m.group(4): cells.append(['', '\n'])
        elif m.group(3): cells.append([m.group(3), ''])
        else: cells.append([m.group(1), m.group(2)])
    cells = [c for c in cells if c[1] or c[0]]
    plain = ''.join(c[1] for c in cells)
    for bad, good in FIXES:
        for mm in list(re.finditer(re.escape(bad), plain))[::-1]:
            i, j = mm.span()
            old = cells[i:j]; carry = [c[0] for c in old]
            new = [['', ch] for ch in good]
            for k, ch in enumerate(carry):
                if ch: new[min(len(good)-1, round(k * (len(good)-1) / max(len(old)-1, 1)))][0] += ch
            cells[i:j] = new; plain = ''.join(c[1] for c in cells)
    out = ''.join(a + b for a, b in cells)
    # Two words stuck together: lowercase followed by a capital.
    out = re.sub(r'(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])', ' ', out)
    return out
data = json.load(open(PATH, encoding='utf-8'))
changed = 0
for s in data['songs']:
    new = '\n'.join(fix_line(l) for l in s['words'].split('\n'))
    if new != s['words']: changed += 1; s['words'] = new
json.dump(data, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('songs changed', changed)
# Rare words that still look joined (two common words stuck together), for a person to check.
import unicodedata
from spellchecker import SpellChecker
sp = SpellChecker(language='es')
cnt = collections.Counter(w.lower() for s in data['songs'] for w in re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", re.sub(r'\[[^\]]*\]', '', s['words'])))
def known(w): return w in sp or cnt[w] >= 6 or w in ('a','y','o','e','u','la','el','de','en','que','con','por','mi','tu','su','al','del','los','las','se','me','te','le','lo','no','es','un','una','yo','ya','si')
rows = []
for s in data['songs']:
    for w in set(re.findall(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ]+", re.sub(r'\[[^\]]*\]', '', s['words']))):
        lw = w.lower()
        if len(lw) < 6 or cnt[lw] > 3 or known(lw): continue
        for i in range(2, len(lw) - 1):
            if known(lw[:i]) and known(lw[i:]): rows.append(f"{s['book']}{s['num']}: {w} (maybe '{lw[:i]} {lw[i:]}')"); break
open('songbook/glued-words.txt', 'w', encoding='utf-8').write('\n'.join(sorted(rows)) + '\n')
print('glued-looking words listed', len(rows))
