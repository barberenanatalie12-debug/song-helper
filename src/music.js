// Everything about keys, chords and transposing. No UI in here.
const LETTERS = 'CDEFGAB';
const PITCH = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
const SOLFEGE = { Do: 'C', Re: 'D', Mi: 'E', Fa: 'F', Sol: 'G', La: 'A', Si: 'B' };
const LATIN = Object.fromEntries(Object.entries(SOLFEGE).map(([k, v]) => [v, k]));

export const MAJOR_KEYS = ['C', 'Db', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B'];
export const MINOR_KEYS = ['Cm', 'C#m', 'Dm', 'Ebm', 'Em', 'Fm', 'F#m', 'Gm', 'G#m', 'Am', 'Bbm', 'Bm'];

const mod = (n, m) => ((n % m) + m) % m;
const accValue = (s) => (s.match(/#/g) || []).length - (s.match(/b/g) || []).length;
const accText = (n) => (n > 0 ? '#'.repeat(n) : 'b'.repeat(-n));
const tonic = (key) => key.replace(/m$/, '');
export const isMinor = (key) => key.endsWith('m');
export const pitchOf = (note) => mod(PITCH[note[0]] + accValue(note.slice(1)), 12);
export const keysFor = (key) => (isMinor(key) ? MINOR_KEYS : MAJOR_KEYS);

/** The listed key that sounds the same, e.g. Gb becomes F#. */
export const normalizeKey = (key) =>
  keysFor(key).find((k) => pitchOf(tonic(k)) === pitchOf(tonic(key))) || key;

export const stepKey = (key, by) => keysFor(key)[mod(pitchOf(tonic(key)) + by, 12)];

/** Distance between two keys, by the shortest route: semitones and letter names. */
export function interval(from, to) {
  const semis = mod(pitchOf(tonic(to)) - pitchOf(tonic(from)) + 6, 12) - 6;
  const raw = mod(LETTERS.indexOf(to[0]) - LETTERS.indexOf(from[0]), 7);
  const ideal = (semis * 7) / 12;
  const steps = [raw - 7, raw, raw + 7].sort((a, b) => Math.abs(a - ideal) - Math.abs(b - ideal))[0];
  return { semis, steps };
}

export function transposeNote(note, { semis, steps }) {
  const letter = LETTERS[mod(LETTERS.indexOf(note[0]) + steps, 7)];
  const target = mod(pitchOf(note) + semis, 12);
  const acc = mod(target - PITCH[letter] + 6, 12) - 6;
  if (Math.abs(acc) < 2) return letter + accText(acc);
  // Avoid double sharps and flats in chord names.
  return (acc > 0 ? ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    : ['C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B'])[target];
}

const ROOT = '(Sol|Do|Re|Mi|Fa|La|Si|[A-G])([#b♯♭]?)';
const CHORD = new RegExp(`^${ROOT}((?:maj|Maj|min|dim|aug|sus|add|m|M|°|ø|\\+|-|[#b]?\\d+|\\(|\\))*)(?:/${ROOT})?$`);
const toNote = (root, acc = '') => (SOLFEGE[root] || root) + acc.replace('♯', '#').replace('♭', 'b');

/** Reads "F#m7/C#" or "Fa#m7/Do#". Returns null when the text is not a chord. */
export function parseChord(text) {
  const m = CHORD.exec(text.trim());
  if (!m) return null;
  return { root: toNote(m[1], m[2]), quality: m[3], bass: m[4] ? toNote(m[4], m[5]) : null };
}

export function formatChord(text, move, latin = false) {
  const c = parseChord(text);
  if (!c) return text;
  const name = (n) => {
    const t = transposeNote(n, move);
    return latin ? LATIN[t[0]] + t.slice(1) : t;
  };
  // Without brackets, C(#9) would read as C# 9.
  const quality = /^[#b]/.test(c.quality) ? `(${c.quality})` : c.quality;
  return name(c.root) + quality + (c.bass ? '/' + name(c.bass) : '');
}

export const pretty = (s) => s.replace(/#/g, '♯').replace(/([A-G]|Do|Re|Mi|Fa|Sol|La|Si)b/g, '$1♭');
export const keyName = (key, latin) =>
  pretty(latin ? LATIN[key[0]] + key.slice(1) : key);

// ---- Words and chords ----

const isChordLine = (line) => {
  const t = line.trim().split(/\s+/).filter((x) => !/^[|\-–]+$/.test(x));
  return t.length > 0 && t[0] !== '' && t.every(parseChord);
};

function mergeLines(chords, words) {
  let out = '';
  let at = 0;
  for (const m of chords.matchAll(/\S+/g)) {
    if (!parseChord(m[0])) continue;
    out += words.slice(at, m.index).padEnd(m.index - at) + `[${m[0]}]`;
    at = m.index;
  }
  return out + words.slice(at);
}

/** Turns pasted text into lines. Accepts [G]inline chords or chords typed above the words. */
export function parseSong(text) {
  const rows = text.replace(/\r/g, '').replace(/\t/g, '    ').split('\n');
  const lines = [];
  for (let i = 0; i < rows.length; i++) {
    let row = rows[i];
    const trimmed = row.trim();
    if (!trimmed) { lines.push({ type: 'blank' }); continue; }
    const directive = /^\{(\w+)(?::\s*(.*))?\}$/.exec(trimmed);
    if (directive) {
      const [, name, value] = directive;
      if (/^(c|comment|soc|sov|sob|start_of_\w+)$/.test(name))
        lines.push({ type: 'label', text: value || (/c$|chorus/.test(name) ? 'Chorus' : 'Verse') });
      continue;
    }
    const label = /^\[([^\]]+)\]$/.exec(trimmed);
    if (label && !parseChord(label[1])) { lines.push({ type: 'label', text: label[1] }); continue; }
    if (/^[^[\]]{1,30}:$/.test(trimmed)) { lines.push({ type: 'label', text: trimmed.slice(0, -1) }); continue; }
    if (!row.includes('[') && isChordLine(row)) {
      const next = rows[i + 1];
      const hasWords = next?.trim() && !next.includes('[') && !isChordLine(next) && !/:$/.test(next.trim());
      row = mergeLines(row, hasWords ? next : '');
      if (hasWords) i++;
    }
    const parts = [];
    let chord = null;
    for (const piece of row.split(/(\[[^\]]+\])/)) {
      const c = /^\[([^\]]+)\]$/.exec(piece);
      if (c) { if (chord) parts.push({ chord, text: '' }); chord = c[1]; }
      else if (piece) { parts.push({ chord, text: piece }); chord = null; }
    }
    if (chord) parts.push({ chord, text: '' });
    lines.push({ type: 'line', parts });
  }
  return lines;
}

const sectionName = (row) => {
  const m = /^\s*(?:\[([^\]]+)\]|([^[\]]{1,30}):)\s*$/.exec(row);
  return m && !parseChord(m[1] || m[2]) ? m[1] || m[2] : null;
};

/** Our church always sings the Coro right after the first verse, so it is always the second part. */
export function coroSecond(text) {
  const parts = [];
  for (const row of text.replace(/\r/g, '').split('\n')) {
    const name = sectionName(row);
    if (name || !parts.length) parts.push({ coro: /^(coro|estribillo|chorus)\b/i.test(name || ''), rows: [] });
    parts.at(-1).rows.push(row);
  }
  const blocks = parts.map((p) => ({ coro: p.coro, text: p.rows.join('\n').trim() })).filter((p) => p.text);
  const coros = blocks.filter((p, i) => p.coro && blocks.findIndex((q) => q.text === p.text) === i);
  const verses = blocks.filter((p) => !p.coro);
  if (!coros.length || !verses.length) return text;
  return [verses[0], ...coros, ...verses.slice(1)].map((p) => p.text).join('\n\n');
}

/** Groups a line into words so it never wraps in the middle of one. */
export function toWords(parts) {
  const words = [[]];
  for (const { chord, text } of parts) {
    const bits = text.match(/\S+\s*|\s+/g) || [''];
    bits.forEach((bit, i) => {
      words.at(-1).push({ chord: i === 0 ? chord : null, text: bit });
      if (/\s$/.test(bit) || bit === '') words.push([]);
    });
  }
  return words.filter((w) => w.length);
}

export const plainText = (line) => line.parts.map((p) => p.text).join('').replace(/\s+/g, ' ').trim();

/** Songs usually end on their home chord, so that is our guess for the key. */
export function guessKey(text) {
  const chords = parseSong(text).flatMap((l) => l.parts || []).map((p) => p.chord && parseChord(p.chord)).filter(Boolean);
  const last = chords.at(-1);
  return last ? normalizeKey(last.root + (/^(m(?!aj)|min|-)/.test(last.quality) ? 'm' : '')) : null;
}

// ---- Written notes (ABC notation) ----

const FIFTHS = { C: 0, G: 1, D: 2, A: 3, E: 4, B: 5, 'F#': 6, 'C#': 7, F: -1, Bb: -2, Eb: -3, Ab: -4, Db: -5, Gb: -6, Cb: -7 };
function signature(key) {
  const major = isMinor(key) ? transposeNote(tonic(key), { semis: 3, steps: 2 }) : key;
  const n = FIFTHS[major] ?? 0;
  const altered = n > 0 ? 'FCGDAEB'.slice(0, n) : 'BEADGCF'.slice(0, -n);
  return (letter) => (altered.includes(letter) ? Math.sign(n) : 0);
}

export function abcKey(abc) {
  const m = /^K:\s*([A-G][#b]?)\s*(m(?!aj|ix)|min)?/m.exec(abc);
  return m ? m[1] + (m[2] ? 'm' : '') : null;
}

const ABC_ACC = { '^^': 2, '^': 1, '=': 0, _: -1, __: -2 };
const ABC_OUT = { 2: '^^', 1: '^', 0: '=', [-1]: '_', [-2]: '__' };

export function transposeAbc(abc, to, latin = false) {
  const from = abcKey(abc);
  if (!from) return abc;
  const move = interval(from, to);
  const before = signature(from);
  const after = signature(to);
  const note = (_, acc, letter, marks) => {
    const upper = letter.toUpperCase();
    const octave = (letter === upper ? 0 : 1) + (marks.match(/'/g) || []).length - (marks.match(/,/g) || []).length;
    const index = LETTERS.indexOf(upper) + octave * 7 + move.steps;
    const L = LETTERS[mod(index, 7)];
    const o = Math.floor(index / 7);
    const outAcc = acc ? ABC_OUT[ABC_ACC[acc] - before(upper) + after(L)] ?? acc : '';
    return outAcc + (o >= 1 ? L.toLowerCase() + "'".repeat(o - 1) : L + ','.repeat(-o));
  };
  return abc.split('\n').map((line) => {
    if (/^K:/.test(line)) return `K:${to}`;
    if (/^([A-Za-z]:|%)/.test(line)) return line;
    return line.split(/("[^"]*"|![^!]*!|\[[A-Za-z]:[^\]]*\])/).map((part, i) => {
      if (i % 2 === 0) return part.replace(/(\^\^|\^|__|_|=)?([A-Ga-g])([,']*)/g, note);
      return part[0] === '"' ? `"${formatChord(part.slice(1, -1), move, latin)}"` : part;
    }).join('');
  }).join('\n');
}
