"""发现飞书文档中的文件块 token，或妙记（Minutes）视频的预览 token。

飞书文件块的下载地址不直接出现在页面里，需要点击文件块，页面请求
/space/api/box/file/info 后才拿到 file_token 与 data_version。妙记页面则
在播放器初始化时请求带 mount_point=minutes 的预览地址。

用法：
    python feishu_discover.py doc <文档URL> --out tokens.json
    python feishu_discover.py minutes <妙记URL> [更多URL ...] --out minutes.json
"""
import argparse
import asyncio
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from feishu_cdp import (CDP_DEFAULT, collect_file_blocks, connect, ensure_mounted,
                        open_doc)

MINUTES_RE = re.compile(
    r"download/preview/([A-Za-z0-9]{20,})\?[^ ]*mount_point=minutes")


def write_json(path, value):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


async def discover_doc(ctx, url, click=True, wait_ms=2500):
    page = await open_doc(ctx, url)
    try:
        blocks = await collect_file_blocks(page)
        print(f"文件块 {len(blocks)} 个")
        if not click:
            return blocks

        state = {"record": None, "token": None, "version": None, "previews": None}
        tasks = set()

        async def on_response(response):
            if "/space/api/box/file/info" not in response.url or not state["record"]:
                return
            try:
                post = json.loads(response.request.post_data or "{}")
            except Exception:
                return
            token = post.get("file_token")
            if not token:
                return
            state["token"] = token
            try:
                body = json.loads(await response.text())
                data = body.get("data") or {}
                state["token"] = data.get("file_token") or token
                state["version"] = data.get("data_version") or data.get("version")
                state["previews"] = (data.get("available_preview_types")
                                     or data.get("available_preview_type"))
            except Exception:
                pass

        def handler(response):
            tasks.add(asyncio.create_task(on_response(response)))

        page.on("response", handler)
        for block in blocks:
            record = block["record_id"]
            state.update(record=record, token=None, version=None, previews=None)
            if not await ensure_mounted(page, record):
                print(f"  未挂载：{block['name'][:60]}")
                block.update(file_token=None, data_version=None)
                continue
            selector = f'.docx-file-block[data-record-id="{record}"]'
            try:
                locator = page.locator(selector).first
                await locator.scroll_into_view_if_needed(timeout=6000)
                await page.wait_for_timeout(300)
                before = set(ctx.pages)
                await locator.click(force=True, timeout=6000)
                await page.wait_for_timeout(wait_ms)
                for extra in [pg for pg in ctx.pages if pg not in before]:
                    await extra.close()
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(600)
            except Exception as exc:
                print(f"  点击失败：{block['name'][:60]} {str(exc)[:60]}")
            block["file_token"] = state["token"]
            block["data_version"] = state["version"]
            block["available_previews"] = state["previews"]
            print(f"  {block['name'][:60]} -> {state['token']}")
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        page.remove_listener("response", handler)
        return blocks
    finally:
        await page.close()


async def discover_minutes(ctx, urls):
    results = []
    for url in urls:
        page = await ctx.new_page()
        found = {"url": url, "token": None, "title": None}
        found["minutes_id"] = url.rstrip("/").rsplit("/", 1)[-1]

        def on_request(request, entry=found):
            if entry["token"]:
                return
            match = MINUTES_RE.search(request.url)
            if match:
                entry["token"] = match.group(1)

        page.on("request", on_request)
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=45000)
            await page.wait_for_timeout(5000)
            if not found["token"]:
                for selector in ("video", "[class*=player]"):
                    locator = page.locator(selector).first
                    if await locator.count():
                        try:
                            await locator.click(force=True, timeout=2000)
                            break
                        except Exception:
                            pass
                await page.wait_for_timeout(5000)
            try:
                found["title"] = (await page.title())[:120]
            except Exception:
                pass
        except Exception as exc:
            found["error"] = str(exc)[:120]
        results.append(found)
        print(f"{found['minutes_id']} -> {found['token']}")
        await page.close()
    return results


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["doc", "minutes"])
    parser.add_argument("urls", nargs="+")
    parser.add_argument("--out", required=True)
    parser.add_argument("--cdp", default=CDP_DEFAULT)
    parser.add_argument("--no-click", action="store_true",
                        help="只枚举文件块，不点击抓取 token")
    parser.add_argument("--wait", type=int, default=2500,
                        help="点击文件块后等待文件信息请求的毫秒数")
    args = parser.parse_args()

    pw, browser, ctx = await connect(args.cdp)
    try:
        if args.mode == "doc":
            if len(args.urls) != 1:
                parser.error("doc 模式只接受一个文档 URL")
            result = await discover_doc(ctx, args.urls[0], not args.no_click, args.wait)
        else:
            result = await discover_minutes(ctx, args.urls)
        write_json(args.out, result)
        print(f"已写入 {args.out}")
    finally:
        await pw.stop()


if __name__ == "__main__":
    asyncio.run(main())
