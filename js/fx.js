/** Small DOM helpers, haptics, toast, confetti. */

export function h(html) {
  const t = document.createElement("template");
  t.innerHTML = html.trim();
  return t.content.firstElementChild;
}

export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

export function shuffle(arr) {
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

export const sample = (arr, n) => shuffle(arr).slice(0, n);
export const wait = (ms) => new Promise((r) => setTimeout(r, ms));

export const haptic = {
  tap: () => navigator.vibrate?.(8),
  right: () => navigator.vibrate?.(18),
  wrong: () => navigator.vibrate?.([40, 50, 40]),
};

let toastTimer;
export function toast(msg) {
  let el = document.querySelector(".toast");
  if (!el) { el = h(`<div class="toast" role="status"></div>`); document.body.append(el); }
  el.textContent = msg;
  requestAnimationFrame(() => el.classList.add("show"));
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 2200);
}

export function confetti({ count = 120, duration = 2200 } = {}) {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const cv = h(`<canvas id="confetti"></canvas>`);
  document.body.append(cv);
  const dpr = devicePixelRatio || 1;
  const W = (cv.width = innerWidth * dpr), H = (cv.height = innerHeight * dpr);
  const g = cv.getContext("2d");
  const css = getComputedStyle(document.documentElement);
  const colors = ["--gold", "--c-high", "--c-low", "--c-vowel", "--c-compound"].map((v) => css.getPropertyValue(v).trim());
  const parts = Array.from({ length: count }, () => ({
    x: W / 2 + (Math.random() - 0.5) * W * 0.3,
    y: H * 0.35,
    vx: (Math.random() - 0.5) * 18 * dpr,
    vy: (-Math.random() * 16 - 6) * dpr,
    w: (6 + Math.random() * 6) * dpr,
    h: (8 + Math.random() * 10) * dpr,
    r: Math.random() * Math.PI,
    vr: (Math.random() - 0.5) * 0.4,
    c: colors[(Math.random() * colors.length) | 0],
  }));
  const t0 = performance.now();
  (function frame(t) {
    const p = (t - t0) / duration;
    g.clearRect(0, 0, W, H);
    g.globalAlpha = Math.max(0, 1 - Math.max(0, p - 0.7) / 0.3);
    for (const q of parts) {
      q.vy += 0.5 * dpr; q.vx *= 0.99; q.x += q.vx; q.y += q.vy; q.r += q.vr;
      g.save(); g.translate(q.x, q.y); g.rotate(q.r);
      g.fillStyle = q.c; g.fillRect(-q.w / 2, -q.h / 2, q.w, q.h * Math.abs(Math.cos(q.r * 2)));
      g.restore();
    }
    if (p < 1) requestAnimationFrame(frame); else cv.remove();
  })(t0);
}

/** Horizontal swipe detector. Calls onLeft/onRight. */
export function onSwipe(el, { onLeft, onRight }) {
  let x0 = null, y0 = null;
  el.addEventListener("pointerdown", (e) => { x0 = e.clientX; y0 = e.clientY; });
  el.addEventListener("pointerup", (e) => {
    if (x0 == null) return;
    const dx = e.clientX - x0, dy = e.clientY - y0;
    x0 = null;
    if (Math.abs(dx) > 60 && Math.abs(dx) > Math.abs(dy) * 1.5) (dx < 0 ? onLeft : onRight)?.();
  });
}

/** Bottom feedback sheet. Resolves when the button is pressed. */
export function sheet({ tone, title, glyphHtml = "", bodyHtml = "", extraHtml = "", button = "继续", onShow }) {
  return new Promise((resolve) => {
    const scrim = h(`<div class="scrim"></div>`);
    const el = h(`<div class="sheet ${tone}" role="dialog">
      <div class="s-title">${title}</div>
      <div class="s-body">${glyphHtml}<div class="s-text">${bodyHtml}</div></div>
      ${extraHtml}
      <button class="btn block ${tone === "ok" ? "ok" : tone === "bad" ? "bad" : ""}">${button}</button>
    </div>`);
    document.body.append(scrim, el);
    requestAnimationFrame(() => { scrim.classList.add("show"); el.classList.add("show"); });
    onShow?.(el);
    const close = () => {
      el.classList.remove("show"); scrim.classList.remove("show");
      setTimeout(() => { el.remove(); scrim.remove(); }, 380);
      resolve();
    };
    el.querySelector(".btn").addEventListener("click", close, { once: true });
  });
}
