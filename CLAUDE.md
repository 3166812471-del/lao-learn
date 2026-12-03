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
- `audio/l/<id>.mp3`、`<id>_kw.mp3`，`audio/w/<id>.mp3`、`<id>_s<n>.mp3`：由 `tools/gen_audio.py`（edge-tts，lo-LA-KeomanyNeural）生成。加了新字母/单词后运行 `tools/.venv/bin/python tools/gen_audio.py`，只会补缺的文件。
- `js/storage.js` 存储适配层（移植小程序时只换这里）；`js/srs.js` 简化艾宾浩斯；`js/store.js` 状态与数据，无 DOM。
- `js/views/*` 页面；`css/tokens.css` 设计变量；`css/app.css` 全部样式。

## 规则
- **DeepSeek 严禁改动 CSS、界面排版和 `js/views/`。** 它只能产出 `data/*.json` 里的内容数据（例如批量单词），由 Claude 校验后合并。
- 调用 DeepSeek（`DEEPSEEK_API_KEY`）前必须先问用户，用户要确认是否处于低价时段。
- 复杂翻译/语言问题可调用 Gemini（`GEMINI_API_KEY`）。
- 新增单词必须包含：`id, lao, roman, zh, emoji, cat, syllables[[老挝文, 罗马音]]`；`image` 字段预留给以后的场景插图。
