import { content, state, isUnlocked, levelState, recordLevel, enrollLetters, answer, dueCards, wrongBook, card } from "../store.js";
import { play, letterUrl, letterKwUrl, sfx } from "../audio.js";
import { h, esc, shuffle, sample, wait, haptic, toast, confetti, onSwipe, sheet } from "../fx.js";
import { go } from "../router.js";

const L = (id) => content.letterById[id];
const glyph = (it) => it.display || it.char;
/** Groups with "listen": false have recordings too alike to be quizzed by ear. */
const canListen = (id) => content.groupById[L(id).group]?.listen !== false;
const groupTitle = (g) => content.groupById[g]?.title || "";
/** Letters quiz against their own family: consonants, vowels, finals or tones. */
const FAMILY = { mid: "c", high: "c", low: "c", vowel: "v", compound: "v" };
const family = (g) => FAMILY[g] || g;
/** Escape text and set its Lao runs in the looped teaching font. */
const laoText = (t) => esc(t).replace(/[\u0E80-\u0EFF]+/g, (m) => `<span class="lao-t">${m}</span>`);

/* ============================================================
   地图（首页）
   ============================================================ */
export function lettersHome() {
  const { groups, levels, items } = content.letters;
  const learned = items.filter((it) => card("l", it.id)).length;
  const due = dueCards("l").length;
  const currentId = levels.find((l) => !levelState(l.id)?.passedAt && isUnlocked(l.id))?.id;

  const el = h(`<div>
    <header class="page-head">
      <div><div class="lao-title">ຮຽນພາສາລາວ</div><h1>字母闯关</h1></div>
    </header>
    <section class="hero">
      <div class="big-lao">ກ</div>
      <h2>${learned ? `已认识 ${learned} 个字母` : "从第一个字母开始"}</h2>
      <p>颜色就是声调类别：<b style="color:var(--c-mid)">金=中</b> · <b style="color:var(--c-high)">红=高</b> · <b style="color:var(--c-low)">青=低</b></p>
      <div class="meter"><div class="bar"><i style="width:${(learned / items.length) * 100}%"></i></div>${learned}/${items.length}</div>
      ${due
        ? `<button class="btn gold block review-cta" data-go="#/lreview/due">复习到期字母 · ${due}</button>`
        : currentId ? `<button class="btn gold block review-cta" data-go="#/learn/${currentId}">${learned ? "继续闯关" : "开始第一关"} →</button>` : ""}
    </section>
    <div class="map"></div>
  </div>`);

  const map = el.querySelector(".map");
  for (const g of groups) {
    const gl = levels.filter((l) => l.group === g.id);
    const sec = h(`<section class="section g-${g.id}">
      <div class="section-head">
        <div class="dot">${esc(glyph(L(gl[0].items[0])))}</div>
        <div><h3>${esc(g.title)} <span class="lao-sub">${esc(g.lao)}</span></h3><div class="desc">${esc(g.desc)}</div></div>
        ${g.guide ? `<button class="guide-btn" data-guide="${g.id}">📖 规则</button>` : ""}
      </div>
      <div class="path"></div>
    </section>`);
    const path = sec.querySelector(".path");
    for (const lv of gl) {
      const st = levelState(lv.id);
      const locked = !isUnlocked(lv.id);
      const stars = st?.stars || 0;
      const preview = lv.items.slice(0, 3).map((id) => esc(L(id).char)).join("");
      path.append(h(`<div class="node-row">
        <button class="node ${locked ? "locked" : ""} ${lv.id === currentId ? "current" : ""}" data-go="#/learn/${lv.id}" aria-label="${esc(lv.title)}">
          <span class="disc">${locked ? "🔒" : `<span class="letters">${preview}</span>`}</span>
          <span class="stars">${[1, 2, 3].map((i) => `<span class="${i <= stars ? "on" : "off"}">★</span>`).join("")}</span>
          <span class="label">${esc(lv.title)}</span>
        </button>
      </div>`));
    }
    map.append(sec);
  }
  map.addEventListener("click", (e) => {
    const b = e.target.closest("[data-guide]");
    if (!b) return;
    const g = content.groupById[b.dataset.guide];
    sheet({ title: `${esc(g.title)} · 规则`, bodyHtml: `<ul class="guide-list">${g.guide.map((x) => `<li>${laoText(x)}</li>`).join("")}</ul>`, button: "知道了" });
  });
  requestAnimationFrame(() => el.querySelector(".node.current")?.scrollIntoView({ block: "center", behavior: "smooth" }));
  return { el };
}

/* ============================================================
   学习卡片
   ============================================================ */
export function learnView({ levelId }) {
  const level = content.letters.levels.find((l) => l.id === levelId);
  if (!level) return go("#/letters");
  const ids = level.items;
  let i = 0;

  const el = h(`<div class="learn-stage">
    <div class="topbar">
      <button class="icon-btn" data-go="#/letters" aria-label="返回">✕</button>
      <div class="progress"><i></i></div>
      <span class="combo"></span>
    </div>
    <div class="slot"></div>
    <div class="dots">${ids.map(() => "<i></i>").join("")}</div>
  </div>`);
  const slot = el.querySelector(".slot");

  function render(dir) {
    const it = L(ids[i]);
    const last = i === ids.length - 1;
    el.querySelector(".progress i").style.width = `${((i + 1) / ids.length) * 100}%`;
    el.querySelector(".combo").textContent = `${i + 1}/${ids.length}`;
    el.querySelectorAll(".dots i").forEach((d, k) => d.classList.toggle("on", k === i));
    const kwHtml = it.keyword
      ? `<button class="kw" data-act="kw">
          <span class="emo">${it.keyword.emoji}</span>
          <span><div class="w">${highlight(it.keyword.lao, it.char, it.group === "final")}</div><div class="m">${esc(it.keyword.roman)} · ${esc(it.keyword.zh)}</div></span>
          <span class="play">🔊</span>
        </button>`
      : pairHtml(it);

    const c = h(`<article class="learn-card g-${it.group} ${dir ? (dir > 0 ? "slide-l" : "slide-r") : ""}">
      <div class="learn-top">
        <span class="chip g">${esc(groupTitle(it.group))}</span>
        <span class="chip">${esc(it.roman)}</span>
      </div>
      <div class="glyph-wrap" data-act="say">${glyphSvg(glyph(it))}<span class="tap-hint">点我发音</span></div>
      <div class="say-row">
        <span class="name">${esc(it.name)}</span><span class="roman">${esc(it.nameRoman)}</span>
        <button class="speak" data-act="say" aria-label="播放">🔊</button>
        <button class="speak sm slow" data-act="slow" aria-label="慢速">🐢</button>
      </div>
      <div class="hint-line">${it.group === "tone" ? "听感" : "谐音"}：<b>${esc(it.hint)}</b></div>
      ${kwHtml}
      <div class="tip"><div class="t">${it.group === "tone" ? "规则" : "记忆口诀"}</div>${laoText(it.mnemonic)}</div>
      <div class="tip"><div class="t">${esc(it.strokeTitle || "笔顺 · 起笔")}${it.strokeTitle ? "" : `<button data-act="trace">✍️ 再描一遍</button>`}</div>${laoText(it.stroke)}</div>
      <div class="learn-nav">
        <button class="btn ghost" data-act="prev" ${i === 0 ? "disabled" : ""} aria-label="上一个">←</button>
        <button class="btn ${last ? "gold" : ""}" data-act="next">${last ? "开始闯关测试 →" : "下一个 →"}</button>
      </div>
    </article>`);
    slot.replaceChildren(c);
    onSwipe(c, { onLeft: next, onRight: prev });
    if (state.settings.autoplay) setTimeout(() => say(c), 350);
  }

  function say(c = slot.firstElementChild, slow) {
    const g = c.querySelector(".glyph-wrap");
    g.classList.remove("playing"); void g.offsetWidth; g.classList.add("playing");
    play(letterUrl(ids[i]), { slow });
  }
  function next() {
    if (i < ids.length - 1) { i++; haptic.tap(); render(1); }
    else go(`#/quiz/${levelId}`);
  }
  function prev() { if (i > 0) { i--; haptic.tap(); render(-1); } }

  el.addEventListener("click", (e) => {
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (!act) return;
    const c = slot.firstElementChild;
    if (act === "say") say(c);
    else if (act === "slow") say(c, true);
    else if (act === "kw") play(letterKwUrl(ids[i]));
    else if (act === "pair") play(letterUrl(e.target.closest("[data-id]").dataset.id));
    else if (act === "next") next();
    else if (act === "prev") prev();
    else if (act === "trace") { const t = c.querySelector(".glyph-text"); t.classList.remove("trace"); void t.getBBox(); t.classList.add("trace"); }
  });

  render(0);
  return { el, immersive: true };
}

function glyphSvg(text) {
  // Long strings (e.g. ເອືອ) need a smaller size to fit.
  const size = text.length >= 4 ? 96 : text.length === 3 ? 118 : text.length === 2 ? 140 : 168;
  return `<svg viewBox="0 0 300 240" aria-hidden="true"><text class="glyph-text trace" x="150" y="128" text-anchor="middle" dominant-baseline="central" font-size="${size}">${esc(text)}</text></svg>`;
}

function highlight(word, ch, fromEnd) {
  const i = fromEnd ? word.lastIndexOf(ch) : word.indexOf(ch);
  if (i < 0 || ch.length > 1) return esc(word);
  return esc(word.slice(0, i)) + `<em>${esc(ch)}</em>` + esc(word.slice(i + ch.length));
}

function pairHtml(it) {
  const p = it.pair && L(it.pair);
  if (!p) return `<div class="tip"><div class="t">写法</div>元音不能单独出现，这里用 <span class="lao">ອ</span> 做载体：<span class="lao" style="font-size:22px">${esc(it.display)}</span></div>`;
  const isShort = /短/.test(it.hint);
  return `<button class="kw" data-act="pair" data-id="${p.id}">
    <span class="emo lao" style="font-family:var(--f-lao);color:var(--g)">${esc(glyph(p))}</span>
    <span><div class="m">对比${isShort ? "长音" : "短音"}</div><div class="w" style="font-size:18px">${esc(p.nameRoman)} · ${esc(p.hint)}</div></span>
    <span class="play">🔊</span>
  </button>`;
}

/* ============================================================
   刷题：听音选字 / 看字选音
   ============================================================ */
export function quizView({ levelId }) {
  const level = content.letters.levels.find((l) => l.id === levelId);
  if (!level) return go("#/letters");
  const pool = poolFor(level);
  const qs = shuffle(level.items.flatMap((id) => (canListen(id) ? ["listen", "look"] : ["look"]).map((type) => ({ id, type }))));
  return runQuiz({
    questions: qs,
    pool,
    onDone: (res) => {
      const { stars, passed } = recordLevel(levelId, res.score);
      if (passed) enrollLetters(level.items);
      const idx = content.letters.levels.findIndex((l) => l.id === levelId);
      const nextLevel = content.letters.levels[idx + 1];
      return resultView({
        ...res, stars, passed,
        title: passed ? "闯关成功！" : "差一点点",
        primary: passed && nextLevel ? { label: `下一关：${nextLevel.title}`, href: `#/learn/${nextLevel.id}` } : { label: "再学一遍", href: `#/learn/${levelId}` },
        secondary: passed ? { label: "回到地图", href: "#/letters" } : { label: "直接重测", href: `#/quiz/${levelId}?r=${Date.now()}` },
      });
    },
  });
}

/** Review of due letters or of the wrong-book. */
export function letterReviewView({ mode }) {
  const ids = mode === "wrong" ? wrongBook("l").map((x) => x.id) : dueCards("l");
  const pick = ids.slice(0, 12);
  if (!pick.length) { toast(mode === "wrong" ? "错题本是空的 🎉" : "暂时没有要复习的字母"); return go(mode === "wrong" ? "#/wrong" : "#/letters"); }
  const pool = content.letters.items.filter((it) => card("l", it.id)).map((it) => it.id);
  const qs = shuffle(pick.map((id, k) => ({ id, type: k % 2 || !canListen(id) ? "look" : "listen" })));
  return runQuiz({
    questions: qs,
    pool,
    onDone: (res) => resultView({
      ...res, passed: true, stars: res.score >= 0.95 ? 3 : res.score >= 0.8 ? 2 : 1,
      title: mode === "wrong" ? "错题复习完成" : "复习完成",
      primary: { label: "完成", href: mode === "wrong" ? "#/wrong" : "#/letters" },
    }),
  });
}

/** Letters used as distractors: this level + everything in the same family up to it. */
function poolFor(level) {
  const lvls = content.letters.levels;
  const upto = lvls.slice(0, lvls.indexOf(level) + 1);
  const fam = family(level.group);
  const ids = upto.filter((l) => family(l.group) === fam).flatMap((l) => l.items);
  // Early levels have too few items — borrow from the whole family.
  if (ids.length >= 8) return ids;
  return content.letters.items.filter((it) => family(it.group) === fam).map((it) => it.id).slice(0, 12);
}

function distractors(id, pool) {
  const it = L(id);
  // Homophones (e.g. ຂ່າ / ຄ່າ, both khàa) would make two options right.
  const ok = (x) => x !== id && L(x).char !== it.char && !(it.group === "tone" && L(x).nameRoman === it.nameRoman);
  const same = pool.filter((x) => ok(x) && family(L(x).group) === family(it.group));
  // A review mixing families falls back to anything learned if a family is too small.
  const others = same.length >= 3 ? same : pool.filter(ok);
  // Confusables first: same romanisation (e.g. ຂ/ຄ, ສ/ຊ) or the long/short pair.
  const tricky = others.filter((x) => L(x).roman === it.roman || x === it.pair);
  const rest = shuffle(others.filter((x) => !tricky.includes(x)));
  return [...sample(tricky, 2), ...rest].slice(0, 3);
}

function runQuiz({ questions, pool, onDone }) {
  const queue = questions.slice();
  const total = questions.length;
  const missed = new Set();
  const retried = new Set();
  let firstTry = 0, combo = 0, done = 0;

  const el = h(`<div>
    <div class="topbar">
      <button class="icon-btn" data-quit aria-label="退出">✕</button>
      <div class="progress"><i></i></div>
      <span class="combo"></span>
    </div>
    <div class="q"></div>
  </div>`);
  el.querySelector("[data-quit]").onclick = () => history.back();
  const qEl = el.querySelector(".q");
  const comboEl = el.querySelector(".combo");

  async function ask() {
    if (!queue.length) {
      const res = { score: firstTry / total, right: firstTry, total, missed: [...missed].map((id) => L(id)) };
      if (res.score >= 0.6) { sfx.win(); confetti(); }
      const v = onDone(res);
      el.replaceChildren(v.el);
      return;
    }
    const q = queue.shift();
    const it = L(q.id);
    const opts = shuffle([q.id, ...distractors(q.id, pool)]);
    el.querySelector(".progress i").style.width = `${(done / total) * 100}%`;

    const prompt = q.type === "listen"
      ? `<div class="quiz-kind">听音选字</div><button class="big-speaker" data-play aria-label="再听一次">🔊</button><div class="quiz-sub">点喇叭可以再听 · 长按慢速</div>`
      : `<div class="quiz-kind">看字选读音</div><div class="prompt-glyph g-${it.group}" style="color:var(--g)">${esc(glyph(it))}</div>`;

    const optHtml = opts.map((id) => {
      const o = L(id);
      return q.type === "listen"
        ? `<button class="opt" data-id="${id}"><span class="g1">${esc(glyph(o))}</span><span class="mark"></span></button>`
        : `<button class="opt" data-id="${id}"><span class="t1">${esc(o.nameRoman)}</span><span class="t2">${esc(o.hint.split("，")[0])}</span><span class="mark"></span></button>`;
    }).join("");

    qEl.replaceChildren(h(`<div class="view-enter"><div class="quiz-prompt">${prompt}</div><div class="options">${optHtml}</div></div>`));
    const sp = qEl.querySelector("[data-play]");
    const doPlay = async (slow) => { if (!sp) return; sp.classList.add("playing"); await play(letterUrl(q.id), { slow }); sp.classList.remove("playing"); };
    if (sp) {
      sp.onclick = () => doPlay(false);
      let lp; sp.onpointerdown = () => (lp = setTimeout(() => doPlay(true), 450)); sp.onpointerup = sp.onpointerleave = () => clearTimeout(lp);
      setTimeout(() => doPlay(false), 280);
    }

    const box = qEl.querySelector(".options");
    box.onclick = async (e) => {
      const b = e.target.closest(".opt");
      if (!b) return;
      box.classList.add("locked");
      const ok = b.dataset.id === q.id;
      const first = !retried.has(q.id + q.type);
      answer("l", q.id, ok);
      if (ok) {
        b.classList.add("right"); b.querySelector(".mark").textContent = "✓";
        box.querySelectorAll(".opt:not(.right)").forEach((x) => x.classList.add("dim"));
        sfx.right(); haptic.right();
        if (first) firstTry++;
        combo++; done++;
        comboEl.textContent = combo >= 2 ? `🔥${combo}` : "";
        comboEl.classList.remove("bump"); void comboEl.offsetWidth; comboEl.classList.add("bump");
        if (q.type === "look") await play(letterUrl(q.id)); else await wait(450);
        await wait(250);
      } else {
        b.classList.add("wrong"); b.querySelector(".mark").textContent = "✕";
        const r = box.querySelector(`[data-id="${q.id}"]`); r.classList.add("right"); r.querySelector(".mark").textContent = "✓";
        sfx.wrong(); haptic.wrong();
        combo = 0; comboEl.textContent = "";
        missed.add(q.id);
        play(letterUrl(q.id));
        const chosen = L(b.dataset.id);
        await sheet({
          tone: "bad",
          title: "✕ 记一下",
          glyphHtml: `<span class="s-glyph g-${it.group}" style="color:var(--g)">${esc(glyph(it))}</span>`,
          bodyHtml: `<b>${esc(it.name)} · ${esc(it.nameRoman)}</b><br>${esc(it.hint)}<br><span class="muted">你选的是 <span class="lao">${esc(glyph(chosen))}</span>（${esc(chosen.nameRoman)}，${esc(groupTitle(chosen.group))}）</span>`,
          button: "知道了",
        });
        if (!retried.has(q.id + q.type)) { retried.add(q.id + q.type); queue.splice(Math.min(2, queue.length), 0, q); }
        else done++;
      }
      ask();
    };
  }

  ask();
  return { el, immersive: true };
}

/* ============================================================
   结果
   ============================================================ */
export function resultView({ score, right, total, missed = [], stars = 0, passed, title, primary, secondary }) {
  const pct = Math.round(score * 100);
  const el = h(`<div class="result ${passed ? "" : "fail"}">
    <div class="medal">${passed ? (stars === 3 ? "🏆" : "🎉") : "💪"}</div>
    <h2>${esc(title)}</h2>
    <div class="big-stars">${[1, 2, 3].map((i) => `<span style="color:${i <= stars ? "var(--gold)" : "var(--line-2)"}">★</span>`).join("")}</div>
    <div class="score-row">
      <div class="stat-pill"><div class="n">${pct}%</div><div class="l">一次答对率</div></div>
      <div class="stat-pill"><div class="n">${right}/${total}</div><div class="l">答对题数</div></div>
    </div>
    ${missed.length ? `<div class="quiz-sub" style="margin-bottom:10px">已加入错题本</div><div class="miss-list">${missed.map((m) => `<span>${esc(glyph(m))}</span>`).join("")}</div>` : ""}
    <div class="actions">
      <button class="btn gold block" data-go="${primary.href}">${esc(primary.label)}</button>
      ${secondary ? `<button class="btn ghost block" data-go="${secondary.href}">${esc(secondary.label)}</button>` : ""}
    </div>
  </div>`);
  return { el, immersive: true };
}
