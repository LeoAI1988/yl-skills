# 个人预设

运行 `python scripts/layout.py --style my-style --width 2560 --height 1440`。名称从个人 profile 的 `video.presenter_board_styles` 解析，也可传入 `--style path/to/preset.json`。注册的相对路径从 profile 目录解析。

```json
{
  "schema": 1,
  "name": "my-style",
  "windows": {
    "split": [0.65, 0.10, 0.94, 0.86],
    "hero": [0.46, 0, 1, 1],
    "demo": [0.88, 0.04, 0.965, 0.19]
  },
  "caption_centres": [0.91, 0.96],
  "opening": {"mode": "fullscreen_to_split", "transition_seconds": 0.8, "land_on": "first_analysis_clause", "ease": "smoothstep"},
  "palette": {
    "background": "#141216", "panel": "#242125", "white": "#F8F6F2",
    "muted": "#BEB9B2", "accent": "#F3BD50", "secondary": "#75CED5"
  }
}
```

矩形按有效画布的左、上、右、下边界记录。两行字幕分别记录字形中心。演示圆窗取目标矩形内的最大正圆。项目可额外保存连续取样时码、可选色、字体、半径和进退场时间。

有全屏缩窗开场时，起始矩形覆盖整个画布，终止矩形取 `windows.split`。每条按第一段完整观点结束的时刻设置落点，用预设时长倒推运动起点。人物、声音与字幕共享剪后帧时钟，左图从落点淡入。

## 注册背景字纹

个人预设可加 `watermark`。底色始终读取 `palette.background`，字体路径可相对当前预设文件。位置、字高、间距和羽化均使用参考高度的像素，导出时随画布高度等比缩放。以下为独立示例，字号和边距由实际版式测量。

```json
{
  "text": "STUDIO",
  "color": "#55575A",
  "font_file": "fonts/title.ttf",
  "reference_height": 1080,
  "font_size": 36,
  "origin": [-90, 18],
  "step": [260, 82],
  "row_offset": 90,
  "caption_guard": {
    "color": "#27292B",
    "padding": [20, 6],
    "feather": 8,
    "lines": [
      {"font_file": "fonts/title.ttf", "font_size": 52, "height": 60},
      {"font_file": "fonts/latin.ttf", "font_size": 34, "height": 46}
    ]
  }
}
```

`python scripts/layout.py --style my-style --width 2560 --height 1440 --captions final.srt --texture-out work/board.png` 使用 Pillow 生成整张底板，返回 PNG 哈希和字幕保护矩形。SRT 每页按实际排版分行，顺序与 `caption_centres` 及 `caption_guard.lines` 相同。每行用本片各页的最长实际字宽和预设上下留白计算保护范围。保护区域使用弱字色，向边缘渐变，覆盖在底纹上的卡片、人物和字幕另层合成。无字幕成片传 `--no-captions`。未设字纹的旧预设仍可单独查询布局或导出纯色底板。

图板及转场缓存键包含生成的底板哈希；重排字幕、改色、替换字体、改画幅后重新生成底板并比较哈希。正式合成以本次底板文件为同一输入。
