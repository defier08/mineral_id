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
│   ├── config.py               运行时配置（MINERAL_DELIVERY_ROOT 数据根）
│   ├── schemas.py              请求/响应模型（含图片与光谱类型契约）
│   ├── routers/
│   │   ├── ask.py              POST /api/ask、POST /api/explain
│   │   └── minerals.py         图鉴与示例图
│   └── services/
│       ├── ask_service.py      问答编排（不调用 LLM）
│       ├── chat_service.py     检索缓存、紧凑上下文、提示词
│       └── minerals_service.py 图鉴查询
├── engine/
│   ├── identification.py       领域层：抽取 → 打分 → 模板结论
│   ├── property_extractor.py   本地性质抽取（词表 + 正则，零模型）
│   ├── physical_filter.py      加权规则打分
│   ├── llm_client.py           Ollama 流式客户端（提速参数）
│   ├── image_recognition.py    图片识别扩展点（自训练模型）
│   └── demo.py                命令行 demo
├── db/connection.py            MongoDB 同步/异步单例
└── mineral-id-ui/               Vue 3 前端
    └── src/
        ├── pages/               Identify(问答) / Atlas(图鉴) / About
        ├── components/identify/ ChatPanel + AnswerCard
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

## 4. 分层与依赖方向

- `engine/` 是领域层，不依赖 FastAPI 或 Pydantic，命令行 demo 与 HTTP 共用同一段逻辑。
- `api/services` 负责编排与格式转换，`api/routers` 只做校验、调用与响应封装。
- 快速路径与 LLM 路径分离，把等待变成用户可选项；这是响应速度的主要来源。
- 提速靠四件事：短提示词、Ollama `keep_alive` 常驻、`num_predict` 输出上限、
  矿物文档内存缓存。不靠换模型，也不做结果缓存投机。

## 5. 扩展点

**图片**：前端可选图、粘贴、预览，随 `AskRequest.images` 发送 base64。
`engine/image_recognition.py` 定义 `ImageRecognizer.predict()` 接口与
`get_image_recognizer()` 注册点；接入自训练模型只需让该函数返回适配器实例，
其余代码不改。未接入时 `recognize()` 明确返回 `available=False`，不伪造结果。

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
ollama pull qwen2.5:3b && ollama serve      # 仅按需解读需要
uvicorn api.main:app --reload --port 8000
cd mineral-id-ui && npm run dev            # http://localhost:5173
```

图鉴示例图需要指定数据交付包根目录：复制 `code/.env.example` 为 `code/.env.local`，
把 `MINERAL_DELIVERY_ROOT` 改成交付包所在目录；`start.bat` 会自动读取。
数据库里若仍是旧库的绝对路径，可不配置。跨机迁移与验收见 `MIGRATION.md`。

Windows 下可双击 `code/start.bat` 一键启动前后端，`stop.ps1` 按端口关闭。

## 7. 约定

- 问答接口不暴露任何匹配参数：性质抽取、权重与返回条数都由服务端决定。
- 输入边界交给 Pydantic 校验，非法值返回 422，不在业务层静默修正。
- 函数注释写清参数与返回值语义，关键分支（缓存、抽取优先级、SSE 分帧、
  快慢路径分离）单行说明，不做逐行翻译式注释。
