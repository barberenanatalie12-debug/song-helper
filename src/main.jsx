import React, { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import abcjs from 'abcjs';
import { abcKey, coroSecond, formatChord, guessKey, interval, keyName, keysFor, MAJOR_KEYS, MINOR_KEYS, normalizeKey, parseSong, plainText, pretty, stepKey, toWords, transposeAbc } from './music.js';
import { BOOKS, bookName, loadPrefs, loadSongs, newId, plain, readSongbook, save } from './store.js';
import './style.css';

const VIEWS = [['sheet', 'Sheet music'], ['lead', 'Lead sheet'], ['lyrics', 'Lyrics']];

function SheetMusic({ song, to, latin }) {
  const box = useRef(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    setWidth(box.current.clientWidth);
    const ro = new ResizeObserver(([e]) => setWidth(Math.floor(e.contentRect.width)));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);
  useEffect(() => {
    if (!width || !song.abc) return;
    const scale = width < 500 ? 0.75 : 0.95;
    abcjs.renderAbc(box.current.firstChild, transposeAbc(song.abc, to, latin), {
      scale, staffwidth: width - 12, paddingleft: 4, paddingright: 4, paddingtop: 0,
      wrap: { minSpacing: 1.25, maxSpacing: 2.6, preferredMeasuresPerLine: width < 500 ? 2 : 4 },
      format: { gchordfont: 'Avenir Next, sans-serif 15 bold', vocalfont: 'Georgia, serif 14' },
    });
    // A crowded line can come out wider than asked for, so shrink the music to fit.
    const target = box.current.firstChild;
    target.style.transform = '';
    const left = target.getBoundingClientRect().left;
    const right = Math.max(0, ...[...target.querySelectorAll('path,text')].map((el) => el.getBoundingClientRect().right - left));
    if (right > width) { target.style.transformOrigin = '0 0'; target.style.transform = `scale(${width / right})`; }
  }, [song.abc, to, latin, width]);
  return <div ref={box} className="staff"><div aria-label={`Sheet music for ${song.title}`} /></div>;
}

function Words({ lines, chords, move, latin }) {
  return <div className={chords ? 'words with-chords' : 'words'}>
    {lines.map((l, i) => {
      if (l.type === 'blank') return <div key={i} className="gap" />;
      if (l.type === 'label') return <h3 key={i}>{l.text}</h3>;
      if (!chords) { const t = plainText(l); return t ? <p key={i}>{t}</p> : null; }
      const any = l.parts.some((p) => p.chord);
      return <p key={i} className={any ? 'chorded' : ''}>{toWords(l.parts).map((w, j) =>
        <span className="word" key={j}>{w.map((s, k) => <span className="seg" key={k}>
          {any && <b>{s.chord ? pretty(formatChord(s.chord, move, latin)) : ''}</b>}
          <span>{s.text || ' '}</span>
        </span>)}</span>)}</p>;
    })}
  </div>;
}

function SongView({ song, prefs, setPrefs, onBack, onEdit }) {
  const original = song.key && normalizeKey(song.key);
  const to = (original && prefs.keys[song.id]) || original;
  const { latin, view, size } = prefs;
  const lines = useMemo(() => parseSong(song.words), [song.words]);
  const setKey = (k) => setPrefs({ keys: { ...prefs.keys, [song.id]: k } });
  const move = original ? interval(song.key, to) : { semis: 0, steps: 0 };
  return <main className="song">
    <header className="top">
      <button className="back" onClick={onBack}>‹ Songs</button>
      <div className="title"><h1>{song.num && <span className="num">{song.num}</span>}{song.title}</h1><p>{[bookName(song.book), song.author].filter(Boolean).join(' · ')}</p></div>
      <button onClick={onEdit}>Edit</button>
    </header>
    <div className="tabs" role="group" aria-label="View">
      {VIEWS.map(([id, label]) => <button key={id} aria-pressed={view === id} onClick={() => setPrefs({ view: id })}>{label}</button>)}
    </div>
    <div className="page" style={{ '--size': `${size}px` }}>
      {view === 'sheet' && (song.abc && to
        ? <SheetMusic song={song} to={to} latin={latin} />
        : <p className="note">This song doesn't have written notes yet. Lead sheet and Lyrics still work.</p>)}
      {view === 'lead' && !lines.some((l) => l.parts?.some((p) => p.chord)) && <p className="note">No chords yet. Tap Edit to type them above the words.</p>}
      {view !== 'sheet' && <Words lines={lines} chords={view === 'lead'} move={move} latin={latin} />}
    </div>
    <footer className="bar">
      {original && view !== 'lyrics' && <>
        <div className="bar-row">
          <button aria-label="Down a half step" onClick={() => setKey(stepKey(to, -1))}>−</button>
          <div className="now" aria-live="polite">Key of <strong>{keyName(to, latin)}</strong></div>
          <button aria-label="Up a half step" onClick={() => setKey(stepKey(to, 1))}>+</button>
          <button className="reset" disabled={to === original} onClick={() => setKey(original)}>Original: {keyName(original, latin)}</button>
        </div>
        <div className="keys" role="group" aria-label="Choose a key">
          {keysFor(original).map((k) => <button key={k} aria-pressed={k === to} onClick={() => setKey(k)}>{keyName(k, latin)}</button>)}
        </div>
      </>}
      <div className="bar-row small">
        {view !== 'lyrics' && <button aria-pressed={latin} onClick={() => setPrefs({ latin: !latin })}>Do Re Mi</button>}
        {view !== 'sheet' && <>
          <button aria-label="Smaller words" disabled={size <= 14} onClick={() => setPrefs({ size: size - 2 })}>A−</button>
          <button aria-label="Larger words" disabled={size >= 40} onClick={() => setPrefs({ size: size + 2 })}>A+</button>
        </>}
      </div>
    </footer>
  </main>;
}

function Editor({ song, onSave, onCancel, onDelete }) {
  const [f, setF] = useState({ title: '', author: '', words: '', abc: '', key: null, book: '', num: '', ...song });
  const [picked, setPicked] = useState(Boolean(song?.key));
  const guess = useMemo(() => abcKey(f.abc) || guessKey(f.words), [f.abc, f.words]);
  const key = picked ? f.key : guess && normalizeKey(guess);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return <form className="editor" onSubmit={(e) => { e.preventDefault(); onSave({ ...f, edited: true, words: coroSecond(f.words), title: f.title.trim(), id: f.id || newId(), key }); }}>
    <h1>{song ? 'Edit song' : 'Add a song'}</h1>
    <label>Title<input required pattern=".*\S.*" value={f.title} onChange={set('title')} /></label>
    <div className="pair"><label>Section<select value={f.book} onChange={set('book')}><option value="">None</option>{BOOKS.map(([id, , name]) => <option key={id} value={id}>{name}</option>)}</select></label>
      <label>Number (optional)<input value={f.num} onChange={set('num')} /></label></div>
    <label>Writer (optional)<input value={f.author} onChange={set('author')} /></label>
    <label>Words, with chords if you have them
      <small>Type chords on the line above the words. C D Em or Do Re Mim both work.</small>
      <textarea rows="14" spellCheck="false" value={f.words} onChange={set('words')} placeholder={'Verse 1:\nG          C      G\nType your words here'} /></label>
    <label>Key<select value={key || ''} onChange={(e) => { setPicked(true); setF({ ...f, key: e.target.value || null }); }}>
      <option value="">No chords yet</option>
      {[...MAJOR_KEYS, ...MINOR_KEYS].map((k) => <option key={k} value={k}>{keyName(k)} ({keyName(k, true)})</option>)}
    </select></label>
    <details open={Boolean(f.abc)}><summary>Written notes (advanced)</summary>
      <label>Melody in ABC notation<textarea rows="7" spellCheck="false" value={f.abc} onChange={set('abc')} /></label></details>
    <div className="actions">
      <button className="primary">Save song</button>
      <button type="button" onClick={onCancel}>Cancel</button>
      {song && <button type="button" className="danger" onClick={() => confirm(`Delete "${song.title}"? This can't be undone.`) && onDelete()}>Delete</button>}
    </div>
  </form>;
}

function App() {
  const [songs, setSongs] = useState(loadSongs);
  const [prefs, setAll] = useState(loadPrefs);
  const [openId, setOpenId] = useState(null);
  const [editing, setEditing] = useState(null); // null, 'new' or 'song'
  const [query, setQuery] = useState('');
  const [message, setMessage] = useState('');
  const file = useRef(null);
  const setPrefs = (p) => setAll((old) => ({ ...old, ...p }));
  useEffect(() => { save('prefs', prefs); }, [prefs]);
  const keep = (list) => {
    if (!save('songs', list)) { setMessage("This device wouldn't save that. Its storage may be full or turned off."); return false; }
    setSongs(list); setMessage(''); return true;
  };
  const song = songs.find((s) => s.id === openId);
  const index = useMemo(() => songs.map((s) => ({ s, title: plain(`${s.num || ''} ${s.title}`).trim(),
    all: plain(`${s.book || ''} ${s.num || ''} ${s.title} ${s.author} ${parseSong(s.words).filter((l) => l.parts).map(plainText).join(' ')}`) }))
    .sort((a, b) => BOOKS.findIndex((x) => x[0] === a.s.book) - BOOKS.findIndex((x) => x[0] === b.s.book)
      || (a.s.num || '').localeCompare(b.s.num || '', undefined, { numeric: true }) || a.title.localeCompare(b.title)), [songs]);
  const q = plain(query.trim());
  const found = index.filter((x) => (!prefs.book || x.s.book === prefs.book) && x.all.includes(q)).sort((a, b) => b.title.includes(q) - a.title.includes(q));

  const importFile = async (e) => {
    const f = e.target.files[0];
    e.target.value = '';
    if (!f) return;
    try {
      // Songs changed by hand are never overwritten by a songbook file.
      const mine = new Set(songs.filter((s) => s.edited).map((s) => s.id));
      const added = readSongbook(await f.text()).filter((s) => !mine.has(s.id));
      const ids = new Set(added.map((s) => s.id));
      const replaced = songs.filter((s) => ids.has(s.id)).length;
      if (replaced && !confirm(`This replaces ${replaced} songs you already have. Continue?`)) return;
      if (keep([...songs.filter((s) => !ids.has(s.id)), ...added])) setMessage(`Added ${added.length} songs.`);
    } catch { setMessage("That isn't a Song Helper songbook file."); }
  };
  const exportFile = () => {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify({ songs }, null, 1)], { type: 'application/json' }));
    a.download = 'songbook.json'; a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };

  return <div className={song || editing ? 'app open' : 'app'}>
    <aside>
      <div className="brand"><h2>Song Helper</h2><button onClick={() => setEditing('new')}>+ Add</button></div>
      <input type="search" aria-label="Search songs" placeholder="Search title or words" value={query} onChange={(e) => setQuery(e.target.value)} />
      {message && <p className="message" role="status">{message}</p>}
      <div className="books" role="group" aria-label="Section">{[['', 'Todos'], ...BOOKS].map(([id, label]) => <button key={id} aria-pressed={prefs.book === id} onClick={() => setPrefs({ book: id })}>{label}</button>)}</div>
      <ul>{found.map(({ s }) => <li key={s.id}><button aria-current={s.id === openId ? 'true' : undefined} onClick={() => { setOpenId(s.id); setEditing(null); scrollTo(0, 0); }}>
        <span>{s.num && <span className="num">{s.num}</span>}{s.title}{s.abc && <span className="has-sheet" title="Has sheet music" aria-label="has sheet music"> ♪</span>}<small>{prefs.book ? s.author : bookName(s.book) || s.author}</small></span>{s.key && <em>{keyName(prefs.keys[s.id] || normalizeKey(s.key), prefs.latin)}</em>}
      </button></li>)}</ul>
      {!found.length && <p className="message">No songs found.</p>}
      <div className="files"><button onClick={() => file.current.click()}>Load songbook</button><button onClick={exportFile}>Save a backup</button>
        <input ref={file} type="file" accept=".json,application/json" hidden onChange={importFile} /></div>
    </aside>
    {editing ? <Editor key={editing + openId} song={editing === 'song' ? song : null} onCancel={() => setEditing(null)}
      onSave={(s) => {
        if (!keep([...songs.filter((x) => x.id !== s.id), s])) return;
        // A changed original key makes the remembered key meaningless.
        if (song?.id === s.id && song.key !== s.key) setPrefs({ keys: { ...prefs.keys, [s.id]: undefined } });
        setOpenId(s.id); setEditing(null);
      }}
      onDelete={() => { if (keep(songs.filter((x) => x.id !== song.id))) { setOpenId(null); setEditing(null); } }} />
      : song ? <SongView key={song.id} song={song} prefs={prefs} setPrefs={setPrefs} onBack={() => setOpenId(null)} onEdit={() => setEditing('song')} />
        : <main className="empty"><p>Choose a song to begin.</p></main>}
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
