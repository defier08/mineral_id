## 1. 架构设计

```mermaid
flowchart LR
    subgraph "前端 Frontend"
        FE["Vue 3 + Vite + TailwindCSS"]
    end
    subgraph "后端 Backend"
        API["FastAPI 网关 api/"]
    end
    subgraph "本地服务 Local Services"
        DB[("MongoDB mineral_id")]
        LLM["Ollama qwen2.5:3b"]
    end
    FE -->|"REST /api/*"| API
    API -->|"engine.physical_filter"| DB
    API -->|"engine.nl_identify"| LLM
    API -->|"读取图鉴列表"| DB
```

三层架构：
- **前端**（`mineral-id-ui/`）：Vue SPA，仅负责 UI 与用户交互，不直接连数据库
- **后端**（`api/`）：新增的 FastAPI 网关，复用项目已有的 `engine.physical_filter` / `engine.nl_identify` / `db.connection` 模块
- **本地服务**：MongoDB（矿物数据）+ Ollama（NL 模式的 LLM）

## 2. 技术说明

### 2.1 前端

- **前端框架**：Vue@3 + Vite@5 + TypeScript（`<script setup>` 单文件组件）
- **路由**：Vue Router@4
- **样式方案**：TailwindCSS@3 + CSS 变量（矿物色板）
- **字体**：Cormorant Garamond（标题）+ Manrope（正文）+ JetBrains Mono（数据），通过 `@fontsource` 自托管
- **图标**：`lucide-vue-next` + 自绘 SVG 晶体线框
- **动画**：CSS keyframes + `@vueuse/motion`（结果卡片入场、抽屉滑出）
- **状态管理**：组件本地 `ref`/`reactive` + 轻量 composable（`src/composables/`），无需 Pinia
- **HTTP 客户端**：原生 `fetch`，封装 `src/lib/api.ts`，通过 Vite 代理转发到 FastAPI
- **初始化工具**：`npm create vite@latest mineral-id-ui -- --template vue-ts`

### 2.2 后端

- **框架**：FastAPI + Uvicorn
- **依赖**：复用项目 `pyproject.toml` 已声明的 `pymongo` / `motor` / `numpy` / `scipy`，新增 `fastapi` / `uvicorn[standard]`
- **数据来源**：MongoDB `mineral_id.minerals` 集合（由 `db.seed_minerals` 导入）
- **业务逻辑**：直接调用 `engine.physical_filter.PhysicalFilter` 与 `engine.nl_identify.identify_nl`
- **CORS**：开发环境允许 `http://localhost:5173`（Vite 默认端口）

## 3. 路由定义（前端）

| 路由 | 用途 |
|------|------|
| `/` | 识别工作台（首页） |
| `/atlas` | 矿物图鉴 |
| `/about` | 关于本系统 |

## 4. API 定义

所有接口前缀 `/api`，由 FastAPI 提供。

### 4.1 物理性质识别

```
POST /api/identify/physical
```

```typescript
interface PhysicalRequest {
  hardness?: number;
  hardness_range?: [number, number];
  streak?: string;
  luster?: string;
  cleavage?: string;
  fracture?: string;
  specific_gravity?: number;
  crystal_system?: string;
  crystal_habit?: string[];
  color?: string[];
  transparency?: string[];
  reaction_to_hcl?: string;
  magnetism?: string;
  fluorescence?: string;
  top_k?: number; // 默认 10
}

interface MatchResult {
  name_zh: string;
  name_en: string;
  score: number; // 0.0 ~ 1.0
  matched_fields: string[];
  details: Record<string, string>;
}

interface PhysicalResponse {
  results: MatchResult[];
}
```

实现：将请求体映射为 `engine.physical_filter.Observation`，调用 `PhysicalFilter().match(obs, top_k)` 返回。

### 4.2 自然语言识别

```
POST /api/identify/nl
```

```typescript
interface NLRequest {
  description: string;
  top_k?: number;
}

interface NLResponse {
  results: MatchResult[];
  extracted: Record<string, unknown>; // LLM 提取的性质
  interpretation: string; // LLM 中文解读
}
```

实现：直接调用 `engine.nl_identify.identify_nl(description, top_k)`，把返回的 `MatchResult` 列表序列化（注意 `dataclass → dict`）。

### 4.3 矿物图鉴

```
GET /api/minerals?crystal_system=&mineral_class=&q=&limit=&offset=
```

```typescript
interface Mineral {
  name_zh: string;
  name_en: string;
  formula: string;
  mineral_class: string;
  subclass?: string;
  hardness_min: number;
  hardness_max: number;
  streak: string;
  luster: string;
  specific_gravity_min: number;
  specific_gravity_max: number;
  crystal_system: string;
  crystal_habit: string[];
  color_typical: string[];
  description_zh: string;
  key_identifiers: string[];
}

interface MineralListResponse {
  total: number;
  items: Mineral[];
}
```

实现：`db.connection.get_async_collection("minerals")` 异步查询，过滤 `_id` 字段，支持按 `crystal_system` / `mineral_class` / 关键字 `q`（匹配 `name_zh` / `name_en`）筛选。

### 4.4 单个矿物详情

```
GET /api/minerals/:name_en
```

返回单个 `Mineral` 对象（按 `name_en` 精确匹配）。

## 5. 服务端架构

```mermaid
flowchart TD
    R["FastAPI Router"] --> C1["identify_router"]
    R --> C2["minerals_router"]
    C1 --> S1["IdentifyService"]
    C2 --> S2["MineralsService"]
    S1 --> E1["engine.physical_filter"]
    S1 --> E2["engine.nl_identify"]
    S2 --> DB["db.connection AsyncIOMotorClient"]
    E1 --> DB
    E2 --> LLM["engine.llm_client → Ollama"]
```

## 6. 数据模型

### 6.1 数据模型定义

```mermaid
erDiagram
    MINERAL ||--o{ COLOR_VARIETY : has
    MINERAL ||--o{ CRYSTAL_HABIT : has
    MINERAL {
      string name_zh
      string name_en
      string formula
      string mineral_class
      float hardness_min
      float hardness_max
      string streak
      string luster
      string crystal_system
      float specific_gravity_min
      float specific_gravity_max
      string description_zh
    }
    COLOR_VARIETY {
      string color
    }
    CRYSTAL_HABIT {
      string habit
    }
```

### 6.2 数据初始化

数据已存在于 MongoDB `mineral_id.minerals` 集合，由现有的 `db.seed_minerals` 脚本导入。前端不内置任何矿物数据，全部通过 API 实时读取。

## 7. 项目结构

```
d:\智能体\code/
├── pyproject.toml                  # 追加 fastapi/uvicorn 依赖
├── db/                             # 已有
├── engine/                         # 已有
├── api/                            # 新增 FastAPI 网关
│   ├── __init__.py
│   ├── main.py                     # FastAPI app + CORS + 路由挂载
│   ├── routers/
│   │   ├── __init__.py
│   │   ├── identify.py             # /api/identify/*
│   │   └── minerals.py             # /api/minerals/*
│   ├── schemas.py                  # Pydantic 请求/响应模型
│   └── services/
│       ├── __init__.py
│       ├── identify_service.py     # 封装 engine 调用
│       └── minerals_service.py     # 封装 motor 查询
└── mineral-id-ui/                  # 新增前端工程
    ├── index.html
    ├── package.json
    ├── tailwind.config.js
    ├── vite.config.ts              # 配置 /api 代理到 http://localhost:8000
    ├── tsconfig.json
    ├── src/
    │   ├── main.ts
    │   ├── App.vue
    │   ├── index.css               # Tailwind + CSS 变量 + 字体
    │   ├── router/
    │   │   └── index.ts            # Vue Router 配置
    │   ├── lib/
    │   │   └── api.ts              # fetch 封装，baseURL = /api
    │   ├── composables/
    │   │   ├── useIdentify.ts      # 识别逻辑封装
    │   │   └── useMinerals.ts      # 图鉴列表/筛选
    │   ├── components/
    │   │   ├── AppLayout.vue       # 顶导 + 页脚
    │   │   ├── CrystalMotif.vue    # SVG 晶体线框装饰
    │   │   ├── HardnessSlider.vue  # 莫氏硬度双滑块
    │   │   ├── TagSelector.vue     # 颜色/晶习多选
    │   │   ├── ResultCard.vue      # 匹配结果卡片
    │   │   └── MineralCard.vue     # 图鉴卡片
    │   ├── pages/
    │   │   ├── Workbench.vue       # 识别工作台
    │   │   ├── Atlas.vue           # 矿物图鉴
    │   │   └── About.vue
    │   └── types/
    │       └── mineral.ts          # 共享类型
    └── public/
        └── textures/               # 等高线/噪点 SVG
```

## 8. 运行流程

```bash
# 1. 启动 MongoDB（本地 27017）
# 2. 导入种子数据（首次）
python -m db.seed_minerals

# 3. （可选）启动 Ollama 并拉取模型（NL 模式才需要）
ollama pull qwen2.5:3b

# 4. 启动后端 FastAPI
uvicorn api.main:app --reload --port 8000

# 5. 启动前端 Vite 开发服务器
cd mineral-id-ui
npm install
npm run dev    # http://localhost:5173
```

Vite 通过 `vite.config.ts` 的 `server.proxy` 把 `/api` 请求转发到 `http://localhost:8000`，前端代码无需感知后端地址。
