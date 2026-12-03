/** Minimal hash router. Routes are "#/name/:param". */
const routes = [];
let mount = null;

export function route(pattern, view, { tab } = {}) {
  const keys = [];
  const re = new RegExp("^" + pattern.replace(/:(\w+)/g, (_, k) => (keys.push(k), "([^/?]+)")) + "(?:\\?.*)?$");
  routes.push({ re, keys, view, tab });
}

export function go(hash, { replace } = {}) {
  if (location.hash === hash) render();
  else if (replace) { history.replaceState(null, "", hash); render(); }
  else location.hash = hash;
  return { el: document.createElement("div") };
}

export function start(onRender) {
  mount = onRender;
  addEventListener("hashchange", render);
  render();
}

function render() {
  const hash = location.hash || "#/letters";
  for (const r of routes) {
    const m = hash.match(r.re);
    if (!m) continue;
    const params = Object.fromEntries(r.keys.map((k, i) => [k, decodeURIComponent(m[i + 1])]));
    mount(r.view, params, r.tab);
    return;
  }
  location.replace("#/letters");
}
