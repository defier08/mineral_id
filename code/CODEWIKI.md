# Mineral-ID 代码地图

## 1. 这是什么

单对话框矿物问答系统。用户只输入一句话（可附图片与光谱数据），后端在几百毫秒内
给出候选矿物与命中依据；需要口语化解释时，再按需调用本地 LLM 流式生成。
所有推理都在本机完成，不依赖云端模型。

## 2. 目录结构

```
code/
├── api/
│   ├── main.py                 FastAPI 入口、CORS、健康检查
│   ├── config.py               运行时配置（数据根目录，委托 infra/settings）
│   ├── schemas.py              请求/响应模型（含图片与光谱类型契约）
│   ├── routers/
│   │   ├── ask.py              POST /api/ask、POST /api/explain
│   │   ├── agent.py            POST /api/agent/chat（ReAct 智能体）
│   │   └── minerals.py         图鉴、详情、图片分页与示例图
│   └── services/
│       ├── ask_service.py      问答编排（不调用 LLM）
│       ├── agent_service.py    装配工具表并运行 Agent 内核
│       ├── minerals_service.py 图鉴查询（只读 MongoDB）
│       └── image_service.py    示例图序号 → 磁盘文件
├── agent/                      通用 ReAct 内核（与业务路由解耦）
│   ├── loop.py                 模型决策 → 白名单校验 → 工具执行 → 反思
│   ├── skill.py                SkillSpec：system_prompt + 工具白名单 + 结果校验
│   ├── state.py                单次会话状态与 trace_id
│   └── tools/
│       ├── registry.py         进程内工具表，按白名单导出 schema
│       ├── schemas.py          每个工具的 pydantic 入参模型
│       ├── implementations.py  5 个原子工具，复用 engine 与 infra
│       └── dispatcher.py       结构校验 → 执行 → 统一异常包装
├── engine/                     领域层：只做纯计算，不发生 I/O
│   ├── identification.py       抽取 → 打分 → 模板结论
│   ├── property_extractor.py   本地性质抽取（词表 + 正则，零模型）
│   ├── physical_filter.py      加权规则打分
│   ├── retrieval.py            矿物检索、参考摘要、紧凑上下文与提示词
│   └── spectrum_parser.py      光谱文本解析：格式、单位、异常点与质量告警
├── infra/                      基础设施层：所有 I/O 集中在此
│   ├── mongo.py                MongoDB 同步/异步单例
│   ├── mineral_repository.py   矿物文档读取与进程内缓存
│   ├── llm_client.py           模型调用：本地 Ollama 与云端 OpenAI 兼容接口
│   ├── settings.py             `.env.local` 读取（api 与 infra 共用）
│   └── image_recognition.py    图片识别 HTTP 适配（调 :8010）
├── scripts/
│   └── demo.py                 命令行 demo（python -m scripts.demo）
└── mineral-id-ui/               Vue 3 前端
    └── src/
        ├── pages/               Identify(问答) / Atlas(图鉴)
        ├── components/identify/ ChatPanel + AnswerCard + AgentCard
        ├── components/          AppLayout、MineralCard 等通用组件
        ├── composables/         useChat / useMinerals
        ├── lib/api.ts           HTTP + SSE 客户端
        └── types/mineral.ts     共享类型
```

## 3. 请求链路

```
用户一句话 → POST /api/ask
  ├─ property_extractor（本地词表，约 1ms）
  ├─ PhysicalFilter.match（约 10ms，矿物文档进程内缓存）
  ├─ 抽到性质 → candidates + 命中维度 + 模板结论
  └─ 没抽到 → search_minerals → references（对比型提问）
  → AskResponse（百毫秒级，全程不调用 LLM）

用户点「让模型详细说说」→ POST /api/explain（SSE）
  ├─ 重算候选 + 检索资料 → 压成几行上下文
  └─ stream_chat → message* → done
```

图鉴 `/api/minerals/*` 与 `/api/mineral-image/*` 是独立只读通道，不参与问答。
图鉴详情为左图右文两栏，图片按 48 张分批加载并可点开放大；
问答侧边栏的知识卡详情只展示属性加 3 张示例图，不请求全量图片。
`GET /api/minerals/{name_en}` 现在同时返回 `image_count` 与 3 个 `sample_images`。

图鉴的晶系与矿物大类在库里中英混存（`monoclinic` 13 条、`单斜晶系` 5 条），
直接精确筛选会漏掉一半。`engine/mineral_labels.py` 负责对照：
出口一律转中文（`_normalize`、`to_reference` 各转一次），
前端传来的中文筛选项再折回英文并用 `$in` 展开全部写法。
库里大小写也不统一（`tectosilicate (K-feldspar)`），所以匹配用锚定首尾的
大小写不敏感正则；把 `{"$regex": ...}` 文档塞进 `$in` 会被 Mongo 拒绝。
列表查询带 `sort("name_en")`，否则换筛选条件后卡片顺序会变。

光泽与条痕同样是中英混存（`vitreous` 36 条、「玻璃光泽」2 条），
还带 `metallic to dull`、`vitreous/pearly` 这类组合写法，所以按整值建表
（15 个光泽、27 个条痕），未收录的才退回 `a to b` / `a/b` 分词拼接。
这两项只做展示翻译，`physical_filter` 仍吃原始英文，规则匹配不受影响。

图鉴列表一次取满 200 条（库内 76 种矿物 + 14 个变种 = 90 条）：此前默认只取 20 条
却把 `total` 显示在顶部，「49 种」和 20 张卡片对不上，看起来像筛选漏数据。

变种单独成卡。`varieties` 集合的 14 条文档原本只有英文名，挂着的 2823 张图片
在图鉴里完全没有入口。`scripts/fill_varieties.py` 幂等补齐文档：物性字段按
`variety_of` 从母体复制（玛瑙、紫水晶等 11 个归石英、微斜长石、透辉石），
三个在库内没有对应母体的（普通角闪石、拉长石、奥长石）自带完整物性。
变种**不写进 `minerals` 集合**：规则匹配与关键词检索读的是那份进程内缓存，
混进去会让同物性的条目重复命中、排名失真；写进 `varieties` 由看图鉴侧合并才干净。
`_load_atlas_docs` 把两个集合取出后统一在内存里筛选排序——总量仅 90 条，
比分阶段拼接 Mongo 查询更直观；详情接口先查 `minerals` 再兜底查 `varieties`，
卡片用 `is_variety` 渲染「变种」徽章，`variety_of` 写在 title 里。

顺带修正 `proustite` 的中文名：原来写成「浓红银矿」，那是 `pyrargyrite` 的别名，
标准名是「淡红银矿」（硫砷银矿），旧名保留在 `aliases` 便于检索。

物性字段全部中文化，出口统一在 `_normalize` 里做：

- **颜色**：`color_typical` 有 54 种取值（`lead-gray`、`pale brass-yellow`、
  `green tarnish` 这类复合与锖色写法）。`COLORS` 表同时给中文名和十六进制色值，
  `label_colors` / `color_hexes` 各转一遍，输出 `color_typical`（中文）与
  `color_swatches`（与之一一对应的 hex）。此前卡片色点把 `background` 写死成
  `currentColor`，所有矿物都是同一个灰点。
- **晶习 / 解理 / 断口**：`HABITS`(23)、`CLEAVAGES`(35)、`FRACTURES`(10) 三张整值表。
  解理带米勒指数与交角（`perfect {001}/{010} ~90°`），必须整值翻译，逐词拼会把
  晶面符号读错。全库扫描确认 0 条漏译。
- **亚类**：`subclass` 原先混装三种东西——与大类重复的分类名、英文矿物种属
  （`argentite group`）、中文亚类（`碱式碳酸盐`）。`scripts/clean_subclass.py` 按
  「与大类显示名相同就删除，其余落成中文」清洗，删除冗余 70 条、转中文 10 条；
  另有 8 条把结构信息全压在 subclass（class 只写 `silicate`）的，把结构提升进大类、
  subclass 清空，于是「硅酸盐」这个只剩 4 条的筛选项消失，粒度与其余条目对齐。
  成分细分（铜硫化物、碱式碳酸盐）保留在 subclass，只把大类换成英文规范值。
  `label_subclass` 在出口再做一次兜底：与本条大类相同就返回空串，
  详情页不会出现「硅酸盐 · 硅酸盐」。
- **化学式**：`eudialyte` 原来是截断的 `Na₁₅Ca₆Fe₃Zr₃SiO₁₉...`，补全为
  `Na₁₅Ca₆Fe₃Zr₃Si₂₅O₇₃(OH)₃`；`amber` 的 `C₁₀H₁₆O (fossil resin)` 去掉英文注释。

智能体链路是第三条可选通道，把同样的能力交给模型自主编排：

```
用户一句话 → POST /api/agent/chat
  ├─ ToolRegistry 只导出白名单工具的 schema
  ├─ chat（非流式）→ 模型返回 tool_calls
  ├─ dispatcher：入参校验 → 执行 → 结构化错误回填
  ├─ Skill.validator：低置信 / 候选接近时追加反思提示
  └─ 无 tool_call 时收口 → answer + tool_history + trace_id
```

轮次上限 5 轮；`risk_level=high` 的工具会停在 `need_confirm`，等人工确认。
前端问答页右上角可在「快速 / 智能体」之间切换。智能体请求可携带最多最近 6 条对话和 5 张图片；
页面在 localStorage 保存最近 50 条文字对话，切换页面或刷新后恢复，点「清空」才删除；
图片 base64 不做持久化。
附件按顺序登记成 `img_1`、`img_2`，编号写进用户消息。模型要识别时调用
`recognize_image` 并传编号，图片字节存在 `agent/tools/context.py` 的 ContextVar 里
按请求隔离——既不进对话也不进工具流水，模型也无从伪造。要不要识别、识别哪张
由模型决定，代码不再在模型之前强制跑一遍识别。
模型可以继续检索矿物库。工具 schema 每轮都交给模型，用不用、用哪个由它自己判断——
此前用正则预判意图（命中“矿物/硬度”才给工具）是给本地 qwen3:14b 打的补丁，
实测两边都不再需要，且正则会把“解理是什么”这类没列举到的问法挡在工具之外。

智能体实际查到的矿物会记进 `agent/tools/context.py` 的 `session_minerals`：
`search_mineral` 与 `get_mineral_detail` 命中时各记一笔，按英文名去重、最多 3 条，
随 `AgentChatResponse.minerals` 返回。对话框取第 1 张、侧边栏取全部 3 张，
和快速模式的 `knowledge_cards` 共用同一个 `KnowledgeCard` 组件。
这里不靠模型在答案里复述矿物名——它会漏报，也会写错拼写。

前端把 `tool_history` 渲染成可折叠的「执行链路」：每步一行，格式是
「动作：参数摘要」——性质匹配带问题原文、矿物详情带矿物名（能从本轮
`minerals` 里对上中文名的就显示中文，否则退回英文名）、图片识别带编号、
光谱解析带文件名。以前只显示「第 2 轮 · 矿物详情」这种标签，同一轮并行查
5 个矿物会得到 5 个一模一样的标签，看不出查了什么。

光谱文件由 `parse_spectrum_file` 处理：自动识别逗号/制表符/分号/空格分隔，
跳过注释与表头，把百分比反射率换算成小数、微米波长换算成纳米，
剔除越界点并按波长重排，返回点数、波段范围、反射率统计和质量告警。
完整曲线缓存在进程内（保留最近 8 条），只返回 `series_id`，避免上千个点挤占上下文。

## 4. 分层与依赖方向

依赖只能向外：`api → agent → engine → infra`，反向不允许。

- `engine/` 是领域层，只做纯计算，不依赖 FastAPI、Pydantic，也不发生 I/O。
- `infra/` 集中所有 I/O：MongoDB 连接、矿物文档缓存、Ollama 客户端、识别服务适配。
  换数据库或换模型服务只改这一层。
- `agent/` 只依赖 `engine` 与 `infra`，不反向依赖 `api`，避免包级循环导入。
- `api/services` 负责编排与格式转换，`api/routers` 只做校验、调用与响应封装。
- 快速路径与 LLM 路径分离，把等待变成用户可选项；这是响应速度的主要来源。
- 提速靠四件事：短提示词、Ollama `keep_alive` 常驻、`num_predict` 输出上限、
  矿物文档内存缓存。不靠换模型，也不做结果缓存投机。

## 5. 扩展点

**图片**：前端可选图、粘贴、预览，随 `AskRequest.images` 发送 base64。
`infra/image_recognition.py` 已接入实验15 自训练 Xception 8 分类模型（辉银矿/阳起石/
金刚石/锡石/赤铁矿/磁铁矿/石英/黄玉，test 84.73%）：模型以独立 FastAPI 服务运行在
`127.0.0.1:8010`（源码在 `D:\DH\projects\矿物智能体-图像\图片识别`），本模块只做 HTTP 适配，
默认用 FastSAM 自动取框口径，快速模式结果写入 `AskResponse.images.predictions`；
智能体模式通过 `recognize_image` 工具读取相同结果。
服务未启动时 `recognize()` 返回 `available=False` 并说明原因，不伪造结果。
地址可用 `MINERAL_RECOGNIZER_URL` 覆盖，`MINERAL_RECOGNIZER_AUTO=0` 关闭自动取框。

**光谱**：`SpectrumData` 类型契约（format / filename / wavelengths / intensities）
已在两端定义，后端只接收、不解析、不参与匹配，也没有新增路由。
接入光谱分析时消息协议无需改动。

**数据根**：图鉴示例图由 `api/config.py` 的 `MINERAL_DELIVERY_ROOT` 指向数据交付包
根目录，`mineral_images.storage_path` 相对它解析；旧库写死的绝对路径仍直接可用，
所以本机不配置也能运行。跨机步骤见 `MIGRATION.md`。

## 6. 运行

```bash
# MongoDB 监听 27017，矿物数据位于 mineral_id 库
python -m venv .venv && .venv/Scripts/pip install -e .
ollama pull qwen3:14b && ollama serve       # 仅按需解读需要
uvicorn api.main:app --host 127.0.0.1 --port 8001
cd mineral-id-ui && npm run dev -- --host 127.0.0.1 --port 5600
```

图鉴示例图需要指定数据交付包根目录：复制 `code/.env.example` 为 `code/.env.local`，
把 `MINERAL_DELIVERY_ROOT` 改成交付包所在目录；`start.bat` 会自动读取。
数据库里若仍是旧库的绝对路径，可不配置。跨机迁移与验收见 `MIGRATION.md`。

模型服务用 `LLM_PROVIDER` 切换：`ollama`（默认，本地 qwen3:14b）或 `openai`
（任意 OpenAI 兼容云端接口）。切云端只需在同一文件里填 `LLM_BASE_URL`、
`LLM_API_KEY`、`LLM_MODEL` 三项并改掉 `LLM_PROVIDER`，代码不用动——
请求体、工具调用结构与流式帧格式的差异都在 `infra/llm_client.py` 内部消化。
未配置密钥时会在调用处直接抛出中文提示，不会静默失败。
生成上限按来源区分：本地 400 token（受速度限制），云端 1200 token——
本地模型很少输出长表格，云端会，400 会把完整回答截断在句子中间。

Windows 下可双击 `code/start.bat` 一键启动前端、问答后端与图片识别服务，`stop.ps1` 按端口关闭。

## 7. 约定

- 问答接口不暴露任何匹配参数：性质抽取、权重与返回条数都由服务端决定。
- 输入边界交给 Pydantic 校验，非法值返回 422，不在业务层静默修正。
- 函数说明用 `#` 注释写在 `def` 上方（紧贴函数定义），不放在函数体内；
  说明写清参数与返回值语义；关键分支（缓存、抽取优先级、SSE 分帧、
  快慢路径分离）保留单行说明，不做逐行翻译式注释。
