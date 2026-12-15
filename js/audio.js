/** Audio playback for pre-generated TTS files + tiny synthesized UI sounds. */
import { state, content } from "./store.js";

let current = null;

export const letterUrl = (id) => `audio/l/${id}.m4a`;
export const letterKwUrl = (id) => `audio/l/${id}_kw.m4a`;
export const wordUrl = (id) => `audio/w/${id}.m4a`;
export const exUrl = (id) => `audio/w/${id}_ex.m4a`;
/** Syllable clips are shared between words; the file is named after the Lao characters (offset from U+0E80, hex). */
export function sylUrl(id, i) {
  const syls = content.wordById[id].syllables;
  while (i > 0 && syls[i][0] === "ໆ") i--; // repeat mark: say the syllable before it
  return `audio/s/${[...syls[i][0]].map((c) => (c.charCodeAt(0) - 0x0e80).toString(16).padStart(2, "0")).join("")}.m4a`;
}

/** Play a file; resolves when it ends (or fails). `slow` overrides the setting. */
export function play(url, { slow } = {}) {
  if (current) { current.pause(); current = null; }
  const a = new Audio(url);
  a.preservesPitch = true;
  a.playbackRate = (slow ?? state.settings.slow) ? 0.7 : 1;
  current = a;
  return new Promise((resolve) => {
    a.onended = a.onerror = () => resolve();
    a.play().catch(() => resolve());
  });
}

/* --- UI sounds via WebAudio (no files needed) --- */
let ctx;
function tone(freqs, { dur = 0.12, type = "sine", gain = 0.08, gap = 0.07 } = {}) {
  try {
    ctx ||= new (window.AudioContext || window.webkitAudioContext)();
    const t0 = ctx.currentTime;
    freqs.forEach((f, i) => {
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = type;
      o.frequency.value = f;
      const s = t0 + i * gap;
      g.gain.setValueAtTime(0, s);
      g.gain.linearRampToValueAtTime(gain, s + 0.01);
      g.gain.exponentialRampToValueAtTime(0.0001, s + dur);
      o.connect(g).connect(ctx.destination);
      o.start(s);
      o.stop(s + dur + 0.02);
    });
  } catch {}
}
export const sfx = {
  right: () => tone([880, 1320], { dur: 0.18, type: "triangle", gain: 0.07 }),
  wrong: () => tone([220, 180], { dur: 0.2, type: "square", gain: 0.035, gap: 0.09 }),
  win: () => tone([523, 659, 784, 1047], { dur: 0.25, type: "triangle", gain: 0.06, gap: 0.11 }),
  tap: () => tone([600], { dur: 0.05, type: "sine", gain: 0.03 }),
  slash: () => tone([1400, 700], { dur: 0.12, type: "sawtooth", gain: 0.025, gap: 0.04 }),
};
