"""Generate Lao audio for letters and words with Microsoft Edge neural TTS.

Usage:
    tools/.venv/bin/python tools/gen_audio.py            # only missing files
    tools/.venv/bin/python tools/gen_audio.py --force    # regenerate all
    tools/.venv/bin/python tools/gen_audio.py --voice lo-LA-ChanthavongNeural

Output layout (read by js/audio.js):
    tools/letters_raw/<letterId>.mp3     letter name, e.g. ກໍ
    tools/letters_raw/<letterId>_kw.mp3  keyword, e.g. ໄກ່
    audio/w/<wordId>.mp3          whole word
    audio/w/<wordId>_s<n>.mp3     n-th syllable (0-based)
    audio/w/<wordId>_ex.mp3       example sentence (re-run with --force after editing a sentence)
"""
import argparse
import asyncio
import json
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "audio"
LETTERS = ROOT / "tools/letters_raw"  # fix_letter_tones.py turns these into audio/l/*.m4a


def jobs():
    letters = json.loads((ROOT / "data/letters.json").read_text("utf-8"))
    for it in letters["items"]:
        yield LETTERS / f"{it['id']}.mp3", it["name"]
        if it.get("keyword"):
            yield LETTERS / f"{it['id']}_kw.mp3", it["keyword"]["lao"]
    words = json.loads((ROOT / "data/words.json").read_text("utf-8"))
    for w in words["items"]:
        yield AUDIO / "w" / f"{w['id']}.mp3", w["lao"]
        if len(w.get("syllables", [])) > 1:
            for i, (syl, _) in enumerate(w["syllables"]):
                yield AUDIO / "w" / f"{w['id']}_s{i}.mp3", syl
        if w.get("ex"):  # example sentence, read without the learner word-spacing
            yield AUDIO / "w" / f"{w['id']}_ex.mp3", "".join(l for l, _ in w["ex"]["words"])


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice", default="lo-LA-KeomanyNeural")
    ap.add_argument("--rate", default="-10%")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    todo = [(p, t) for p, t in jobs() if args.force or not p.exists() or p.stat().st_size == 0]
    print(f"{len(todo)} files to generate with {args.voice}")
    sem = asyncio.Semaphore(6)

    async def one(path, text):
        async with sem:
            path.parent.mkdir(parents=True, exist_ok=True)
            for attempt in range(3):
                try:
                    await edge_tts.Communicate(text, args.voice, rate=args.rate).save(str(path))
                    return
                except Exception as e:  # network hiccups
                    if attempt == 2:
                        print(f"FAILED {path.name} ({text}): {e}")
                    await asyncio.sleep(1.5)

    await asyncio.gather(*(one(p, t) for p, t in todo))
    print("done")


if __name__ == "__main__":
    asyncio.run(main())
