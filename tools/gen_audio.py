"""Generate Lao audio for letters and words with Microsoft Edge neural TTS.

Usage:
    tools/.venv/bin/python tools/gen_audio.py            # only missing files
    tools/.venv/bin/python tools/gen_audio.py --force    # regenerate all
    tools/.venv/bin/python tools/gen_audio.py --voice lo-LA-ChanthavongNeural

Output: raw recordings, which the fix_*_tones.py tools turn into the app's .m4a files with Vientiane tones:
    tools/letters_raw/<letterId>.mp3, <letterId>_kw.mp3
    tools/words_raw/<wordId>.mp3, <wordId>_ex.mp3      (--force after editing a sentence)
    tools/syl_raw/<hex>.mp3                            one clip per distinct syllable
"""
import argparse
import asyncio
import json
from pathlib import Path

import edge_tts

ROOT = Path(__file__).resolve().parent.parent
WORDS = ROOT / "tools/words_raw"      # fix_word_tones.py (one syllable) / fix_long_tones.py -> audio/w/*.m4a
SYLS = ROOT / "tools/syl_raw"         # fix_long_tones.py -> audio/s/*.m4a
LETTERS = ROOT / "tools/letters_raw"  # fix_letter_tones.py turns these into audio/l/*.m4a


def jobs():
    letters = json.loads((ROOT / "data/letters.json").read_text("utf-8"))
    for it in letters["items"]:
        yield LETTERS / f"{it['id']}.mp3", it["name"]
        if it.get("keyword"):
            yield LETTERS / f"{it['id']}_kw.mp3", it["keyword"]["lao"]
    syls = {}
    words = json.loads((ROOT / "data/words.json").read_text("utf-8"))
    for w in words["items"]:
        yield WORDS / f"{w['id']}.mp3", w["lao"]
        for syl, _ in w.get("syllables", []):
            if syl != "ໆ": syls[syl] = SYLS / ("".join(f"{ord(c) - 0x0E80:02x}" for c in syl) + ".mp3")
        if w.get("ex"):  # example sentence, read without the learner word-spacing
            yield WORDS / f"{w['id']}_ex.mp3", "".join(l for l, _ in w["ex"]["words"])
    for syl, path in syls.items(): yield path, syl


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
