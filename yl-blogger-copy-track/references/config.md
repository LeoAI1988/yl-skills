# 配置约定

本成员的看板名单、输出目录、时区、平台和官方主页 URL 都走安装者个人配置或当前任务，不写入通用核心。

## 读取顺序

1. 当前任务明确给出的窗口、平台、输出目录和名单。
2. 个人配置里指向的外置文件（建议由 `yl-toolbox` 个人 profile 中的配置指针给出，例如 `research.blogger_copy_track.config_file`）。
3. 空白模板见 [config.example.json](config.example.json)。没有配置仍可凭本次任务执行；不要猜测作者机器上的路径或账号。

凭证、登录态和浏览器会话由宿主已授权环境提供，不把密码、cookie 或密钥写进本 Skill 或配置模板。

## 字段说明

| 字段 | 含义 |
| --- | --- |
| timezone | 用户时区。发布时间和扫描窗口按此时区记录；未配置则使用当前任务或宿主用户时区，并在扫描记录里写明。 |
| output_dir | 文案归档根目录。其下按人建子文件夹。 |
| platforms | 默认 `douyin` 与 `xiaohongshu`。视频号或其他平台仅在本配置或用户明确要求时才增加。 |
| first_scan_window_days | 首轮默认回溯天数，未配置时按 14 天（近两周，含首尾）。 |
| watchlist_file | 可选的外置名单文件路径；与 `watchlist` 同时存在时，当前任务优先，其次本对象，再读该文件。 |
| watchlist[].watchlist_name | 看板原名，必须按原字使用，不能用形近字替换。 |
| watchlist[].folder_name | 可选。默认用已确认账号的页面展示名；看板名与展示名不同时在说明里注明对应关系。 |
| accounts | 该人在各平台的主页。`status` 建议使用 `confirmed` / `probable` / `probable_uncertain` / `not_found`。URL 由安装者填写，模板不预填。 |

升级通用核心时不得覆盖这份外置配置。真实名单、私有路径和运行截图都放在 Skill 目录之外。
