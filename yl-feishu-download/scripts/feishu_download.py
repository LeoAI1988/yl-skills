"""按任务清单批量下载飞书文件，支持断点续传和字节校验。

任务清单是一个 JSON 文件，可写数组或 {"site": ..., "jobs": [...]}：
    [
      {"name": "资料.pdf", "kind": "pdf", "token": "xxx",
       "version": "123", "path": "01_资料/资料.pdf"},
      {"name": "回放.mp4", "kind": "video", "token": "xxx",
       "path": "02_回放/01.mp4"},
      {"name": "妙记.mp4", "kind": "minutes", "token": "xxx",
       "path": "02_回放/08.mp4"},
      {"name": "原始链接文件", "kind": "url", "url": "https://...", "path": "x.zip"}
    ]

kind 对应地址：
    pdf      /stream/download/preview/{token}?preview_type=16&version={version}&mount_point=docx_file
    video    /stream/download/video/{token}/?quality={quality}
    minutes  /stream/download/preview/{token}?preview_type=16&mount_point=minutes
    url      使用清单里给出的 url

用法：
    python feishu_download.py jobs.json --out <资料目录> --site https://<租户>.feishu.cn/
"""
import argparse
import asyncio
import json
import os
import re
import sys
import time

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from feishu_cdp import CDP_DEFAULT, browser_cookies, cookie_dict, infer_stream_host

INVALID = re.compile(r'[\\/:*?"<>|]')
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/157.0.0.0 Safari/537.36")


def build_url(job, stream_host, quality):
    kind = job.get("kind", "url")
    token = job.get("token")
    if kind == "url":
        if not job.get("url"):
            raise ValueError("kind=url 的任务缺少 url")
        return job["url"]
    if not token:
        raise ValueError(f"kind={kind} 的任务缺少 token")
    base = f"https://{stream_host}"
    if kind == "pdf":
        if not job.get("version"):
            raise ValueError("kind=pdf 的任务缺少 version")
        return (f"{base}/space/api/box/stream/download/preview/{token}"
                f"?preview_type=16&version={job['version']}&mount_point=docx_file")
    if kind == "video":
        return (f"{base}/space/api/box/stream/download/video/{token}/"
                f"?quality={quality}")
    if kind == "minutes":
        return (f"{base}/space/api/box/stream/download/preview/{token}"
                f"?preview_type=16&mount_point=minutes")
    raise ValueError(f"未知 kind：{kind}")


def safe_path(value):
    """逐段清洗相对路径，保留目录层级；拒绝绝对路径和 ..。"""
    if not value:
        raise ValueError("任务缺少 path/name")
    parts = re.split(r"[\\/]+", value)
    cleaned = []
    for part in parts:
        part = INVALID.sub(" ", part).strip()
        if part in ("", ".", ".."):
            continue
        cleaned.append(part)
    if not cleaned:
        raise ValueError("任务路径为空")
    return os.path.join(*cleaned)


def load_cookies_from_file(path):
    with open(path, encoding="utf-8-sig") as handle:
        data = json.load(handle)
    if isinstance(data, list):
        return cookie_dict(data)
    return {key: value for key, value in data.items() if isinstance(value, str)}


def download_one(job, session, out_dir, site, stream_host, quality,
                 retries=3, force=False):
    url = build_url(job, stream_host, quality)
    rel = safe_path(job.get("path") or job.get("name") or "")
    dest = os.path.join(out_dir, rel)
    os.makedirs(os.path.dirname(dest) or out_dir, exist_ok=True)
    if os.path.exists(dest) and not force:
        size = os.path.getsize(dest)
        if size > 0:
            print(f"[跳过] {rel} {size // 1048576} MB 已存在", flush=True)
            return True, size
    part = dest + ".part"

    for attempt in range(1, retries + 1):
        pos = os.path.getsize(part) if os.path.exists(part) else 0
        headers = {"Referer": site, "User-Agent": UA}
        if pos:
            headers["Range"] = f"bytes={pos}-"
        try:
            response = session.get(url, headers=headers, stream=True,
                                   timeout=120, allow_redirects=True)
            if response.status_code not in (200, 206):
                hint = ""
                if response.status_code == 403:
                    hint = "（预览/下载权限被禁用，确认当前账号可查看该文件）"
                print(f"[失败] {rel} HTTP {response.status_code}{hint}", flush=True)
                return False, 0
            total = pos
            content_range = response.headers.get("Content-Range")
            if content_range and "/" in content_range:
                total = int(content_range.rsplit("/", 1)[-1])
            elif response.headers.get("Content-Length"):
                total = pos + int(response.headers["Content-Length"])
            mode = "ab" if response.status_code == 206 else "wb"
            if mode == "wb":
                pos = 0
            done, last, started = pos, 0, time.time()
            with open(part, mode) as handle:
                for chunk in response.iter_content(256 * 1024):
                    if not chunk:
                        continue
                    handle.write(chunk)
                    done += len(chunk)
                    percent = done * 100 // total if total else 0
                    if percent >= last + 10:
                        last = percent
                        print(f"  {rel} {percent}% "
                              f"{done // 1048576}/{total // 1048576} MB", flush=True)
            final = os.path.getsize(part)
            if total and final != total:
                print(f"[不完整] {rel} {final}/{total} 字节，保留 .part 以便续传",
                      flush=True)
                continue
            os.replace(part, dest)
            print(f"[完成] {rel} {os.path.getsize(dest) // 1048576} MB "
                  f"{int(time.time() - started)}s", flush=True)
            return True, os.path.getsize(dest)
        except Exception as exc:
            print(f"[重试 {attempt}/{retries}] {rel} {str(exc)[:120]}", flush=True)
            time.sleep(2 * attempt)
    return False, 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("jobs")
    parser.add_argument("--out", required=True)
    parser.add_argument("--site", required=True,
                        help="飞书站点根地址，例如 https://<租户>.feishu.cn/")
    parser.add_argument("--cdp", default=CDP_DEFAULT)
    parser.add_argument("--cookies-json", default=None,
                        help="可选：Playwright 导出的 cookie 列表，或 name->value 字典")
    parser.add_argument("--stream-host", default=None,
                        help="默认按站点推导：internal-api-drive-stream.feishu.cn")
    parser.add_argument("--quality", default="1080p")
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--force", action="store_true", help="忽略已存在文件重新下载")
    args = parser.parse_args()

    with open(args.jobs, encoding="utf-8-sig") as handle:
        manifest = json.load(handle)
    if isinstance(manifest, dict):
        jobs = manifest.get("jobs") or []
        args.site = manifest.get("site") or args.site
        args.stream_host = manifest.get("stream_host") or args.stream_host
    else:
        jobs = manifest
    if not jobs:
        parser.error("任务清单为空")

    site = args.site if args.site.endswith("/") else args.site + "/"
    stream_host = args.stream_host or infer_stream_host(site)
    os.makedirs(args.out, exist_ok=True)

    cookies = (load_cookies_from_file(args.cookies_json)
               if args.cookies_json else asyncio.run(browser_cookies(args.cdp)))
    session = requests.Session()
    session.cookies.update(cookies)
    ok = fail = 0
    for job in jobs:
        try:
            success, _ = download_one(job, session, args.out, site, stream_host,
                                      args.quality, args.retries, args.force)
        except Exception as exc:
            print(f"[错误] {job.get('name') or job.get('path')} {exc}", flush=True)
            success = False
        ok += 1 if success else 0
        fail += 0 if success else 1
    print(f"全部结束 ok={ok} fail={fail}", flush=True)
    sys.exit(0 if fail == 0 else 2)


if __name__ == "__main__":
    main()
