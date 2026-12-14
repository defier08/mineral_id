// 共享类型 — 与后端 api/schemas.py 逐字段对齐，字段名不做二次映射

/** 图片附件，为自训练识别模型预留的数据通道。 */
export interface ImageAttachment {
  name: string
  mime: string
  size: number
  /** 可选 base64（可带 data:image/...;base64, 前缀）；模型接入前只用于上传与预览。 */
  data?: string
}

/** 光谱数据契约（预留）：后端只接收、不解析、不参与匹配。 */
export interface SpectrumData {
  format: string
  filename?: string | null
  wavelengths: number[]
  intensities: number[]
}

/** 一次快速问答请求，零参数：只有一句提问与可选附件。 */
export interface AskRequest {
  question: string
  images?: ImageAttachment[]
  spectrum?: SpectrumData | null
}

/** 规则匹配得到的单条候选。 */
export interface Candidate {
  name_zh: string
  name_en: string
  /** 加权得分，0-1。 */
  score: number
  /** 得分大于 0 的维度名。 */
  matched_fields: string[]
  /** 各维度的中文打分说明。 */
  details: Record<string, string>
}

/** 名称或关键词检索到的矿物资料摘要。 */
export interface Reference {
  name_zh: string
  name_en: string
  formula: string
  mineral_class: string
  crystal_system: string
  streak: string
  luster: string
  hardness_min: number | null
  hardness_max: number | null
}

/** 单张图片的识别结果。 */
export interface ImagePrediction {
  label: string
  confidence: number
}

/** 本轮图片识别能力状态。 */
export interface ImageStatus {
  attached: number
  available: boolean
  message: string
  predictions?: ImagePrediction[]
}

/** 一次快速问答的完整结果。 */
export interface AskResponse {
  question: string
  /** rules = 提问里抽到了性质并走了打分；lookup = 只检索到相关资料。 */
  source: 'rules' | 'lookup'
  /** 从提问中抽到的性质，便于用户核对抽取是否准确。 */
  extracted: Record<string, unknown>
  summary: string
  candidates: Candidate[]
  references: Reference[]
  /** 来自矿物库的 Top-3 知识卡：对话框取第 1 张，侧边栏展示全部 3 张。 */
  knowledge_cards: Reference[]
  images: ImageStatus
  spectrum_received: boolean
  response_time_ms: number
}

export type ChatRole = 'user' | 'assistant'

/** 对话历史中的一条消息，供可选解读保持上下文。 */
export interface ChatMessage {
  role: ChatRole
  content: string
}

/** 流式解读请求，由用户在结果卡上主动触发。 */
export interface ExplainRequest {
  question: string
  history?: ChatMessage[]
}

/** 智能体对话请求：当前提问加上之前的对话，调用哪些工具由模型自行决定。 */
export interface AgentChatRequest {
  query: string
  user_id?: string
  /** 本轮之前的对话，按时间正序；不传时模型只能看到当前这一句提问。 */
  history?: ChatMessage[]
  /** 本次上传的图片，交给 recognize_image 工具，不直接发给大模型。 */
  images?: ImageAttachment[]
}

/** 智能体的一次工具调用记录，用于向用户展示它查了什么。 */
export interface AgentToolStep {
  /** 位于第几轮循环，从 0 开始。 */
  step: number
  trace_id: string
  tool: string
  args: Record<string, unknown>
  ok: boolean
}

/** 调用工具前模型写下的一句思路，与工具调用按 step 对齐。 */
export interface AgentThought {
  step: number
  text: string
}

/** 智能体对话结果：模型的文字答案与完整的工具调用记录。 */
export interface AgentChatResponse {
  /** ok 正常结束 / max_loop 达到轮次上限 / need_confirm 有工具等待人工确认 */
  status: string
  answer: string
  trace_id: string
  skill: string
  tool_history: AgentToolStep[]
  /** 每轮调用工具前模型写的思路，与 tool_history 按 step 对齐。 */
  thoughts?: AgentThought[]
  errors: string[]
  /** 结果校验给出的提醒，如置信度偏低、候选接近。 */
  reflect_notes: string[]
  /** 本轮工具查到的矿物：对话框取第 1 张，侧边栏展示全部 3 张。 */
  minerals: Reference[]
  pending_tool?: string | null
  pending_args?: Record<string, unknown>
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
  /** 与 color_typical 一一对应的十六进制色值，用于色点渲染。 */
  color_swatches: string[]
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
  /** 是否为变种：物性继承母体，名称与图片独立，卡片上要标明母体。 */
  is_variety?: boolean
  /** 变种所属母体的英文名，非变种为 null。 */
  variety_of?: string | null
}

/** 某个矿物的图片分页：total 是该矿物的图片总数，images 是当前一批的 URL。 */
export interface MineralImages {
  name_en: string
  total: number
  images: string[]
  has_more: boolean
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
