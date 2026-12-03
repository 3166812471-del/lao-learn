"""Word illustrations with Gemini, cheaply: 16 words per generated sheet (4x4 grid),
sliced into images/w/<id>.webp (256px). Only words without an image are drawn.

Usage:
    tools/.venv/bin/python tools/gen_images.py [--limit SHEETS] [--model MODEL] [--sheets w001-w010,...]
"""
import argparse, base64, io, json, os, sys, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "images" / "w"
SHEETS = ROOT / "tools" / "out" / "sheets"
N = 4  # grid is N x N
SIZE = 256
# English picture descriptions per word id (no Chinese in the prompt, or the model writes it into the art)
HINTS = json.loads((ROOT / "tools" / "visual_hints.json").read_text())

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
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt(words)}]}],
        "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "1:1"}},
    }).encode()
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", body,
        {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=300) as r:
        res = json.load(r)
    for p in res["candidates"][0]["content"]["parts"]:
        if "inlineData" in p:
            return Image.open(io.BytesIO(base64.b64decode(p["inlineData"]["data"]))).convert("RGB"), res.get("usageMetadata")
    raise RuntimeError(f"no image returned: {json.dumps(res)[:500]}")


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


def slice_sheet(sheet, words, grid):
    rows, cols = grid
    for i, w in enumerate(words):
        (y0, y1), (x0, x1) = rows[i // N], cols[i % N]
        side = min(x1 - x0, y1 - y0)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        box = tuple(round(v) for v in (cx - side / 2, cy - side / 2, cx + side / 2, cy + side / 2))
        sheet.crop(box).resize((SIZE, SIZE), Image.LANCZOS).save(IMG / f"{w['id']}.webp", "WEBP", quality=78, method=6)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=999)
    ap.add_argument("--model", default="gemini-3.1-flash-lite-image")
    ap.add_argument("--sheets", default="", help="comma-separated sheet names to redraw")
    a = ap.parse_args()
    IMG.mkdir(parents=True, exist_ok=True)
    SHEETS.mkdir(parents=True, exist_ok=True)
    data = json.loads((ROOT / "data" / "words.json").read_text())
    byid = {w["id"]: w for w in data["items"]}
    if a.sheets:
        batches = [[byid[i] for i in json.loads((SHEETS / f"{n}.json").read_text())] for n in a.sheets.split(",")]
    else:
        order = {c["id"]: i for i, c in enumerate(data["categories"])}
        todo = [w for w in sorted(data["items"], key=lambda w: order[w["cat"]])
                if not (IMG / f"{w['id']}.webp").exists()]
        batches = [todo[i:i + N * N] for i in range(0, len(todo), N * N)]
    batches = batches[: a.limit]
    print(f"{sum(map(len, batches))} words -> {len(batches)} sheets with {a.model}", file=sys.stderr)
    for words in batches:
        name = f"{words[0]['id']}-{words[-1]['id']}"
        for attempt in range(3):
            sheet, usage = gen(words, a.model)
            grid = detect_grid(sheet)
            print(name, "try", attempt + 1, "ok" if grid else "bad grid", usage.get("totalTokenCount"), file=sys.stderr)
            if grid:
                break
        sheet.save(SHEETS / f"{name}.png")
        (SHEETS / f"{name}.json").write_text(json.dumps([w["id"] for w in words]))
        if grid:
            slice_sheet(sheet, words, grid)
        else:
            print(f"!! {name}: no clean {N}x{N} grid after 3 tries, images not updated", file=sys.stderr)


if __name__ == "__main__":
    main()
