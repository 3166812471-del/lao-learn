"""Vientiane tones for longer clips (multi-syllable words, example sentences).

The TTS voice speaks with Luang Prabang tones (533 / 12 / 32 / 552 / 34); the lessons teach Vientiane ones. Syllables are
located with align_syllables.py, then only the pitch inside each syllable is redrawn; timing and consonants are kept.

    tools/words_raw/<id>.mp3, <id>_ex.mp3  ->  audio/w/<id>.m4a, <id>_ex.m4a
    tools/syl_raw/<hex>.mp3                ->  audio/s/<hex>.m4a     (one clip per distinct syllable)

Run after gen_audio.py; only missing files unless --force. Single-syllable words: fix_word_tones.py.
"""
import argparse, collections, json, subprocess, tempfile, wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pyworld as pw

from align_syllables import align, load
from fix_letter_tones import CONTOUR, convert, trimmed_f0
from lao_syllable import parse

ROOT = Path(__file__).resolve().parent.parent
SYL = ROOT / "tools/syl_raw"
SR = 24000
MAX_COST = 3.15  # alignment worse than this: keep the recording (tested: above it, words get less clear)
syl_file = lambda s: "".join(f"{ord(c) - 0x0E80:02x}" for c in s)


def expand(sylls):
    """ໆ repeats what came before it."""
    out = []
    for s in sylls: out.append(out[-1] if s == "ໆ" and out else s)
    return out


def save(y, dst, sr=SR):
    with tempfile.NamedTemporaryFile(suffix=".wav") as t:
        o = wave.open(t.name, "wb"); o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr)
        o.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes()); o.close()
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", t.name, str(dst)], check=True, capture_output=True)


def redraw(src, dst, sylls, spread=1.0):
    """Returns "ok" or the reason the recorded pitch was kept."""
    x = load(src, SR); loud = np.where(np.abs(x) > 0.01)[0]
    x = np.ascontiguousarray(x[max(0, loud[0] - 1200):loud[-1] + 2400])
    sylls = expand(sylls); why = "ok"
    tones = [parse(s) for s in sylls]
    if not all((SYL / f"{syl_file(s)}.mp3").exists() for s in sylls): why = "no reference"
    else:
        y16 = np.interp(np.arange(0, len(x), SR / 16000), np.arange(len(x)), x)
        cuts, cost = align(y16, [load(SYL / f"{syl_file(s)}.mp3") for s in sylls])
        if cost > MAX_COST or min(np.diff(cuts)) < 800: why = f"alignment {cost:.1f}"
    if why == "ok":
        f0, ts = trimmed_f0(x, SR)
        sp, ap = pw.cheaptrick(x, f0, ts, SR), pw.d4c(x, f0, ts, SR)
        new = f0.copy()
        for k, p in enumerate(tones):
            a, b = cuts[k] // 80, cuts[k + 1] // 80
            v = np.where(f0[a:b] > 0)[0]
            if not p or len(v) < 6: continue
            c = np.array(CONTOUR[p["tone"]], float)
            if p["tone"] == "low-rising" and k < len(tones) - 1: c = np.array([182, 168, 162, 162, 165.])  # 11 before another syllable
            c = 205 * (c / 205) ** spread * (1.03 - 0.08 * k / max(1, len(tones) - 1))
            new[a + v] = np.interp(np.linspace(0, 4, v[-1] - v[0] + 1), range(5), c)[v - v[0]]
        on = np.where(new > 0)[0]  # glide between neighbouring syllables instead of jumping
        full = np.exp(np.convolve(np.pad(np.log(np.interp(np.arange(len(new)), on, new[on])), 4, "edge"), np.hanning(11)[1:-1] / np.hanning(11).sum(), "valid"))
        y = pw.synthesize(np.where(new > 0, full, 0), sp, ap, SR)[:len(x)]
        # Only voiced stretches come from the vocoder; consonant noise, bursts and pauses stay as recorded.
        mask = np.interp(np.arange(len(x)) / SR / 0.005, np.arange(len(new)), np.convolve(new > 0, np.ones(3) / 3, "same"))[:len(y)]
        x = x[:len(y)]
        gain = np.sqrt((x ** 2 * mask).sum() / max(1e-9, (y ** 2 * mask).sum()))
        x = x * (1 - mask) + y * gain * mask
        x = x / np.abs(x).max() * 0.85
    save(np.concatenate([np.zeros(600), x]), dst)
    return why


def split(text, known):
    """Cut a word that isn't in the bank into syllables we have clips for (fewest pieces), or None."""
    best = {0: []}
    for i in range(1, len(text) + 1):
        for j in range(max(0, i - 8), i):
            if j in best and text[j:i] in known and (i not in best or len(best[j]) + 1 < len(best[i])): best[i] = best[j] + [text[j:i]]
    return best.get(len(text))


def job(a):
    kind, src, dst, sylls = a
    try:
        if kind == "syl":
            if parse(sylls[0]):
                convert(src, dst, sylls[0]); return kind, dst.stem, "ok"
            save(load(src, SR), dst); return kind, dst.stem, "loanword"
        return kind, dst.stem, redraw(src, dst, sylls, 0.85 if kind == "ex" else 1.0)
    except Exception as e:
        save(load(src, SR), dst)
        return kind, dst.stem, f"error {e!r}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--force", action="store_true"); args = ap.parse_args()
    items = json.loads((ROOT / "data/words.json").read_text())["items"]
    bank = {w["lao"]: [s for s, _ in w["syllables"]] for w in items}
    sylls = sorted({s for v in bank.values() for s in v} - {"ໆ"})
    known = {s for s in sylls if parse(s)}
    RAW, OUT, SOUT = ROOT / "tools/words_raw", ROOT / "audio/w", ROOT / "audio/s"
    SOUT.mkdir(exist_ok=True)
    jobs = [("syl", SYL / f"{syl_file(s)}.mp3", SOUT / f"{syl_file(s)}.m4a", [s]) for s in sylls]
    for w in items:
        if len(w["syllables"]) > 1: jobs.append(("word", RAW / f"{w['id']}.mp3", OUT / f"{w['id']}.m4a", bank[w["lao"]]))
        if w.get("ex"):
            parts = [bank.get(l) or split(l, known) or ["?"] for l, _ in w["ex"]["words"]]
            jobs.append(("ex", RAW / f"{w['id']}_ex.mp3", OUT / f"{w['id']}_ex.m4a", [s for p in parts for s in p]))
    jobs = [j for j in jobs if args.force or not j[2].exists()]
    with ProcessPoolExecutor() as ex: res = list(ex.map(job, jobs, chunksize=8))
    print(len(jobs), "clips")
    for (k, why), n in sorted(collections.Counter((k, y.split()[0]) for k, _, y in res).items()): print(k, why, n)
    (ROOT / "tools/out/long_tones.json").write_text(json.dumps([r for r in res if r[2] != "ok"], ensure_ascii=False, indent=0))


if __name__ == "__main__":
    main()
