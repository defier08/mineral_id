# CodeWiki — Mineral-ID

物理性质规则匹配 + 本地大语言模型的矿物识别系统。不含任何视觉模型、深度学习模型或云端推理。

## 1. 能力边界

| 能力 | 实现 | 外部依赖 |
|---|---|---|
| 物理性质软匹配 | `engine/physical_filter.py` | MongoDB |
| 自然语言性质提取与结果解读 | `engine/nl_identify.py` → `engine/llm_client.py` | Ollama `qwen2.5:3b` |
| 多轮矿物学问答（RAG + SSE 流式） | `api/services/chat_service.py` | MongoDB + Ollama |
| 矿物图鉴浏览 | `api/routers/minerals.py` | MongoDB |

**只填物理性质时不调用大模型**，整条链路离线可跑；填写描述或进入对话时才需要 Ollama。

## 2. 技术栈

- 后端：Python 3.13 / FastAPI / Pydantic v2 / Uvicorn / PyMongo + Motor
- 前端：Vue 3 / Vite / TypeScript / TailwindCSS 3 / Vue Router 4 / marked
- 存储：MongoDB `mineral_id`，集合 `minerals`
- 本地推理：Ollama HTTP API（标准库 `urllib`，无 SDK）

## 3. 目录结构

```
code/
├─ api/                         HTTP 适配层
│  ├─ main.py                   FastAPI 入口、CORS、路由注册
│  ├─ schemas.py                请求/响应 Pydantic 模型
│  ├─ routers/                  路由：identify / chat / minerals
│  └─ services/                 用例适配：identification_service / chat_service / minerals_service
├─ engine/                      领域层（不依赖 FastAPI）
│  ├─ identification.py         识别编排：合并输入 → 规则匹配 → 解读
│  ├─ physical_filter.py        Observation / MatchResult / PhysicalFilter 打分
│  ├─ nl_identify.py            描述 ↔ 结构化性质、结果解读
│  ├─ llm_client.py             Ollama 薄封装：chat / chat_json / stream_chat
│  └─ demo.py                   命令行 demo
├─ db/connection.py             MongoDB 连接
├─ mineral-id-ui/               前端
│  ├─ src/pages/                页面：Identify / Atlas / About
│  ├─ src/components/           通用组件 + identify/ 业务组件
│  ├─ src/composables/          状态：useIdentify / useChat / useMinerals
│  ├─ src/lib/api.ts            API 客户端（含 SSE 解析）
│  └─ src/types/mineral.ts      与后端 schema 对齐的类型
├─ start.bat / stop.ps1         一键启停
└─ pyproject.toml / CODEWIKI.md
```

## 4. 分层与依赖方向

```
前端 pages → components / composables → lib/api.ts → HTTP
                                            ↓
路由 api/routers  →  服务 api/services  →  领域 engine  →  数据 db
```

- `engine` 不 import `api`，不 import `fastapi`；命令行 demo 直接调 `engine.identification.identify`。
- `api/services` 只做请求转换与响应组装，不含业务规则。
- 路由不写业务逻辑，只做输入校验与服务调用。
- MongoDB 访问只在 `db/connection.py` 与 `engine/physical_filter.py` / `api/services/chat_service.py` 里发生。

## 5. API

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/identify` | 统一识别入口 |
| `POST` | `/api/chat` | SSE 流式对话 |
| `GET` | `/api/minerals` | 图鉴列表（可按晶系、大类、关键词筛选） |
| `GET` | `/api/minerals/options` | 筛选项 |
| `GET` | `/api/minerals/{name_en}` | 单条矿物 |
| `GET` | `/api/mineral-image/{name_en}/{index}` | 示例图 |
| `GET` | `/api/health` | 健康检查 |

### `POST /api/identify`

请求：

```json
{
  "description": "暗绿色长柱状晶体，小刀能划动，条痕白色",
  "properties": { "hardness": 7, "streak": "white" },
  "top_k": 10
}
```

`description` 与 `properties` 至少提供一项，否则 `400`。两者都有时，表单里显式填写的值优先于大模型提取值。

响应：

```json
{
  "results": [{ "name_zh": "…", "name_en": "…", "score": 0.82, "matched_fields": ["hardness"], "details": {} }],
  "extracted": {},
  "interpretation": "…",
  "response_time_ms": 12.4
}
```

### `POST /api/chat`

`text/event-stream`，事件依次为 `context`（检索到的参考矿物）、`message`（逐 token）、`done`；失败时发 `error`。请求体是 `{ messages: [{role, content}], system? }`。

## 6. 识别流程

```
description ──→ LLM 提取性质 ┐
                            ├─→ Observation ─→ PhysicalFilter.match ─→ Top-K
表单填写的性质（优先）     ┘                                    │
                                                              └─→ LLM 解读（仅填描述时）
```

`engine/identification.py` 是唯一编排入口。`_coerce` 负责把大模型返回的自由格式值收敛成 `Observation` 声明的类型；这是唯一一处针对 LLM 输出的类型处理，其余层不再重复校验。

## 7. 前端结构

`pages/Identify.vue` 只做模式切换，业务拆成：

| 文件 | 职责 |
|---|---|
| `components/identify/PropertyForm.vue` | 收集物理性质与描述，emit `submit` |
| `components/identify/ResultPanel.vue` | 骨架屏 / 错误重试 / 空态 / 候选列表 / 解读 |
| `components/identify/ChatPanel.vue` | 多轮对话、流式渲染、中断与重试 |
| `components/identify/ContextPanel.vue` | 本轮问答检索到的参考矿物 |
| `composables/useIdentify.ts` | 识别状态与重试 |
| `composables/useChat.ts` | 对话状态、SSE 接收、中断 |

响应式：`lg` 以上表单与结果双栏，以下单栏；`md` 以下用底部导航栏；对话高度按视口自适应。全局样式在 `src/style.css`，包含键盘焦点可见、减少动效偏好与移动端输入字号处理。

## 8. 启动与验证

```bash
# 后端（在 code/ 下）
uvicorn api.main:app --reload --port 8000

# 前端
cd mineral-id-ui && npm install && npm run dev

# 命令行 demo（不需要 Web 服务）
python -m engine.demo --quick --hardness 7 --streak white --luster vitreous
python -m engine.demo --nl --desc "暗绿色长柱状，刀能划动，条痕白色"
```

依赖服务：MongoDB 监听 `27017`；自然语言识别与对话还需要 Ollama 监听 `11434` 且已拉取 `qwen2.5:3b`。纯规则识别只需 MongoDB。

前端构建检查：`npm --prefix mineral-id-ui run build`（`vue-tsc -b` + `vite build`）。

## 9. 开发约定

1. **边界校验交给 Pydantic**：越界值返回 422，不在业务层静默改成默认值，避免前端拿到与提交值不一致的结果。
2. **失败直接抛错**：不写「降级到无上下文」这类掩盖故障的兜底；流式响应只捕获 `ConnectionError` 并转成 `error` 事件，因为那属于客户端需要知道的真实故障。
3. **路径与连接配置集中在 `db/connection.py` 与 `engine/llm_client.py`**，其他模块不硬编码地址。
4. **前端类型与 `api/schemas.py` 一一对应**，字段名不做二次映射。
5. **组件只管展示与收集，状态放 composable，请求放 `lib/api.ts`**。
