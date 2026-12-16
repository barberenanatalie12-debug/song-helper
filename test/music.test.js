import test from 'node:test';
import assert from 'node:assert/strict';
import * as m from '../src/music.js';
import { STARTER_SONGS } from '../src/songs.js';

const ch = (c, a, b, latin) => m.formatChord(c, m.interval(a, b), latin);
test('chords are spelled for the new key', () => {
  assert.equal(ch('D7', 'G', 'Ab'), 'Eb7');
  assert.equal(ch('D/F#', 'G', 'E'), 'B/D#');
  assert.equal(ch('F#m7', 'D', 'Eb'), 'Gm7');
  assert.equal(ch('Bb', 'F', 'G'), 'C');
  assert.equal(ch('E7', 'Am', 'Cm'), 'G7');
  assert.equal(ch('Eb#9b5', 'Eb', 'C'), 'C(#9b5)');
  assert.equal(ch('Cmaj7', 'C', 'F#'), 'F#maj7');
});
test('Do Re Mi chords work in and out', () => {
  assert.equal(ch('Lam7/Sol', 'C', 'D'), 'Bm7/A');
  assert.equal(ch('G', 'G', 'A', true), 'La');
  assert.equal(m.parseChord('Coro'), null);
  assert.equal(m.parseChord('Amen'), null);
});
test('chords above words land on the right letters', () => {
  const [l] = m.parseSong('G     C\nHello world');
  assert.deepEqual(l.parts, [{ chord: 'G', text: 'Hello ' }, { chord: 'C', text: 'world' }]);
  assert.equal(m.parseSong('Coro:')[0].text, 'Coro');
  assert.equal(m.guessKey('[Am]one [E7]two [Am]three'), 'Am');
});
test('the Coro is always the second part', () => {
  const heads = (t) => m.parseSong(m.coroSecond(t)).filter((l) => l.type === 'label').map((l) => l.text);
  assert.deepEqual(heads('[Estrofa 1]\na\n\n[Estrofa 2]\nb\n\n[Coro]\nc'), ['Estrofa 1', 'Coro', 'Estrofa 2']);
  assert.deepEqual(heads('Coro:\nc\n\nVerso 1:\na\n\nVerso 2:\nb'), ['Verso 1', 'Coro', 'Verso 2']);
  assert.equal(m.coroSecond('[G]solo\nuna'), '[G]solo\nuna');
  const once = m.coroSecond('a\n\n[Coro]\nc\n\n[2]\nb\n\n[Coro]\nc');
  assert.equal(once, 'a\n\n[Coro]\nc\n\n[2]\nb');
});
test('written notes keep their accidentals', () => {
  const t = (a, k) => m.transposeAbc(a, k).split('\n').at(-1);
  assert.equal(t('K:C\nC ^F B, c', 'D'), 'D ^G C d');
  assert.equal(t('K:C\n_B', 'D'), '=c');
  assert.equal(t('K:Am\n^G A', 'Cm'), '=B c');
});
// Compare actual sounding pitch for every note, in every key.
const sound = (abc) => {
  const key = m.abcKey(abc), P = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
  const n = { C: 0, G: 1, D: 2, A: 3, E: 4, B: 5, 'F#': 6, F: -1, Bb: -2, Eb: -3, Ab: -4, Db: -5 }[key];
  const alt = n > 0 ? 'FCGDAEB'.slice(0, n) : 'BEADGCF'.slice(0, -n);
  return abc.split('\n').filter((l) => !/^[A-Za-z]:/.test(l)).join('').replace(/"[^"]*"/g, '')
    .match(/[A-Ga-g][,']*/g).map((x) => {
      const u = x[0].toUpperCase();
      return P[u] + (alt.includes(u) ? Math.sign(n) : 0) + (x[0] !== u ? 12 : 0)
        + 12 * ((x.match(/'/g) || []).length - (x.match(/,/g) || []).length);
    });
};
test('every starter song moves evenly into all 12 keys', () => {
  for (const s of STARTER_SONGS) for (const k of m.MAJOR_KEYS) {
    const d = m.interval(s.key, k).semis, a = sound(s.abc), b = sound(m.transposeAbc(s.abc, k));
    assert.deepEqual(b, a.map((x) => x + d), `${s.title} in ${k}`);
  }
});
test('every bar of the starter songs has the right number of beats', () => {
  for (const s of STARTER_SONGS) {
    const unit = /L:1\/4/.test(s.abc) ? 1 : 1, want = { '3/4': 3, '6/8': 6, '4/4': 4 }[/M:(.*)/.exec(s.abc)[1]];
    const body = s.abc.split('\n').filter((l) => !/^[A-Za-z]:/.test(l)).join('').replace(/"[^"]*"/g, '');
    const bars = body.split(/\|\]?/).filter((b) => b.trim()).map((b) => {
      let t = 0;
      for (const x of b.matchAll(/[A-Ga-g](\d*)(\/?)/g)) t += (x[1] ? +x[1] : 1) / (x[2] ? 2 : 1);
      return t * unit;
    });
    if (s.id === 'amazing-grace') { assert.equal(bars.shift() + bars.pop(), want); }
    assert.ok(bars.every((b) => b === want), `${s.title}: ${bars}`);
  }
});
