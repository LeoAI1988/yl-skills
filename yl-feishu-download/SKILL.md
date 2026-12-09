---
name: yl-feishu-download
description: 从飞书知识库、文档和妙记批量下载视频、PDF、附件，并把在线文档重建为本地 Markdown（保留标题层级、表格、代码块和图片）。适用于整页资料归档、离线备份，以及页面提示“下载按钮禁用但可预览”的受限资料。
---

# 飞书资料下载与离线化

只处理当前账号有权查看的内容。下载范围、保存位置和是否对外分发以本次任务为准；不绕过租户权限，不尝试破解加密文件。

## 前置条件

1. 本机 Chrome 以调试端口启动并已登录飞书。推荐独立用户目录，避免影响日常浏览器：

   ```text
   chrome.exe --remote-debugging-port=9222 --user-data-dir=<临时目录>
   ```

   若 9222 已被占用，先在浏览器里确认同一账号已登录目标租户。

2. Python 环境安装 `playwright` 与 `requests`，无需 `playwright install`（脚本连接现有 Chrome，不启动自带 Chromium）：

   ```text
   pip install playwright requests
   ```

3. 脚本目录：`scripts/`。所有命令中的 URL、目录、token 均来自本次任务，不写死租户或个人路径。

## 工作流

### 1. 清点页面

打开资料目录页，逐屏记录条目：标题、类型（文档 / PDF / 视频 / 附件 / 妙记）、页面内链接。先形成清单再下载，避免漏项或重复。视频可能以两种形式存在：文档内嵌文件块，或独立“妙记”页面，二者 token 获取方式不同。

### 2. 文档转 Markdown

```text
python scripts/feishu_doc.py <文档URL> <输出.md> [--cdp http://127.0.0.1:9222]
```

- 飞书使用虚拟滚动，视口外的块会卸载。脚本默认每步滚动 0.65 个视口、等待 420ms；长文档偏慢但更完整。
- 表格和代码块在块可见时抓取；图片下载到与 Markdown 同级的 `images/<文件名>/`。
- 结果具有时序差异：同一文档两次抓取可能相差少量段落。重要文档可重复抓取，保留体积更大且结尾完整的版本，并抽查章节边界。
- 提取的是正文重建稿，不是飞书官方导出；格式细节以原页面为准。

### 3. 发现文件 token

```text
python scripts/feishu_discover.py doc <文档URL> --out tokens.json
python scripts/feishu_discover.py minutes <妙记URL> [更多URL ...] --out minutes.json
```

- `doc` 模式先枚举 `.docx-file-block`，再逐个点击以捕获 `/space/api/box/file/info`，得到 `file_token`、`data_version` 和可预览类型。虚拟列表会卸载块，脚本会自动滚回顶部重新定位；点击后打开的预览页会被关闭。
- `minutes` 模式打开妙记页并捕获播放器请求中的预览 token（`mount_point=minutes`）。
- 页面显示“下载按钮禁用”时，文件通常仍可通过预览流读取；若预览也返回 403，则记录为受限项，不反复尝试。
- 压缩包、HTML 等类型可能没有可用预览接口；接口返回 403/404 时按受限处理，并向用户说明。

### 4. 批量下载

按[任务清单示例](examples/jobs.example.json)编写 JSON，再执行：

```text
python scripts/feishu_download.py jobs.json --out <资料目录> --site https://<租户>.feishu.cn/
```

- `kind` 取 `pdf`、`video`、`minutes`、`url`；`path` 为相对保存路径，目录层级会保留。
- 使用浏览器会话 cookie；也可用 `--cookies-json` 提供导出的 cookie。
- 支持 `.part` 断点续传、Range 请求、按 `Content-Range` 校验总字节数；已存在文件默认跳过，`--force` 重下。
- 默认视频画质 `1080p`，可用 `--quality` 调整。
- 403 提示权限受限；尺寸不符会保留 `.part` 并报告，不把不完整文件改名成功。

### 5. 验收与清单

1. 逐项核对文件数、类型和大小；视频大小应与服务器返回的总字节数一致。
2. Markdown 抽查首尾与章节边界，确认不是中途截断；检查 `images/` 引用是否存在。
3. 更新资料清单：本地相对链接、时长或大小、来源 URL、受限原因。受限项单独列出，不用空文件占位。
4. 报告实际完成范围与未获取项，不把“接口失败”写成“页面没有”。

## 故障排查

| 现象 | 处理 |
| --- | --- |
| 页面跳到登录页 | 在 CDP Chrome 中手动登录后重试 |
| 没有读到块 / 文件块为 0 | 确认 URL 是文档页且已加载；增加 `--initial-wait` |
| 下载 403 | 预览权限也未开放；记录受限，不绕过 |
| 表格为空 | 表格块需在可见时抓取；放慢滚动、重跑 |
| 图片缺失 | 检查 Referer 是否与文档站点一致；`--referer` 可覆盖 |
| 文件大小对不上 | 保留 `.part` 续传，核对是否 Range 被忽略 |

端点与权限细节见 [飞书接口备忘](references/feishu-api.md)。
