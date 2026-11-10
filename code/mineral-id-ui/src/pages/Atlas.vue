<script setup lang="ts">
// ============================================================
// Atlas — 矿物图鉴页面
// 从后端分页拉取矿物列表，支持关键字搜索 + 晶系/大类筛选
// 点击卡片弹出右侧抽屉（Teleport 到 body），展示完整矿物性质
// ============================================================
import { onMounted, ref, watch } from 'vue'
import { Search, Loader2, X, AlertTriangle, Layers } from 'lucide-vue-next'
import AppLayout from '@/components/AppLayout.vue'
import MineralCard from '@/components/MineralCard.vue'
import { useMinerals } from '@/composables/useMinerals'
import type { Mineral } from '@/types/mineral'

const { state, filters, showAll, loadOptions, load, loadAll, getMineral } = useMinerals()

/** 当前查看详情的矿物 */
const selectedMineral = ref<Mineral | null>(null)
/** 详情加载中（列表数据可能不完整，需重新请求完整详情） */
const loadingDetail = ref(false)
/** 详情抽屉是否打开 */
const drawerOpen = ref(false)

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
 * 打开矿物详情抽屉。
 * @param m 列表卡片传来的矿物摘要，先立即展示避免等待白屏。
 * @returns 无返回值；随后异步拉取完整详情替换摘要，
 *          请求失败时保留原摘要，不把抽屉清空。
 */
async function openDetail(m: Mineral) {
  drawerOpen.value = true
  selectedMineral.value = m
  loadingDetail.value = true
  // 列表接口可能少返回某些字段，详情另发一次请求
  const full = await getMineral(m.name_en)
  if (full) selectedMineral.value = full
  loadingDetail.value = false
}

/**
 * 关闭详情抽屉。
 * @returns 无返回值；selectedMineral 保留，下次打开时先显示上一条的缓存。
 */
function closeDrawer() {
  drawerOpen.value = false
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

    <!-- 详情抽屉 — 使用 Teleport 渲染到 <body> 层，避免 transform/overflow 等 CSS 隔离问题 -->
    <Teleport to="body">
      <transition name="drawer">
        <div v-if="drawerOpen" class="fixed inset-0 z-50 flex justify-end">
          <!-- 遮罩 -->
          <div class="absolute inset-0 bg-ink-900/70 backdrop-blur-sm" @click="closeDrawer" />

          <!-- 抽屉本体 -->
          <aside class="relative w-full max-w-md h-full bg-ink-800 border-l border-parchment/12 overflow-y-auto shadow-2xl">
            <div v-if="selectedMineral" class="p-6 lg:p-8">
              <!-- 关闭 -->
              <div class="flex justify-end mb-4">
                <button
                  @click="closeDrawer"
                  class="w-9 h-9 flex items-center justify-center border border-parchment/12 rounded-sm text-parchment-dim hover:text-parchment hover:border-chalcopyrite/40 transition-colors"
                >
                  <X class="w-4 h-4" />
                </button>
              </div>

              <Loader2 v-if="loadingDetail" class="w-5 h-5 text-chalcopyrite animate-spin mb-4" />

              <!-- 标题 -->
              <h2 class="font-display text-4xl text-parchment mb-1">{{ selectedMineral.name_zh }}</h2>
              <p class="font-mono text-sm text-parchment-dim mb-3">{{ selectedMineral.name_en }}</p>
              <p class="font-mono text-base text-chalcopyrite mb-6">{{ selectedMineral.formula }}</p>

              <!-- 关键参数表 -->
              <dl class="grid grid-cols-2 gap-y-4 gap-x-6 mb-6 pb-6 border-b border-parchment/8">
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">矿物大类</dt>
                  <dd class="font-mono text-sm text-parchment">{{ selectedMineral.mineral_class }}<span v-if="selectedMineral.subclass"> · {{ selectedMineral.subclass }}</span></dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">晶系</dt>
                  <dd class="font-mono text-sm text-parchment">{{ selectedMineral.crystal_system || '—' }}</dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">硬度</dt>
                  <dd class="font-mono text-sm text-parchment">
                    {{ selectedMineral.hardness_min }}{{ selectedMineral.hardness_max !== selectedMineral.hardness_min ? ' – ' + selectedMineral.hardness_max : '' }}
                  </dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">比重</dt>
                  <dd class="font-mono text-sm text-parchment">
                    {{ selectedMineral.specific_gravity_min }}{{ selectedMineral.specific_gravity_max !== selectedMineral.specific_gravity_min ? ' – ' + selectedMineral.specific_gravity_max : '' }}
                  </dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">条痕</dt>
                  <dd class="font-mono text-sm text-parchment">{{ selectedMineral.streak || '—' }}</dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">光泽</dt>
                  <dd class="font-mono text-sm text-parchment">{{ selectedMineral.luster || '—' }}</dd>
                </div>
                <div v-if="selectedMineral.cleavage">
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">解理</dt>
                  <dd class="font-mono text-sm text-parchment">{{ selectedMineral.cleavage }}</dd>
                </div>
                <div v-if="selectedMineral.fracture">
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">断口</dt>
                  <dd class="font-mono text-sm text-parchment">{{ selectedMineral.fracture }}</dd>
                </div>
              </dl>

              <!-- 描述 -->
              <div v-if="selectedMineral.description_zh" class="mb-6">
                <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">描述</h3>
                <p class="text-sm text-parchment leading-relaxed">{{ selectedMineral.description_zh }}</p>
              </div>

              <!-- 关键鉴定特征 -->
              <div v-if="selectedMineral.key_identifiers.length > 0" class="mb-6">
                <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">关键鉴定特征</h3>
                <ul class="space-y-1">
                  <li v-for="(k, i) in selectedMineral.key_identifiers" :key="i" class="text-sm text-parchment-dim flex gap-2">
                    <span class="text-chalcopyrite">◆</span>
                    <span>{{ k }}</span>
                  </li>
                </ul>
              </div>

              <!-- 晶习 / 颜色 / 透明度 -->
              <div class="space-y-4 mb-6">
                <div v-if="selectedMineral.crystal_habit.length > 0">
                  <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">晶习</h3>
                  <div class="flex flex-wrap gap-1.5">
                    <span v-for="h in selectedMineral.crystal_habit" :key="h" class="text-[11px] font-mono px-1.5 py-0.5 bg-parchment/5 text-parchment-dim border border-parchment/10 rounded-sm">{{ h }}</span>
                  </div>
                </div>
                <div v-if="selectedMineral.color_typical.length > 0">
                  <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">典型颜色</h3>
                  <div class="flex flex-wrap gap-1.5">
                    <span v-for="c in selectedMineral.color_typical" :key="c" class="text-[11px] font-mono px-1.5 py-0.5 bg-parchment/5 text-parchment-dim border border-parchment/10 rounded-sm">{{ c }}</span>
                  </div>
                </div>
                <div v-if="selectedMineral.color_varieties.length > 0">
                  <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">颜色变种</h3>
                  <div class="flex flex-wrap gap-1.5">
                    <span v-for="c in selectedMineral.color_varieties" :key="c" class="text-[11px] font-mono px-1.5 py-0.5 bg-amethyst/10 text-amethyst border border-amethyst/30 rounded-sm">{{ c }}</span>
                  </div>
                </div>
              </div>

              <!-- 来源 -->
              <div v-if="selectedMineral.source" class="text-[10px] font-mono text-parchment-faint pt-4 border-t border-parchment/8">
                Source · {{ selectedMineral.source }}
              </div>
            </div>
          </aside>
        </div>
      </transition>
    </Teleport>
  </AppLayout>
</template>

<style scoped>
.drawer-enter-active,
.drawer-leave-active {
  transition: opacity 0.25s ease;
}
.drawer-enter-active aside,
.drawer-leave-active aside {
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.drawer-enter-from,
.drawer-leave-to {
  opacity: 0;
}
.drawer-enter-from aside,
.drawer-leave-to aside {
  transform: translateX(100%);
}
</style>
