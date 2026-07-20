// 识别逻辑 composable
import { reactive, ref } from 'vue'
import { api } from '@/lib/api'
import type {
  MatchResult,
  NLResponse,
  PhysicalRequest,
  PhysicalResponse,
} from '@/types/mineral'

export type IdentifyMode = 'physical' | 'nl'

interface IdentifyState {
  loading: boolean
  error: string | null
  results: MatchResult[]
  extracted: Record<string, unknown> | null
  interpretation: string | null
  lastMode: IdentifyMode | null
}

export function useIdentify() {
  const state = reactive<IdentifyState>({
    loading: false,
    error: null,
    results: [],
    extracted: null,
    interpretation: null,
    lastMode: null,
  })

  const topK = ref(10)

  async function identifyPhysical(req: PhysicalRequest): Promise<void> {
    state.loading = true
    state.error = null
    try {
      const payload: PhysicalRequest = { ...req, top_k: topK.value }
      const res: PhysicalResponse = await api.identifyPhysical(payload)
      state.results = res.results
      state.extracted = null
      state.interpretation = null
      state.lastMode = 'physical'
    } catch (e: unknown) {
      state.error = e instanceof Error ? e.message : '识别失败'
      state.results = []
    } finally {
      state.loading = false
    }
  }

  async function identifyNL(description: string): Promise<void> {
    state.loading = true
    state.error = null
    try {
      const res: NLResponse = await api.identifyNL({
        description,
        top_k: topK.value,
      })
      state.results = res.results
      state.extracted = res.extracted
      state.interpretation = res.interpretation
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
