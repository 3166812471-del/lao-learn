# 老挝语学习 App

零构建 PWA（纯 HTML/CSS/ES Modules），先给自己的小米手机用，以后可能打包成安卓 App（Capacitor）或移植小程序。

## 运行
```
python3 -m http.server 5173
```
打开 http://localhost:5173 。改了 app 文件后，把 `sw.js` 里的 `VERSION` 加一。

## 发布
线上地址：https://3166812471-del.github.io/lao-learn/ （GitHub Pages，main 分支根目录）。
发布 = 把 `sw.js` 的 `VERSION` 加一 → commit → `git push`，约 1 分钟后生效。`gh` 在 `tools/bin/gh`（不进仓库）。

## 结构
- `data/letters.json` 字母（groups / levels / items），`data/words.json` 单词。**内容只改这两个文件。**
- `audio/l/<id>.m4a`、`<id>_kw.m4a`：字母音频。TTS 单念音节时音高一律下滑、声调不对，所以原始录音放 `tools/letters_raw/`，再由 `tools/fix_letter_tones.py` 按拼写推出声调、重画音高和元音长短（改/加字母后先 gen_audio 再跑它）；`tools/check_letter_audio.py` 用 Gemini 盲听并量音高。
- `audio/w/<id>.mp3`、`<id>_s<n>.mp3`：由 `tools/gen_audio.py`（edge-tts，lo-LA-KeomanyNeural）生成。加了新字母/单词后运行 `tools/.venv/bin/python tools/gen_audio.py`，只会补缺的文件。
- `images/w/<id>.webp`（256px）：单词场景图，由 `tools/gen_images.py`（Gemini 图像模型）生成：每 16 个词画一张 4×4 网格图再自动切片（省钱），提示词用 `tools/visual_hints.json` 里的英文画面描述（不能放中文，否则模型会把答案写进图里）。只补缺图；`--sheets <名字>` 重画某张网格。生成后要人工过一遍网格（`tools/out/sheets/`）。
- `tools/gen_words.py`：用 DeepSeek 起草新词到 `tools/out/words_raw.json`，Claude 校验（拼写、音节拼接、重复、转写风格）并可用 Gemini 交叉核对后再合并。罗马音风格：长元音双写，ອ 短读 o（ຕອນ→ton），ື→ue，ເ-ິ→oe。
- 例句：每个词的 `ex = {words: [[老挝词, 罗马音], …], zh}`（给学习者看时词间留空；词库里有的词罗马音以词库为准）。`tools/gen_examples.py` 用 DeepSeek 起草缺例句的词 → Gemini 分词并核对 → Claude 检查后合并。音频 `audio/w/<id>_ex.mp3`（朗读时去掉空格）；改了已有例句要 `gen_audio.py --force`。
- 大批扩词：`tools/expand_words.py`（DeepSeek 按分类+轮换子话题起草到 `tools/out/expand_raw.json`）→ `tools/review_words.py`（规则过滤+Gemini 复核，被标记的直接丢弃，不自动修）→ 合并进 `words.json`。每个词有 `tier`：1 核心 / 2 常用 / 3 进阶，新词按 tier 顺序出现。
- 例句分词：`tools/seg_examples.py`（Gemini 分词，目标词须独立成词，罗马音取词库）。生图遇到 Gemini 消费上限会自动退出；抽象词 hint 为空、不画图。
- `js/storage.js` 存储适配层（移植小程序时只换这里）；`js/srs.js` 简化艾宾浩斯；`js/store.js` 状态与数据，无 DOM。
- `js/views/*` 页面；`css/tokens.css` 设计变量；`css/app.css` 全部样式。

## 规则
- **DeepSeek 严禁改动 CSS、界面排版和 `js/views/`。** 它只能产出 `data/*.json` 里的内容数据（例如批量单词），由 Claude 校验后合并。
- 调用 DeepSeek（`DEEPSEEK_API_KEY`）前必须先问用户，用户要确认是否处于低价时段。
- 复杂翻译/语言问题可调用 Gemini（`GEMINI_API_KEY`）。
- 新增单词必须包含：`id, lao, roman, zh, emoji, cat, syllables[[老挝文, 罗马音]]`；`image`（`images/w/<id>.webp`）有图时填，界面没图时回退 emoji；新词还要在 `tools/visual_hints.json` 加英文画面描述。
