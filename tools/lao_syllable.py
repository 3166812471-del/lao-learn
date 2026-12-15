"""Parse one written Lao syllable: consonant class, vowel, length, live/dead -> Vientiane tone."""
import re

CLASS = {**dict.fromkeys("ກຈດຕບປຢອ", "mid"), **dict.fromkeys("ຂສຖຜຝຫໜໝ", "high")}
SYL = re.compile(r"^([ເແໂໃໄ]?)(ຫ(?=[ງຍນມລວຣ])[ງຍນມລວຣ](?=.)|[ກ-ຮໜໝ]ຼ?)(ວ(?=[າະັ]))?(.*)$")


def parse(text):
    """dict(tone, long, dead, vowel), or None for loanword spellings the rules don't cover."""
    if re.search(r"[໊໋໌ໆ]", text): return None
    s = re.sub(r"[່້]", "", text)
    m = SYL.match(s)
    # ຫວງ is h-ua-ng, not hw-: without a vowel sign the ວ is the vowel itself.
    if m and m[2] == "ຫວ" and not m[1] and re.fullmatch(r"[ກງຍດນບມ]", m[4]): pre, on, r = "", "ຫ", "ວ" + m[4]
    elif m: pre, on, r = m[1], m[2], m[4]
    else: return None
    if len(re.findall(r"[ກ-ຮຽໜໝ]", re.sub(r"^[ອວ](?=.)|(?<=[ືົັ])[ອວ]", "", r))) > 1 + ("ຽ" in r): return None  # clusters like ຄລິກ
    if r and r[-1] not in "ະາິີຶືຸູໍຳອວຽກງຍດຖນບມ": return None
    stop = bool(r) and r[-1] in "ກດບຖ"
    short = bool(pre and pre in "ໃໄ") or r.endswith(("ະ", "ົາ", "ຳ")) or bool(re.search(r"[ັິຶຸ]|ົ(?!ວ)", r))
    open_short = r.endswith("ະ") or bool(re.search(r"[ິຶຸ]$", r))
    dead = stop or open_short
    cls = CLASS.get(on[0], "low")
    if "່" in text: tone = "mid"
    elif "້" in text: tone = "low-falling" if cls == "high" else "high-falling"
    elif not dead: tone = {"mid": "low-rising", "high": "rising", "low": "high"}[cls]
    elif short: tone = "mid" if cls == "low" else "high"
    else: tone = "high-falling" if cls == "low" else "low-falling"
    if pre and pre in "ໃໄ": v = "ai"
    elif "ົາ" in r: v = "ao"
    elif pre == "ເ" and "າະ" in r: v = "aw"
    elif re.search(r"[ົັ]ວ$", r) or re.match(r"ວ.", r): v = "ua"
    elif "ຽ" in r or pre == "ເ" and re.fullmatch(r"ັ?ຍ", r): v = "ia"
    elif "ືອ" in r: v = "uea"
    elif pre == "ເ": v = "oe" if re.search(r"[ິີ]", r) else "e"
    elif pre: v = {"ແ": "ae", "ໂ": "o"}[pre]
    elif re.match(r"[ໍອ]", r): v = "aw"
    elif re.search(r"[າັ]ຍ$", r): v = "ai"
    elif re.search(r"[າັ]ວ$", r): v = "ao"
    else:
        v = next((k for k, cs in {"a": "າະັຳ", "i": "ິີ", "ue": "ຶື", "u": "ຸູ", "o": "ົ"}.items() if re.search(f"[{cs}]", r)), None)
        if not v: return None
    return dict(tone=tone, long=not short, dead=dead, stop=stop, vowel=v, onset=on, cls=cls)
