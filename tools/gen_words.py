"""Draft new words with DeepSeek (content data only — never UI/CSS).

Writes tools/out/words_raw.json; Claude validates before merging into data/words.json.
Usage: python3 tools/gen_words.py
"""
import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out"
API = "https://api.deepseek.com/chat/completions"

# category id -> (中文标题, how many new words, guidance)
PLAN = {
    "greet":  ("问候", 14, "常用问候语、礼貌用语、简单应答（如：没关系、请、欢迎、多少钱、好的）"),
    "food":   ("吃喝", 30, "常见食物、饮料、水果、蔬菜、调味、老挝特色菜（如 ລາບ、ຕຳໝາກຫຸ່ງ）"),
    "animal": ("动物", 20, "常见家畜、野生动物、昆虫、水生动物"),
    "life":   ("生活", 25, "日常物品、家具、衣物、电器、用品"),
    "nature": ("自然", 18, "天气、地形、天体、植物、季节"),
    "adj":    ("形容", 25, "常用形容词（大小、多少、新旧、快慢、贵便宜、远近等），尽量选能用画面表达的"),
    "verb":   ("动作", 30, "高频动词（来、看、听、喝、走、跑、坐、写、读、洗、做、给、等等）"),
    "family": ("家人", 16, "家庭成员与人物称谓、职业（老师、医生、警察等）"),
    "num":    ("数字", 20, "数字 0-10、20、100、1000，以及'多少/第一/一半'等基础数量词"),
    "body":   ("身体", 18, "身体部位（头、眼、耳、鼻、嘴、手、脚等）"),
    "color":  ("颜色", 10, "常用颜色"),
    "time":   ("时间", 14, "时间词：明天、昨天、早上、晚上、星期、年、现在、小时等"),
    "place":  ("地点", 10, "常见场所：机场、银行、餐厅、寺庙、酒店、厕所、路等"),
}

SYSTEM = """你是老挝语（Lao）教学内容专家，为中文母语初学者编写单词卡数据。
严格要求：
- lao：标准老挝文书写（万象标准语，使用现代拼写，例如 ໜ ໝ ຫຼ 合字），不要泰文。
- roman：简单易读的拉丁转写，音节之间用连字符，长元音双写，与示例风格一致：
  ສະບາຍດີ→sa-baai-dii, ຂອບໃຈ→khop-jai, ເຂົ້າໜຽວ→khao-niao, ໂຮງໝໍ→hoong-mor, ເດືອນ→duean, ໃຫຍ່→nyai
- zh：最常用的简体中文释义（简短，最多 6 个字；多义用 " / " 分隔，最多两个）。
- emoji：一个最贴切的 emoji。
- syllables：按书写音节拆分 [[老挝文音节, 罗马音]]，所有老挝文音节按顺序拼接后必须与 lao 完全相同，罗马音用连字符连接后必须与 roman 相同。
- 只选初学者最高频、最实用的词，不要与"已有词"重复（含同义）。
只输出 JSON：{"items":[{"lao":"","roman":"","zh":"","emoji":"","syllables":[["",""]]}]}"""


def ask(cat, existing):
    title, n, guide = PLAN[cat]
    user = (f"类别：{title}（{guide}）。请给出 {n} 个新词。\n"
            f"已有词（不要重复）：{'、'.join(existing)}")
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
        "temperature": 0.3,
        "max_tokens": 6000,
    }).encode()
    req = urllib.request.Request(API, body, {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}",
    })
    with urllib.request.urlopen(req, timeout=300) as r:
        res = json.load(r)
    items = json.loads(res["choices"][0]["message"]["content"])["items"]
    for it in items:
        it["cat"] = cat
    return cat, items, res.get("usage", {})


def main():
    words = json.loads((ROOT / "data" / "words.json").read_text())
    existing = [f"{w['lao']}({w['zh']})" for w in words["items"]]
    OUT.mkdir(parents=True, exist_ok=True)
    out, usage = {}, {"prompt_tokens": 0, "completion_tokens": 0}
    with ThreadPoolExecutor(6) as ex:
        for cat, items, u in ex.map(lambda c: ask(c, existing), PLAN):
            out[cat] = items
            for k in usage:
                usage[k] += u.get(k, 0)
            print(f"{cat}: {len(items)}", file=sys.stderr)
    (OUT / "words_raw.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("usage", usage, file=sys.stderr)


if __name__ == "__main__":
    main()
