"""Give single-syllable word clips their textbook tone (see fix_letter_tones.py) and check each one by ear.

    tools/words_raw/<id>.mp3  ->  audio/w/<id>.m4a      (run after gen_audio.py and fix_long_tones.py; only missing files unless --force)

Gemini picks the vowel it hears in each new clip. If the new pitch muddied the vowel, a half-strength change is tried,
then the recorded pitch. Results are kept in tools/out/word_tones.json. Loanwords the rules don't cover stay as recorded.
"""
import argparse, base64, json, os, random, shutil, subprocess, time, urllib.error, urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from check_letter_audio import wav
from fix_letter_tones import convert
from lao_syllable import parse

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT, LOG = ROOT / "tools/words_raw", ROOT / "audio/w", ROOT / "tools/out/word_tones.json"
VOWELS = {"a": "a", "i": "i", "ue": "ɯ", "u": "u", "e": "e", "ae": "ɛ", "o": "o", "aw": "ɔ", "oe": "ɤ",
          "ia": "iə", "uea": "ɯə", "ua": "uə", "ai": "ai", "ao": "ao"}


def hear(path):
    opts = random.sample(list(VOWELS.values()), len(VOWELS))
    text = (f"One isolated syllable, Lao speaker. Which vowel do you hear? Ignore tone, length and final consonant. Options: {' | '.join(opts)}. "
            'Return JSON {"pick":"<option verbatim>"}')
    body = json.dumps({"contents": [{"parts": [{"text": text}, {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav(path)).decode()}}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.4}}).encode()
    for attempt in range(5):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent", body,
                {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]}), timeout=120))
            j = json.loads(r["candidates"][0]["content"]["parts"][0]["text"])
            return (j[0] if isinstance(j, list) else j)["pick"]
        except urllib.error.HTTPError as e:
            if b"spending cap" in e.read(): raise SystemExit("Gemini spending cap reached")
            time.sleep(2 ** attempt)
        except Exception:
            time.sleep(1)
    return None


def make(job):
    wid, lao, strength = job
    dst = OUT / f"{wid}.m4a"
    if strength is None:
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", str(RAW / f"{wid}.mp3"), str(dst)], check=True, capture_output=True)
    else:
        convert(RAW / f"{wid}.mp3", dst, lao, 1, strength)


def votes(ws, path, n=3):
    with ThreadPoolExecutor(10) as ex:
        res = list(ex.map(lambda w: hear(path(w)), [w for w in ws for _ in range(n)]))
    return {w["id"]: sum(x == VOWELS[parse(w["lao"])["vowel"]] for x in res[i * n:i * n + n]) for i, w in enumerate(ws)}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--force", action="store_true"); args = ap.parse_args()
    ws = [w for w in json.loads((ROOT / "data/words.json").read_text())["items"] if len(w["syllables"]) == 1]
    if not args.force: ws = [w for w in ws if not (OUT / f"{w['id']}.m4a").exists()]
    log = json.loads(LOG.read_text()) if LOG.exists() else {}
    known = [w for w in ws if parse(w["lao"])]
    with ProcessPoolExecutor() as ex:
        list(ex.map(make, [(w["id"], w["lao"], 1.0 if parse(w["lao"]) else None) for w in ws]))
        raw = votes(known, lambda w: RAW / f"{w['id']}.mp3")
        score = votes(known, lambda w: OUT / f"{w['id']}.m4a")
        for w in known: log[w["id"]] = {"lao": w["lao"], "raw": raw[w["id"]], "full": score[w["id"]], "used": 1.0}
        # Muddied = clearly worse than the recording, not merely a vowel Gemini never recognises.
        bad = [w for w in known if score[w["id"]] < min(2, raw[w["id"]])]
        print(len(ws), "words,", len(known), "redrawn,", len(bad), "muddied at full strength")
        for s in (0.5, 0.0):
            if not bad: break
            list(ex.map(make, [(w["id"], w["lao"], s) for w in bad]))
            for w in bad: log[w["id"]]["used"] = s
            if s:
                again = votes(bad, lambda w: OUT / f"{w['id']}.m4a")
                bad = [w for w in bad if again[w["id"]] < min(2, raw[w["id"]])]
                print(len(bad), "still muddied at", s)
    for w in ws:  # the syllable buttons use the same checked clip
        shutil.copy(OUT / f"{w['id']}.m4a", ROOT / "audio/s" / ("".join(f"{ord(c) - 0x0E80:02x}" for c in w["lao"]) + ".m4a"))
    LOG.write_text(json.dumps(log, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
