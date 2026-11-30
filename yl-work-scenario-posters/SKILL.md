---
name: yl-work-scenario-posters
description: 沿用已确认母版制作单张或一批工作场景系列海报。按编号把一个真实工作难题、场景图、解决办法、前后对比、三项课程权益和课程商品码排成可交付的竖版 PNG。
---

# 工作场景系列海报

1. 先看安装者最新确认的海报母版、正在使用的课程商品资料和已有系列清单。沿用版式和已定稿的固定权益，只换本期场景。在已有编号后编排，同批编号唯一，海报独立转发也能看懂。
2. 一期只讲一个工作问题。把发生在哪个环节、旧流程卡在哪、工具接收什么以及产出什么交代清楚。示例数字在对比标题中明确标为工时或情境示例，引用实绩须有原始记录和同口径依据。三项权益先回读原话，通常分别对应能带走的工具、完整做一遍的体验和学完后更明确的学习目标。课程、价格和开发费用按当前确认资料填写。
3. 先准备场景图，再填海报正文。优先复用已确认的截图或原图，必要时制作同题图解。场景图建议约 1.85∶1，让读者能看出问题和操作。课程主图和官方购买商品码从当前有效商品物料读取，保留完整码和静区。
4. 用 [渲染器](scripts/render.py) 逐期出图。个人配置默认读取 `~/.config/yl-toolbox/work-scenario-posters/profile.json`，用 `--profile` 指定其他配置。批量时复用同一配置，为每期准备独立场景 JSON 和输出文件。

   ```text
   python scripts/render.py --profile profile.json --scene scene-01.json --output scene-01.png
   ```

5. 打开成图逐张核对标题、文字换行、场景图与前后数字、三项权益、课程名和底栏。海报宽 2700 px，底栏 236 CSS px 且沿用整页背景，商品码 180 CSS px。渲染器以 450 × 450 px 商品码覆盖截图码位并逐像素回验。用对应购买应用识别最终 PNG，确认能打开预期商品页。扫码状态单独记录。

## 输入格式

运行需 Python、Pillow、Playwright 和本机 Chromium 浏览器。可用 `python -m pip install pillow playwright` 与 `python -m playwright install chromium` 准备依赖。

- 个人配置中的文本字段为 `brand`、`series_label`、`title_lines`、`title_end`、`offer`、`offer_detail`、`gains_heading`、`gains`、`price_note`、`course_name`、`course_detail`、`qr_hint`。其中 `title_lines` 是三个字符串，依次为标题首行、次行前缀、次行着色词，`title_end` 衔接次行着色词。 `gains` 是三项 `{"title":"…","body":"…"}`，正文可用 `{tool}` 插入当前场景的工具名称。
- `cover` 和 `qr` 指向课程原图与方形商品码。可选 `font` 指向本地标题字库，可选 `browser` 指向本地 Chromium 可执行文件。未设置 `browser` 时尝试 Playwright Chromium、已安装的 Chrome、Edge 或 PATH 中的 Chromium。
- 场景 JSON 包含字符串 `number`、`sector`、`headline`、`pain`、`image`、`solution`、`comparison_label`、`before_label`、`after_label`、`before`、`after`、`tool`。 `number` 例为 `"01"`。 `pain` 可用 JSON 换行符安排换行。图片、字体、浏览器路径可为绝对路径，或相对于定义它的 JSON。

