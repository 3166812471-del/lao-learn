"""Split drafted example sentences into words with Gemini Flash, check them, merge as `ex`.

Accepts a sentence only if: Lao script only, the target word is one of the words (a token that
merely contains it is split when the leftover pieces are bank words), and Gemini kept it short.
Romanization of bank words always comes from the bank. Rejected words simply get no example
(re-run tools/gen_examples.py then this script to retry them).
Usage: python3 tools/seg_examples.py
"""
import json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out"
LAO = re.compile(r"^[຀-໿]+$")
ROM = re.compile(r"^[a-z]+(-[a-z]+)*$")
FIX = {"ຂາວ": "khaao", "ລາວ": "laao", "ພາສາລາວ": "phaa-saa-laao", "ພວກເຮົາ": "phuak-hao", "ຫຍັງ": "nyang",
       "ເທິງ": "thoeng", "ໂມງ": "moong", "ຍິງ": "nying", "ຫິວ": "hiu", "ຂອງ": "khong", "ແລ້ວ": "laew"}
P = ("You are an expert in Lao (Vientiane standard) and Chinese. Each line: id, target word (Lao), target meaning, "
     "example sentence (Lao), its Chinese translation. For each sentence:\n"
     "1) Split it into dictionary words (keep compounds like ເຂົ້າໜຽວ, ໂຮງຮຽນ, ມື້ນີ້ together; the target word must be "
     "exactly one of the words). Concatenating the words must reproduce the sentence; do not change spelling unless it is wrong.\n"
     "2) Romanize each word: syllables joined by hyphens, no tones, long vowels doubled, style: ສະບາຍດີ sa-baai-dii, "
     "ຂອບໃຈ khop-jai, ບໍ່ bor, ຂໍ khor, ຂ້ອຍ khoi, ຮ້ອນ hon, ຕອນ ton, ມື້ mue, ເງິນ ngoen, ແມວ maew, ໂຕ to, ຂອງ khong, "
     "ໃນ nai, ຢູ່ yuu, ແລ້ວ laew, ເທິງ thoeng.\n"
     "3) If the sentence is ungrammatical/unnatural or the Chinese is wrong, correct it; keep it short and simple.\n"
     'Return JSON {"<id>": {"words": [["lao","roman"], ...], "zh": "Chinese translation"}, ...}\n\n')


def call(lines):
    body = json.dumps({"contents": [{"parts": [{"text": P + lines}]}], "generationConfig": {
        "responseMimeType": "application/json", "temperature": 0.1, "thinkingConfig": {"thinkingBudget": 2048}}}).encode()
    req = urllib.request.Request("https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent",
                                 body, {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    for attempt in range(3):
        try:
            r = json.load(urllib.request.urlopen(req, timeout=600))
            return json.loads(r["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e:
            err = e
    print("chunk failed", err, file=sys.stderr)
    return {}


def main():
    data = json.loads((ROOT / "data" / "words.json").read_text())
    raw = json.loads((OUT / "examples_raw.json").read_text())
    bank = {w["lao"]: w["roman"] for w in data["items"]}
    todo = [w for w in data["items"] if "ex" not in w and w["id"] in raw]
    chunks = [todo[i:i + 60] for i in range(0, len(todo), 60)]
    seg = {}
    with ThreadPoolExecutor(10) as ex:
        for got in ex.map(lambda ch: call("\n".join(
                f"{w['id']}\t{w['lao']}\t{w['zh']}\t{raw[w['id']]['lao'].replace(' ', '')}\t{raw[w['id']]['zh']}"
                for w in ch)), chunks):
            seg.update(got)
    ok = 0
    for w in todo:
        s = seg.get(w["id"])
        try:
            words = [[str(l).strip(), str(r).strip().lower()] for l, r in s["words"]]
            zh = s["zh"].strip()
        except Exception:
            continue
        toks = [l for l, _ in words]
        if w["lao"] not in toks:  # split a token that merely contains the target
            for i, t in enumerate(toks):
                if w["lao"] in t:
                    pre, _, post = t.partition(w["lao"])
                    if all(p in bank for p in (pre, post) if p):
                        words[i:i + 1] = [[p, bank[p]] for p in (pre,) if p] + [[w["lao"], w["roman"]]] + [[p, bank[p]] for p in (post,) if p]
                    break
            toks = [l for l, _ in words]
        words = [[l, bank.get(l) or FIX.get(l) or r] for l, r in words]
        if (w["lao"] not in toks or not all(LAO.match(l) for l in toks) or not all(ROM.match(r) for _, r in words)
                or not zh or len(words) > 10):
            continue
        w["ex"] = {"words": words, "zh": zh}
        ok += 1
    (ROOT / "data" / "words.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print(f"examples merged {ok}/{len(todo)}; words without example: {sum(1 for w in data['items'] if 'ex' not in w)}", file=sys.stderr)


if __name__ == "__main__":
    main()
