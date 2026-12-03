/**
 * Storage adapter. The rest of the app only calls load/save, so porting to a
 * mini-program means replacing these two functions with wx.getStorageSync /
 * wx.setStorageSync (and Capacitor can keep localStorage or use Preferences).
 */
const KEY = "laoapp:v1";

export function load() {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function save(data) {
  try {
    localStorage.setItem(KEY, JSON.stringify(data));
    return true;
  } catch (e) {
    console.warn("save failed", e);
    return false;
  }
}

/** Ask the browser not to evict our data (Android Chrome honours this for installed PWAs). */
export async function requestPersist() {
  try {
    if (navigator.storage?.persist && !(await navigator.storage.persisted())) {
      await navigator.storage.persist();
    }
  } catch {}
}
