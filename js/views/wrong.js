import { content, wrongBook } from "../store.js";
import { play, letterUrl, wordUrl } from "../audio.js";
import { h, esc } from "../fx.js";

let tab = "w";

function ago(ts) {
  const m = Math.round((Date.now() - ts) / 60000);
  if (m < 1) return "刚刚";
  if (m < 60) return `${m} 分钟前`;
  const hr = Math.round(m / 60);
  if (hr < 24) return `${hr} 小时前`;
  return `${Math.round(hr / 24)} 天前`;
}

export function wrongView() {
  const el = h(`<div>
    <header class="page-head"><div><div class="lao-title">ຂໍ້ຜິດ</div><h1>错题本</h1></div><div class="sub">连续答对 2 次自动移出</div></header>
    <div class="seg"><span class="thumb"></span><button data-t="w">单词</button><button data-t="l">字母</button></div>
    <div class="body"></div>
  </div>`);
  const seg = el.querySelector(".seg");
  const body = el.querySelector(".body");

  function render() {
    seg.classList.toggle("right", tab === "l");
    seg.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.t === tab));
    const items = wrongBook(tab);
    if (!items.length) {
      body.replaceChildren(h(`<div class="empty"><div class="e">🌿</div><b>这里空空如也</b>${tab === "w" ? "背单词时选错的词" : "闯关时答错的字母"}会自动收进来，并更频繁地出现。</div>`));
      return;
    }
    const rows = items.map(({ id, card }, i) => {
      if (tab === "l") {
        const it = content.letterById[id];
        return `<button class="row g-${it.group}" data-id="${id}" style="animation-delay:${i * 30}ms">
          <span class="g1">${esc(it.display || it.char)}</span>
          <span class="meta"><div class="a">${esc(it.nameRoman)} · ${esc(content.groupById[it.group].title)}</div><div class="b">${esc(it.hint)}</div></span>
          <span class="cnt">错 ${card.wrong}</span></button>`;
      }
      const w = content.wordById[id];
      return `<button class="row" data-id="${id}" style="animation-delay:${i * 30}ms">
        ${w.image ? `<img class="row-pic" src="${w.image}" alt="" loading="lazy">` : `<span class="g1" style="font-family:inherit">${w.emoji}</span>`}
        <span class="meta"><div class="w1">${esc(w.lao)}</div><div class="b">${esc(w.roman)} · ${esc(w.zh)} · ${ago(card.lastWrong)}</div></span>
        <span class="cnt">错 ${card.wrong}</span></button>`;
    }).join("");
    body.replaceChildren(h(`<div>
      <button class="btn gold block" style="margin-bottom:16px" data-go="${tab === "w" ? "#/study/wrong" : "#/lreview/wrong"}">复习这 ${items.length} 个错题</button>
      <div class="list">${rows}</div>
    </div>`));
    body.querySelectorAll(".row").forEach((r) => (r.onclick = () => play(tab === "w" ? wordUrl(r.dataset.id) : letterUrl(r.dataset.id))));
  }

  seg.onclick = (e) => { const t = e.target.closest("[data-t]")?.dataset.t; if (t && t !== tab) { tab = t; render(); } };
  if (!wrongBook("w").length && wrongBook("l").length) tab = "l";
  render();
  return { el };
}
