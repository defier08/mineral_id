// 识别状态 — 单个接口、单次请求，页面只负责提交与展示
import { reactive } from 'vue'
import { api } from '@/lib/api'
import type { IdentifyRequest, MatchResult } from '@/types/mineral'

/**
 * 识别工作台的响应式状态。
 * hasSearched 用于区分「还没提交过」与「查过但没结果」两种空态。
 */
export interface IdentifyState {
  loading: boolean
  error: string | null
  /** 按得分降序的候选列表。 */
  results: MatchResult[]
  /** LLM 从描述中提取的性质；纯规则识别时为空字典。 */
  extracted: Record<string, unknown>
  /** LLM 解读文本；纯规则识别时为空串。 */
  interpretation: string
  responseTimeMs: number
  hasSearched: boolean
}

/**
 * 生成一份全新的初始状态。
 * @returns 各字段的默认值；每次识别前用它重置，避免残留上一次的结果。
 */
function initialState(): IdentifyState {
  return {
    loading: false,
    error: null,
    results: [],
    extracted: {},
    interpretation: '',
    responseTimeMs: 0,
    hasSearched: false,
  }
}

/**
 * 识别状态与操作的统一入口。
 * @returns state（响应式状态）、identify、retry、reset 四个成员。
 */
export function useIdentify() {
  const state = reactive<IdentifyState>(initialState())
  // 保留最近一次请求，供「重试」原样重发
  let lastRequest: IdentifyRequest | null = null

  /**
   * 发起一次识别，并就地更新 state。
   * @param request 描述、物理性质与 top_k。
   * @returns 无返回值；成功写入结果与耗时，失败写入 error 并清空结果，
   *          两种情况都会把 loading 复位。
   */
  async function identify(request: IdentifyRequest): Promise<void> {
    lastRequest = request
    Object.assign(state, initialState(), { loading: true, hasSearched: true })
    try {
      const response = await api.identify(request)
      state.results = response.results
      state.extracted = response.extracted
      state.interpretation = response.interpretation
      state.responseTimeMs = response.response_time_ms
    } catch (error) {
      state.error = error instanceof Error ? error.message : '识别失败'
    } finally {
      state.loading = false
    }
  }

  /**
   * 用上一次的请求参数重新识别。
   * @returns identify 的 Promise；从未发起过请求时返回 undefined。
   */
  function retry(): Promise<void> | undefined {
    if (lastRequest) return identify(lastRequest)
  }

  /**
   * 清空状态与重试记录。
   * @returns 无返回值，state 回到初始值。
   */
  function reset(): void {
    lastRequest = null
    Object.assign(state, initialState())
  }

  return { state, identify, retry, reset }
}
