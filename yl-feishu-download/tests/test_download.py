"""不联网的单元检查：地址拼接、路径清洗、cookie 过滤。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))

from feishu_cdp import cookie_dict, infer_stream_host, site_of
from feishu_download import build_url, safe_path


def test_site_and_host():
    assert site_of("https://demo.feishu.cn/wiki/abc?from=x") == "https://demo.feishu.cn/"
    assert infer_stream_host("https://demo.feishu.cn/") == "internal-api-drive-stream.feishu.cn"
    assert infer_stream_host("https://demo.larksuite.com/") == "internal-api-drive-stream.larksuite.com"


def test_urls():
    host = "internal-api-drive-stream.feishu.cn"
    pdf = build_url({"kind": "pdf", "token": "T", "version": "9"}, host, "1080p")
    assert pdf.endswith("/preview/T?preview_type=16&version=9&mount_point=docx_file")
    video = build_url({"kind": "video", "token": "T"}, host, "720p")
    assert video.endswith("/video/T/?quality=720p")
    minutes = build_url({"kind": "minutes", "token": "T"}, host, "1080p")
    assert minutes.endswith("/preview/T?preview_type=16&mount_point=minutes")


def test_safe_path_keeps_dirs_and_blocks_escape():
    assert safe_path("01_资料/a:b.pdf") == os.path.join("01_资料", "a b.pdf")
    assert safe_path("../../etc/passwd") == os.path.join("etc", "passwd")
    assert safe_path("dir/sub/file.mp4") == os.path.join("dir", "sub", "file.mp4")


def test_cookie_filter():
    cookies = [
        {"name": "a", "value": "1", "domain": ".feishu.cn"},
        {"name": "b", "value": "2", "domain": ".other.com"},
        {"name": "c", "value": "3", "domain": ".larksuite.com"},
    ]
    assert cookie_dict(cookies) == {"a": "1", "c": "3"}


if __name__ == "__main__":
    test_site_and_host()
    test_urls()
    test_safe_path_keeps_dirs_and_blocks_escape()
    test_cookie_filter()
    print("ok")
