---
name: yl-write-impact-wechat
description: Use when drafting, revising, or packaging Chinese WeChat Official Account opinion, trend, or marketing articles from recordings, transcripts, notes, or the author's prior writing, especially when the user asks to preserve original phrases, remove generic AI prose, strengthen rapid-fire rhythm, create a high-impact opening, or use a 暴击风格.
---

# 暴击风格公众号写作

## 共同写作约束（每次必读）

遵循 [写作公共约束](references/writing-foundation.md) 的原话与来源边界，以及 [统一协作协议](../yl-writing/references/collaboration.md) 的执笔、检索与原稿保存机制。审稿意见在正文外，不自动改写执笔者原文；本人表达和当前任务优先。


公开版保留高冲击判断、事实推进和作者原话的方法。用户也可能将这一方向称为“咪蒙风格”；这里提供高层叙事机制，不复制具体作者的身份、签名或独特受保护表达。

运行要求：Node.js 18 或更新版本，仅使用内置模块。先读取 [SOURCE.md](SOURCE.md) 了解来源与许可范围。用户稿件、CTA 文件、图像和生成结果放在安装者自己的项目中，不写入 Skill 目录。图片生成和笔记连接器是可选能力；没有这些工具仍可完成正文与本地 HTML。

## 核心合同

把作者的真实语言组织成有冲击力的文章，不把作者改造成“标准 AI 文案作者”。

“有冲击力”不等于短视频口号密集轰炸。公众号要保留原稿能传播的核心判断，同时把措辞、事件交代和留白提升到长文阅读需要的层次。

## 安装者表达校准

- 用户交回手调稿时，先与上一版逐处对照，学习修改的功能；不要把明显笔误或单篇题材词固化。
- 开头可以前置最高能量判断，但紧接着必须讲清事件。不要写“我昨天发过视频”“上一篇文章”“播放量多少”等幕后元叙述。
- 科技产品稿优先按“发生什么 → 新东西是什么 → 与主流有何不同 → 第一性原理 → 人话解释 → 动作背后的意义”推进，不把顺序机械变成六个小标题。
- 技术解释到普通人能懂原理和差异就停。把剩余篇幅留给组织力量、生态和局面。
- 历史暗示、商业案例和典故融在同一条主线上，点到为止；不逐项对标，不把寓意解释干。
- 不替读者说“谁是脊梁”或“让人后背发凉”。用事实、力量对比和停顿形成共鸣。
- 少分节，一气呵成；只有进入安装教程等阅读任务切换时才使用小标题。
- 篇幅服从当次任务与相关认可作品，不设统一1800/2000字门槛。

交付必须分两阶段：

1. **阶段A：文字定稿。** 只创建和维护一份正文 Markdown。
2. **阶段B：完整包装。** 用户确认文字或明确要求一并包装时，锁定当前文本，制作独立封面、所需配图和排版 HTML。要求存入草稿箱时接着完成微信写入与回读。

违反阶段门槛，就是违反本 Skill。赶时间、节省步骤、用户最终肯定会同意，都不是提前做图或 HTML 的理由。

## 阶段A：只做文字 Markdown

1. 从任务中提取主题、读者、篇幅、核心判断、必须保留内容、禁用内容和结尾。
2. 素材来自 Get笔记时，使用安装者已配置并授权的笔记连接器，或读取安装者导出的原始 Markdown/逐字稿。搜索后读取笔记详情；Get笔记录音以 `data.note.audio.original` 为第一证据，不用摘要代替逐字稿。没有连接器时使用导出文件，不要求安装未列明的私人 Skill。
3. 阅读 [references/sourcing-and-claims.md](references/sourcing-and-claims.md)，保留实际采用来源的归属与定位；工具回执可以复用。
4. 阅读 [references/style-contract.md](references/style-contract.md)，由执笔者根据完整素材和作者定调组织正文，不要求执行端预制段落框架。
5. 输出或保存唯一一份 `.md`。不加入 Markdown 图片、不调用图片工具、不创建或更新 HTML。
6. 结尾使用安装者本轮提供或确认的署名与 CTA。未提供时自然收束，不添加原作者的固定结尾、赠品入口或联系方式。需要逐字校验结尾时，把确认的结尾单独保存到项目里的 `CTA.txt`，给校验器和 HTML 构建器追加 `--cta-file CTA.txt`。

7. 执行文字校验：

   ```powershell
   node scripts/validate-wechat-article.mjs --phase text --md ARTICLE.md
   ```

   当次任务明确字数上限时，文字和成品校验均追加 `--max-chars 数字`。核对具体问题，正文修改由作者或原执笔者完成并另存版本，不因风格候选强制改稿。
8. 按本次授权衔接包装。用户交来定稿并要求排版或入草稿箱时，直接使用该版本。仍在讨论文字、只要求记录意见时，等作者明确要求再改。

## 阶段B：定稿后完整包装

先阅读 [references/staged-delivery.md](references/staged-delivery.md)，然后：

1. 冻结已确认正文；只从这一份 Markdown 派生其他交付物。
2. 封面涉及真实人物时，优先寻找有公开来源的真人照片并记录原始链接；只做裁切、色调、明暗、背景和标题排版，不伪造人物、篡改面部或用AI生成图冒充真人照片。需要生成或编辑位图时，使用当前环境已提供的图片工具；没有工具时交付可复用设计规格并如实说明图片状态，不假装已生成图片。
3. 给需要视觉解释的原段配资料图、数据图或原创示意图。按本次和个人规则选择图源；概念对照图分别画清两侧的对象、关系和变化。整篇无此需要时可只配独立封面。
4. 将正文配图按阅读顺序加入 Markdown，独立封面通过参数传入，生成离线 HTML：

   ```powershell
   node scripts/build-wechat-html.mjs --input ARTICLE.md --output ARTICLE.html --cover assets/cover.png
   ```

5. 执行成品校验：

   ```powershell
   node scripts/validate-wechat-article.mjs --phase package --md ARTICLE.md --html ARTICLE.html --cover assets/cover.png
   ```

6. 检查封面下载、标题和正文各自的复制范围。用户要求入草稿时，按[微信草稿写入与回读](references/official-account-draft.md)逐篇继续。区分本地校验、接口回读和微信编辑器目视检查。

默认排版合同：

- 二级小标题使用约22px、900字重；三级小标题也必须明显加粗；
- 提供 `--cta-file` 时，匹配末尾 CTA 段落并使用红色、加粗，与上文额外拉开约一行；未提供时保留普通段落样式；
- 这些样式必须进入复制到公众号的内联HTML，不能只存在于预览页CSS。

## 快速验收

| 维度 | 通过标准 |
|---|---|
| 原话 | 有辨识度的口语、动作和比喻仍然属于作者 |
| 标题 | 核心事件/对象＋明确判断，必要时带读者后果 |
| 开头 | 尽早让读者理解具体对象、判断及继续读的理由 |
| 节奏 | 信息与情绪随内容推进，长短句与停顿有作用 |
| 结构 | 按本题材料形成完整论述，不强制科技稿顺序或行动尾句 |
| 主张 | 事实、亲历、判断、营销口径和第三方信息已分层 |
| 交付 | 未定稿只有 Markdown；定稿后各版本从同一母版派生 |

## 红线自检

发现以下实际问题时，记录在正文外并交给作者或原执笔者处理：

- 先按摘要写完，再找原话装饰。
- 用工整排比、抽象总结覆盖作者口语。
- 静默删除用户明确要求保留的营销判断。
- 用户还在改文字，却提前生成图片或 HTML。
- 为了“像暴击文”而编造数字、经历、对白或心理活动。
- 把另一篇文章的视觉模板机械套到本篇。
