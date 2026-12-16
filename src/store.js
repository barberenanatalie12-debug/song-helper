import { coroSecond } from './music.js';
import { STARTER_SONGS } from './songs.js';

export const BOOKS = [['HC', 'Himnario', 'Himnario Congregacional'], ['HI', 'Infantil', 'Himnario Infantil'], ['HE', 'Coros', 'Coros y Cantos']];
export const bookName = (id) => BOOKS.find((b) => b[0] === id)?.[2] || '';

const read = (k, fallback) => { try { return JSON.parse(localStorage.getItem(k)) ?? fallback; } catch { return fallback; } };
export const loadSongs = () => read('songs', null) || STARTER_SONGS;
export const loadPrefs = () => ({ keys: {}, view: 'lead', book: '', latin: false, size: 20, ...read('prefs', {}) });
/** Returns false when the device refuses to save, so the screen can say so. */
export const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch { return false; } };

export const newId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
export const plain = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

/** A songbook file is a JSON list of { book, num, title, author, key, words, abc }. */
export function readSongbook(text) {
  const data = JSON.parse(text);
  const list = Array.isArray(data) ? data : data.songs;
  if (!Array.isArray(list)) throw new Error('No songs');
  const str = (v) => (typeof v === 'string' ? v : '');
  return list.filter((s) => s && str(s.title).trim()).map((s) => ({
    id: str(s.id) || newId(), title: s.title.trim(), author: str(s.author),
    key: /^[A-G][#b]?m?$/.test(s.key) ? s.key : null, words: coroSecond(str(s.words)),
    book: BOOKS.some((b) => b[0] === s.book) ? s.book : '', num: str(s.num), abc: str(s.abc),
  }));
}
