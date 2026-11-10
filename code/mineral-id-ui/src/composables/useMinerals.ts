// 矿物图鉴状态 — 列表加载、筛选、展开与详情查看
import { reactive, ref } from 'vue'
import { api } from '@/lib/api'
import type { Mineral, MineralOptions } from '@/types/mineral'

/** 图鉴页面的响应式状态。 */
interface AtlasState {
  loading: boolean
  error: string | null
  /** 当前筛选结果。 */
  items: Mineral[]
  /** 满足筛选条件的总数，不受分页影响。 */
  total: number
  /** 下拉框的可选项。 */
  options: MineralOptions
}

/**
 * 图鉴页面的状态与操作。
 * @returns state、filters、showAll，以及 loadOptions / load / loadAll /
 *          getMineral 四个方法。筛选条件变化由页面负责 watch 后调用 load。
 */
export function useMinerals() {
  const state = reactive<AtlasState>({
    loading: false,
    error: null,
    items: [],
    total: 0,
    options: { crystal_systems: [], mineral_classes: [] },
  })

  /** 筛选条件；空串表示不限制，由 load 转成 undefined 再发给后端。 */
  const filters = ref({
    crystal_system: '',
    mineral_class: '',
    q: '',
  })

  /** 是否展开显示全部矿物（默认只看图片充足的 20 种）。 */
  const showAll = ref(false)

  /**
   * 加载筛选项下拉列表。
   * @returns 无返回值；失败只打印警告，因为筛选项为空不影响列表展示。
   */
  async function loadOptions(): Promise<void> {
    try {
      state.options = await api.getOptions()
    } catch (e) {
      console.warn('加载筛选项失败', e)
    }
  }

  /**
   * 按当前筛选条件加载矿物列表，并就地更新 state。
   * @returns 无返回值；成功写入 items/total，失败写入 error 并清空列表。
   *          默认只取图片数 > 100 的前 20 条，showAll 时放宽到 200 条且不限图片数。
   */
  async function load(): Promise<void> {
    state.loading = true
    state.error = null
    try {
      const limit = showAll.value ? 200 : 20
      // 传 0 而非 undefined：后端只有收到该参数才会统计图片数量，
      // 不传的话每条记录的 image_count 会恒为 0
      const minImageCount = showAll.value ? 0 : 101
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

  /**
   * 展开为全部矿物并重新加载。
   * @returns 无返回值；等价于把 showAll 置为 true 后调用 load。
   */
  async function loadAll(): Promise<void> {
    showAll.value = true
    await load()
  }

  /**
   * 按英文名获取单个矿物的完整详情。
   * @param name_en 矿物英文名。
   * @returns 完整的 Mineral；请求失败时打印警告并返回 null，由调用方决定是否保留摘要数据。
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
