// 共享类型 — 与后端 api/schemas.py 逐字段对齐，字段名不做二次映射

/** 单条规则匹配结果。 */
export interface MatchResult {
  name_zh: string
  name_en: string
  /** 加权得分，0-1。 */
  score: number
  /** 得分大于 0 的维度名，用于结果卡片上的标签。 */
  matched_fields: string[]
  /** 各维度的中文打分说明。 */
  details: Record<string, string>
}

/**
 * 用户填写的物理性质，全部可选。
 * 数值边界（硬度 0-10、比重非负）由后端 Pydantic 校验，前端只做输入控件约束。
 */
export interface PhysicalProperties {
  hardness?: number | null
  hardness_range?: [number, number] | null
  streak?: string | null
  luster?: string | null
  cleavage?: string | null
  fracture?: string | null
  specific_gravity?: number | null
  crystal_system?: string | null
  crystal_habit?: string[]
  color?: string[]
  transparency?: string[]
  reaction_to_hcl?: string | null
  magnetism?: string | null
  fluorescence?: string | null
}

/**
 * 统一识别请求。
 * description 与 properties 至少提供一项；同时提供时显式填写的值优先覆盖 LLM 提取值。
 */
export interface IdentifyRequest {
  /** 中文自然语言描述，最长 2000 字。 */
  description?: string
  properties?: PhysicalProperties
  /** 返回条数，后端限制 1-50。 */
  top_k?: number
}

/** 统一识别响应。 */
export interface IdentifyResponse {
  /** 按得分降序。 */
  results: MatchResult[]
  /** LLM 提取的性质；纯规则识别时为空字典。 */
  extracted: Record<string, unknown>
  /** LLM 解读；纯规则识别时为空串。 */
  interpretation: string
  /** 服务端耗时，单位毫秒。 */
  response_time_ms: number
}

/** 图鉴中的矿物文档。 */
export interface Mineral {
  name_zh: string
  name_en: string
  formula: string
  mineral_class: string
  subclass?: string | null
  hardness_min?: number | null
  hardness_max?: number | null
  streak?: string | null
  luster?: string | null
  cleavage?: string | null
  fracture?: string | null
  specific_gravity_min?: number | null
  specific_gravity_max?: number | null
  crystal_system?: string | null
  crystal_habit: string[]
  color_typical: string[]
  color_varieties: string[]
  transparency: string[]
  reaction_to_hcl?: string | null
  magnetism?: string | null
  fluorescence?: string | null
  occurrence: string[]
  typical_paragenesis: string[]
  visual_features: string[]
  rarity?: number | null
  description_zh?: string | null
  key_identifiers: string[]
  source?: string | null
  tags: string[]
  /** 由服务层即时统计，不在矿物文档里存储。 */
  image_count: number
  /** 最多 3 个 `/api/mineral-image/...` URL，不含磁盘绝对路径。 */
  sample_images: string[]
}

/** 图鉴分页响应：total 是筛选后的总数，items 是当前页。 */
export interface MineralListResponse {
  total: number
  items: Mineral[]
}

/** 图鉴筛选项的去重列表。 */
export interface MineralOptions {
  crystal_systems: string[]
  mineral_classes: string[]
}

export type ChatRole = 'user' | 'assistant'

/** 单条对话消息；system 由后端构造，客户端只能发 user / assistant。 */
export interface ChatMessage {
  role: ChatRole
  content: string
}

/** 多轮对话请求，messages 按时间正序。 */
export interface ChatRequest {
  messages: ChatMessage[]
  /** 可选；传入会覆盖默认专家提示词，仍会做 {{CONTEXT}} 占位符替换。 */
  system?: string
}

/** 对话参考面板展示的矿物摘要，字段比 Mineral 更少。 */
export interface ContextMineral {
  name_zh: string
  name_en: string
  formula: string
  mineral_class: string
  crystal_system: string
  hardness_min?: number | null
  hardness_max?: number | null
  streak: string
  luster: string
}
