"""Blind check of letter audio: Gemini transcribes each clip without seeing the answer; pitch and length are measured.

Usage: tools/.venv/bin/python tools/check_letter_audio.py [dir] [id ...]     # default dir: audio/l
"""
import base64, json, os, subprocess, sys, tempfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "audio/l"
PROMPT = ("This clip is one isolated Lao (Vientiane) syllable. Transcribe exactly what you hear, do not guess a likely word. "
          'Return JSON {"ipa":"","lao":"","onset":"","vowel":"","length":"short|long","coda":"","clear":true}.')


def wav(p, sr=16000):
    with tempfile.NamedTemporaryFile(suffix=".wav") as t:
        subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{sr}", "-c", "1", str(p), t.name], check=True, capture_output=True)
        return Path(t.name).read_bytes()


def hear(p):
    body = json.dumps({"contents": [{"parts": [{"text": PROMPT}, {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav(p)).decode()}}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}).encode()
    err = None
    for _ in range(4):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(
                "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent", body,
                {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]}), timeout=120))
            j = json.loads(r["candidates"][0]["content"]["parts"][0]["text"])
            return j[0] if isinstance(j, list) else j
        except Exception as e:
            err = e
    return {"error": str(err)}


def measure(p):
    """Voiced length (ms) and pitch contour (Hz at 5 points) from autocorrelation."""
    raw = wav(p)  # skip to the PCM data; afconvert may write an "extensible" header that wave.py rejects
    x = np.frombuffer(raw[raw.index(b"data") + 8:][: (len(raw) - raw.index(b"data") - 8) // 2 * 2], np.int16) / 32768
    f0 = []
    for i in range(0, len(x) - 640, 160):
        f = x[i:i + 640]; f = f - f.mean()
        if np.sqrt((f ** 2).mean()) < 0.015: continue
        ac = np.correlate(f, f, "full")[639:]; k = 40 + int(np.argmax(ac[40:230]))
        if ac[k] > 0.45 * ac[0]: f0.append(16000 / k)
    if len(f0) < 5: return len(f0) * 10, []
    return len(f0) * 10, [round(float(np.median(c))) for c in np.array_split(np.array(f0), 5)]


if __name__ == "__main__":
    items = [i for i in json.loads((ROOT / "data/letters.json").read_text())["items"] if not sys.argv[2:] or i["id"] in sys.argv[2:]]
    items = [i for i in items if (DIR / f"{i['id']}.m4a").exists()]
    with ThreadPoolExecutor(6) as ex:
        heard = list(ex.map(lambda i: hear(DIR / f"{i['id']}.m4a"), items))
    for i, g in zip(items, heard):
        ms, f0 = measure(DIR / f"{i['id']}.m4a")
        print(f"{i['id']:8} {i['name']:6} want {i['nameRoman']:6} | heard {g.get('ipa', g.get('error'))} {g.get('lao','')} {g.get('length','')} | {ms}ms {f0}")
