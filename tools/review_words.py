"""Validate DeepSeek word drafts, have Gemini flag bad entries, merge the rest into data/words.json.

Rules: Lao script only; syllables must rebuild lao and roman; no duplicate spelling or meaning;
anything Gemini flags is dropped (never auto-"fixed": its fixes can misspell too).
Usage: python3 tools/review_words.py [--dry]
"""
import json, os, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from expand_words import CATS

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out"
LAO = re.compile(r"^[຀-໿]+$")
ROM = re.compile(r"^[a-z]+(-[a-z]+)*$")

PROMPT = ("You are an expert in Lao (Vientiane standard) and Chinese. Below are draft flashcards for Chinese "
          "learners: id, Lao spelling, romanization (simplified, no tones, long vowels doubled), Chinese meaning. "
          "Flag ONLY entries with a real problem: not a real/standard Lao word, misspelled, Thai spelling, Chinese "
          "meaning wrong or misleading, or romanization that clearly does not match the Lao (ignore tones and minor "
          "vowel-length style). Be strict about correctness, but do not flag correct entries.\n"
          'Return JSON {"bad":[{"id":"","why":""}]}.\n\n')


def gemini(lines):
    body = json.dumps({"contents": [{"parts": [{"text": PROMPT + lines}]}],
                       "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1,
                                            "thinkingConfig": {"thinkingBudget": 4096}}}).encode()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash:generateContent", body,
        {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    for attempt in range(3):
        try:
            r = json.load(urllib.request.urlopen(req, timeout=600))
            return json.loads(r["candidates"][0]["content"]["parts"][0]["text"]).get("bad", [])
        except Exception as e:
            err = e
    raise RuntimeError(err)


def main():
    dry = "--dry" in sys.argv
    data = json.loads((ROOT / "data" / "words.json").read_text())
    raw = json.loads((OUT / "expand_raw.json").read_text())
    seen_lao = {w["lao"] for w in data["items"]}
    seen_zh = {w["zh"] for w in data["items"]}
    cand, rej = [], {}
    for cat, items in raw.items():
        for it in items:
            try:
                syl = [[str(a), str(b).lower()] for a, b in it["syllables"]]
                lao, zh = it["lao"].strip(), it["zh"].strip()
                roman = "-".join(b for _, b in syl)
                why = ("lao" if not LAO.match(lao) else "sylcat" if "".join(a for a, _ in syl) != lao
                       else "roman" if not ROM.match(roman) else "zh" if not zh or len(zh) > 20
                       else "dup" if lao in seen_lao or zh in seen_zh else None)
            except Exception:
                why = "shape"
            if why:
                rej[why] = rej.get(why, 0) + 1
                continue
            seen_lao.add(lao); seen_zh.add(zh)
            tier = it.get("tier") if it.get("tier") in (1, 2, 3) else 2
            cand.append({"lao": lao, "roman": roman, "zh": zh, "emoji": (it.get("emoji") or "📘").strip(),
                         "cat": cat, "tier": tier, "syllables": syl})
    print("candidates", len(cand), "rejected", rej, file=sys.stderr)

    for i, c in enumerate(cand):
        c["_k"] = f"c{i}"
    chunks = [cand[i:i + 150] for i in range(0, len(cand), 150)]
    with ThreadPoolExecutor(8) as ex:
        flagged = [b for res in ex.map(lambda ch: gemini("\n".join(
            f"{c['_k']}\t{c['lao']}\t{c['roman']}\t{c['zh']}" for c in ch)), chunks) for b in res]
    bad = {b.get("id") for b in flagged}
    (OUT / "review_flagged.json").write_text(json.dumps(
        [{**next(c for c in cand if c["_k"] == b.get("id")), "why": b.get("why")} for b in flagged
         if any(c["_k"] == b.get("id") for c in cand)], ensure_ascii=False, indent=1))
    keep = [c for c in cand if c["_k"] not in bad]
    print("gemini flagged", len(bad), "keep", len(keep), file=sys.stderr)
    if dry:
        return

    order = {c: i for i, c in enumerate(CATS)}
    keep.sort(key=lambda c: (c["tier"], order[c["cat"]]))
    n = max(int(w["id"][1:]) for w in data["items"]) + 1
    n = max(n, 1000)
    for c in keep:
        c.pop("_k")
        c["id"] = f"w{n}"; n += 1
    for w in data["items"]:
        w.setdefault("tier", 1)  # the original hand-checked core
    have = {c["id"] for c in data["categories"]}
    for cid, (title, _, _) in CATS.items():
        if cid not in have:
            data["categories"].append({"id": cid, "title": title})
    for c in data["categories"]:
        c["title"] = CATS.get(c["id"], (c["title"],))[0]
    key_order = ["id", "lao", "roman", "zh", "emoji", "cat", "tier", "syllables"]
    data["items"] += [{k: c[k] for k in key_order} for c in keep]
    (ROOT / "data" / "words.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print("total words", len(data["items"]), file=sys.stderr)


if __name__ == "__main__":
    main()
