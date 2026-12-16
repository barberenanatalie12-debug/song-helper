"""Rebuilds the sung melody (top voice) of one hymnal music system as ABC notation.
Every measure must add up to the time signature; anything that does not is reported, never guessed."""
import itertools, re
from fractions import Fraction as F

HEADS = {'': F(1), '': F(2), '': F(4)}            # in quarter notes
RESTS = {'': F(1), '': F(1, 2), '': F(1, 4), '': F(2), '': F(4)}
FLAGS = {'': (1, 'up'), '': (1, 'down'), '': (2, 'up'), '': (2, 'down')}
ACC = {'': '^', '': '_', '': '='}
LETTERS = 'CDEFGAB'

class Unsure(Exception): pass

def shapes(page):
    v, beams, curves = [], [], []
    for d in page.get_drawings():
        kinds = ''.join(i[0] for i in d['items']); r = d['rect']
        for it in d['items']:
            if it[0] == 'l' and abs(it[1].x - it[2].x) < .3 and d['type'] == 's': v.append((it[1].x, min(it[1].y, it[2].y), max(it[1].y, it[2].y)))
        if 'f' in d['type'] and 'c' not in kinds and r.width > 4 and r.height < 45 and r.height > 1.5: beams.append(r)
        if 'c' in kinds and r.width > 3.5 and r.height < 40: curves.append(r)
    return v, beams, curves

def meter_of(music, a, b):
    digits = [c for c in music if a - 2 < c['y'] < b + 4 and 0xf030 <= ord(c['c']) <= 0xf039 and c['size'] > 17]
    if digits:
        x0 = min(c['x'] for c in digits); near = sorted((c for c in digits if c['x'] - x0 < 12), key=lambda c: c['x']); mid = (a + b) / 2
        top = ''.join(str(ord(c['c']) - 0xf030) for c in near if c['y'] < mid + 2 and c['y'] < b - 6); bot = ''.join(str(ord(c['c']) - 0xf030) for c in near if c['y'] > b - 6)
        if len([c for c in digits if c['x'] - x0 > 20]) : raise Unsure('meter changes')
        if top and bot: return int(top), int(bot), max(c['x'] for c in near)
    for c in music:
        if a < c['y'] < b and c['c'] in '' and c['size'] > 17: return (4, 4, c['x']) if c['c'] == '' else (2, 2, c['x'])
    return None

def groups_of(music, a, b, sh):
    """Notes sharing one stem, with their length."""
    v, beams, _ = sh; half = (b - a) / 8
    lo, hi = a - 26, b + 22
    mus = [c for c in music if lo < c['y'] < hi and c['size'] > 17]
    heads = [c for c in mus if c['c'] in HEADS]; dots = [c for c in mus if c['c'] == '']
    flags = [c for c in mus if c['c'] in FLAGS]; accs = [c for c in mus if c['c'] in ACC]
    stems = [s for s in v if s[2] - s[1] > 8 and lo - 15 < s[1] and s[2] < hi + 25 and not (abs(s[1] - a) < .7 and abs(s[2] - b) < .7 and not any(abs(h['x'] + 6.1 - s[0]) < .8 or abs(h['x'] + .3 - s[0]) < .8 for h in heads))]
    out, used = [], set()
    for x, y0, y1 in stems:
        up = [h for h in heads if abs(h['x'] + 6.1 - x) < 1.6 and y0 + 5 < h['y'] < y1 + 3]
        dn = [h for h in heads if abs(h['x'] + .3 - x) < 1.6 and y0 - 3 < h['y'] < y1 - 5]
        pick = 'up' if up and (not dn or max(h['y'] for h in up) > y1 - 3) else 'down' if dn else None
        if not pick: continue
        hs = up if pick == 'up' else dn
        # Seconds sit on the other side of the stem.
        hs = hs + [h for h in heads if h not in hs and any(abs(h['y'] - g['y']) < half * 1.3 and 4 < abs(h['x'] - g['x']) < 7.5 for g in hs) and (abs(h['x'] + .3 - x) < 1.6 if pick == 'up' else abs(h['x'] + 6.1 - x) < 1.6) and not any(abs(s[0] - x) > 1 and abs(h['x'] + (.3) - s[0]) < 1 for s in stems)]
        end = y0 if pick == 'up' else y1
        n = 0
        for r in beams:
            if r.x0 - 1 < x < r.x1 + 1 and r.y0 - 9 < end < r.y1 + 9: n += 1
        fl = [FLAGS[f['c']][0] for f in flags if FLAGS[f['c']][1] == pick and abs(f['x'] - x) < 1.6 and abs(f['y'] - end) < 14]
        dur = HEADS[hs[0]['c']]
        if dur == 1: dur = F(1, 2 ** (n or sum(fl)))
        out.append(dict(x=min(h['x'] for h in hs), dir=pick, heads=hs, dur=dur, stem=x, end=end)); used.update(id(h) for h in hs)
    for h in heads:
        if id(h) in used: continue
        if h['c'] == '':
            g = next((g for g in out if g['dir'] is None and abs(g['x'] - h['x']) < 7), None)
            if g: g['heads'].append(h)
            else: out.append(dict(x=h['x'], dir=None, heads=[h], dur=F(4), stem=None, end=None))
        elif a - 18 < h['y'] < b + 12: raise Unsure('note without stem')
    for g in out:
        top = min(g['heads'], key=lambda h: h['y']); g['top'] = top
        w = 8 if g['dur'] == 4 else 6
        near = [d for d in dots if any(w - 1 < d['x'] - h['x'] < w + 10 and -4 < d['y'] - h['y'] < 1.5 for h in ([top] if len([o for o in out if abs(o['x'] - g['x']) < 8]) > 1 else g['heads']))]
        xs = sorted({round(d['x']) for d in near}); k = 1 if xs else 0
        if len(xs) > 1 and 2 < xs[1] - xs[0] < 5: k = 2
        g['dur'] = g['dur'] * (F(3, 2) if k == 1 else F(7, 4) if k == 2 else 1)
        step = round((b - top['y']) / half); n = 30 + step                      # bottom line is E4 = 4*7+2
        ac = [c for c in accs if 2 < top['x'] - c['x'] < 17 and abs(c['y'] - top['y']) < 1.5]
        g['pitch'] = n; g['acc'] = ACC[ac[0]['c']] if ac else ''
    for c in mus:
        if c['c'] in RESTS and a - 14 < c['y'] < b + 14:
            d = RESTS[c['c']]
            if any(4 < q['x'] - c['x'] < 12 and -6 < q['y'] - c['y'] < 4 for q in dots): d = d * F(3, 2)
            out.append(dict(x=c['x'], dir='rest', dur=d, y=c['y'], pitch=None, acc='', heads=[], stem=None, end=None))
    return sorted(out, key=lambda g: g['x'])

def measures(music, a, b, start, sh, groups):
    v = sh[0]
    bars = sorted({round(x, 1) for x, y0, y1 in v if abs(y0 - a) < 1 and (abs(y1 - b) < 1 or y1 > b + 20) and x > start
                   and not any(g['stem'] and abs(g['stem'] - x) < .2 for g in groups)})
    edges = [start]
    for x in bars:
        if x - edges[-1] > 7: edges.append(x)
    edges.append(9999); out = []
    for l, r in zip(edges, edges[1:]):
        g = [g for g in groups if l < g['x'] + 2 < r]
        if g: out.append((g, l, r))
    return out

def melody_of(gs, want):
    """Picks the top voice. Lower-voice notes may be skipped only if that makes the measure add up."""
    cl = []
    for g in gs:
        if cl and g['x'] - cl[-1][0]['x'] < 7.6: cl[-1].append(g)
        else: cl.append([g])
    two = any(len({g['dir'] for g in c if g['dir'] in ('up', 'down')}) == 2 for c in cl) or any(len(c) > 1 for c in cl)
    line = []
    for c in cl:
        notes = [g for g in c if g['dir'] != 'rest']
        ups = [g for g in notes if g['dir'] == 'up']
        best = min(ups, key=lambda g: g['top']['y']) if ups and len(notes) > 1 else min(notes, key=lambda g: g['top']['y']) if notes else min(c, key=lambda g: g['y'])
        line.append((best, two and not ups))
    total = sum(g['dur'] for g, _ in line)
    if total == want: return [g for g, _ in line], total
    can = [i for i, (_, d) in enumerate(line) if d]
    if total > want:
        for n in range(1, len(can) + 1):
            ok = [c for c in itertools.combinations(can, n) if total - sum(line[i][0]['dur'] for i in c) == want]
            if len(ok) == 1: return [g for i, (g, _) in enumerate(line) if i not in ok[0]], want
            if ok: raise Unsure('two ways to read a measure')
    return [g for g, _ in line], total

def abc_pitch(n):
    o, l = divmod(n, 7)
    return LETTERS[l] + ',' * (4 - o) if o <= 4 else LETTERS[l].lower() + "'" * (o - 5)

def abc_len(d):
    d = d * 2                                                           # L:1/8
    return ('' if d == 1 else str(d.numerator) if d.denominator == 1 else (str(d.numerator) if d.numerator > 1 else '') + '/' + str(d.denominator))

def align(syl, notes):
    """Matches syllables to notes left to right with the least total distance."""
    n, m = len(syl), len(notes); INF = 10 ** 9
    if n > m: raise Unsure('more syllables than notes')
    best = [[0] * (m + 1)] + [[INF] * (m + 1) for _ in range(n)]
    for i in range(1, n + 1):
        for j in range(i, m + 1):
            s, g = syl[i-1], notes[j-1]
            cost = abs((s['x'] + s['r']) / 2 - g['x'] - 3) + (25 if g.get('tied') else 0)
            best[i][j] = min(best[i][j-1], best[i-1][j-1] + cost)
    out, j = {}, m
    for i in range(n, 0, -1):
        while best[i][j] == best[i][j-1]: j -= 1
        out[j-1] = syl[i-1]; j -= 1
    far = [s['t'] for j, s in out.items() if abs((s['x'] + s['r']) / 2 - notes[j]['x'] - 3) > 16]
    if far: raise Unsure('word far from its note: ' + ' '.join(far[:3]))
    return out

def song_abc(song, pages, split_syllables):
    """song['systems'] come from convert_hymnal; pages gives (music glyphs, shapes) for a page number."""
    meter = None; lines = []; prev = None; sums = []
    for sy in song['systems']:
        music, sh = pages(sy['page']); a, b = sy['y'], sy['bottom']
        if sy.get('volta') and not sy.get('brackets'): raise Unsure('first and second endings')
        if any(c['c'] == '' and c['size'] < 17 and a - 30 < c['y'] < b + 5 for c in music) or sy.get('triplet'): raise Unsure('triplets')
        clef = min(c['x'] for c in music if c['c'] == '' and a - 3 < c['y'] < b + 3)
        m = meter_of(music, a, b)
        if m and meter and (m[0], m[1]) != meter: raise Unsure('meter changes')
        if m: meter = m[:2]
        if not meter: raise Unsure('no time signature')
        start = m[2] + 4 if m else clef + 17 + 5.2 * abs(sy['sig'])
        want = F(meter[0] * 4, meter[1]); gs = [g for g in groups_of(music, a, b, sh) if g['x'] > start - 1]
        if sy['sig'] != song['systems'][0]['sig']: raise Unsure('key changes')
        # An accidental with no note beside it is a new key signature in the middle of a line.
        heads = [c for c in music if c['c'] in HEADS and c['size'] > 17]
        for c in music:
            if c['c'] in ACC and c['size'] > 17 and c['x'] > start and a - 4 < c['y'] < b + 4 and not any(0 < h['x'] - c['x'] < 26 and abs(h['y'] - c['y']) < 1.6 for h in heads): raise Unsure('key changes mid-line')
        row, flat = [], []
        for g, l, r in measures(music, a, b, start, sh, gs):
            # A repeat sign is two dots beside a barline: after the bar it opens a repeat, before it closes one.
            dots = [c for c in music if c['c'] == '' and a < c['y'] < b and not any(0 < c['x'] - h['x'] < 13 and abs(c['y'] - h['y']) < 1.6 for q in g for h in q['heads'])]
            opens = [c for c in dots if 0 < c['x'] - l < 8]; closes = [c for c in dots if -9 < c['x'] - r < 0]
            if len(opens) not in (0, 2) or len(closes) not in (0, 2): raise Unsure('repeat signs')
            mel, total = melody_of(g, want); row.append(mel); flat += mel; sums.append(total)
            # A first or second ending is a bracket above the staff: its measures go in order, the first ending before the second.
            inside = [(x0, dg) for x0, x1, dg in sy.get('brackets', []) if x0 - 5 <= l and r <= x1 + 5]
            if sy.get('brackets') and len(inside) > 1: raise Unsure('endings overlap')
            if inside and mel:
                mel[0]['ending'] = inside[0][1]
                if abs(inside[0][0] - l) > 6: raise Unsure('ending bracket does not start at a barline')
            elif sy.get('brackets') and any(abs(x0 - l) < 6 for x0, x1, dg in sy['brackets']): raise Unsure('ending bracket with no notes')
            if mel and opens: mel[0]['rep_start'] = True
            if mel and closes: mel[-1]['rep_end'] = True
        notes = [g for g in flat if g['pitch'] is not None]
        if not notes: raise Unsure('no notes')
        for g, h in zip(([prev] if prev else []) + notes, notes if prev else notes[1:]):
            if g['pitch'] != h['pitch']: continue
            if g is prev: ok = any(c.x1 > 545 and abs(c.x0 - g['x'] - 6) < 9 and abs((c.y0+c.y1)/2 - g['top']['y']) < 13 for c in prev['curves'])
            else: ok = any(abs(c.x0 - g['x'] - 5) < 8 and abs(c.x1 - h['x'] - 1) < 8 and abs((c.y0+c.y1)/2 - g['top']['y']) < 13 for c in sh[2])
            if ok: g['tie'] = True; h['tied'] = True
        prev = notes[-1]; prev['curves'] = sh[2]
        for x, name in sy['chords']:
            g = min(flat, key=lambda g: abs(g['x'] - 1.5 - x))
            if abs(g['x'] - 1.5 - x) > 9 or g.get('chord'): raise Unsure(f'chord {name} falls between notes')
            g['chord'] = name
        for x, t in sy['labels']: min(flat, key=lambda g: abs(g['x'] - x))['label'] = t.capitalize()
        for x, t in sy['marks']: min(flat, key=lambda g: abs(g['x'] - x)).setdefault('marks', []).append(t)
        words = []
        for _, runs in sy['verses']:
            syl, join = [], []
            for s in split_syllables(runs):
                if s['t'] == '-':
                    if join: join[-1] = True
                else: syl.append(s); join.append(False)
            at = align(syl, notes); order = {id(s): i for i, s in enumerate(syl)}; w = []; seen = False; joined = False
            for j, g in enumerate(notes):
                if j in at:
                    s = at[j]; joined = join[order[id(s)]]
                    w.append((s['t'].replace('_', '~').replace('*', ''), joined)); seen = True
                else: w.append(None)
            words.append(w)
        lines.append(dict(row=row, notes=notes, words=words, beams=sh[1]))
    # Each measure must be full, apart from a pickup and places where two short pieces make one.
    want = F(meter[0] * 4, meter[1]); i = 0; bad = []
    short = [(i, s) for i, s in enumerate(sums) if s != want]
    if short:
        if any(s > want for _, s in short): raise Unsure(f'measure {next(i for i, s in short if s > want) + 1} is too long')
        rest = list(short)
        if rest[0][0] == 0 and (len(rest) == 1 or rest[-1][0] == len(sums) - 1 and rest[0][1] + rest[-1][1] == want): rest = rest[1:-1] if len(rest) > 1 else []
        elif rest[0][0] == 0: rest = rest[1:]
        while rest:
            if len(rest) > 1 and rest[1][0] == rest[0][0] + 1 and rest[0][1] + rest[1][1] == want: rest = rest[2:]
            else: raise Unsure(f'measure {rest[0][0] + 1} has {rest[0][1]} of {want} beats')
    return meter, lines

def write_abc(meter, lines, key):
    out = ['X:1', f'M:{meter[0]}/{meter[1]}', 'L:1/8', f'K:{key}']; last = len(lines) - 1
    for li, L in enumerate(lines):
        bars = []
        for mel in L['row']:
            s = ''
            for i, g in enumerate(mel):
                nx = mel[i+1] if i + 1 < len(mel) else None
                if g.get('label'): s += f'"^{g["label"]}"'
                for t in g.get('marks', []): s += f'"^{t}"'
                if g.get('chord'): s += f'"{g["chord"]}"'
                s += (g['acc'] + abc_pitch(g['pitch']) if g['pitch'] is not None else 'z') + abc_len(g['dur']) + ('-' if g.get('tie') else '')
                beamed = nx and g['stem'] and nx['stem'] and any(r.x0 - 1 < g['stem'] and nx['stem'] < r.x1 + 1 and r.y0 - 9 < g['end'] < r.y1 + 9 for r in L['beams'])
                s += '' if beamed else ' '
            bars.append((s.strip(), bool(mel and mel[0].get('rep_start')), bool(mel and mel[-1].get('rep_end')), mel[0].get('ending') if mel else None))
        line = ''
        for k, (text, start_rep, end_rep, ending) in enumerate(bars):
            if k:
                prev_end = bars[k-1][2]
                line += ' ' + (':||:' if prev_end and start_rep else ':|' if prev_end else '|:' if start_rep else '|') + ' '
            if ending: line += f'[{ending} '
            line += text
        line += ':|' if bars and bars[-1][2] else ' |]' if li == last else ' |'
        out.append(line.strip())
        for w in L['words']:
            t = ''; prev = None; end = max((i for i, x in enumerate(w) if x), default=-1)
            for i, x in enumerate(w):
                if x: t += x[0] + ('-' if x[1] else ' '); prev = x
                else: t += '* ' if not prev or prev[1] or i > end and not L['notes'][i].get('tied') else '_ '
            out.append('w: ' + t.strip())
    return '\n'.join(out)
