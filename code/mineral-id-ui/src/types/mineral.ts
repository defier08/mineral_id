// 共享类型 — 与后端 api/schemas.py 保持一致

export interface MatchResult {
  name_zh: string
  name_en: string
  score: number // 0.0 ~ 1.0
  matched_fields: string[]
  details: Record<string, string>
}

/**
 * 物理性质识别请求
 *
 * 边界约束:
 * - hardness: 莫氏硬度范围 0-10，自动修正
 * - top_k: 范围 1-100，超出范围自动修正
 */
export interface PhysicalRequest {
  hardness?: number | null
  hardness_range?: [number, number] | null
  streak?: string | null
  luster?: string | null
  cleavage?: string | null
  fracture?: string | null
  specific_gravity?: number | null
  crystal_system?: string | null
  crystal_habit?: string[] | null
  color?: string[] | null
  transparency?: string[] | null
  reaction_to_hcl?: string | null
  magnetism?: string | null
  fluorescence?: string | null
  top_k?: number
}

export interface PhysicalResponse {
  results: MatchResult[]
}

export interface NLRequest {
  description: string
  top_k?: number
}

export interface NLResponse {
  results: MatchResult[]
  extracted: Record<string, unknown>
  interpretation: string
}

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
  image_count: number              // 图片总数
  sample_images: string[]          // 示例图 URL（最多 3 张主图）
}

export interface MineralListResponse {
  total: number
  items: Mineral[]
}

export interface MineralOptions {
  crystal_systems: string[]
  mineral_classes: string[]
}

// ---- 聊天 ----

export type ChatRole = 'user' | 'assistant'

/**
 * 聊天消息（单条）
 *
 * 边界约束:
 * - role: 必须是 'user' | 'assistant' | 'system'，非法值降级为 'user'
 * - content: 最大 10000 字符
 * - image: base64 最大 10MB（约 7.5MB 原图）
 */
export interface ChatMessage {
  role: ChatRole
  content: string
  image?: string | null
}

/**
 * 聊天请求
 *
 * 边界约束:
 * - messages: 1-50 条
 * - system: 最大 5000 字符
 */
export interface ChatRequest {
  messages: ChatMessage[]
  system?: string
}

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

export interface ChatContextData {
  minerals: ContextMineral[]
  keywords_used: string[]
}

export interface VisionRankItem {
  name_zh: string
  name_en: string
  score: number
}

export interface ChatVisionData {
  success: boolean
  ranked: VisionRankItem[]
  error: string | null
}

// ---- 统一识别接口（设计文稿 v4.0）----

/**
 * 物性值包装
 *
 * 边界约束:
 * - value: 单值或数组，数组最大 20 项
 * - confidence: 必须是枚举值，非法值降级为 'observed'
 */
export interface PropertyValue {
  value: string | number | string[] | null
  confidence: 'measured' | 'estimated' | 'observed'
}

/**
 * 统一识别请求
 *
 * 边界约束:
 * - image: base64 最大 10MB（约 7.5MB 原图）
 * - spectrum: CSV 文本最大 1MB
 * - coordinates: [经度, 纬度]，经度 [-180, 180]，纬度 [-90, 90]，非法值忽略
 * - properties: 对象属性数量建议 ≤ 20
 * - mode: 必须是枚举值，非法值降级为 'guided'
 * - top_k: 范围 1-100，超出范围自动修正
 */
export interface IdentifyRequest {
  image?: string | null
  spectrum?: string | null
  coordinates?: [number, number] | null
  properties: Record<string, PropertyValue>
  mode: 'guided' | 'expert' | 'simple'
  top_k?: number
}

export interface PipelineStage {
  stage: string
  input_count: number
  output_count: number
  excluded_count: number
  details: Record<string, unknown>
  elapsed_ms: number
}

export interface Candidate {
  rank: number
  name_zh: string
  name_en: string
  formula: string
  mineral_class: string
  confidence: number
  pipeline: Record<string, unknown>
}

export interface IdentifyResponse {
  session_id: string
  candidates: Candidate[]
  excluded: { name_zh: string; name_en: string; reason: string }[]
  stages: PipelineStage[]
  next_action?: { type: string; message: string }
  response_time_ms: number
}
