// 矿物详情抽屉状态 — 图鉴页与问答页共用，统一“打开 → 拉取完整文档与图片 → 展示”的流程
import { ref } from 'vue'
import { api } from '@/lib/api'
import type { Mineral } from '@/types/mineral'
import { toErrorMessage } from '@/utils/format'

const IMAGE_PAGE_SIZE = 48

export function useMineralDetail() {
  const isOpen = ref(false)
  const mineral = ref<Mineral | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  const images = ref<string[]>([])
  const imageTotal = ref(0)
  const imagesLoading = ref(false)
  const imagesError = ref<string | null>(null)
  // 当前打开的矿物名，防止切换矿物时旧请求把图片写进新详情
  let currentName = ''

  /**
   * 加载一段图片并追加到列表。
   * @param nameEn 矿物英文名。
   * @param offset 起始序号，0 表示重新加载。
   * @returns 无返回值；失败时写入 imagesError，已加载的图片保留。
   */
  async function loadImages(nameEn: string, offset: number): Promise<void> {
    imagesLoading.value = true
    imagesError.value = null
    try {
      const page = await api.getMineralImages(nameEn, offset, IMAGE_PAGE_SIZE)
      if (currentName !== nameEn) return
      images.value = offset === 0 ? page.images : [...images.value, ...page.images]
      imageTotal.value = page.total
    } catch (e) {
      if (currentName === nameEn) imagesError.value = toErrorMessage(e, '加载图片失败')
    } finally {
      if (currentName === nameEn) imagesLoading.value = false
    }
  }

  /**
   * 打开详情并加载完整文档；withImages 为 true 时才加载图片。
   * @param nameEn 矿物英文名。
   * @param fallback 已有摘要时传入，请求期间先展示它；失败时保留它。
   * @param withImages 只在图鉴需要图片；问答侧边栏的知识卡只展示属性。
   */
  async function open(
    nameEn: string,
    fallback: Mineral | null = null,
    withImages = false,
  ): Promise<void> {
    currentName = nameEn
    isOpen.value = true
    loading.value = true
    error.value = null
    mineral.value = fallback
    images.value = []
    imageTotal.value = 0
    imagesError.value = null
    if (withImages) void loadImages(nameEn, 0)
    try {
      const detail = await api.getMineral(nameEn)
      if (currentName === nameEn) mineral.value = detail
    } catch (e) {
      if (currentName === nameEn) {
        error.value = toErrorMessage(e, '加载矿物详情失败')
        if (!fallback) mineral.value = null
      }
    } finally {
      if (currentName === nameEn) loading.value = false
    }
  }

  /**
   * 继续加载下一批图片。
   * @returns 无返回值；没有更多、正在加载或缺矿物名时直接返回。
   */
  function loadMoreImages(): void {
    const nameEn = mineral.value?.name_en
    if (!nameEn || imagesLoading.value) return
    if (images.value.length >= imageTotal.value) return
    void loadImages(nameEn, images.value.length)
  }

  /** 关闭抽屉；不清空 mineral，便于再次打开时复用缓存。 */
  function close(): void {
    isOpen.value = false
  }

  return {
    isOpen, mineral, loading, error, images, imageTotal, imagesLoading, imagesError,
    open, close, loadMoreImages,
  }
}
