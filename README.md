# YL 工具箱

本地版本 **3.34.0**，共 **57 个 Skill**。整套安装，内部模块化，按任务加载。日常使用与同版本发行包共用一套通用核心；个人配置独立留在本地，升级不会覆盖。此版本汇集知识管理、自媒体创作与复盘、办公与管理，以及完整安装更新流程。远端下载附件以 GitHub Releases 当前发布的版本为准。

## 能做什么

| 板块 | 入口 | 能力 |
|---|---|---|
| 知识管理 | `yl-knowledge` | 建库、来源同步、本地接入、归档去重、原子/表达、思想树、检索、Obsidian、复盘回流、验收 |
| 自媒体 | `yl-media` | 写作、朋友圈文案与配图、数字分身剧情短视频、课程与演示长视频、长视频切片、口播/访谈、长稿逻辑重构、横竖屏字幕标题版式和重点图解、爆款同稿多拍混剪、封面、工作场景系列海报、成片母带归档、抖音与视频号发布、小红书发布准备、视频号/公众号复盘、成交资料更新、对标博主文案跟踪，以及X热点选题与YouTube详细总结 |
| 办公与管理 | `yl-ppt`、`yl-course-summary`、`yl-anti-entropy`、`yl-c-drive-cleanup`、`yl-openai-api-credits` | PPT 规划、制作与迭代，长视频总结（课程、访谈等）与 MD/PDF，磁盘膨胀排查、唯一文件、映射、归档与工程清场，C 盘缓存、更新残留与重复备份清理，以及用 OpenAI API 赠额运行模型任务 |
| 安装更新 | `yl-skill-sync`、`yl-skill-maintainer`、[`yl-multi-end-update`](yl-multi-end-update/SKILL.md) | 整包安装/升级、校验、其他宿主共享映射，技能方法维护，以及 GitHub、客户端、工作台的多端更新 |

四大板块包含知识管理 14 项、自媒体 34 项、办公与管理 5 项、安装与更新 3 项，另有总入口 1 项，共 57 个 Skill。写作与视频通过 `yl-media` 统一进入，不再作为平级板块。

单条口播可组合[口播基础剪辑](yl-remotion-talking-head-editor/SKILL.md)、[长视频文案逻辑重构](yl-long-video-script-structure/SKILL.md)、[字幕标题版式](yl-video-text-layout/SKILL.md)与[重点图解](yl-video-emphasis-graphics/SKILL.md)。后两项都可独立处理横屏或竖屏成片。

超长素材需重组为不同主题、不同论证线的多个短视频时，使用 `yl-long-video-multi-topic-editor`：全文分题、低重叠素材分配、详细脚本、逐字精剪、多轮意见、批次版本及未增强/增强双版本交付；普通切片继续使用 `yl-remotion-video-slicer`。

知识管理是 1 个分类入口＋13 个功能成员。用户说“同步/导入”默认走到蒸馏、去重、表达、体系与检查，不必另说“蒸馏”。只有数据改变不重复提炼正文。语义判断由 Agent 完成，脚本不冒充理解；缺原文、工具或核验时明确报告部分完成。

原文检索使用全文匹配＋免费本地中文语义模型，返回完整原段与出处，包括未形成原子的内容。模型、数据库、来源清单和个人语料保存在核心外，依赖安装和模型下载需明确授权；不默认上传正文或调用收费接口。配置与验证见 [检索说明](yl-knowledge-search/references/retrieval.md)。

[项目案例](yl-project-cases/SKILL.md)支持沿稳定 ID 归档和修订，按任务、标签、用途和正文查找，并核对可回溯的本地证据。

核心知识服务副本增量同步使用 `yl-knowledge-cloud-sync`；安装者授权范围与私有配置决定同步内容，不默认上传个人资料。

## 安装与升级

从 [GitHub Releases](https://github.com/LeoAI1988/yl-skills/releases/latest) 取得整个 ZIP 和 SHA-256，核对版本和校验值后安全解压。源码、发行包与本地安装分别标记版本；以实际下载附件为准。

Python 3.10+，从完整发行目录执行：

抖音和小红书工作台另需 Python 3.11+。浏览器、Codex CLI、FFmpeg 等按实际使用的成员配置，不随整包安装自动启用。

```text
python -B install.py --target /your-agent/skills --dry-run
python -B install.py --target /your-agent/skills
python -B install.py --target /your-agent/skills --upgrade
```

首次冲突、未登记旧入口、被私改的核心会拒绝覆盖。迁移旧版先比对能力、保存个人设置及恢复副本；正常升级只替换登记的未改核心。退出的成员移到恢复目录，不永久删除。

其他 Agent 不重复安装，映射到主安装（常用为 Codex）：

```text
python -B yl-skill-sync/scripts/sync.py map --target /codex/skills --map-target /workbuddy/skills --dry-run
python -B yl-skill-sync/scripts/sync.py map --target /codex/skills --map-target /workbuddy/skills
python -B yl-skill-sync/scripts/sync.py status --target /codex/skills --map-target /workbuddy/skills
```

Windows 用 Junction，其余系统用符号链接。维护者可使用根安装器 `--link` 将主安装指向长期核心目录；不能指向临时解压位置。已链接成员跟随主安装的同一份文件更新；新增成员仍需再次运行 map，不能只靠旧链接自动发现。安装后刷新客户端技能列表或新建任务核对真实调用。

安装成员支持显式 HTTPS ZIP＋独立 SHA-256 下载、持久缓存和安全解包，再使用随自身审核的安装器；没有后台自动更新。不会自动安装第三方软件、转写模型或开通账号。

## 个人配置

定位：命令 `--profile` → `YL_PROFILE` → `~/.config/yl-toolbox/profile.json`。详情见 [配置约定](yl-toolbox/references/profile.md)。个人路径、来源库名、工具位置、排除材料、领域和表达偏好在这里；凭据使用安全存储/环境变量。

首次建库明确选择沿用现有结构或新建推荐结构。Get 有只读连接器；Notion、飞书等使用宿主已授权接口或导出文件，不能把预留适配当已验证原生同步。没有 Obsidian，Markdown 知识库仍可使用。

统一流程、蒸馏质量和排名属于核心方法，不放个人开关。视频评分：完播率百分位35%＋平均播放时长百分位20%＋万播放涨粉百分位10%＋涨粉数百分位25%＋三秒完播率百分位10%；五项均为组内百分位，分数上限100。详见 [评分约定](yl-media/references/ranking.md)。

## 使用

- “用 OpenAI 的 API 赠额跑这项任务。”已有可用赠额时，直接在官方 Playground 执行。也可以单独查询余额或首次关联接收组织。[OpenAI API 赠额](yl-openai-api-credits/SKILL.md)
- “把实践经验更新进技能，并清理多轮修改留下的重复和冲突”：使用 `yl-skill-maintainer`，也可单独检查或优化现有技能，按目标梳理规则和依赖并验证执行结果。
- “用我的原话和最新形象做一条双人剧情视频”：`yl-ai-dialogue-video`，先定观众、问答与场景，锁定人物分段生成，再本地调速、保留换人停顿、同步字幕并制作原帧封面；平台权益现场核查。
- “把这篇文章写成约300字朋友圈，再配张图”：`yl-wechat-moments`，保留原话与一条完整论述，按需生成配图；认可后只改点名文字或画面元素。
- “用防熵增排查电脑为什么越来越满，合理清理指定范围”：`yl-anti-entropy`，可独立扫描磁盘/目录、完整哈希排重、保留唯一原件与确认成果；按授权归档清理，日常产出/发布不额外备份，分类入口只放映射。
- “把这三个笔记库同步到本地”：完整处理新增/修订本人语料。
- “帮我建立本地知识库”：提供沿用/新建选择并创建可读结构。
- “从我的知识库找相关观点”：只读检索并回读原文。
- “复盘视频号和公众号”：采集、分析、作品/选题回流、新文稿蒸馏。
- “建立抖音发布工作台，按首末时刻安排成片”：`yl-douyin-publisher`，多文件夹选片、双列拖动、视频与封面预览、模型选择及授权后的发布核验。
- “把工作台开发陪跑做成分行业海报并续号”：`yl-media → yl-work-scenario-posters`，沿用确认母版，逐期检查一个工作问题、前后对比、课程权益及商品码。
- “把这些成片按时刻表发到视频号”：`yl-channels-publisher`，核对账号、自定义封面、标题、商品、位置与定时结果。
- “建立小红书视频发布工作台”：`yl-xiaohongshu-publisher`，标题 20 单位、正文连话题 1000 单位保守预检，最多 10 个话题；逐篇辅助准备，用户在平台最终提交。安装和本地排期不授权上传，不提供规避风控或无人值守代发。
- “用这份逐字稿做 PPT，风格参考上一节”：进入 `yl-ppt`，按要求先出逐页方案或直接制作。
- “把课程每小节总结成学员实操教程，导出 MD 和 PDF”：办公与管理板块“长视频总结” `yl-course-summary`，也适用于访谈、讲座和分享；复用完整转录，写清观点、步骤、金句和流程，提供分节文件、阅读目录及合集。
- “按批注修改两版 PPT”：保留最新手调，按版本差异矩阵修改和核验。
- “视频改完按规则归档，不接开拍”：`yl-media → yl-video → yl-video-archive`，核验最终成片、封面、完整审查稿和母带，再清理已授权的本批过程文件。
- “课程或带演示画面的长视频按章节轻剪，示例播放声不要突然变大”：`yl-media → yl-video → yl-course-video-editor`，保留教学过程，字幕与音画共用冻结映射，播放声单独平衡。
- “长视频切成多条独立短片，用Remotion，先剪后加标题，原片已有字幕”：`yl-media → yl-video → yl-remotion-video-slicer`，源内强开头、独立论述、二维码遮盖及逐条导出；不重复叠加字幕。
- “用我的口述稿写公众号”：在本人原稿上修补，按需检索原子和表达。
- “用 yl-x-topic-research 查我的X近24小时短视频选题，配截图”：核验原帖时间、热度与真实截图，交付本地Markdown。需要宿主提供搜索/页面读取与截图能力，不捆绑账号登录。
- “按对标博主名单，把抖音和小红书窗口内高互动文案按人归档”：`yl-media → yl-blogger-copy-track`，只读公开作品页，按人追加 Markdown 和真实截图。名单与输出目录在个人配置；不启动发布、视频号后台复盘或 X 选题。
- “用 yl-youtube-deep-summary 总结这个YouTube访谈，保留细节和原话”：读取完整字幕或匹配的公开转录，逐字回源，明确原音未核范围；工具缺失或文本不完整时报告缺口。

写作风格不是冒充作者，真实原话与本人事实优先。双模式封面保留黑底白字和半透明选择；个人头像由本地配置提供，不随包分发。

## 维护与许可

[维护流程](MAINTAINING.md)、[架构说明](PRD.md)、[当前成员目录](yl-toolbox/references/catalog.json)。旧来源快照是方法出处/历史比较，不是继续调用散装版的入口。

当前整包采用 MIT、Apache-2.0、CC BY 4.0 与 CC BY-SA 4.0 等文件级许可。3.17.0 替换旧版 DBS 摘编，保留历史署名和许可记录。商业分发须履行对应署名、许可文本及同方式共享条件，契诃夫材料可按这些条件随商业产品分发，接收者须能行使原许可授予的复制、修改及再分发权利。具体范围见 [第三方声明](THIRD_PARTY_NOTICES.md) 及各成员 LICENSE/NOTICE。用户创作物按其实际内容来源判断权利。

分享整个 `yl-toolbox-cluster.zip`，不要分拆散装成员。公开仓库 [LeoAI1988/yl-skills](https://github.com/LeoAI1988/yl-skills)，本地构建不自动推送或发布。v3.14.1 当前提供黑金版与彩色信息图版宣传海报（42 项），可交给智能体按图中说明整包安装：

![YL Skill 集群 v3.14.1 彩色清晰版](YL-Skill集群_v3.14.1_42项_彩色清晰版.png)

![YL Skill 集群 v3.14.1 黑金版](YL-Skill集群_v3.14.1_42项_智能体安装版.png)

历史版本：![YL Skill 集群 v3.7.14（34 项）](YL-Skill集群_v3.7.14_34项_智能体安装版.png)

## 数据驱动口播写作

`yl-data-driven-copy` 支持从本人成交母稿持续续写，以及把新灵感、新闻或外部文章与本人知识表达资产融合。每次读取最新本地复盘与成交证据，保留账号、原稿版本和窗口，登记生成历史并承接发布反馈。该成员独立维护写作方法，个人数据及配置存放在核心外。

## 真实案例整理成文章

`yl-case-to-article` 从已完成项目、操作记录、无稿口播和成果数据中恢复完整过程，组织痛点、目的、关键步骤、前后对照、用法与使用场景，支持公众号文章和 GitHub 案例介绍。已有项目上下文直接复用，作者原话与手改优先，数据和截图逐项对应。

调用示例：“把这个项目整理成案例文章，查已有过程记录，附前后对照和真实数据，讲清别人怎样使用。”
