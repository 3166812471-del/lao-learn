/**
 * Simplified Ebbinghaus spaced repetition.
 *
 * Each card has a level 0..MAX. A correct answer moves it up one level and
 * schedules the next review after INTERVALS[level]; a wrong answer drops it
 * back to level 0, puts it in the wrong-book and brings it back in 1 minute.
 * A card leaves the wrong-book after WRONG_EXIT correct answers in a row.
 */
const MIN = 60 * 1000;
const DAY = 24 * 60 * MIN;

//             lv0     lv1      lv2    lv3    lv4    lv5    lv6     lv7
export const INTERVALS = [1 * MIN, 10 * MIN, 1 * DAY, 2 * DAY, 4 * DAY, 7 * DAY, 15 * DAY, 30 * DAY];
export const MAX_LEVEL = INTERVALS.length - 1;
export const WRONG_EXIT = 2;
export const MASTERED_LEVEL = 5; // shown as “已掌握” from here on

export function newCard(now = Date.now()) {
  return { lv: 0, due: now, seen: 0, right: 0, wrong: 0, streak: 0, inWrong: false, lastWrong: 0, created: now };
}

export function grade(card, correct, now = Date.now()) {
  const c = { ...card, seen: card.seen + 1 };
  if (correct) {
    c.right += 1;
    c.streak += 1;
    c.lv = Math.min(c.lv + 1, MAX_LEVEL);
    c.due = now + INTERVALS[c.lv];
    if (c.inWrong && c.streak >= WRONG_EXIT) c.inWrong = false;
  } else {
    c.wrong += 1;
    c.streak = 0;
    c.lv = 0;
    c.due = now + INTERVALS[0];
    c.inWrong = true;
    c.lastWrong = now;
  }
  return c;
}

/** “斩”: the learner says they already know it — jump straight to a long interval. */
export function kill(card, now = Date.now()) {
  return { ...card, seen: card.seen + 1, right: card.right + 1, lv: MAX_LEVEL, due: now + INTERVALS[MAX_LEVEL], killed: true };
}

export function isDue(card, now = Date.now()) {
  return card && card.due <= now;
}

/**
 * Review priority: wrong-book cards first, then the ones overdue the longest,
 * with frequently-missed cards weighted forward.
 */
export function priority(card, now = Date.now()) {
  const overdue = Math.max(0, now - card.due) / DAY;
  return (card.inWrong ? 100 : 0) + card.wrong * 3 + overdue;
}
