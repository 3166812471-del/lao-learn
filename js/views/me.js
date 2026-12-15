import { state, persist, counts, currentStreak, dayKey, exportData, importData, resetAll, content } from "../store.js";
import { h, toast } from "../fx.js";
import { go } from "../router.js";

export function meView() {
  const c = counts();
  const s = state.settings;

  // 28-day heat map, oldest first, ending today.
  const cells = [];
  for (let i = 27; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i);
    const n = state.days[dayKey(d)]?.done || 0;
    const lvl = n === 0 ? "" : n < 15 ? "l1" : n < 40 ? "l2" : "l3";
    cells.push(`<i class="${lvl} ${i === 0 ? "today" : ""}" title="${dayKey(d)}：${n}"></i>`);
  }

  const el = h(`<div>
    <header class="page-head"><div><div class="lao-title">ຂ້ອຍ</div><h1>我的</h1></div></header>
    <div class="stat-grid">
      <div class="stat-pill"><div class="n">🔥${currentStreak()}</div><div class="l">连续天数</div></div>
      <div class="stat-pill"><div class="n">${c.letters}<small class="muted" style="font-size:13px">/${content.letters.items.length}</small></div><div class="l">学过字母</div></div>
      <div class="stat-pill"><div class="n">${c.mastered}<small class="muted" style="font-size:13px">/${c.words}</small></div><div class="l">掌握/学过词</div></div>
    </div>
    <div class="card heat">${cells.join("")}</div>

    <div class="group-title">学习设置</div>
    <div class="card settings">
      <div class="set-row"><span class="k">每日新词数<small>到期复习不受限制</small></span>
        <span class="stepper"><button data-step="-5">−</button><span data-v>${s.dailyNew}</span><button data-step="5">+</button></span></div>
      <button class="set-row" data-toggle="autoplay"><span class="k">自动发音<small>卡片出现时自动播放</small></span><span class="switch ${s.autoplay ? "on" : ""}"></span></button>
      <button class="set-row" data-toggle="slow"><span class="k">默认慢速<small>0.7 倍速，适合刚入门</small></span><span class="switch ${s.slow ? "on" : ""}"></span></button>
    </div>

    <div class="group-title">数据（只保存在这台设备）</div>
    <div class="card settings">
      <button class="set-row" data-act="export"><span class="k">导出备份<small>下载一个 JSON 文件，换手机时用</small></span><span class="v">↓</span></button>
      <label class="set-row"><span class="k">导入备份<small>会覆盖当前进度</small></span><span class="v">↑</span><input type="file" accept="application/json,.json" hidden data-import></label>
      <button class="set-row danger" data-act="reset"><span class="k">清空所有进度</span><span class="v">⚠︎</span></button>
    </div>
    <p class="muted" style="text-align:center;font-size:12px;margin-top:22px">发音：Microsoft Edge 神经语音（Keomany），声调已按万象标准音调整</p>
  </div>`);

  el.querySelectorAll("[data-step]").forEach((b) => (b.onclick = () => {
    s.dailyNew = Math.min(50, Math.max(5, s.dailyNew + Number(b.dataset.step)));
    el.querySelector("[data-v]").textContent = s.dailyNew;
    persist();
  }));
  el.querySelectorAll("[data-toggle]").forEach((b) => (b.onclick = () => {
    const k = b.dataset.toggle;
    s[k] = !s[k];
    b.querySelector(".switch").classList.toggle("on", s[k]);
    persist();
  }));
  el.querySelector('[data-act="export"]').onclick = () => {
    const blob = new Blob([exportData()], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `lao-backup-${dayKey()}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  el.querySelector("[data-import]").onchange = async (e) => {
    const f = e.target.files[0];
    if (!f) return;
    try { importData(await f.text()); toast("已导入备份"); go("#/me"); }
    catch (err) { toast(err.message || "导入失败"); }
  };
  el.querySelector('[data-act="reset"]').onclick = () => {
    if (confirm("确定清空所有学习进度？此操作无法撤销。")) { resetAll(); toast("已清空"); go("#/letters"); }
  };
  return { el };
}
