/**
 * App state + content data. Pure data/logic, no DOM — portable to other shells.
 *
 * Persisted shape (version 1):
 * {
 *   version: 1,
 *   settings: { dailyNew, autoplay, slow, order }   order: "tier" | "random",
 *   levels:   { [levelId]: { stars, best, plays, passedAt } },
 *   cards:    { "l:<letterId>" | "w:<wordId>": SRS card (see srs.js) },
 *   days:     { "YYYY-MM-DD": { done, right, newWords } },
 *   streak:   { count, last }
 * }
 */
import { load, save } from "./storage.js";
import { newCard, grade, kill, isDue, priority, MASTERED_LEVEL } from "./srs.js";

const DEFAULTS = {
  version: 1,
  settings: { dailyNew: 10, autoplay: true, slow: false, order: "tier" },
  levels: {},
  cards: {},
  days: {},
  streak: { count: 0, last: null },
};

export const state = Object.assign(structuredClone(DEFAULTS), load() || {});
state.settings = { ...DEFAULTS.settings, ...state.settings };

export const content = { letters: null, words: null, letterById: {}, wordById: {}, groupById: {} };

export async function loadContent() {
  const [letters, words] = await Promise.all([
    fetch("data/letters.json").then((r) => r.json()),
    fetch("data/words.json").then((r) => r.json()),
  ]);
  content.letters = letters;
  content.words = words;
  for (const it of letters.items) content.letterById[it.id] = it;
  for (const g of letters.groups) content.groupById[g.id] = g;
  for (const w of words.items) content.wordById[w.id] = w;
}

let saveTimer = 0;
export function persist() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => save(state), 120);
}

/* ---------- Dates & streak ---------- */
export function dayKey(d = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}
export function today() {
  const k = dayKey();
  return (state.days[k] ||= { done: 0, right: 0, newWords: 0 });
}
function touchStreak() {
  const k = dayKey();
  if (state.streak.last === k) return;
  const y = new Date(); y.setDate(y.getDate() - 1);
  state.streak.count = state.streak.last === dayKey(y) ? state.streak.count + 1 : 1;
  state.streak.last = k;
}
export function currentStreak() {
  const y = new Date(); y.setDate(y.getDate() - 1);
  return state.streak.last === dayKey() || state.streak.last === dayKey(y) ? state.streak.count : 0;
}

/* ---------- Cards ---------- */
export const key = (kind, id) => `${kind}:${id}`;
export function card(kind, id) { return state.cards[key(kind, id)]; }

export function answer(kind, id, correct) {
  const k = key(kind, id);
  const isNew = !state.cards[k];
  state.cards[k] = grade(state.cards[k] || newCard(), correct);
  const t = today();
  t.done += 1;
  if (correct) t.right += 1;
  if (isNew && kind === "w") t.newWords += 1;
  touchStreak();
  persist();
  return state.cards[k];
}

export function killWord(id) {
  const k = key("w", id);
  const isNew = !state.cards[k];
  state.cards[k] = kill(state.cards[k] || newCard());
  const t = today();
  t.done += 1; t.right += 1;
  if (isNew) t.newWords += 1;
  touchStreak();
  persist();
}

/** Make sure letters of a passed level are tracked by the SRS (without counting as answers). */
export function enrollLetters(ids) {
  for (const id of ids) {
    const k = key("l", id);
    if (!state.cards[k]) state.cards[k] = { ...newCard(), lv: 1, due: Date.now() + 10 * 60 * 1000 };
  }
  persist();
}

export function dueCards(kind, now = Date.now()) {
  return Object.entries(state.cards)
    .filter(([k, c]) => k.startsWith(kind + ":") && isDue(c, now))
    .sort((a, b) => priority(b[1], now) - priority(a[1], now))
    .map(([k]) => k.slice(2));
}

export function wrongBook(kind) {
  return Object.entries(state.cards)
    .filter(([k, c]) => k.startsWith(kind + ":") && c.inWrong)
    .sort((a, b) => b[1].lastWrong - a[1].lastWrong)
    .map(([k, c]) => ({ id: k.slice(2), card: c }));
}

export function counts() {
  let letters = 0, words = 0, mastered = 0;
  for (const [k, c] of Object.entries(state.cards)) {
    if (k.startsWith("l:")) letters++;
    else { words++; if (c.lv >= MASTERED_LEVEL) mastered++; }
  }
  return { letters, words, mastered };
}

/* ---------- Letter levels ---------- */
export function levelState(levelId) { return state.levels[levelId]; }

export function isUnlocked(levelId) {
  const lv = content.letters.levels;
  const i = lv.findIndex((l) => l.id === levelId);
  if (i <= 0) return true;
  // A group marked "open" starts unlocked; its later levels still unlock in order.
  if (lv[i - 1].group !== lv[i].group && content.groupById[lv[i].group]?.open) return true;
  return !!state.levels[lv[i - 1].id]?.passedAt;
}

export function recordLevel(levelId, score) {
  const stars = score >= 0.95 ? 3 : score >= 0.8 ? 2 : score >= 0.6 ? 1 : 0;
  const prev = state.levels[levelId] || { stars: 0, best: 0, plays: 0, passedAt: 0 };
  state.levels[levelId] = {
    stars: Math.max(prev.stars, stars),
    best: Math.max(prev.best, score),
    plays: prev.plays + 1,
    passedAt: prev.passedAt || (stars > 0 ? Date.now() : 0),
  };
  persist();
  return { stars, passed: stars > 0 };
}

/* ---------- Words session ---------- */
export function newWordsLeftToday() {
  return Math.max(0, state.settings.dailyNew - today().newWords);
}
/** Words not studied yet, optionally from one category. */
export function unseenWords(cat) {
  // Most useful words first: tier 1 (core) → 2 → 3, keeping file order within a tier.
  return content.words.items.filter((w) => (!cat || w.cat === cat) && !state.cards[key("w", w.id)])
    .sort((a, b) => (a.tier || 1) - (b.tier || 1)).map((w) => w.id);
}

/* ---------- Backup ---------- */
export function exportData() {
  return JSON.stringify({ app: "lao-learn", exportedAt: new Date().toISOString(), data: state }, null, 1);
}
export function importData(text) {
  const parsed = JSON.parse(text);
  const data = parsed.data || parsed;
  if (!data || typeof data.cards !== "object") throw new Error("不是有效的备份文件");
  for (const k of Object.keys(state)) delete state[k];
  Object.assign(state, structuredClone(DEFAULTS), data);
  save(state);
}
export function resetAll() {
  for (const k of Object.keys(state)) delete state[k];
  Object.assign(state, structuredClone(DEFAULTS));
  save(state);
}
