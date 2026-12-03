"""Word illustrations with Gemini, cheaply: 16 words per generated sheet (4x4 grid),
sliced into images/w/<id>.webp (256px). Only words without an image are drawn.

Steps (all automatic): missing English picture descriptions are written by Gemini Flash into
tools/visual_hints.json ("" = not picturable, the app shows the emoji); sheets are drawn in parallel;
a sheet must have a clean 4x4 grid and Gemini Flash must find no written text in it, else it is
redrawn (3 tries; cells still showing text are skipped).

Usage:
    tools/.venv/bin/python tools/gen_images.py [--limit SHEETS] [--model MODEL] [--sheets w001-w010,...]
"""
import argparse, base64, io, json, os, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "images" / "w"
SHEETS = ROOT / "tools" / "out" / "sheets"
N = 4  # grid is N x N
SIZE = 256
# English picture descriptions per word id (no Chinese in the prompt, or the model writes it into the art)
HINTS_FILE = ROOT / "tools" / "visual_hints.json"
HINTS = json.loads(HINTS_FILE.read_text())
FLASH = "gemini-3.5-flash"
LOCK = threading.Lock()


def _post(model, payload, timeout=300):
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", json.dumps(payload).encode(),
        {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    for attempt in range(8):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            err = e
            body = e.read().decode("utf-8", "ignore")
            if "spending cap" in body:  # the user's monthly budget is used up: stop everything
                print("!! Gemini monthly spending cap reached, stopping", file=sys.stderr)
                os._exit(2)
            if e.code in (429, 500, 503):  # rate limit / overload: back off and retry
                time.sleep(min(15 * 2 ** attempt, 300))
                continue
            break
        except Exception as e:
            err = e
            time.sleep(5)
    raise RuntimeError(err)


def _json_text(res):
    return json.loads(res["candidates"][0]["content"]["parts"][0]["text"])


def fill_hints(words):
    """Write a short English picture description for every word that lacks one."""
    todo = [w for w in words if w["id"] not in HINTS]
    if not todo:
        return
    p = ("For each flashcard word (id, Chinese meaning, emoji hint) write a short English description (max 12 words) "
         "of ONE simple picture a learner would instantly recognize as that meaning, with no text, letters or digits "
         "in it. Numbers: that many identical apples. Colors: a paint splash plus one object of that color. "
         "Lao/Southeast Asian context where natural. If the word is abstract or grammatical and no clear picture "
         'can convey it (e.g. "because", "very", "of", particles), return "" for it.\n'
         'Return JSON {"<id>": "<description or empty>", ...} for all ids.\n\n')
    chunks = [todo[i:i + 150] for i in range(0, len(todo), 150)]

    def one(ch):
        lines = "\n".join(f"{w['id']}\t{w['zh']}\t{w['emoji']}" for w in ch)
        return _json_text(_post(FLASH, {"contents": [{"parts": [{"text": p + lines}]}], "generationConfig": {
            "responseMimeType": "application/json", "temperature": 0.2, "thinkingConfig": {"thinkingBudget": 0}}}, 600))
    with ThreadPoolExecutor(8) as ex:
        for got in ex.map(one, chunks):
            HINTS.update({k: (v or "").strip() for k, v in got.items()})
    HINTS_FILE.write_text(json.dumps(HINTS, ensure_ascii=False, indent=1))
    print(f"hints: {len(todo)} new, {sum(1 for w in todo if not HINTS.get(w['id']))} not picturable", file=sys.stderr)


def text_cells(sheet):
    """Ask Gemini Flash which grid cells contain written text. Returns a set of 0-based cell indexes."""
    buf = io.BytesIO(); sheet.resize((768, 768)).save(buf, "JPEG", quality=85)
    q = (f"This image is a {N}x{N} grid of pictures. List every cell that contains ANY written text, letters, "
         "words, digits or captions (ignore pure symbols like a check mark, heart or question mark). "
         'Return JSON {"cells": [[row, column], ...]} with 1-based row/column; empty list if none.')
    res = _post(FLASH, {"contents": [{"parts": [{"inlineData": {"mimeType": "image/jpeg", "data": base64.b64encode(buf.getvalue()).decode()}}, {"text": q}]}],
                        "generationConfig": {"responseMimeType": "application/json", "temperature": 0, "thinkingConfig": {"thinkingBudget": 0}}})
    try:
        return {(r - 1) * N + (c - 1) for r, c in _json_text(res).get("cells", [])}
    except Exception:
        return set()

STYLE = ("Flat vector illustration, simple bold shapes, soft rounded forms, warm palette "
         "(cream, golden yellow, coral, teal, indigo accents), no outlines or thin dark outlines, "
         "no gradients, no shadows, friendly and clear like a children's picture dictionary. "
         "Southeast Asian (Lao) everyday context where relevant.")


def prompt(words):
    cells = []
    for i, w in enumerate(words):
        cells.append(f"Row {i // N + 1}, column {i % N + 1}: {HINTS[w['id']]}")
    for i in range(len(words), N * N):
        cells.append(f"Row {i // N + 1}, column {i % N + 1}: leave this cell empty (plain cream)")
    return (
        f"Create ONE square image that is an exact {N}x{N} grid of {N * N} equal square cells, "
        "separated by pure white (#FFFFFF) gutter lines, every cell has the same plain cream (#FBF6EC) background. "
        "Each cell shows one centered picture as described, with generous margin; "
        "nothing crosses cell borders. This is a WORDLESS picture grid: absolutely NO text, captions, words, letters, "
        "digits, symbols of writing or labels anywhere in the image "
        "(for numbers, show that many identical objects; for colors, show a paint blob and an object of that color; "
        "for abstract words, show a simple scene of a person or object conveying it).\n"
        f"Style: {STYLE}\n\n" + "\n".join(cells)
    )


def gen(words, model):
    res = _post(model, {
        "contents": [{"parts": [{"text": prompt(words)}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1"}},
    })
    for p in res["candidates"][0]["content"]["parts"]:
        if "inlineData" in p:
            return Image.open(io.BytesIO(base64.b64decode(p["inlineData"]["data"]))).convert("RGB"), res.get("usageMetadata")
    raise RuntimeError(f"no image returned: {json.dumps(res)[:300]}")


def _bands(white, min_len=60):
    out, start = [], None
    for i, w in enumerate(list(white) + [True]):
        if not w and start is None:
            start = i
        if w and start is not None:
            if i - start > min_len:
                out.append((start, i))
            start = None
    return out


def detect_grid(sheet):
    """Find the cells between the white gutters; returns (rows, cols) or None if not N x N."""
    white = np.asarray(sheet).min(axis=2) >= 249
    rows = _bands(white.mean(axis=1) > 0.85)
    cols = _bands(white.mean(axis=0) > 0.85)
    return (rows, cols) if len(rows) == N and len(cols) == N else None


def slice_sheet(sheet, words, grid, skip=()):
    rows, cols = grid
    for i, w in enumerate(words):
        if i in skip:
            continue
        (y0, y1), (x0, x1) = rows[i // N], cols[i % N]
        side = min(x1 - x0, y1 - y0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        box = tuple(round(v) for v in (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2))
        sheet.crop(box).resize((SIZE, SIZE), Image.LANCZOS).save(IMG / f"{w['id']}.webp", "WEBP", quality=78, method=6)


def draw(words, model):
    name = f"{words[0]['id']}-{words[-1]['id']}"
    best = None
    try:
        for attempt in range(3):
            sheet, _ = gen(words, model)
            grid = detect_grid(sheet)
            bad = text_cells(sheet) & set(range(len(words))) if grid else None
            if grid and (best is None or len(bad) < len(best[2])):
                best = (sheet, grid, bad)
            if grid and not bad:
                break
    except Exception as e:
        print(f"!! {name}: {e}", file=sys.stderr)
    if not best:
        print(f"!! {name}: no clean grid", file=sys.stderr)
        return 0
    sheet, grid, bad = best
    sheet.save(SHEETS / f"{name}.png")
    (SHEETS / f"{name}.json").write_text(json.dumps([w["id"] for w in words]))
    slice_sheet(sheet, words, grid, skip=bad)
    with LOCK:
        print(name, "ok" if not bad else f"skipped {len(bad)} cells with text", file=sys.stderr)
    return len(words) - len(bad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=9999)
    ap.add_argument("--model", default="gemini-3.1-flash-lite-image")
    ap.add_argument("--sheets", default="", help="comma-separated sheet names to redraw")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    IMG.mkdir(parents=True, exist_ok=True)
    SHEETS.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "data" / "words.json").read_text())
    byid = {w["id"]: w for w in data["items"]}
    if a.sheets:
        batches = [[byid[i] for i in json.loads((SHEETS / f"{n}.json").read_text())] for n in a.sheets.split(",")]
    else:
        fill_hints(data["items"])
        order = {c["id"]: i for i, c in enumerate(data["categories"])}
        todo = [w for w in sorted(data["items"], key=lambda w: order[w["cat"]])
                if HINTS.get(w["id"]) and not (IMG / f"{w['id']}.webp").exists()]
        batches = [todo[i:i + N * N] for i in range(0, len(todo), N * N)]
    batches = batches[: a.limit]
    print(f"{sum(map(len, batches))} words -> {len(batches)} sheets with {a.model}", file=sys.stderr)
    with ThreadPoolExecutor(a.workers) as ex:
        done = sum(ex.map(lambda b: draw(b, a.model), batches))
    print(f"done: {done} pictures", file=sys.stderr)


if __name__ == "__main__":
    main()
