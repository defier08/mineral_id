// ============================================================
// useMinerals — 矿物图鉴 Composable
// 管理矿物列表的加载、筛选和详情查看
// 筛选条件变化时自动重新请求后端
// ============================================================
import { reactive, ref } from 'vue'
import { api } from '@/lib/api'
import type { Mineral, MineralOptions } from '@/types/mineral'

/** 图鉴页面状态 */
interface AtlasState {
  loading: boolean
  error: string | null
  items: Mineral[]            // 当前筛选后的矿物列表
  total: number               // 总数
  options: MineralOptions     // 筛选项（晶系列表、大类列表）
}

export function useMinerals() {
  const state = reactive<AtlasState>({
    loading: false,
    error: null,
    items: [],
    total: 0,
    options: { crystal_systems: [], mineral_classes: [] },
  })

  /** 筛选条件：晶系、矿物大类、关键字 */
  const filters = ref({
    crystal_system: '',
    mineral_class: '',
    q: '',
  })

  /** 加载筛选项（晶系和矿物大类去重列表，用于下拉框） */
  async function loadOptions(): Promise<void> {
    try {
      state.options = await api.getOptions()
    } catch (e) {
      // 静默失败 — 筛选项为空不影响列表展示
      console.warn('加载筛选项失败', e)
    }
  }

  /** 当前是否展示全部矿物（默认只展示前 20 种） */
  const showAll = ref(false)

  /**
   * 加载矿物列表
   * 默认只展示图片数量 > 100 的前 20 种矿物
   * showAll=true 时加载全部（不限图片数量）
   */
  async function load(): Promise<void> {
    state.loading = true
    state.error = null
    try {
      const limit = showAll.value ? 200 : 20
      const minImageCount = showAll.value ? undefined : 101  // 图片 >100 才纳入
      const res = await api.listMinerals({
        crystal_system: filters.value.crystal_system || undefined,
        mineral_class: filters.value.mineral_class || undefined,
        q: filters.value.q || undefined,
        limit,
        offset: 0,
        min_image_count: minImageCount,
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

  /** 展开：加载全部矿物 */
  async function loadAll(): Promise<void> {
    showAll.value = true
    await load()
  }

  /**
   * 按英文名获取单个矿物完整详情
   * @returns 完整 Mineral 对象，失败返回 null
   */
  async function getMineral(name_en: string): Promise<Mineral | null> {
    try {
      return await api.getMineral(name_en)
    } catch (e) {
      console.warn('加载矿物详情失败', e)
      return null
    }
  }

  return { state, filters, showAll, loadOptions, load, loadAll, getMineral }
}
