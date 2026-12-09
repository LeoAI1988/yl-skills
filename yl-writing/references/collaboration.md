# 作者与执笔者协作协议

## 输入与阶段

保留完整素材、完整作者定调和逐轮反馈。原话直投时原样传递，不附自拟提纲、通用字数或风格框架。常规任务使用以下阶段，可按当次要求跳过讨论直接成文。

| 阶段 | 产出与动作 |
| --- | --- |
| plan | 执笔者读素材、查本人原文，交选题与论述卡：讲什么、为什么成立、读者为什么看、可用证明、真正缺口、建议拆几篇 |
| feedback | 作者完整定调写入同一上下文，本地保存，不调用付费模型 |
| draft | 同一执笔者依据定调成文，标题与正文共同兑现主张 |
| review | 执行端把审稿意见放入独立记录，不改正文、不调用付费模型 |
| revise | 执笔者结合作者反馈取舍审校意见，另存完整新稿 |
| dialogue | 直接把作者完整发言交给执笔者讨论，不强迫出稿 |

选题卡必须说明概念指向的具体对象或机制；标题承诺的东西要能在正文里找到。例子要证明当前论点，相关性弱的个人例子不用。结尾从前面的论证、后果或情绪自然推出，不附通用行动口号。过程判断不伪装成发布效果预测。

## 检索

使用 `scripts/writing_assets.py` 连接 profile 中已有检索引擎，不能另建小型写作知识库代替原库。`knowledge` 提供已登记允许范围内的作者原文；`expressions` 与 `atoms` 帮助定位，派生摘要不冒充原话；`sales` 等附加范围由外置 `writing.reference_roots` 配置。

执笔者可调用 `list_scopes`、`list_assets`、`search_assets`、`read_asset`。搜索结果用于定位；采用前回读完整原段及上下文，记录归属、时点、行号、哈希。知识检索支持现有关键词、语义和混合模式；普通附加参考为关键词检索，明确标记实际模式。只向外部模型发送本次获准的查询结果和原段，不预先上传整库。

## 执行

使用 profile 的 `retrieval.python` 运行 `scripts/collaborative_writer.py`。外置 `writing.collaboration.config_file` 指定服务地址、精确模型、上游、推理档、凭据适配器、输出预算和作者参考。单篇可用 `--config-file` 指向外置配置覆盖，不必修改全局模型。没有该配置时按已获准的宿主模型工作，明确检索与原稿记录的实际能力，不能声称调用了指定外部模型。

```text
RETRIEVAL_PYTHON -B collaborative_writer.py --profile PROFILE --run RUN_DIR --stage plan --request-file REQUEST.txt --material SOURCE.md --live
RETRIEVAL_PYTHON -B collaborative_writer.py --profile PROFILE --run RUN_DIR --stage feedback --request-file AUTHOR.txt
RETRIEVAL_PYTHON -B collaborative_writer.py --profile PROFILE --run RUN_DIR --stage draft --request-file DRAFT_REQUEST.txt --live
```

执行端根据当次任务授权选择资料范围。默认沿用本机已配置写作资料，作者要求限定范围时，可重复使用 `--allow-scope` 指定已登记分类。同一运行目录的后续阶段继承该选择。需要调整范围时新建运行目录并登记本次资料，以免一并发送原会话的历史检索结果。发送到外部模型的材料以本次授权为准。

`--material` 把文字文件登记为可按需回读的来源。`--extra-assets` 可登记带来源 ID 的临时资料。作者要求把一段原话完整直投时，使用 `dialogue` 阶段，把指定原文完整放入 `--request-file`，保留原有字句与段落。需要引用检索范围内的其他资料时，模型用工具回读，记录实际读到的范围。

运行目录放在核心之外。模型阶段省略 `--live` 会预览本次调用或可恢复的结果，不发送请求，也不写文件。feedback 和 review 阶段仅保存本地记录。

预算由当次要求与配置确定，不使用短稿统一3000上限；未设 max_tokens 时交由服务决定，受实际上下文、服务和账户余额限制。不改变用户指定模型，不在失败后自动重试或回退。明确失败/截断在检查回执后可用 `--resume` 继续；结果不明先查服务记录，不能重复扣费。连续工具调用属于同一次阶段执行。

## 保存与交付

session.json 保存对话和工具读出的来源；每阶段回执保存精确模型、上游、用量、完成状态与原文哈希。模型原始回复原字节另存，部分回复使用 partial 标记。重复执行已完成的同一请求复用结果。运行锁阻止同目录并发；崩溃后先核对进程与回执再移除遗留锁。

正文质量通过作者阅读及真实发布反馈判断。脚本验证来源、版本和交付完整性，不宣称像作者的程度或流量已达标。只需记录实际关键问题，不为完成报告逐句生成证据卡，不要求检查器候选清零。
