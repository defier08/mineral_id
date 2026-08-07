// ============================================================
// useIdentify — 矿物识别 Composable
// 封装物理性质识别和自然语言识别两个 API 调用
// 管理 loading / error / results 状态，提供 reset 清理方法
// ============================================================
import { reactive, ref } from 'vue'
import { api } from '@/lib/api'
import type {
  MatchResult,
  NLResponse,
  PhysicalRequest,
  PhysicalResponse,
} from '@/types/mineral'

export type IdentifyMode = 'physical' | 'nl'

/** 识别状态结构 */
interface IdentifyState {
  loading: boolean
  error: string | null
  results: MatchResult[]                // 匹配结果列表（按 score 降序）
  extracted: Record<string, unknown> | null  // NL 模式下 LLM 提取的结构化性质
  interpretation: string | null              // NL 模式下 LLM 给出的解读文本
  lastMode: IdentifyMode | null              // 最后一次使用的识别模式
}

export function useIdentify() {
  /** 响应式状态（使用 reactive 以便深层追踪） */
  const state = reactive<IdentifyState>({
    loading: false,
    error: null,
    results: [],
    extracted: null,
    interpretation: null,
    lastMode: null,
  })

  const topK = ref(10)  // 返回的 Top-K 匹配数量

  /**
   * 物理性质识别
   * POST /api/identify/physical
   * 将用户填写的硬度/条痕/光泽等物性提交到物理规则匹配引擎
   */
  async function identifyPhysical(req: PhysicalRequest): Promise<void> {
    state.loading = true
    state.error = null
    try {
      const payload: PhysicalRequest = { ...req, top_k: topK.value }
      const res: PhysicalResponse = await api.identifyPhysical(payload)
      state.results = res.results
      state.extracted = null          // 物理模式无 LLM 提取
      state.interpretation = null     // 物理模式无 LLM 解读
      state.lastMode = 'physical'
    } catch (e: unknown) {
      state.error = e instanceof Error ? e.message : '识别失败'
      state.results = []
    } finally {
      state.loading = false
    }
  }

  /**
   * 自然语言识别
   * POST /api/identify/nl
   * LLM 先将中文描述提取为结构化性质，再走规则引擎匹配，最后生成解读
   */
  async function identifyNL(description: string): Promise<void> {
    state.loading = true
    state.error = null
    try {
      const res: NLResponse = await api.identifyNL({
        description,
        top_k: topK.value,
      })
      state.results = res.results
      state.extracted = res.extracted       // LLM 提取的物性回显
      state.interpretation = res.interpretation  // LLM 生成的通俗解读
      state.lastMode = 'nl'
    } catch (e: unknown) {
      state.error = e instanceof Error ? e.message : '识别失败'
      state.results = []
      state.extracted = null
      state.interpretation = null
    } finally {
      state.loading = false
    }
  }

  /** 重置所有状态到初始值 */
  function reset(): void {
    state.loading = false
    state.error = null
    state.results = []
    state.extracted = null
    state.interpretation = null
    state.lastMode = null
  }

  return { state, topK, identifyPhysical, identifyNL, reset }
}
