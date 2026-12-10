// 矿物详情抽屉状态 — 图鉴页与问答页共用，统一“打开 → 拉取完整文档 → 展示”的流程
import { ref } from 'vue'
import { api } from '@/lib/api'
import type { Mineral } from '@/types/mineral'
import { toErrorMessage } from '@/utils/format'

export function useMineralDetail() {
  const isOpen = ref(false)
  const mineral = ref<Mineral | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  /**
   * 打开详情并加载完整文档。
   * @param nameEn 矿物英文名。
   * @param fallback 已有摘要时传入，请求期间先展示它；失败时保留它。
   */
  async function open(nameEn: string, fallback: Mineral | null = null): Promise<void> {
    isOpen.value = true
    loading.value = true
    error.value = null
    mineral.value = fallback
    try {
      mineral.value = await api.getMineral(nameEn)
    } catch (e) {
      error.value = toErrorMessage(e, '加载矿物详情失败')
      if (!fallback) mineral.value = null
    } finally {
      loading.value = false
    }
  }

  /** 关闭抽屉；不清空 mineral，便于再次打开时复用缓存。 */
  function close(): void {
    isOpen.value = false
  }

  return { isOpen, mineral, loading, error, open, close }
}
