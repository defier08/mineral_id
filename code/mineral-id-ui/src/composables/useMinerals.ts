// 矿物图鉴 composable — 列表/筛选/详情
import { reactive, ref } from 'vue'
import { api } from '@/lib/api'
import type { Mineral, MineralOptions } from '@/types/mineral'

interface AtlasState {
  loading: boolean
  error: string | null
  items: Mineral[]
  total: number
  options: MineralOptions
}

export function useMinerals() {
  const state = reactive<AtlasState>({
    loading: false,
    error: null,
    items: [],
    total: 0,
    options: { crystal_systems: [], mineral_classes: [] },
  })

  const filters = ref({
    crystal_system: '',
    mineral_class: '',
    q: '',
  })

  async function loadOptions(): Promise<void> {
    try {
      state.options = await api.getOptions()
    } catch (e) {
      // 静默失败，筛选项可空
      console.warn('加载筛选项失败', e)
    }
  }

  async function load(): Promise<void> {
    state.loading = true
    state.error = null
    try {
      const res = await api.listMinerals({
        crystal_system: filters.value.crystal_system || undefined,
        mineral_class: filters.value.mineral_class || undefined,
        q: filters.value.q || undefined,
        limit: 200,
        offset: 0,
      })
      state.items = res.items
      state.total = res.total
    } catch (e: unknown) {
      state.error = e instanceof Error ? e.message : '加载矿物列表失败'
      state.items = []
      state.total = 0
    } finally {
      state.loading = false
    }
  }

  async function getMineral(name_en: string): Promise<Mineral | null> {
    try {
      return await api.getMineral(name_en)
    } catch (e) {
      console.warn('加载矿物详情失败', e)
      return null
    }
  }

  return { state, filters, loadOptions, load, getMineral }
}
