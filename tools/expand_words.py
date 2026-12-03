"""Grow the word bank toward a target size with DeepSeek (content data only).

Per category, asks for batches of new words (sequentially within a category so it can avoid
its own repeats; categories run in parallel). Output: tools/out/expand_raw.json.
Claude-side validation + Gemini review happen in tools/review_words.py before merging.
Usage: python3 tools/expand_words.py
"""
import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tools" / "out"
API = "https://api.deepseek.com/chat/completions"
BATCH = 50

# id: (title, total words wanted in this category incl. existing, guidance)
CATS = {
    "greet":   ("问候", 120, "问候、礼貌用语、常用应答、社交短语（单个常用表达）"),
    "pron":    ("代词·疑问", 80, "人称代词、指示词、疑问词、常用语气词/助词"),
    "food":    ("吃喝", 400, "食物、菜肴、饮料、水果、蔬菜、调料、烹饪方式、餐具、味道"),
    "animal":  ("动物", 200, "家畜、野生动物、鸟、鱼、昆虫、动物相关词"),
    "life":    ("生活", 400, "家居物品、家具、电器、工具、日用品、家务"),
    "clothes": ("穿戴", 120, "衣服、鞋帽、饰品、布料、穿戴动作"),
    "nature":  ("自然", 220, "天气、地形、天体、植物、季节、环境、自然现象"),
    "adj":     ("形容", 450, "常用形容词：外观、性质、状态、程度、感觉、评价"),
    "verb":    ("动作", 900, "高频动词：日常动作、心理动词、交流、移动、工作、学习、买卖等"),
    "family":  ("人物", 250, "家庭成员、亲属称谓、人物称呼、职业、身份"),
    "num":     ("数字·量词", 150, "数字、序数、量词（老挝语类别词）、数量词、度量单位"),
    "body":    ("身体·健康", 250, "身体部位、器官、疾病、症状、医疗、药品"),
    "color":   ("颜色", 25, "颜色及深浅"),
    "time":    ("时间", 200, "时间词、日期、星期、月份、节令、时间副词"),
    "place":   ("地点", 250, "场所、建筑、方位、方向、地理名称类词（城市、国家、乡村等）"),
    "trans":   ("交通出行", 180, "交通工具、道路交通、旅行、住宿、行李、问路"),
    "work":    ("工作·学习", 300, "学校、学科、文具、办公、职场、商业、金钱、银行"),
    "feel":    ("情感", 200, "情绪、心理、性格、态度、人际关系"),
    "society": ("社会文化", 300, "政府、法律、宗教（佛教、寺庙）、节日、传统、风俗、新闻"),
    "tech":    ("科技", 150, "手机、电脑、网络、通信、电器、媒体"),
    "sport":   ("运动娱乐", 150, "体育运动、游戏、音乐、电影、爱好、休闲"),
    "adv":     ("副词·连词", 250, "常用副词、连词、介词、程度词、语法功能词"),
}

# Narrow focus areas, rotated per batch: with one broad prompt the model keeps returning
# the same most-common words no matter how long the "already have" list is.
SUB = {
    "life": ["厨房用品", "卫生间与洗漱用品", "卧室与床上用品", "客厅与家具", "清洁工具与家务用品", "维修工具与五金",
             "园艺与农具", "容器与包装", "房屋结构与部件", "材料（木头、铁、塑料、布等）", "小物件与随身物品", "家用电器部件"],
    "verb": ["身体与姿势动作", "手部动作", "做饭与厨房动作", "家务动作", "说话与交流", "思考与心理活动", "移动与方向",
             "买卖与金钱", "学习与教学", "工作与制作", "感官与感知", "社交与人际", "变化与状态", "给予、拿取与放置",
             "开始、结束与持续", "农业与劳动", "旅行与交通", "健康与医疗", "情感表达", "手机与网络操作"],
    "adj": ["外形与尺寸", "质地与触感", "味道与气味", "人的性格", "人的外貌", "情绪状态", "天气与温度感觉",
            "质量与评价", "速度与时间", "数量与程度", "位置与距离", "难易与重要性"],
    "time": ["一天中的时段", "星期与月份", "节日与季节", "频率副词", "过去现在将来", "时间单位与时长"],
    "food": ["老挝菜肴", "肉类与海鲜", "蔬菜与香草", "水果", "零食与甜点", "饮料", "调料与烹饪方式", "味道与口感"],
    "nature": ["天气", "地形与水体", "植物与树木", "天体与自然现象", "环境与资源"],
    "feel": ["正面情绪", "负面情绪", "性格与态度", "人际关系", "心理活动"],
}

SYSTEM = """你是老挝语（万象标准语）词汇专家，为中文母语学习者建一个约 5000 词的高频词库。
要求：
- lao：标准现代老挝文（ໜ ໝ ຫຼ 等合字），绝不能用泰文。只收真实常用的词或固定复合词，不要句子或自造短语。
- roman：拉丁转写，音节之间用连字符，长元音双写，不标声调。风格：
  ສະບາຍດີ→sa-baai-dii, ຂອບໃຈ→khop-jai, ເຂົ້າໜຽວ→khao-niao, ໂຮງໝໍ→hoong-mor, ເດືອນ→duean, ໃຫຍ່→nyai,
  ບໍ່→bor, ຂ້ອຍ→khoi, ຮ້ອນ→hon, ຕອນ→ton, ມື້→mue, ເງິນ→ngoen, ແມວ→maew, ເທິງ→thoeng, ຍິງ→nying
- zh：最常用的简体中文释义（最多 8 个字，多义用 " / " 分隔，最多两个）。
- emoji：一个最贴切的 emoji。
- tier：常用度 1=最基础（初学第一个月）、2=常用、3=进阶。
- syllables：按音节拆分 [[老挝文音节, 罗马音]]；老挝文音节顺序拼接必须与 lao 完全一致，罗马音用连字符连接必须与 roman 完全一致。
- 按常用度从高到低给词；绝不与"已有词"重复（含同义重复）。
只输出 JSON：{"items":[{"lao":"","roman":"","zh":"","emoji":"","tier":1,"syllables":[["",""]]}]}"""


def ask(cat, n, have, focus=None):
    title, _, guide = CATS[cat]
    scope = f"本批只给“{focus}”方面的词" if focus else guide
    user = (f"类别：{title}（{scope}）。请再给出 {n} 个新词，宁可少给也不要重复。\n已有词（不要重复）：{'、'.join(have)}")
    body = json.dumps({
        "model": "deepseek-chat",
        "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}],
        "response_format": {"type": "json_object"},
        "temperature": 0.4, "max_tokens": 8000,
    }).encode()
    req = urllib.request.Request(API, body, {
        "Content-Type": "application/json", "Authorization": f"Bearer {os.environ['DEEPSEEK_API_KEY']}"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=400) as r:
                res = json.load(r)
            obj = json.loads(res["choices"][0]["message"]["content"])
            items = obj.get("items") or next((v for v in obj.values() if isinstance(v, list)), [])
            return items, res.get("usage", {})
        except Exception as e:
            err = e
    print(f"{cat}: batch failed {err}", file=sys.stderr)
    return [], {}


def run_cat(cat, existing):
    target = CATS[cat][1]
    have = [f"{w['lao']}({w['zh']})" for w in existing if w["cat"] == cat]
    seen = {w["lao"] for w in existing}
    got, usage, stalls = [], [0, 0], 0
    subs, k = SUB.get(cat), 0
    limit = len(subs) + 2 if subs else 5
    while len(have) < target and stalls < limit:
        focus = subs[k % len(subs)] if subs else None
        k += 1
        items, u = ask(cat, min(BATCH, target - len(have)), have, focus)
        usage[0] += u.get("prompt_tokens", 0); usage[1] += u.get("completion_tokens", 0)
        new = [it for it in items if isinstance(it, dict) and it.get("lao") and it["lao"] not in seen]
        stalls = stalls + 1 if len(new) < 5 else 0
        for it in new:
            it["cat"] = cat
            seen.add(it["lao"]); have.append(f"{it['lao']}({it.get('zh','')})"); got.append(it)
    return cat, got, usage


def main():
    existing = json.loads((ROOT / "data" / "words.json").read_text())["items"]
    OUT.mkdir(parents=True, exist_ok=True)
    prev = json.loads((OUT / "expand_raw.json").read_text()) if (OUT / "expand_raw.json").exists() else {}
    existing = existing + [it for items in prev.values() for it in items]  # top-up runs build on earlier drafts
    out, tot = dict(prev), [0, 0]
    with ThreadPoolExecutor(8) as ex:
        for cat, got, u in ex.map(lambda c: run_cat(c, existing), CATS):
            out[cat] = prev.get(cat, []) + got; tot[0] += u[0]; tot[1] += u[1]
            (OUT / "expand_raw.json").write_text(json.dumps(out, ensure_ascii=False))
    print("new:", sum(map(len, out.values())), "tokens in/out:", tot, file=sys.stderr)


if __name__ == "__main__":
    main()
