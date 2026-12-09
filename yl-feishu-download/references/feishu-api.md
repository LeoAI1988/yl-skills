# 飞书接口与页面结构备忘

本文记录飞书文档下载时实际使用到的观察结论，接口属于前端内部接口，可能随版本变化。先以页面行为为准，再调整脚本。

## 页面结构

- 文档块：`div.block[data-block-id][data-block-type]`，文字、标题、列表、代码块、表格、图片、文件都是块。
- 文件块：`.docx-file-block[data-record-id]`，`data-record-id` 用于点击，`file_token` 不在 DOM 里。
- 滚动容器：最大的可滚动元素（`scrollHeight - clientHeight > 0` 且 `clientHeight > 200`）。块在视口外会被卸载，因此必须逐屏收集，不能一次读取整页。
- 代码块行：`.editor-kit-code-block .ace-line`；标签行（“代码块/Plain Text/复制”等）需要剔除。
- 表格：`tr/td`，单元格正文在内部的 `[data-block-type=text]` 块中；表格离开视口后行数据会消失，应在首次出现时抓取。

## 文件信息

点击文件块后，页面请求：

```text
POST /space/api/box/file/info
body: {"file_token": "...", ...}
```

响应中可取得：

- `data.file_token`
- `data.data_version`（预览地址需要）
- `data.available_preview_types`（是否有可用预览）

## 下载与预览端点

域名为 `internal-api-drive-stream.feishu.cn`（Lark 国际版为 larksuite.com）：

```text
# 普通下载（页面禁用下载时返回 403）
/space/api/box/stream/download/all/{token}

# 预览流：PDF 等附件通常可读，返回原始字节
/space/api/box/stream/download/preview/{token}?preview_type=16&version={version}&mount_point=docx_file

# 视频文件块，支持 Range 和质量参数
/space/api/box/stream/download/video/{token}/?quality=1080p

# 妙记视频预览
/space/api/box/stream/download/preview/{token}?preview_type=16&mount_point=minutes
```

请求需要携带浏览器会话 cookie，并带同租户 `Referer`（例如 `https://<租户>.feishu.cn/`）。只带 referer 不带 cookie 通常会 401/403。

## 权限边界

- “下载按钮禁用”不等于不可读：`all` 端点 403，但 `preview` 往往仍可用；视频文件块用 `video` 端点。
- 压缩包一般没有预览流；`preview_type=13` 只返回文件树 JSON，内部文件下载端点可能 404。
- HTML 附件若无 `available_preview_types`，通常无法通过接口取回。
- 妙记页面在播放器初始化时请求预览地址，可从网络请求中提取 token；若未自动播放，点击视频区域触发。
- 任何 403 都应视为当前账号权限不足，记录受限原因，不尝试绕过。

## 完整性

- 视频请求返回 `Content-Range: bytes 0-.../总长度`，可用于校验最终文件大小；`Accept-Ranges` 支持断点续传。
- 预览下载可能不返回总长度，此时以 HTTP 200 且无 `.part` 残留作为完成判据。
- 大文件按 256KB 分块写入；异常中断后保留 `.part`，下次带 `Range` 续传。
