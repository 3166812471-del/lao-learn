import { content, state, persist, card, answer, killWord, dueCards, wrongBook, newWordsLeftToday, unseenWords, today } from "../store.js";
import { MASTERED_LEVEL } from "../srs.js";
import { play, wordUrl, sylUrl, exUrl, sfx } from "../audio.js";
import { h, esc, shuffle, sample, wait, haptic, toast, confetti, sheet } from "../fx.js";
import { go } from "../router.js";
import { resultView } from "./letters.js";

const W = (id) => content.wordById[id];
// Scene picture (falls back to the emoji if the image is missing or fails to load).
const pic = (w, cls) => w.image
  ? `<img class="${cls}" src="${w.image}" alt="" loading="lazy" draggable="false" onerror="this.outerHTML='<span class=&quot;emo&quot;>${w.emoji}</span>'">`
  : `<span class="emo">${w.emoji}</span>`;
const CAT_EMOJI = { greet: "👋", food: "🍜", animal: "🐘", life: "🏠", nature: "🌳", adj: "✨", verb: "🏃", family: "👪", num: "🔢", body: "🖐️", color: "🎨", time: "⏰", place: "📍",
  pron: "❓", clothes: "👕", trans: "🚌", work: "💼", feel: "💗", society: "🏛️", tech: "💻", sport: "⚽", adv: "🔗" };

/* ---------- 学习顺序：按难度 / 随机，首页和分类页共用 ---------- */
const orderHtml = () => `<div class="seg" role="group" aria-label="学习顺序">${[["tier", "📶 由易到难"], ["random", "🔀 随机打乱"]]
  .map(([v, t]) => `<button data-order="${v}" aria-pressed="${state.settings.order === v}">${t}</button>`).join("")}</div>`;
function wireOrder(root) {
  const bs = root.querySelectorAll("[data-order]");
  bs.forEach((b) => (b.onclick = () => {
    state.settings.order = b.dataset.order;
    persist(); haptic.tap();
    bs.forEach((x) => x.setAttribute("aria-pressed", x === b));
  }));
}
const inOrder = (ids) => (state.settings.order === "random" ? shuffle(ids) : ids);

/* ---------- 例句：词与词之间留空，词库里的词可点读 ---------- */
let idByLao;
function exampleHtml(w) {
  if (!w.ex) return "";
  idByLao ||= Object.fromEntries(content.words.items.map((x) => [x.lao, x.id]));
  const chips = w.ex.words.map(([l, r]) => {
    const id = idByLao[l];
    return `<button class="ex-w${l === w.lao ? " hit" : ""}${id ? "" : " plain"}" ${id ? `data-wid="${id}"` : "disabled"}><span class="l">${esc(l)}</span><span class="r">${esc(r)}</span></button>`;
  }).join("");
  return `<div class="ex">
    <div class="ex-head"><span>例句</span><button class="ex-play" data-ex aria-label="播放例句">🔊 听例句</button></div>
    <div class="ex-words">${chips}</div>
    <div class="ex-zh">${esc(w.ex.zh)}</div>
  </div>`;
}
function wireExample(root, w) {
  const btn = root.querySelector("[data-ex]");
  if (!btn) return;
  btn.onclick = async () => { btn.classList.add("playing"); await play(exUrl(w.id)); btn.classList.remove("playing"); };
  root.querySelectorAll("[data-wid]").forEach((b) => (b.onclick = async () => {
    b.classList.add("playing"); await play(wordUrl(b.dataset.wid)); b.classList.remove("playing");
  }));
}

/* ============================================================
   单词首页
   ============================================================ */
export function wordsHome() {
  const due = dueCards("w").length;
  const newLeft = Math.min(newWordsLeftToday(), unseenWords().length);
  const wrong = wrongBook("w").length;
  const total = due + newLeft;
  const t = today();

  const cats = content.words.categories.map((c) => {
    const ws = content.words.items.filter((w) => w.cat === c.id);
    const m = ws.filter((w) => (card("w", w.id)?.lv || 0) >= MASTERED_LEVEL).length;
    const seen = ws.filter((w) => card("w", w.id)).length;
    return `<button class="cat" data-go="#/cat/${c.id}"><div class="e">${CAT_EMOJI[c.id] || "📚"}</div><div class="n">${esc(c.title)}</div><div class="c">${seen}/${ws.length}</div><div class="ring"><i style="width:${(m / ws.length) * 100}%"></i></div></button>`;
  }).join("");

  const el = h(`<div>
    <header class="page-head">
      <div><div class="lao-title">ຄຳສັບ</div><h1>图文背单词</h1></div>
      <div class="sub">今日已练 ${t.done} 次</div>
    </header>
    <div class="study-stats">
      <div class="stat-pill new"><div class="n">${newLeft}</div><div class="l">今日新词</div></div>
      <div class="stat-pill rev"><div class="n">${due}</div><div class="l">待复习</div></div>
      <div class="stat-pill bad"><div class="n">${wrong}</div><div class="l">错题</div></div>
    </div>
    ${orderHtml()}
    <div style="margin:14px 0 8px">
      ${total
        ? `<button class="btn gold block" data-go="#/study/daily">开始背单词 · ${total}</button>`
        : `<div class="card empty"><div class="e">🌙</div><b>今天的任务完成啦</b>新词额度用完、复习也清空了。想继续的话，点下面任意板块接着学。</div>`}
      ${wrong ? `<button class="btn ghost block" style="margin-top:12px" data-go="#/study/wrong">专攻错题 · ${wrong}</button>` : ""}
    </div>
    <div class="group-title">词库 · ${content.words.items.length} 词 · 点板块可单独学</div>
    <div class="cat-grid">${cats}</div>
  </div>`);
  wireOrder(el);
  return { el };
}

/* ============================================================
   分类词表：点卡片听发音
   ============================================================ */
export function categoryView({ id }) {
  const c = content.words.categories.find((x) => x.id === id);
  if (!c) return go("#/words");
  const ws = content.words.items.filter((w) => w.cat === id);
  const status = (w) => {
    const k = card("w", w.id);
    if (!k) return ["", "未学"];
    if (k.inWrong) return ["bad", "错题"];
    return k.lv >= MASTERED_LEVEL ? ["ok", "已掌握"] : ["mid", "学习中"];
  };
  const fresh = unseenWords(id).length;
  const due = dueCards("w").filter((x) => W(x).cat === id).length;
  const label = fresh ? `学这个板块 · 未学 ${fresh}${due ? ` · 待复习 ${due}` : ""}` : due ? `复习这个板块 · ${due}` : "再练一遍这个板块";
  const el = h(`<div>
    <header class="page-head">
      <div><button class="icon-btn" data-go="#/words" aria-label="返回">←</button></div>
      <div style="text-align:right"><h1>${CAT_EMOJI[id] || "📚"} ${esc(c.title)}</h1><div class="sub">${ws.length} 词 · 点卡片听发音</div></div>
    </header>
    ${orderHtml()}
    <button class="btn gold block" style="margin:14px 0 18px" data-go="#/catstudy/${id}">${label}</button>
    <div class="word-grid">${ws.map((w) => {
      const [cls, label] = status(w);
      return `<button class="wtile" data-id="${w.id}">
        ${pic(w, "pic")}
        <span class="dot ${cls}" title="${label}"></span>
        <span class="w1">${esc(w.lao)}</span>
        <span class="w2">${esc(w.roman)}</span>
        <span class="w3">${esc(w.zh)}</span>
      </button>`;
    }).join("")}</div>
  </div>`);
  wireOrder(el);
  el.querySelector(".word-grid").onclick = (e) => {
    const t = e.target.closest(".wtile");
    if (!t) return;
    const w = W(t.dataset.id);
    play(wordUrl(w.id));
    sheet({
      tone: "", title: `${CAT_EMOJI[id] || "📚"} ${esc(c.title)}`,
      glyphHtml: w.image ? pic(w, "s-pic") : `<span class="s-glyph" style="font-family:inherit">${w.emoji}</span>`,
      bodyHtml: `<span style="display:flex;align-items:center;gap:10px"><b class="lao" style="font-size:24px">${esc(w.lao)}</b><button class="speak sm" data-say aria-label="播放" style="--g:var(--ink)">🔊</button></span>${esc(w.roman)} · <b>${esc(w.zh)}</b>`,
      extraHtml: exampleHtml(w),
      onShow: (sh) => { wireExample(sh, w); sh.querySelector("[data-say]").onclick = () => play(wordUrl(w.id)); },
      button: "关闭",
    });
  };
  return { el };
}

/* ============================================================
   背单词会话
   ============================================================ */
export function studyView({ mode, cat }) {
  const home = cat ? `#/cat/${cat}` : "#/words";
  let queue;
  if (mode === "wrong") queue = wrongBook("w").map((x) => x.id).slice(0, 20);
  else {
    // A category the user picked is always available: one batch at a time, even past the daily quota.
    const due = inOrder(dueCards("w").filter((id) => !cat || W(id).cat === cat).slice(0, cat ? 20 : 40));
    const fresh = inOrder(unseenWords(cat)).slice(0, cat ? state.settings.dailyNew : newWordsLeftToday());
    // Interleave: two reviews, one new — keeps sessions from front-loading new words.
    queue = [];
    while (due.length || fresh.length) {
      if (due.length) queue.push(due.shift());
      if (due.length) queue.push(due.shift());
      if (fresh.length) queue.push(fresh.shift());
    }
    if (cat && !queue.length) queue = sample(content.words.items.filter((w) => w.cat === cat), 20).map((w) => w.id);
  }
  if (!queue.length) { toast("没有需要学习的单词"); return go(home); }

  const total = queue.length;
  const requeued = new Set();
  const missed = new Set();
  let done = 0, firstTry = 0, combo = 0;

  const el = h(`<div>
    <div class="topbar">
      <button class="icon-btn" data-go="${home}" aria-label="退出">✕</button>
      <div class="progress"><i></i></div>
      <span class="combo"></span>
    </div>
    <div class="stage" style="position:relative"></div>
  </div>`);
  const stage = el.querySelector(".stage");
  const comboEl = el.querySelector(".combo");

  function finish() {
    const score = total ? firstTry / total : 1;
    sfx.win(); confetti({ count: 90 });
    const v = resultView({
      score, right: firstTry, total, passed: true,
      stars: score >= 0.95 ? 3 : score >= 0.8 ? 2 : 1,
      title: cat ? "这一组完成" : mode === "wrong" ? "错题清理完成" : "今日单词完成",
      primary: cat ? { label: "再来一组", href: `#/catstudy/${cat}?r=${Date.now()}` } : { label: "完成", href: "#/words" },
      secondary: cat ? { label: "返回板块", href: home } : null,
    });
    // Words shouldn't render as Lao letters in the miss list.
    if (missed.size) v.el.querySelector(".actions").insertAdjacentHTML("beforebegin",
      `<div class="quiz-sub" style="margin-bottom:10px">已加入错题本</div><div class="miss-list">${[...missed].map((id) => `<span>${esc(W(id).lao)}</span>`).join("")}</div>`);
    el.replaceChildren(v.el);
  }

  function next() {
    el.querySelector(".progress i").style.width = `${(done / total) * 100}%`;
    if (!queue.length) return finish();
    show(queue.shift());
  }

  function show(id) {
    const w = W(id);
    const isNew = !card("w", id);
    const opts = shuffle([id, ...pickDistractors(w)]);
    // New words: see the word, pick the meaning. Reviews rotate through three drills.
    const type = isNew ? "meaning" : ["meaning", "listen", "reverse"][Math.floor(Math.random() * 3)];
    const kindLabel = isNew ? "新词" : card("w", id).inWrong ? "错题" : "复习";
    const head = {
      meaning: `<div class="word-head">
        <div class="quiz-kind">${kindLabel} · 看词选义</div>
        <div class="word-lao">${esc(w.lao)}</div>
        <div class="word-roman">${esc(w.roman)}</div>
        ${w.syllables.length > 1 ? `<div class="syls">${w.syllables.map(([s, r], i) => `<button class="syl" data-syl="${i}"><span class="s1">${esc(s)}</span><span class="s2">${esc(r)}</span></button>`).join("")}</div>` : ""}
        <div class="word-tools">
          <button class="speak" data-say aria-label="播放">🔊</button>
          <button class="speak sm slow" data-slow aria-label="慢速">🐢</button>
        </div>
      </div>`,
      listen: `<div class="quiz-prompt">
        <div class="quiz-kind">${kindLabel} · 听音选义</div>
        <button class="big-speaker" data-say aria-label="再听一次">🔊</button>
        <div class="quiz-sub">点喇叭再听 · 长按慢速</div>
      </div>`,
      reverse: `<div class="quiz-prompt">
        <div class="quiz-kind">${kindLabel} · 看图选词</div>
        <div class="prompt-pic">${pic(w, "big-pic")}</div>
        <div class="prompt-zh">${esc(w.zh)}</div>
      </div>`,
    }[type];
    const optHtml = opts.map((o) => type === "reverse"
      ? `<button class="opt opt-lao" data-id="${o}"><span class="w1">${esc(W(o).lao)}</span><span class="mark"></span></button>`
      : `<button class="opt" data-id="${o}">${pic(W(o), "pic")}<span class="t1">${esc(W(o).zh)}</span><span class="mark"></span></button>`).join("");
    const node = h(`<div class="view-enter">
      ${isNew ? `<button class="zhan" data-zhan title="已经会了，直接斩掉">⚔️ 斩</button>` : ""}
      ${head}
      <div class="options">${optHtml}</div>
    </div>`);
    stage.replaceChildren(node);
    // Reverse drill would give the answer away if it spoke first.
    if (type === "listen" || (type === "meaning" && state.settings.autoplay)) setTimeout(() => say(), 250);

    async function say(slow) {
      const b = node.querySelector(".big-speaker");
      b?.classList.add("playing"); await play(wordUrl(id), { slow }); b?.classList.remove("playing");
    }
    const sayBtn = node.querySelector("[data-say]");
    if (sayBtn) {
      sayBtn.onclick = () => say();
      if (type === "listen") {
        let lp; sayBtn.onpointerdown = () => (lp = setTimeout(() => say(true), 450));
        sayBtn.onpointerup = sayBtn.onpointerleave = () => clearTimeout(lp);
      }
    }
    node.querySelector("[data-slow]")?.addEventListener("click", () => say(true));
    node.querySelectorAll("[data-syl]").forEach((b) => (b.onclick = async () => {
      b.classList.add("playing"); await play(sylUrl(id, b.dataset.syl)); b.classList.remove("playing");
    }));

    node.querySelector("[data-zhan]")?.addEventListener("click", async () => {
      sfx.slash(); haptic.right();
      const s = h(`<div class="slash"></div>`); document.body.append(s);
      node.classList.add("word-card-out");
      killWord(id);
      done++; firstTry++;
      await wait(480); s.remove();
      next();
    });

    const box = node.querySelector(".options");
    box.onclick = async (e) => {
      const b = e.target.closest(".opt");
      if (!b) return;
      box.classList.add("locked");
      node.querySelector("[data-zhan]")?.remove();
      const ok = b.dataset.id === id;
      answer("w", id, ok);
      const right = box.querySelector(`[data-id="${id}"]`);
      right.classList.add("right"); right.querySelector(".mark").textContent = "✓";
      if (ok) {
        sfx.right(); haptic.right();
        box.querySelectorAll(".opt:not(.right)").forEach((x) => x.classList.add("dim"));
        if (!requeued.has(id)) firstTry++;
        done++; combo++;
        comboEl.textContent = combo >= 2 ? `🔥${combo}` : "";
        comboEl.classList.remove("bump"); void comboEl.offsetWidth; comboEl.classList.add("bump");
      } else {
        b.classList.add("wrong"); b.querySelector(".mark").textContent = "✕";
        sfx.wrong(); haptic.wrong();
        combo = 0; comboEl.textContent = "";
        missed.add(id);
        // Bring it back a few cards later in this session (once).
        if (!requeued.has(id)) { requeued.add(id); queue.splice(Math.min(3, queue.length), 0, id); }
        else done++;
      }
      play(wordUrl(id));
      await wait(ok ? 350 : 600);
      await sheet({
        tone: ok ? "ok" : "bad",
        title: ok ? "✓ 答对了" : "✕ 已加入错题本",
        glyphHtml: w.image ? pic(w, "s-pic") : `<span class="s-glyph" style="font-family:inherit">${w.emoji}</span>`,
        bodyHtml: `<b class="lao" style="font-size:24px">${esc(w.lao)}</b><br>${esc(w.roman)} · <b>${esc(w.zh)}</b>${ok ? "" : `<br><span class="muted">你选的是“${esc(type === "reverse" ? `${W(b.dataset.id).lao} ${W(b.dataset.id).zh}` : W(b.dataset.id).zh)}”</span>`}`,
        extraHtml: exampleHtml(w),
        onShow: (el) => wireExample(el, w),
        button: queue.length ? "下一个" : "查看结果",
      });
      next();
    };
  }

  next();
  return { el, immersive: true };
}

function pickDistractors(w) {
  const others = content.words.items.filter((x) => x.id !== w.id && x.zh !== w.zh && x.lao !== w.lao);
  const same = others.filter((x) => x.cat === w.cat);
  const diff = others.filter((x) => x.cat !== w.cat);
  const a = sample(same, 2);
  return [...a, ...sample(diff, 3 - a.length)].map((x) => x.id);
}
