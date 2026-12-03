"""Draft one short example sentence per word with DeepSeek (content data only).

Writes tools/out/examples_raw.json ({word id: {lao, roman, zh}}); Claude validates before
merging into data/words.json as each word's `ex` field. Only words without `ex` are sent.
Usage: python3 tools/gen_examples.py
"""
import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out"
API = "https://api.deepseek.com/chat/completions"
BATCH = 40

SYSTEM = """你是老挝语（万象标准语）教学专家，为中文母语的初学者给每个单词写一个例句。
要求：
- 例句短而自然：3~7 个词，日常口语里真的会说的话，优先使用"词库"里的词，避免生僻词。
- 例句必须原样包含目标单词的老挝文写法。
- lao：标准老挝文，按老挝文习惯词与词之间不加空格，句末不加句号。
- roman：与词库同样风格的拉丁转写（音节间用连字符，长元音双写，不标声调），词与词之间用空格。
  风格示例：ສະບາຍດີ→sa-baai-dii, ຂອບໃຈ→khop-jai, ເຂົ້າໜຽວ→khao-niao, ໂຮງໝໍ→hoong-mor, ຕອນ→ton, ມື້→mue, ເງິນ→ngoen
- zh：自然的简体中文翻译。
只输出 JSON：{"items":{"<单词id>":{"lao":"","roman":"","zh":""}}}"""


def ask(batch, bank):
  for attempt in range(3):
    try:
        return _ask(batch, bank)
    except Exception as e:
        err = e
  print("batch failed", err, file=sys.stderr)
  return {}, {}


def _ask(batch, bank):
    words = "\n".join(f"{w['id']}\t{w['lao']}\t{w['zh']}" for w in batch)
    user = f"词库（可用词）：{bank}\n\n请为以下单词各写一个例句（id\t老挝文\t中文）：\n{words}"
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
        "max_tokens": 8000,
    }).encode()
    req = urllib.request.Request(API, body, {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}",
    })
    with urllib.request.urlopen(req, timeout=300) as r:
        res = json.load(r)
    return json.loads(res["choices"][0]["message"]["content"])["items"], res.get("usage", {})


def main():
    items = json.loads((ROOT / "data" / "words.json").read_text())["items"]
    # Core vocabulary only (keeps the shared, cache-friendly prompt prefix small).
    bank = "、".join(f"{w['lao']}({w['zh']})" for w in items if w.get("tier", 1) == 1)
    todo = [w for w in items if "ex" not in w]
    batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    OUT.mkdir(parents=True, exist_ok=True)
    out, usage = {}, {"prompt_tokens": 0, "completion_tokens": 0}
    with ThreadPoolExecutor(6) as ex:
        for got, u in ex.map(lambda b: ask(b, bank), batches):
            out.update(got)
            for k in usage:
                usage[k] += u.get(k, 0)
    prev = json.loads((OUT / "examples_raw.json").read_text()) if (OUT / "examples_raw.json").exists() else {}
    out = {**prev, **out}
    (OUT / "examples_raw.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print(f"{len(out)}/{len(todo)} sentences", "usage", usage, file=sys.stderr)


if __name__ == "__main__":
    main()
