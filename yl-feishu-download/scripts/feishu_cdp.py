"""飞书页面自动化共享工具。

连接已登录的 Chrome（CDP），定位文档滚动容器，枚举文件块，滚动加载虚拟列表。
只读取用户当前会话有权查看的内容。
"""
import asyncio
import json
from urllib.parse import urlparse

from playwright.async_api import async_playwright

CDP_DEFAULT = "http://127.0.0.1:9222"

SCROLLER_JS = """() => {
  let best = null, bh = 0;
  document.querySelectorAll('*').forEach(el => {
    const d = el.scrollHeight - el.clientHeight;
    if (d > bh && el.clientHeight > 200) { bh = d; best = el; }
  });
  if (!best) return {sh: 0, ch: 1, top: 0};
  return {sh: best.scrollHeight, ch: best.clientHeight, top: best.scrollTop};
}"""

FILE_BLOCKS_JS = """() => Array.from(document.querySelectorAll('.docx-file-block[data-record-id]')).map(e => ({
  name: (e.innerText || '').trim().split('\\n')[0].slice(0, 160),
  record_id: e.getAttribute('data-record-id'),
  block_id: e.getAttribute('data-block-id')
}))"""

SCROLL_STEP_JS = """(ratio) => {
  let best = null, bh = 0;
  document.querySelectorAll('*').forEach(el => {
    const d = el.scrollHeight - el.clientHeight;
    if (d > bh && el.clientHeight > 200) { bh = d; best = el; }
  });
  if (!best) return {top: -1, atBottom: true};
  const atBottom = best.scrollTop + best.clientHeight >= best.scrollHeight - 12;
  best.scrollTop += best.clientHeight * ratio;
  return {top: best.scrollTop, atBottom};
}"""

SCROLL_TOP_JS = """(top) => {
  let best = null, bh = 0;
  document.querySelectorAll('*').forEach(el => {
    const d = el.scrollHeight - el.clientHeight;
    if (d > bh && el.clientHeight > 200) { bh = d; best = el; }
  });
  if (best) best.scrollTop = top;
}"""


def site_of(url):
    """从文档 URL 推导站点根地址，用作下载请求的 Referer。"""
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        raise ValueError("需要完整的飞书文档 URL")
    return f"{parsed.scheme}://{parsed.netloc}/"


async def connect(cdp=CDP_DEFAULT):
    """返回 (playwright, browser, context)；调用方负责关闭 playwright。"""
    pw = await async_playwright().start()
    browser = await pw.chromium.connect_over_cdp(cdp)
    if not browser.contexts:
        raise RuntimeError("CDP 会话没有可用上下文，请先在该 Chrome 中登录飞书")
    return pw, browser, browser.contexts[0]


async def open_doc(ctx, url, wait_ms=6500):
    page = await ctx.new_page()
    await page.goto(url, wait_until="domcontentloaded", timeout=45000)
    await page.wait_for_timeout(wait_ms)
    if "accounts.feishu.cn" in page.url or "/login" in page.url:
        await page.close()
        raise RuntimeError("飞书未登录：请先在 CDP Chrome 窗口完成登录后重试")
    return page


async def scroll_metrics(page):
    return await page.evaluate(SCROLLER_JS)


async def collect_file_blocks(page, step=0.6, wait_ms=350, max_steps=300):
    """滚动整篇文档，收集出现过的文件块（按 record_id 去重）。"""
    seen = {}
    await page.keyboard.press("Control+Home")
    await page.wait_for_timeout(900)
    for _ in range(max_steps):
        for block in await page.evaluate(FILE_BLOCKS_JS):
            if block["record_id"]:
                seen.setdefault(block["record_id"], block)
        metrics = await scroll_metrics(page)
        if metrics["sh"] <= metrics["ch"]:
            break
        at_bottom = metrics["top"] + metrics["ch"] >= metrics["sh"] - 12
        if at_bottom:
            await page.wait_for_timeout(wait_ms)
            for block in await page.evaluate(FILE_BLOCKS_JS):
                if block["record_id"]:
                    seen.setdefault(block["record_id"], block)
            break
        await page.evaluate(
            "(ratio) => { let best=null,bh=0; document.querySelectorAll('*').forEach(el=>{"
            " const d=el.scrollHeight-el.clientHeight; if(d>bh&&el.clientHeight>200){bh=d;best=el;} });"
            " if(best) best.scrollTop += best.clientHeight*ratio; }",
            step,
        )
        await page.wait_for_timeout(wait_ms)
    return list(seen.values())


async def ensure_mounted(page, record_id, max_steps=220, step=0.55):
    """把目标文件块滚动到已渲染区域；虚拟列表会卸载视口外的块。

    直接操作滚动容器的 scrollTop，避免依赖鼠标位置或键盘焦点。
    """
    selector = f'.docx-file-block[data-record-id="{record_id}"]'
    mounted = "(sel) => !!document.querySelector(sel)"
    if await page.evaluate(mounted, selector):
        return True
    await page.evaluate(SCROLL_TOP_JS, 0)
    await page.wait_for_timeout(800)
    for _ in range(max_steps):
        if await page.evaluate(mounted, selector):
            return True
        state = await page.evaluate(SCROLL_STEP_JS, step)
        await page.wait_for_timeout(280)
        if state["atBottom"]:
            break
    return await page.evaluate(mounted, selector)


def cookie_dict(cookies):
    """把 Playwright cookie 列表转换为 requests 可用的 name=value 字典。"""
    result = {}
    for cookie in cookies:
        domain = cookie.get("domain", "")
        if "feishu.cn" in domain or "larksuite.com" in domain:
            result[cookie["name"]] = cookie["value"]
    return result


async def browser_cookies(cdp=CDP_DEFAULT):
    """连接 CDP，读取并返回飞书相关 cookie，然后关闭连接。"""
    pw, browser, ctx = await connect(cdp)
    try:
        return cookie_dict(await ctx.cookies())
    finally:
        await pw.stop()


def infer_stream_host(site):
    """飞书中国区可直连 internal-api-drive-stream.feishu.cn；Lark 国际版使用 larksuite.com。"""
    return ("internal-api-drive-stream.larksuite.com"
            if "larksuite.com" in site else
            "internal-api-drive-stream.feishu.cn")


def read_json(path):
    with open(path, encoding="utf-8-sig") as handle:
        return json.load(handle)
