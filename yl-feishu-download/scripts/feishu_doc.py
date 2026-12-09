"""把飞书在线文档（docx / wiki）重建为本地 Markdown。

飞书文档使用虚拟滚动，视口外的块会从 DOM 卸载。脚本逐屏滚动、收集已渲染的块，
再按块类型还原标题、列表、代码块、表格、图片和附件。表格和代码块在块可见时抓取。

用法：
    python feishu_doc.py <文档URL> <输出.md> [--cdp URL] [--step 0.65] [--wait 420]
"""
import argparse
import asyncio
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from feishu_cdp import CDP_DEFAULT, connect, open_doc, site_of

COLLECT_JS = r"""() => Array.from(document.querySelectorAll('div.block[data-block-id]')).map(b => {
  if (b.closest('td')) return null;
  const clone = b.cloneNode(true);
  clone.querySelectorAll('div.block[data-block-id]').forEach(e => e.remove());
  const own = (clone.innerText || '').replace(/[\u200b\u200c\u200d\ufeff]/g, '');
  const imgs = Array.from(b.querySelectorAll('img')).map(i => i.getAttribute('src') || i.src)
    .filter(s => s && s.startsWith('http'));
  const attrs = {};
  for (const a of b.attributes) if (a.name.startsWith('data-') || a.name === 'style') attrs[a.name] = a.value;
  let codeLines = null;
  if (b.getAttribute('data-block-type') === 'code') {
    codeLines = Array.from(b.querySelectorAll('.editor-kit-code-block .ace-line'))
      .map(l => (l.innerText || '').replace(/[\u200b\u200c\u200d\ufeff]/g, ''));
  }
  return {id: b.getAttribute('data-block-id'), type: b.getAttribute('data-block-type'),
          own, imgs, codeLines, attrs};
})"""

TABLE_JS = r"""(id) => {
  const b = document.querySelector('div.block[data-block-id="' + id + '"]');
  if (!b) return null;
  const clean = s => (s || '').replace(/[\u200b\u200c\u200d\ufeff]/g, '').trim();
  return Array.from(b.querySelectorAll('tr')).map(tr =>
    Array.from(tr.querySelectorAll('td,th')).map(td => {
      const t = Array.from(td.querySelectorAll('.block[data-block-type=text]'))
        .map(e => clean(e.innerText)).filter(Boolean).join(' ');
      return t || clean(td.innerText);
    }));
}"""

SKIP_TYPES = {"page", "back_ref_list", "comment", "reaction", "warn", "notification",
              "wiki_catalogue", "table_cell"}
CONTAINER_TYPES = {"quote_container", "callout", "grid", "grid_column", "list_container"}
CODE_LABEL = re.compile(
    r"^(代码块|Code|Plain Text|PlainText|Markdown|文本|复制|Copy|Shell|Bash|JavaScript|Python)$")


async def collect(page, step, wait_ms, max_steps=500):
    blocks, order, last_scroll, stable = {}, [], -1, 0
    for _ in range(max_steps):
        snapshot = await page.evaluate(COLLECT_JS)
        new = 0
        for block in snapshot:
            if not block or block["id"] in blocks:
                continue
            blocks[block["id"]] = block
            order.append(block["id"])
            new += 1
            if block["type"] == "table":
                await page.wait_for_timeout(600)
                rows = await page.evaluate(TABLE_JS, block["id"])
                if not rows or not rows[0]:
                    await page.wait_for_timeout(900)
                    rows = await page.evaluate(TABLE_JS, block["id"])
                if rows:
                    block["rows"] = rows
        state = await page.evaluate(
            """(ratio) => {
                 let best = null, bh = 0;
                 document.querySelectorAll('*').forEach(el => {
                   const d = el.scrollHeight - el.clientHeight;
                   if (d > bh && el.clientHeight > 200) { bh = d; best = el; }
                 });
                 if (!best) return {after: -1, atBottom: true};
                 const atBottom = best.scrollTop + best.clientHeight >= best.scrollHeight - 12;
                 best.scrollTop += best.clientHeight * ratio;
                 return {after: best.scrollTop, atBottom};
               }""", step)
        await page.wait_for_timeout(wait_ms)
        if state["atBottom"] and new == 0:
            stable += 1
            if stable >= 2:
                break
        elif state["after"] == last_scroll and new == 0:
            stable += 1
            if stable >= 3:
                break
        else:
            stable = 0
        last_scroll = state["after"]
    return blocks, order


def indent_of(block):
    style = block["attrs"].get("style", "") or ""
    match = re.search(r"padding-left:\s*(\d+(?:\.\d+)?)px", style)
    return max(0, int(round((float(match.group(1)) - 16) / 24))) if match else 0


def to_md(blocks, order):
    parts, img_refs, prev = [], [], None

    def emit(kind, text):
        nonlocal prev
        if kind in ("list", "table") and prev == kind:
            parts.append("\n" + text)
        else:
            parts.append("\n\n" + text)
        prev = kind

    for block_id in order:
        block = blocks[block_id]
        kind = block["type"] or ""
        text = block["own"].strip("\n")
        if kind in SKIP_TYPES:
            continue
        if kind in CONTAINER_TYPES and not text.strip():
            continue
        indent = indent_of(block)
        if kind.startswith("heading") and kind[-1].isdigit():
            level = min(max(int(kind[-1]), 1), 6)
            if text.strip():
                emit("block", "#" * level + " " + text.strip())
        elif kind in ("bullet", "bullet_list"):
            for line in text.split("\n"):
                if line.strip():
                    emit("list", "  " * indent + "- " + line.strip())
        elif kind in ("ordered", "ordered_list"):
            number = 0
            for line in text.split("\n"):
                if line.strip():
                    number += 1
                    emit("list", "  " * indent + f"{number}. " + line.strip())
        elif kind == "code":
            lines = block.get("codeLines") or text.split("\n")
            lines = [line.rstrip() for line in lines]
            while lines and CODE_LABEL.match(lines[0].strip()):
                lines.pop(0)
            lines = [line for line in lines if line.strip() not in ("复制", "Copy")]
            emit("block", "```\n" + "\n".join(lines).strip("\n") + "\n```")
        elif kind == "divider":
            emit("block", "---")
        elif kind == "table":
            rows = [[cell for cell in row] for row in (block.get("rows") or [])
                    if any(cell.strip() for cell in row)]
            if rows:
                width = max(len(row) for row in rows)
                rows = [row + [""] * (width - len(row)) for row in rows]
                table = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * width]
                table += ["| " + " | ".join(row) + " |" for row in rows[1:]]
                emit("table", "\n".join(table))
        elif kind == "image":
            if block["imgs"]:
                placeholder = f"@@IMG{len(img_refs)}@@"
                img_refs.append((placeholder, block["imgs"][0]))
                emit("block", placeholder)
        elif kind == "file":
            name = text.split("\n")[0].strip()
            if name:
                emit("block", "> [附件] " + name)
        elif text.strip():
            emit("block", text.strip())

    md = "".join(parts).strip() + "\n"
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md, img_refs


async def download_images(ctx, refs, out_path, referer):
    if not refs:
        return 0
    stem = os.path.splitext(os.path.basename(out_path))[0]
    img_dir = os.path.join(os.path.dirname(out_path), "images", stem)
    os.makedirs(img_dir, exist_ok=True)
    saved = 0
    for index, (placeholder, url) in enumerate(refs):
        try:
            response = await ctx.request.get(
                url, headers={"Referer": referer}, timeout=30000)
            if response.status != 200:
                print(f"图片 {index} 失败：HTTP {response.status}", file=sys.stderr)
                continue
            content_type = response.headers.get("content-type", "") or ""
            ext = (".png" if "png" in content_type else
                   ".jpg" if ("jpeg" in content_type or "jpg" in content_type) else
                   ".gif" if "gif" in content_type else ".webp")
            name = f"img{index:03d}{ext}"
            with open(os.path.join(img_dir, name), "wb") as handle:
                handle.write(await response.body())
            with open(out_path, encoding="utf-8") as handle:
                text = handle.read()
            with open(out_path, "w", encoding="utf-8") as handle:
                handle.write(text.replace(
                    placeholder, f"![](images/{stem}/{name})"))
            saved += 1
        except Exception as exc:  # 图片失败不影响正文
            print(f"图片 {index} 失败：{str(exc)[:100]}", file=sys.stderr)
    return saved


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("out")
    parser.add_argument("--cdp", default=CDP_DEFAULT)
    parser.add_argument("--step", type=float, default=0.65,
                        help="每次滚动占视口高度的比例，越小越稳但越慢")
    parser.add_argument("--wait", type=int, default=420, help="每步等待毫秒，过快会漏块")
    parser.add_argument("--initial-wait", type=int, default=6500)
    parser.add_argument("--referer", default=None, help="图片请求 Referer，默认取文档站点")
    parser.add_argument("--no-images", action="store_true")
    args = parser.parse_args()

    referer = args.referer or site_of(args.url)
    pw, browser, ctx = await connect(args.cdp)
    page = None
    try:
        page = await open_doc(ctx, args.url, args.initial_wait)
        blocks, order = await collect(page, args.step, args.wait)
        if not order:
            raise RuntimeError("没有读到任何块：文档未加载、无权限或 URL 不是文档页")
        md, refs = to_md(blocks, order)
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(md)
        saved = 0 if args.no_images else await download_images(ctx, refs, args.out, referer)
        print(f"blocks={len(order)} chars={len(md)} images={saved}/{len(refs)}")
    finally:
        if page:
            await page.close()
        await pw.stop()


if __name__ == "__main__":
    asyncio.run(main())
