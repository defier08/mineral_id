<script setup lang="ts">
// ============================================================
// Atlas — 矿物图鉴页面
// 从后端分页拉取矿物列表，支持关键字搜索 + 晶系/大类筛选
// 点击卡片弹出右侧抽屉（Teleport 到 body），展示完整矿物性质
// ============================================================
import { onMounted, watch } from 'vue'
import { Search, Loader2, X, AlertTriangle, Layers } from 'lucide-vue-next'
import AppLayout from '@/components/AppLayout.vue'
import MineralCard from '@/components/MineralCard.vue'
import MineralDetailDrawer from '@/components/MineralDetailDrawer.vue'
import { useMinerals } from '@/composables/useMinerals'
import { useMineralDetail } from '@/composables/useMineralDetail'
import type { Mineral } from '@/types/mineral'

const { state, filters, showAll, loadOptions, load, loadAll } = useMinerals()
const {
  isOpen: drawerOpen,
  mineral: selectedMineral,
  loading: loadingDetail,
  images: detailImages,
  imageTotal: detailImageTotal,
  imagesLoading: detailImagesLoading,
  imagesError: detailImagesError,
  open: loadDetail,
  close: closeDrawer,
  loadMoreImages: loadMoreDetailImages,
} = useMineralDetail()

// 页面挂载时同时加载筛选项和矿物列表
onMounted(async () => {
  await Promise.all([loadOptions(), load()])
})

// 筛选条件变化时自动重新加载列表（深度监听）
watch(filters, () => load(), { deep: true })

/**
 * 清空所有筛选条件，由 watch 自动触发列表重载。
 * @returns 无返回值。
 */
function clearFilters() {
  filters.value = { crystal_system: '', mineral_class: '', q: '' }
}

/**
 * 打开详情：先用列表摘要填充抽屉，再异步拉取完整文档和全部图片。
 * @param mineral 列表卡片传来的矿物摘要。
 * @returns 无返回值；失败时 useMineralDetail 会保留摘要，不清空抽屉。
 */
function openDetail(mineral: Mineral): void {
  void loadDetail(mineral.name_en, mineral, true)
}
</script>

<template>
  <AppLayout>
    <div class="max-w-[1440px] mx-auto px-6 lg:px-10 py-12">
      <!-- 页头 -->
      <div class="mb-10">
        <div class="flex items-center gap-2 mb-3">
          <span class="w-8 h-px bg-amethyst/60" />
          <span class="text-[10px] tracking-wider-2 uppercase text-amethyst">A Catalogue of Specimens</span>
        </div>
        <h1 class="font-display text-4xl lg:text-5xl text-parchment mb-3">
          矿物图鉴
        </h1>
        <p class="text-sm text-parchment-dim max-w-2xl">
          收录数据库中的矿物标本卡片。点击任一卡片查看完整性质表，或使用筛选栏按晶系、矿物大类快速定位。
        </p>
      </div>

      <!-- 筛选栏 -->
      <div class="mineral-card p-4 mb-8 flex flex-wrap items-end gap-4">
        <div class="flex-1 min-w-[200px]">
          <label class="field-label">关键字</label>
          <div class="relative">
            <Search class="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-parchment-faint" />
            <input
              v-model="filters.q"
              type="text"
              placeholder="按中英文名搜索..."
              class="field-input pl-9"
            />
          </div>
        </div>

        <div class="w-48">
          <label class="field-label">晶系</label>
          <select v-model="filters.crystal_system" class="field-select">
            <option value="">全部</option>
            <option v-for="c in state.options.crystal_systems" :key="c" :value="c">{{ c }}</option>
          </select>
        </div>

        <div class="w-48">
          <label class="field-label">矿物大类</label>
          <select v-model="filters.mineral_class" class="field-select">
            <option value="">全部</option>
            <option v-for="c in state.options.mineral_classes" :key="c" :value="c">{{ c }}</option>
          </select>
        </div>

        <button class="btn-mineral" @click="clearFilters">
          <X class="w-4 h-4" />
          <span>清空</span>
        </button>

        <div class="ml-auto flex items-center gap-3">
          <span class="text-xs text-parchment-dim font-mono">
            {{ showAll ? `共 ${state.total} 种矿物` : `${state.total} 种矿物（图片 &gt; 100 张）` }}
          </span>
          <button
            v-if="!showAll"
            class="text-xs text-chalcopyrite hover:text-chalcopyrite/80 transition-colors"
            @click="loadAll"
          >
            查看全部矿物
          </button>
        </div>
      </div>

      <!-- 错误 -->
      <div v-if="state.error" class="mineral-card p-4 mb-6 border-hematite/40 flex items-start gap-3">
        <AlertTriangle class="w-5 h-5 text-hematite flex-shrink-0 mt-0.5" />
        <div>
          <p class="text-sm text-parchment mb-1">加载矿物列表失败</p>
          <p class="text-xs font-mono text-parchment-dim">{{ state.error }}</p>
        </div>
      </div>

      <!-- 加载 -->
      <div v-if="state.loading" class="flex flex-col items-center py-20">
        <Loader2 class="w-8 h-8 text-chalcopyrite animate-spin mb-3" />
        <p class="text-xs text-parchment-dim tracking-wider-2 uppercase">加载图鉴中…</p>
      </div>

      <!-- 空状态 -->
      <div v-else-if="state.items.length === 0" class="mineral-card p-16 text-center">
        <Layers class="w-12 h-12 text-parchment-faint mx-auto mb-4" />
        <p class="font-display text-2xl text-parchment mb-2">没有匹配的标本</p>
        <p class="text-sm text-parchment-dim">尝试调整筛选条件，或清空所有筛选。</p>
      </div>

      <!-- 卡片网格 -->
      <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
        <MineralCard
          v-for="m in state.items"
          :key="m.name_en"
          :mineral="m"
          @click="openDetail"
          class="animate-fade-up"
        />
      </div>
    </div>

    <!-- 详情抽屉：左图右文，图片分批加载 -->
    <MineralDetailDrawer
      :open="drawerOpen" :mineral="selectedMineral" :loading="loadingDetail"
      :images="detailImages" :image-total="detailImageTotal"
      :images-loading="detailImagesLoading" :images-error="detailImagesError"
      two-column paged
      @close="closeDrawer" @load-more="loadMoreDetailImages"
    />
  </AppLayout>
</template>
