# CodeWiki — 矿物识别智能体

> 多模态矿物/岩石识别系统：照片 + 物理性质 + 光谱 → 级联管道识别
> 版本 v0.1.0 · Python 3.13+ / Vue 3 + TypeScript

---

## 1. 项目概览

**定位**：基于级联过滤管道的多模态矿物识别智能体，融合规则引擎、视觉模型（CLIP）与 LLM（Ollama），辅以 MongoDB 矿物知识库（RAG）。

**核心设计思想**（来自设计文稿 v4.0）：

> "规则做减法，光谱做验证，视觉做排序，GNN 做独立推断。不融合，各司其职。"

**四阶段级联**：

| 阶段 | 通道 | 输入规模 | 输出规模 | 职责 |
|------|------|----------|----------|------|
| ① | 规则引擎（守门员） | ~200 | 20–50 | 物理性质软匹配，淘汰明显不符 |
| ② | 光谱验证（可选） | 20–50 | 5–15 | 余弦+皮尔逊+峰匹配（预留接口） |
| ③ | 视觉排序（CLIP） | 5–50 | Top-K | 在缩小的候选池内精排 |
| ④ | 互斥约束校验 | Top-K | ≤Top-K | 规则否决权高于视觉 |

**通道缺失降级**：
- 仅照片 → 跳过 ①②，视觉全库搜索
- 照片+硬度 → ①过滤 → ③精排
- 照片+硬度+光谱 → ①→②→③
- 仅物理性质 → ①过滤 + 引导追问

---

## 2. 技术栈

### 后端
- **FastAPI** 0.115+ — API 网关
- **Pydantic** v2.9+ — 请求/响应模型
- **PyMongo** 4.8 / **Motor** 3.5 — 同步+异步 MongoDB 客户端
- **NumPy** 2.0 / **SciPy** 1.13 — 数值计算
- **Ollama**（本地，`qwen2.5:3b`）— LLM 推理
- **transformers + torch + Pillow** — CLIP 视觉模型（可选）

### 前端
- **Vue** 3.4 + `<script setup>` SFC
- **TypeScript** 5.3
- **Vite** 5.0 — 开发服务器 + 构建
- **Vue Router** 4.2
- **Tailwind CSS** 3.4
- **lucide-vue-next** — 图标
- **marked** — Markdown 渲染

### 数据存储
- **MongoDB** — `mineral_id` 数据库，`minerals` 集合

---

## 3. 目录结构

```
d:\智能体\code\
├── api/                      FastAPI 应用层
│   ├── main.py               入口，路由注册，CORS
│   ├── schemas.py            Pydantic 请求/响应模型
│   ├── routers/              路由处理器
│   │   ├── identify.py       /api/identify/* 识别
│   │   ├── minerals.py       /api/minerals/* 图鉴
│   │   └── chat.py           /api/chat SSE 流式聊天
│   └── services/             业务逻辑
│       ├── identify_service.py
│       ├── minerals_service.py
│       └── chat_service.py   RAG + 视觉通道 + Ollama 封装
├── engine/                   识别引擎（独立于 API）
│   ├── cascade_pipeline.py   级联管道核心
│   ├── physical_filter.py    规则引擎（物理性质软匹配）
│   ├── vision_ranker.py      CLIP 视觉排序
│   ├── nl_identify.py        自然语言识别管线
│   ├── llm_client.py         Ollama 薄封装（标准库）
│   └── demo.py
├── db/                       数据层
│   ├── connection.py         MongoDB 同步/异步连接单例
│   ├── seed_minerals.py      论文 9 种矿物种子
│   ├── seed_rock_forming.py  造岩矿物种子（W7）
│   └── validate_minerals.py  数据校验 V-001~V-009
├── mineral-id-ui/           Vue 3 前端
│   └── src/
│       ├── pages/            Identify / Atlas / About
│       ├── components/       AppLayout / MineralCard / ResultCard / HardnessSlider 等
│       ├── composables/      useIdentify / useMinerals / useTheme
│       ├── lib/api.ts        HTTP + SSE 客户端
│       ├── types/mineral.ts  TS 类型（与 schemas.py 对齐）
│       └── router/index.ts   路由
├── pyproject.toml           项目依赖
├── start.bat                Windows 一键启动
└── stop.ps1
```

---

## 4. 分层架构

```
┌────────────────────────────────────────────────────┐
│  前端 (Vue 3 + Vite, :5173)                        │
│  pages → composables → lib/api.ts → fetch/SSE      │
└──────────────────┬─────────────────────────────────┘
                   │ HTTP /api/* (Vite 代理 → :8000)
┌──────────────────▼─────────────────────────────────┐
│  API 层 (FastAPI, :8000)                            │
│  routers → services → schemas (Pydantic)           │
└──────┬───────────────┬──────────────┬──────────────┘
       │               │              │
┌──────▼─────┐  ┌──────▼──────┐  ┌────▼───────────┐
│  Engine    │  │  LLM Client │  │  DB (Mongo)    │
│  cascade   │  │  Ollama     │  │  motor/pymongo  │
│  physical  │  │  qwen2.5:3b │  │  mineral_id     │
│  vision    │  └─────────────┘  └────────────────┘
│  nl_ident  │
└────────────┘
```

**分层职责**：
- `api/routers/`：仅做请求接收与响应序列化
- `api/services/`：编排多个引擎模块，处理降级
- `engine/`：纯识别逻辑，可独立调用（见 `engine/demo.py`）
- `db/`：连接管理与数据种子

---

## 5. 后端 API 详解

### 5.1 入口 [api/main.py](file:///d:/智能体/code/api/main.py)

- 创建 FastAPI 应用，CORS 允许 `localhost:5173` / `127.0.0.1:5173`
- 注册 3 个路由：`identify` / `minerals` / `chat`
- 健康检查 `GET /api/health`

### 5.2 路由

#### [api/routers/identify.py](file:///d:/智能体/code/api/routers/identify.py)

| 端点 | 方法 | 用途 |
|------|------|------|
| `/api/identify/physical` | POST | 物理性质识别（规则引擎） |
| `/api/identify/nl` | POST | 自然语言识别（LLM 提取+规则+LLM 解读） |
| `/api/identify/v1` | POST | **统一识别接口**（级联管道，设计文稿 v4.0） |

`/v1` 是核心端点，支持：`image`（base64）+ `properties`（带置信度）+ `spectrum`（CSV）+ `coordinates` + `mode`（guided/expert/simple）。

#### [api/routers/minerals.py](file:///d:/智能体/code/api/routers/minerals.py)

| 端点 | 方法 | 用途 |
|------|------|------|
| `/api/minerals` | GET | 列表（支持 `crystal_system` / `mineral_class` / `q` / `limit` / `offset`） |
| `/api/minerals/options` | GET | 筛选项（晶系、矿物大类 distinct） |
| `/api/minerals/{name_en}` | GET | 按英文名查详情 |

#### [api/routers/chat.py](file:///d:/智能体/code/api/routers/chat.py)

`POST /api/chat` — **SSE 流式聊天**，事件类型：
- `context` — RAG 检索到的参考矿物（前端展示）
- `vision` — CLIP 视觉排序结果（若上传图片）
- `message` — LLM 流式 token
- `error` / `done`

**降级策略**：RAG 失败 → 无上下文回答；视觉失败 → 跳过视觉；图片不传给 LLM，由视觉通道独立处理后注入 system prompt。

### 5.3 数据模型 [api/schemas.py](file:///d:/智能体/code/api/schemas.py)

**边界约束**（在 Pydantic 层强制）：
- `top_k`：1–100，超出自动修正
- `hardness`：0–10，超出自动修正
- `ChatMessage.role`：必须 `system|user|assistant`，非法降级 `user`
- `ChatMessage.content`：≤ 10000 字符
- `ChatMessage.image`：≤ 10MB base64（约 7.5MB 原图）
- `ChatRequest.messages`：1–50 条
- `IdentifyRequest.coordinates`：经度 [-180,180] / 纬度 [-90,90]，非法忽略
- `IdentifyRequest.mode`：枚举降级为 `guided`
- `PropertyValue.confidence`：枚举降级为 `estimated`

**核心响应模型**：
- `IdentifyResponse` — 候选列表 + 排除项 + 各阶段详情 + 下一步建议
- `CandidateOut` — rank、置信度、各阶段耗时
- `PipelineStageOut` — 阶段输入/输出/排除计数

---

## 6. 引擎层详解

### 6.1 级联管道 [engine/cascade_pipeline.py](file:///d:/智能体/code/engine/cascade_pipeline.py)

`CascadePipeline.identify()` 主流程：

```
pool = all_minerals  # 全库
if properties:  pool = stage1_rule_filter(pool)    # ①
if spectrum:    pool = stage2_spectrum_verify(pool) # ②（预留）
if image:       pool = stage3_vision_rank(pool)     # ③
if properties and image: pool = stage4_constraint_check(pool)  # ④
return build_candidates(pool, top_k)
```

**数据结构**（dataclass）：
- `PipelineStage` — 阶段记录（input/output/excluded 计数 + details + elapsed_ms）
- `CascadeCandidate` — 候选矿物（score = 视觉分数）
- `CascadeResult` — 完整结果（candidates + stages + excluded + next_action + response_time_ms）

**互斥约束示例**：
- 视觉 Top-1 = 黄铁矿（硬度 6–6.5），用户实测硬度 = 3
- → 规则否决（容差 ±1），递补视觉 Top-2 = 方铅矿 ✓

**下一步建议**：`_suggest_next_action()` 根据缺失输入引导补充测试（如"建议测量硬度，可缩小候选池 60%+"）。

### 6.2 规则引擎 [engine/physical_filter.py](file:///d:/智能体/code/engine/physical_filter.py)

`PhysicalFilter.match(obs, top_k)` — 全量加载（模块级缓存）+ Python 打分。

**打分维度与默认权重**：

| 维度 | 权重 | 打分方式 |
|------|------|----------|
| hardness | 0.20 | Jaccard-like 范围重叠 |
| streak | 0.15 | 精确/部分匹配 |
| luster | 0.15 | 精确/部分匹配 |
| crystal_system | 0.15 | 精确匹配 |
| specific_gravity | 0.10 | 归一化距离 |
| color | 0.10 | 集合交集/观测集 |
| key_identifiers | 0.10 | token 匹配 |
| crystal_habit | 0.05 | 集合交集 |

**缓存机制**：`_mineral_cache` 模块级单例，种子数据重新导入后需调用 `invalidate_mineral_cache()`。

### 6.3 视觉排序 [engine/vision_ranker.py](file:///d:/智能体/code/engine/vision_ranker.py)

`VisionRanker.rank(image_base64, minerals)` — CLIP 零样本排序。

**流程**：
1. base64 解码为 PIL Image
2. `_encode_image()` → 图像特征向量（L2 归一化）
3. 为每个矿物构造 `visual_prompt_en`（或回退到 `name + luster + color`）
4. `_encode_text()` → 文本特征矩阵
5. 点积 = 余弦相似度，降序排序

**模型**：`openai/clip-vit-base-patch32`（CPU 可用，HF 镜像 `hf-mirror.com`）
**降级**：`CLIP_AVAILABLE=False` 时所有候选分数置 0.5，不排序。

### 6.4 LLM 客户端 [engine/llm_client.py](file:///d:/智能体/code/engine/llm_client.py)

Ollama 薄封装（仅 `urllib`，零外部依赖）：

| 函数 | 用途 |
|------|------|
| `chat(prompt, system)` | 单轮对话 |
| `stream_chat(messages)` | NDJSON 流式，逐 token yield |
| `chat_json(prompt, system)` | 强制 JSON 输出，解析失败重试 1 次 |

**配置**：
- `OLLAMA_URL = http://localhost:11434/api/chat`
- `DEFAULT_MODEL = qwen2.5:3b`
- 流式 `temperature=0.4`，JSON `temperature=0.1`

### 6.5 自然语言识别 [engine/nl_identify.py](file:///d:/智能体/code/engine/nl_identify.py)

三步管线 `identify_nl(description, top_k)`：

1. **LLM 提取**：`extract_properties()` — 中文描述 → 物理性质 JSON（硬度/条痕/光泽/晶系…）
   - 支持口语化推断："刀能划动" → hardness < 5.5
2. **规则匹配**：`PhysicalFilter.match()` — 上节引擎
3. **LLM 解读**：`interpret_results()` — Top-3 摘要 + 分差分析 + 下一步测试建议

---

## 7. 数据层 [db/](file:///d:/智能体/code/db/)

### 7.1 连接 [db/connection.py](file:///d:/智能体/code/db/connection.py)

- `MONGO_URI = mongodb://localhost:27017`
- `DB_NAME = mineral_id`
- 同步 `get_collection()` — 种子/脚本用
- 异步 `get_async_collection()` — FastAPI 用
- 双客户端单例（懒加载）

### 7.2 种子数据

| 脚本 | 数据来源 | 用途 |
|------|----------|------|
| [seed_minerals.py](file:///d:/智能体/code/db/seed_minerals.py) | 梁湉论文 9 种矿石 | 基础种子 |
| [seed_rock_forming.py](file:///d:/智能体/code/db/seed_rock_forming.py) | Deer/HZ + Klein 造岩矿物 | W7 扩展 |
| [validate_minerals.py](file:///d:/智能体/code/db/validate_minerals.py) | — | V-001~V-009 校验 |

**使用**：
```bash
python -m db.seed_minerals              # 导入（跳过已存在）
python -m db.seed_minerals --reset      # 清空重导
python -m db.validate_minerals --verbose
```

### 7.3 矿物文档 Schema

关键字段：`name_zh` / `name_en`（主键）/ `formula` / `mineral_class` / `crystal_system` / `hardness_min|max` / `streak` / `luster` / `cleavage` / `fracture` / `specific_gravity_min|max` / `crystal_habit[]` / `color_typical[]` / `color_varieties[]` / `transparency[]` / `reaction_to_hcl` / `magnetism` / `fluorescence` / `occurrence[]` / `typical_paragenesis[]` / `visual_features[]` / `key_identifiers[]` / `visual_prompt_en` / `description_zh` / `source` / `tags[]`。

---

## 8. 前端详解 [mineral-id-ui/](file:///d:/智能体/code/mineral-id-ui/)

### 8.1 路由 [router/index.ts](file:///d:/智能体/code/mineral-id-ui/src/router/index.ts)

| 路径 | 组件 | 用途 |
|------|------|------|
| `/` | `Identify.vue` | 工作台（物理性质/NL/聊天） |
| `/workbench` | → `/` | 重定向 |
| `/atlas` | `Atlas.vue` | 矿物图鉴 |
| `/about` | `About.vue` | 关于 |

### 8.2 API 客户端 [lib/api.ts](file:///d:/智能体/code/mineral-id-ui/src/lib/api.ts)

- `BASE = '/api'`（Vite 代理到 `:8000`）
- `request<T>()` — 通用 JSON 请求，错误优先取 `body.detail`
- `streamChat()` — SSE 流式解析，基于 `ReadableStream` + `TextDecoder`
  - 事件分发：`context` / `vision` / `message` / `error` / `done`
  - 返回 `abort` 函数（`AbortController`）

### 8.3 类型 [types/mineral.ts](file:///d:/智能体/code/mineral-id-ui/src/types/mineral.ts)

与后端 `schemas.py` 一一对应，含完整 JSDoc 边界约束说明。

### 8.4 Composables

| Composable | 职责 |
|-----------|------|
| `useIdentify.ts` | 物理性质/NL 识别状态管理 |
| `useMinerals.ts` | 图鉴列表/详情/筛选项 |
| `useTheme.ts` | 主题切换 |

### 8.5 组件

`AppLayout`（布局壳）/ `MineralCard`（图鉴卡片）/ `ResultCard`（识别结果）/ `HardnessSlider`（硬度滑块）/ `ColorPicker`（颜色选择）/ `TagSelector`（标签多选）/ `CrystalIcon` + `CrystalMotif`（晶系图标/纹样）。

---

## 9. 关键数据流

### 9.1 统一识别（/api/identify/v1）

```
前端 IdentifyRequest
   │ properties: {hardness: {value:7, confidence:"measured"}, ...}
   ▼
[router] post_identify_v1
   │ 提取 PropertyValue.value → 扁平 properties dict
   ▼
[service] cascade_identify()
   ▼
[engine] CascadePipeline.identify()
   ├─ stage1: PhysicalFilter.match()        → 20-50 候选
   ├─ stage2: spectrum_verify (预留)        → 5-15 候选
   ├─ stage3: VisionRanker.rank() (CLIP)    → 按视觉分排序
   └─ stage4: constraint_check (硬度容差±1) → 否决/递补
   ▼
IdentifyResponse {candidates, excluded, stages, next_action, response_time_ms}
```

### 9.2 流式聊天（/api/chat）

```
前端 streamChat(req, onToken, onContext, onVision, ...)
   │ fetch + ReadableStream
   ▼
[router] post_chat → StreamingResponse (text/event-stream)
   ▼
[service] event_generator()
   ├─ search_minerals(query) → MongoDB 关键词检索
   │   └─ 若用户提到矿物名 → 精确返回；否则打分排序 Top-K
   ├─ build_context_prompt() → 格式化为 LLM 上下文
   ├─ run_vision_channel() (若上传图片) → CLIP 排序
   ├─ build_ollama_messages() → 图片不传 LLM
   ├─ yield event: context   (RAG 结果)
   ├─ yield event: vision    (视觉结果，可选)
   ├─ for token in ollama_stream(messages): yield event: message
   └─ yield event: done
```

### 9.3 自然语言识别（/api/identify/nl）

```
description → LLM 提取 JSON → Observation → PhysicalFilter.match()
           → Top-K + LLM 解读（分差分析 + 下一步建议）
```

---

## 10. 启动与开发

### 10.1 一键启动（Windows）

双击 `start.bat`，自动启动后端（:8000）+ 前端（:5173）。

### 10.2 手动启动

```bash
# 1. MongoDB
net start MongoDB

# 2. 后端（在 d:\智能体\code）
.\.venv\Scripts\Activate.ps1          # Python 3.13 venv
python -m db.seed_minerals             # 首次：导入种子数据
uvicorn api.main:app --reload --port 8000

# 3. 前端（在 d:\智能体\code\mineral-id-ui）
npm install                            # 首次
npm run dev
```

### 10.3 依赖服务

| 服务 | 地址 | 用途 |
|------|------|------|
| MongoDB | `mongodb://localhost:27017` | 矿物数据 |
| Ollama | `http://localhost:11434` | LLM 推理（qwen2.5:3b） |
| FastAPI | `http://localhost:8000` | 后端 |
| Vite | `http://localhost:5173` | 前端（代理 `/api` → 8000） |

### 10.4 验证

- 健康：`GET http://localhost:8000/api/health`
- 文档：`http://localhost:8000/docs`
- 前端：`http://localhost:5173/`

---

## 11. 开发约定

### 11.1 类型对齐

前端 `types/mineral.ts` 与后端 `schemas.py` **必须保持字段名与类型一致**。修改任一侧需同步另一侧。

### 11.2 降级优先

任何可选通道（视觉、光谱、RAG）失败时**不得让整个请求挂掉**，需降级处理：
- 视觉失败 → 分数置 0.5，不排序
- RAG 失败 → 无上下文回答
- LLM JSON 解析失败 → 重试 1 次

### 11.3 边界处理

所有外部输入在 Pydantic 层做范围校验与降级（见 [§5.3](#53-数据-model-apischemaspy)），引擎层信任传入数据。

### 11.4 缓存

- `PhysicalFilter._mineral_cache` — 模块级，种子重导后调 `invalidate_mineral_cache()`
- `VisionRanker` / `CascadePipeline` — 全局单例懒加载
- `MongoClient` / `AsyncIOMotorClient` — 单例

### 11.5 代码风格

- 后端：类型注解 + dataclass + docstring 中文注释（关键变量行尾 `# 注释`）
- 前端：`<script setup lang="ts">` + JSDoc + `@/` 路径别名

---

## 12. 后续路线（设计文稿预留）

- **光谱验证**：Stage ② 实现余弦+皮尔逊+峰匹配（当前为预留接口）
- **视觉模型升级**：CLIP → SigLIP 2 + DINOv2 + Xception（精调 40 种常见矿物）
- **GNN 独立推断**：设计文稿提到的独立通道
- **MongoDB 聚合管道**：替换 Python 全量加载打分（当前 ~18 条可接受）
- **解理/断口/HCl/磁性/荧光**：当前权重为 0，留作后续模糊匹配

---

*本文档基于代码现状生成，最后更新：2026-07-23*
