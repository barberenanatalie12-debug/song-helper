"""Turns the hymnal PDF into a Song Helper songbook file.
Usage: python -I convert_hymnal.py hymnal.pdf out.json report.txt     (needs: pip install pymupdf)"""
import json, re, sys, unicodedata
from collections import Counter, defaultdict
import pymupdf
from pathlib import Path

SHARP, FLAT, CLEF, DIM = '\uf023', '\uf062', '\uf026', '\uf06f'
MAJOR = {0:'C',1:'G',2:'D',3:'A',4:'E',5:'B',6:'F#',7:'C#',-1:'F',-2:'Bb',-3:'Eb',-4:'Ab',-5:'Db',-6:'Gb',-7:'Cb'}
MINOR = {0:'Am',1:'Em',2:'Bm',3:'F#m',4:'C#m',5:'G#m',6:'D#m',-1:'Dm',-2:'Gm',-3:'Cm',-4:'Fm',-5:'Bbm',-6:'Ebm'}
CHORD = re.compile(r'^[A-G][#b]?(maj|Maj|min|dim|aug|sus|add|m|M|°|\+|-|[#b]?\d+|\(|\))*(/[A-G][#b]?)?$')
norm = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFD', s).encode('ascii', 'ignore').decode().lower())

def staves(page):
    """Finds groups of five evenly spaced horizontal lines."""
    rows = defaultdict(float)
    for d in page.get_drawings():
        for it in d['items']:
            if it[0] == 'l' and abs(it[1].y - it[2].y) < .4: rows[round(it[1].y, 1)] += abs(it[1].x - it[2].x)
            elif it[0] == 're' and it[1].height < 1.2: rows[round(it[1].y0, 1)] += it[1].width
    ys = []
    for y in sorted(y for y, w in rows.items() if w > 150):
        if not ys or y - ys[-1] > 1: ys.append(y)
    out, i = [], 0
    while i + 4 < len(ys):
        g = [ys[i+k+1] - ys[i+k] for k in range(4)]
        if max(g) - min(g) < .8 and 3 < g[0] < 8: out.append((ys[i], ys[i+4])); i += 5
        else: i += 1
    return out

def chars(page):
    """Every character once. Some bold words are drawn twice, a hair apart."""
    seen = defaultdict(list)
    for c in raw_chars(page):
        k = (c['c'], round(c['size']))
        if c['c'].strip() and 'Maestro' not in c['font'] and any(abs(x - c['x']) < .9 and abs(y - c['y']) < .9 for x, y in seen[k]): continue
        seen[k].append((c['x'], c['y'])); yield c

def raw_chars(page):
    for b in page.get_text('rawdict')['blocks']:
        for l in b.get('lines', []):
            for s in l['spans']:
                for c in s['chars']:
                    yield dict(c=c['c'], x=c['origin'][0], y=c['origin'][1], r=c['bbox'][2], size=s['size'], font=s['font'])

def runs(cs, gap):
    """Joins characters on one line into pieces, splitting where the space is wider than gap."""
    out = []
    for c in sorted(cs, key=lambda c: c['x']):
        if not c['c'].strip(): continue
        if out and c['x'] - out[-1]['r'] < gap: out[-1]['t'] += c['c']; out[-1]['r'] = max(c['r'], out[-1]['r'])
        else: out.append(dict(t=c['c'], x=c['x'], r=c['r'], y=c['y']))
    return out

def lines_of(cs, tol=2.5):
    rows = []
    for c in sorted(cs, key=lambda c: c['y']):
        if rows and c['y'] - rows[-1][0]['y'] < tol: rows[-1].append(c)
        else: rows.append([c])
    return rows

def text_of(cs): return ' '.join(r['t'] for r in runs(cs, 1.2))

def read_page(page, pno):
    """Returns the page's song headings and music systems, top to bottom."""
    cs = list(chars(page)); st = staves(page); ev = []
    music = [c for c in cs if 'Maestro' in c['font']]
    words = [c for c in cs if 'Maestro' not in c['font']]
    treble = [s for s in st if any(c['c'] == CLEF and s[0]-3 < c['y'] < s[1]+3 for c in music)]
    for c in lines_of([c for c in words if c['size'] > 30 and not any(a-2 < c['y'] < b+2 for a, b in st)]):
        num = ''.join(r['t'] for r in runs(c, 30)); y = c[0]['y']
        big = [w for w in words if 15 < w['size'] <= 30 and -30 < w['y']-y < 30]
        ev.append(dict(kind='head', y=y-30, num=num, title=' '.join(text_of(r) for r in lines_of(big)), page=pno))
    for a, b in treble:
        after = [s for s in st if s[0] > b]; before = [s for s in st if s[1] < a]
        bottom = after[0][0] if after else b + 60
        if after and after[0] in treble: bottom -= 22
        ceiling = max([a-30] + [s[1] for s in before])
        row = [c for c in cs if ceiling < c['y'] < a+1 and 7 < c['size'] < 14 or (c in music and c['c'] in (SHARP, FLAT, DIM) and ceiling < c['y'] < a-3)]
        # Chord names sit on one line just above the staff; numbers are raised a little.
        base = Counter(round(c['y']) for c in row if c['c'] in 'ABCDEFG' and 'Cursiva' not in c['font'] and 9 < c['size'] < 11.5)
        chords = []; bad = []
        if base:
            cy = max(base, key=lambda y: (base[y], y))
            near = [dict(c, c={SHARP:'#', FLAT:'b', DIM:'°'}.get(c['c'], c['c'])) for c in row if abs(c['y']-cy) < 7 and (c['size'] > 8.8 or c['c'] == '5' and c['size'] > 8.3) and 'Cursiva' not in c['font'] and 'Negrita' not in c['font']]
            # Drop first and second ending numbers ("1.") that sit over a chord.
            dots = [c for c in near if c['c'] == '.']
            near = [c for c in near if c['c'] != '.' and not any(c['c'].isdigit() and 0 < q['x']-c['x'] < 7 and abs(q['y']-c['y']) < 1 for q in dots)]
            for r in runs(near, 5.5):
                for m in re.finditer(r'[A-G][^A-G/]*(?:/[A-G][#b]?)?', r['t']) if r['t'][0] in 'ABCDEFG' and not re.match(r'Coro|CORO|DORO|Fin|D\.', r['t']) else []:
                    frac = m.start() / max(1, len(r['t'])); t = m[0].replace('♭', 'b').replace('♯', '#')
                    (chords if CHORD.match(t) else bad).append((r['x'] + frac*(r['r']-r['x']), t))
        labels = [(r['x'], r['t']) for l in lines_of([c for c in words if ceiling-12 < c['y'] < a+1]) for r in runs(l, 6) if re.match(r'^(Coro|Estribillo|Final|Fin)\b', r['t'], re.I) and not re.match(r'^Coro\s*[:.]\s*\w', r['t'], re.I)]
        # Signs that tell singers where to go back to, such as "D.C. al Fine".
        marks = [(r['x'], re.sub(r'(?<=\.)(?=al)|(?<=al)(?=[FC])', ' ', r['t'])) for l in lines_of([c for c in words if ceiling-12 < c['y'] < a+3]) for r in runs(l, 5)
                 if re.match(r'^(D\.?C\b|D\.?S\b|Fine\b|Fin\b|Alfine)', r['t'], re.I)]
        marks += [(c['x'], 'Segno') for c in music if c['c'] == '\uf025' and ceiling-12 < c['y'] < a+3]
        # Some songs print more words under the bass staff.
        low = []
        if after and after[0] not in treble:
            base_b = after[0][1]; following = min([s[0] for s in st if s[0] > base_b] + [base_b + 40])
            for l in lines_of([c for c in words if base_b+3 < c['y'] < min(base_b + 26, following - 14) and 9.5 < c['size'] < 11 and 'Cursiva' not in c['font']]):
                t = text_of(l)
                if '-' in t and len(re.findall(r'[^\W\d_]{2,}', t)) > 2 and not re.match(r'^(Letra|M.sica|Arr)', t): low.append(re.sub(r'\s*-\s*', '', t).replace('_', ' '))
        ly = [c for c in words if b+2 < c['y'] < bottom+1 and 7.5 < c['size'] < 13.5 and 'Cursiva' not in c['font']]
        verses = []
        for l in lines_of(ly):
            if re.match(r'^(Letra|M.sica|Arr|D\.?C|Coro$)', text_of(l)): continue
            if any(ch['c'].isalpha() for ch in l): verses.append((l[0]['y'], runs(l, 1.7)))
        # When the Coro starts partway along, its words can be printed at their own height. Everyone
        # sings them, so gather them into one row.
        cut = next((x for x, t in labels if re.match('coro|estrib', t, re.I)), None)
        if cut is not None and len(verses) > 1:
            tail = sorted((r for _, v in verses for r in v if r['x'] >= cut - 8), key=lambda r: r['x'])
            # Echo parts sit a full row lower and must stay separate.
            level = [y for y, v in verses if any(r['x'] >= cut - 8 and r['t'] != '-' for r in v)]
            if tail and max(level, default=0) - min(level, default=0) < 8.5 and all(q['x'] > p['r'] - 1 for p, q in zip(tail, tail[1:])):
                verses = [(y, [r for r in v if r['x'] < cut - 8]) for y, v in verses]
                verses = [v for v in verses if any(r['t'] != '-' for r in v[1])]
                if verses: verses[0] = (verses[0][0], verses[0][1] + tail)
                else: verses = [(0, tail)]
        first = min([c['x'] for c in music if a-12 < c['y'] < b+14 and c['c'] in ''] + [999])
        sig = [c['c'] for c in music if a-6 < c['y'] < b+6 and c['c'] in (SHARP, FLAT) and 66 < c['x'] < first-1 and c['size'] > 14]
        times = [c['x'] for c in music if a < c['y'] < b+3 and c['c'] in '']
        if times: sig = [c['c'] for c in music if a-6 < c['y'] < b+6 and c['c'] in (SHARP, FLAT) and 60 < c['x'] < min(times)]
        # A key signature is an unbroken run right after the clef; anything later is an accidental.
        clef = min(c['x'] for c in music if c['c'] == CLEF and a-3 < c['y'] < b+3); run = []
        for c in sorted((c for c in music if a-6 < c['y'] < b+6 and c['c'] in (SHARP, FLAT) and c['x'] > clef and c['size'] > 14), key=lambda c: c['x']):
            if c['x'] - (run[-1]['x'] if run else clef + 16) > 8 or (run and c['c'] != run[0]['c']): break
            run.append(c)
        # Sharps and flats always appear in the same order, so a wrong height means it belongs to a note.
        order = {SHARP: [0, 3, -1, 2, 5, 1, 4], FLAT: [4, 1, 5, 2, 6, 3, 7]}; sig = []
        half = (b - a) / 8
        for c, want in zip(run, order[run[0]['c']] if run else []):
            if abs((c['y'] - a) / half - want) > .6: break
            sig.append(c['c'])
        # First and second endings are a bracket above the staff with a number like "1." on it.
        # The bracket is a horizontal line above the staff; its number sits at the left end.
        labels_v = [(c['x'], c['c']) for c in words if c['c'] in '12' and a - 22 < c['y'] < a - 2 and any(q['c'] == '.' and 0 < q['x'] - c['x'] < 5 and abs(q['y'] - c['y']) < 1 for q in words)]
        segs = sorted({(round(it[1].x, 1), round(it[2].x, 1)) for d in page.get_drawings() for it in d['items'] if it[0] == 'l' and abs(it[1].y - it[2].y) < .3 and a - 22 < it[1].y < a - 5 and abs(it[2].x - it[1].x) > 10})
        brackets = [(x0, x1, dg) for x0, x1 in segs for x, dg in labels_v if abs(x - x0) < 6]
        volta = bool(labels_v)
        ev.append(dict(kind='sys', y=a, bottom=b, chords=sorted(chords), bad=bad, labels=labels, marks=marks, low=low, verses=verses, sig=sig.count(SHARP)-sig.count(FLAT), page=pno, volta=volta, brackets=brackets))
    for l in lines_of([c for c in words if not any(a-25 < c['y'] < b+2 for a, b in st)]):
        t = re.sub(r'\s+', ' ', text_of(l)).strip()
        m = re.match(r'^(Letra y M.sica|Letra|M.sica)\s*:\s*(.+)', t)
        if m: ev.append(dict(kind='credit', y=l[0]['y'], what=m[1], text=m[2]))
    return sorted(ev, key=lambda e: e['y'])

def place(chords, syl):
    """Pairs each chord with the syllable sung under it."""
    at = defaultdict(list)
    for x, name in chords:
        i = next((i for i, s in enumerate(syl) if s['r'] + 1 > x and s['t'] != '-'), len(syl))
        at[i].append(name)
    return at

def split_syllables(run_list):
    out = []
    for r in run_list:
        bits = [b for b in re.split(r'(-)|(?<=[,;:!?])(?=[^\W\d_])', r['t']) if b]; n = len(r['t']); pos = 0
        for b in bits:
            w = (r['r']-r['x'])/n
            out.append(dict(t=b, x=r['x']+pos*w, r=r['x']+(pos+len(b))*w)); pos += len(b)
    return out

def row_tokens(chords, run_list):
    """One sung row as [chord, text, joins_next]."""
    syl = split_syllables(run_list); at = place(chords, syl); out = []
    for i, s in enumerate(syl):
        if s['t'] == '-':
            if out: out[-1][2] = True
            continue
        out.append([at.get(i, []), s['t'].replace('_', ' '), False])
    if at.get(len(syl)): out.append([at[len(syl)], '', False])
    return out

def to_text(tokens):
    lines, cur, length = [], '', 0
    for i, (ch, t, joined) in enumerate(tokens):
        cur += ''.join(f'[{c}]' for c in ch) + t; length += len(t)
        if joined: continue
        rest = sum(len(x[1])+1 for x in tokens[i+1:])
        if rest and ((re.search(r'[,;.:!?]["”»)]*$', t) and length >= (12 if t[-1] in ".!?" else 20) and rest > 8) or length > 58): lines.append(cur.strip()); cur = ''; length = 0
        else: cur += ' '; length += 1
    if cur.strip(): lines.append(cur.strip())
    return '\n'.join(re.sub(r' {2,}', ' ', l) for l in lines)

def build(song):
    sections = []; coro = False
    def part(kind, rows, chords):
        if not rows and not chords: return
        s = sections[-1] if sections else None
        n = len(rows)
        if not s or (n and s['n'] and (s['kind'] != kind or (n == 1) != (s['n'] == 1))):
            s = dict(kind=kind, n=n, rows=defaultdict(list)); sections.append(s)
        s['n'] = max(s['n'], n)
        for i in range(max(n, 1 if not s['n'] else n)): s['rows'][i] += row_tokens(chords, rows[i] if rows else [])
        if not n:
            for i in range(s['n']): s['rows'][i] += row_tokens(chords, []) if i else []
    for sy in song['systems']:
        rows = [v[1] for v in sy['verses']]
        cut = next((x for x, t in sy['labels'] if re.match('coro|estrib', t, re.I)), None)
        if rows and re.match(r'^1\s*\.', rows[0][0]['t']) and coro: coro = False
        if cut is None and len(rows) > 1 and not coro:
            # A chorus with no label: one row keeps going well after the other verses stop.
            ends = sorted((max(r['r'] for r in row), i) for i, row in enumerate(rows)); far = ends[-1][1]
            tail = [r for r in rows[far] if r['x'] > ends[-2][0] + 12 and r['t'] != '-']
            if len(tail) > 1 and all(e[0] < ends[-1][0] - 45 for e in ends[:-1]): cut = tail[0]['x'] + 4
        if cut is None: part('coro' if coro else 'verse', rows, sy['chords']); continue
        edge = cut - 8
        l = [[r for r in row if r['x'] < edge] for row in rows]; rr = [[r for r in row if r['x'] >= edge] for row in rows]
        part('coro' if coro else 'verse', [x for x in l if x], [c for c in sy['chords'] if c[0] < edge])
        coro = True
        part('coro', [x for x in rr if x], [c for c in sy['chords'] if c[0] >= edge])
    multi = any(s['n'] > 1 for s in sections); out = []
    for s in sections:
        for i in sorted(s['rows']):
            toks = s['rows'][i]; num = None
            for t in toks:
                t[1] = re.sub(r'^\d\.l(?=[A-ZÁÉÍÓÚ¡¿])', '', t[1])
                m = re.match(r'^(\d)\s*(?:\.\s*|(?=[^\W\d]))', t[1])
                if m: num = num or m[1]; t[1] = t[1][m.end():]
                # So can the number of a second ending (drawn twice, as "22..").
                t[1] = re.sub(r'\d+\.\.+l?', '', t[1])
                # Triplet marks from the music can land inside a word.
                t[1] = re.sub(r'(?<=[^\W\d])\d+(?=[^\W\d])|^\d$', '', t[1])
            body = to_text(toks)
            if not body: continue
            if re.match(r'^\W*am.n\W*$', re.sub(r'\[[^\]]*\]', '', body), re.I): head = 'Final'
            elif s['kind'] == 'coro' or (multi and s['n'] == 1): head = 'Coro' + (f' {i+1}' if s['n'] > 1 else '')
            else: head = f'Estrofa {num or i+1}' if s['n'] > 1 or num else None
            out.append((f'[{head}]\n' if head else '') + body)
    return '\n\n'.join(out)

def main(pdf, out, report):
    sys.path.insert(0, str(Path(__file__).resolve().parent)); import melody
    cache = {}; skipped = []
    doc = pymupdf.open(pdf); songs = []; cur = None
    for i, page in enumerate(doc):
        for e in read_page(page, i+1):
            if e['kind'] == 'head': cur = dict(num=e['num'], title=re.sub(r'\s+', ' ', e['title']).strip(), page=e['page'], systems=[], credits=[]); songs.append(cur)
            elif cur and e['kind'] == 'sys': cur['systems'].append(e)
            elif cur and e['kind'] == 'credit': cur['credits'].append(e)
    songs = [s for s in songs if s['systems']]
    index = []
    for p in list(doc)[-8:]:
        ls = [l.strip() for l in p.get_text().split('\n') if l.strip()]
        for a, b in zip(ls, ls[1:]):
            if re.match(r'^H[A-Z]+ \d', b) and not re.match(r'^H[A-Z]+ \d', a): index.append((a, b))
    codes = {b: a for a, b in index}; result = []; notes = []; used = set()
    # The hymnal is several books in one, each starting again near number 1.
    for s in songs:
        s['code'] = next((b for b in codes if b.split(' ', 1)[1].lower() == s['num'].lower() and norm(codes[b])[:9] == norm(s['title'])[:9] and b not in used), None)
        if s['code']: used.add(s['code'])
    # Titles sometimes differ from the index, so use the book that the surrounding songs belong to.
    for k, s in enumerate(songs):
        around = Counter(o['code'].split()[0] for o in songs[max(0, k-6):k+7] if o['code'])
        s['book'] = s['code'].split()[0] if s['code'] else around.most_common(1)[0][0] if around else '?'
        guess = f"{s['book']} {s['num']}"
        if not s['code'] and guess in codes and guess not in used: s['code'] = guess; used.add(guess); s['renamed'] = codes[guess]
    for s in songs:
        words = build(s); names = [c[1] for y in s['systems'] for c in y['chords']]; sig = s['systems'][0]['sig'] if s['systems'] else 0
        last = names[-1] if names else ''
        key = MINOR.get(sig) if last.startswith(MINOR.get(sig, '?')) else MAJOR.get(sig)
        why = []
        if not s['title']: why.append('no title')
        if not s['code']: why.append('not matched to index')
        if s.get('renamed'): why.append(f"index calls it {s['renamed']}")
        syl = [r['t'] for y in s['systems'] for v in y['verses'] for r in v[1]]
        if len(syl) > 30 and sum('-' in t for t in syl) < len(syl) * .12: why.append('few hyphens')
        if not names: why.append('no chords')
        if not re.sub(r'\[[^]]*\]', '', words).strip(): why.append('no words')
        root = re.match(r'[A-G][#b]?', last)
        if root and key and root[0] != key.rstrip('m') and root[0] != MINOR.get(sig,'').rstrip('m'): why.append(f'ends on {last}, key {key}')
        for y in s['systems']:
            if y['low']: why.append('WORDS MISSING, printed under the bass staff: ' + ' / '.join(y['low']))
            if y['bad']: why.append('odd chord ' + ' '.join(t for _, t in y['bad']))
            if y['sig'] != sig: why.append(f'key changes ({sig} to {y["sig"]})')
        abc = ''
        if s['systems']:
            def glyphs(n):
                if n not in cache: cache[n] = ([c for c in chars(doc[n-1]) if 'Maestro' in c['font']], melody.shapes(doc[n-1]))
                return cache[n]
            try: abc = melody.write_abc(*melody.song_abc(s, glyphs, split_syllables), key)
            except melody.Unsure as e: skipped.append(f"p{s['page']} {s['code'] or s['num']} {s['title']}: {e}")
        credit = ' · '.join(dict.fromkeys(c['text'] for c in s['credits']))
        code = s['code'] or f"{s['book']} {s['num']}"
        result.append(dict(id='himnario-' + norm(code) + f"-{s['page']}", book=s['book'], num=code.split(' ', 1)[1], title=s['title'].strip(), author=credit, key=key if names or abc else None, words=words, abc=abc, page=s['page']))
        if why: notes.append(f"p{s['page']} {code} {s['title']}: {'; '.join(dict.fromkeys(why))}")
    json.dump({'songs': result}, open(out, 'w'), ensure_ascii=False, indent=1)
    missing = [f'{b} {a}' for a, b in index if b not in used]
    open(report, 'w').write('\n'.join(notes + ['', 'IN INDEX, NOT FOUND:'] + missing + ['', 'NO SHEET MUSIC YET, AND WHY:'] + skipped))
    print(len(songs), 'songs;', len(index), 'in index;', len(missing), 'missing;', len(notes), 'flagged')
    print(Counter(re.sub(r'[ (].*', '', w) if 'ends' not in w else 'ends' for n in notes for w in n.split(': ')[-1].split('; ')).most_common())
if __name__ == '__main__': main(*sys.argv[1:4])
