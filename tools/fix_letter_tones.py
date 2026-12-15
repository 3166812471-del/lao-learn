"""Give every letter clip its textbook Vientiane tone and a clear vowel length.

The TTS voices let the pitch fall on any isolated syllable, so ຂາ / ຂ່າ / ຄາ sound alike. This keeps the
recorded voice and only redraws pitch and voiced length (WORLD vocoder). Tone is derived from the spelling.

    tools/letters_raw/<id>.mp3  ->  audio/l/<id>.m4a       (run after gen_audio.py; macOS only: afconvert)
"""
import json, re, subprocess, tempfile, wave
from pathlib import Path
import numpy as np
import pyworld as pw

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT, SR = ROOT / "tools/letters_raw", ROOT / "audio/l", 24000
MID, HIGH = "ກຈດຕບປຢອ", "ຂສຖຜຝຫໜໝ"
# Pitch targets in Hz, evenly spaced over the voiced part.
CONTOUR = {"low-rising": [196, 170, 160, 178, 208], "rising": [178, 166, 178, 218, 262], "high": [232, 240, 252, 268, 284],
           "mid": [207, 207, 206, 205, 202], "low-falling": [208, 198, 182, 165, 150], "high-falling": [278, 284, 262, 218, 170]}

# Clips the TTS mispronounces: borrow the same sound from another letter (the tone is redrawn anyway).
SOURCE = {"lo_h": "lo", "v_ia": "v_iia", "wo_h": "wo", "nyo": "nyo_h", "kho_l": "kho_h"}
# Close vowels drift open (u→o, o→ɔ) once the pitch drops: pull their formants down by this factor.
FORMANT = {"v_u": 0.82, "v_o": 0.78}
# Vowel cards whose vowel gets muddied by a new pitch: keep the recorded pitch, only set the length.
KEEP_PITCH = {"v_uu", "v_oo", "v_oe", "v_ua", "v_ee"}


def analyse(s):
    """(tone, long vowel?) of one syllable."""
    cons = re.findall(r"[ກ-ຮໜໝ]", s)
    cls = "mid" if cons[0] in MID else "high" if cons[0] in HIGH else "low"
    body = re.sub(r"[່້]", "", s)
    long = bool(re.search(r"[າີືູໍ]|ອ[ກງດນບມ]$|ເ[^ະັິົ]*ຍ$|ົວ$", body) or re.match(r"^[ເແໂ][^ະັິົາ]+$", body))
    dead = body[-1] in "ກດບຖ" and len(cons) > 1 or body[-1] == "ະ" or (not long and body[-1] in "ິຶຸ") or body.endswith("າະ")
    if body.endswith(("ະ", "ົາ")): long = False
    if "່" in s: return "mid", long
    if "້" in s: return "low-falling" if cls == "high" else "high-falling", long
    if not dead: return {"mid": "low-rising", "high": "rising", "low": "high"}[cls], long
    if long: return "high-falling" if cls == "low" else "low-falling", long
    return "mid" if cls == "low" else "high", long


def convert(src, dst, text, formant=1, keep_pitch=False):
    tone, long = analyse(text)
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{SR}", "-c", "1", str(src), f"{t}/a.wav"], check=True, capture_output=True)
        w = wave.open(f"{t}/a.wav"); x = np.frombuffer(w.readframes(w.getnframes()), np.int16) / 32768.0
        loud = np.where(np.abs(x) > 0.01)[0]
        x = np.ascontiguousarray(x[max(0, loud[0] - 1200):loud[-1] + 1800])
        f0, ts = pw.harvest(x, SR, f0_floor=90, f0_ceil=400)
        f0 = pw.stonemask(x, f0, ts, SR)
        sp, ap = pw.cheaptrick(x, f0, ts, SR), pw.d4c(x, f0, ts, SR)
        low = sp[:, :int(1000 / (SR / 2) * sp.shape[1])].sum(1) > 0.5 * sp.sum(1)  # ignore "voicing" inside f / s noise
        if formant != 1:
            bins = np.arange(sp.shape[1]); top = 1500 / (SR / 2) * len(bins)  # only F1/F2, easing back to normal above
            at = np.where(bins * 1.0 < top * formant, bins / formant, np.interp(bins, [top * formant, len(bins) - 1], [top, len(bins) - 1]))
            sp = np.exp(np.array([np.interp(at, bins, np.log(row + 1e-16)) for row in sp]))
        v = np.where((f0 > 0) & low)[0]; a, b = v[0], v[-1] + 1
        dead = text[-1] in "ກດບຖ"
        ms = {(True, False): 480, (True, True): 340, (False, False): 400, (False, True): 210}[long, dead]
        if not long and not dead and (text[-1] in "ະິຶຸຍ" and text != "ອັຍ" and not text.startswith("ໄ")): ms = 250
        n = round(ms / 5)
        pos = np.concatenate([np.arange(a), np.linspace(a, b - 1, n), np.arange(b, len(f0))])
        lo = np.floor(pos).astype(int); hi = np.minimum(lo + 1, len(f0) - 1); k = (pos - lo)[:, None]
        sp2, ap2 = sp[lo] * (1 - k) + sp[hi] * k, ap[lo] * (1 - k) + ap[hi] * k
        # The recording fades out early, which hides the end of rising tones: hold the level up until the last 15%.
        e = np.sqrt(sp2[a:a + n].sum(1)); peak = e.max(); u = np.linspace(0, 1, n)
        want = np.where(u > 0.3, peak * np.interp(u, [0.3, 0.85, 1], [1, 0.65, 0.15]), e)
        sp2[a:a + n] *= (np.clip(want / np.maximum(e, 1e-9), 1, 5) ** 2)[:, None]
        new = np.zeros(len(pos)); new[a:a + n] = (np.interp(np.linspace(0, len(v) - 1, n), range(len(v)), f0[v]) if keep_pitch
                          else np.interp(np.linspace(0, 4, n), range(5), CONTOUR[tone]))
        y = pw.synthesize(new, np.ascontiguousarray(sp2), np.ascontiguousarray(ap2), SR)
        cut, fade = int(a * 0.005 * SR), 120  # keep the recorded consonant burst as is
        if cut > fade:
            ramp = np.linspace(0, 1, fade)
            y[:cut - fade] = x[:cut - fade]; y[cut - fade:cut] = x[cut - fade:cut] * (1 - ramp) + y[cut - fade:cut] * ramp
        y = y / np.abs(y).max() * 0.85
        o = wave.open(f"{t}/b.wav", "wb"); o.setnchannels(1); o.setsampwidth(2); o.setframerate(SR)
        o.writeframes((np.concatenate([np.zeros(1200), y, np.zeros(2400)]) * 32767).astype(np.int16).tobytes()); o.close()
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", f"{t}/b.wav", str(dst)], check=True, capture_output=True)
    return tone, long


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for it in json.loads((ROOT / "data/letters.json").read_text())["items"]:
        row = [it["id"]]
        for suffix, text in [("", it["name"]), ("_kw", (it.get("keyword") or {}).get("lao"))]:
            if text: row += [text, *map(str, convert(RAW / f"{it['id'] if suffix else SOURCE.get(it['id'], it['id'])}{suffix}.mp3", OUT / f"{it['id']}{suffix}.m4a", text, 1 if suffix else FORMANT.get(it["id"], 1), not suffix and it["id"] in KEEP_PITCH))]
        print(*row)
