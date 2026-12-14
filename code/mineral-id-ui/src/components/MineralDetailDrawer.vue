<script setup lang="ts">
/** 矿物详情抽屉 — 图鉴页与知识卡共用，Teleport 到 body 避免层级隔离 */
import { ref, watch } from 'vue'
import { Loader2, X } from 'lucide-vue-next'
import type { Mineral } from '@/types/mineral'
import { displayValue, formatRange } from '@/utils/format'

const props = defineProps<{
  open: boolean
  mineral: Mineral | null
  loading?: boolean
  error?: string | null
  /** 要展示的图片 URL：图鉴传全量分批结果，知识卡传 3 张示例图。 */
  images?: string[]
  /** 该矿物的图片总数；只在 paged 模式下显示计数。 */
  imageTotal?: number
  imagesLoading?: boolean
  imagesError?: string | null
  /** 左图右文两栏布局，仅图鉴使用。 */
  twoColumn?: boolean
  /** 分批加载模式：显示“已加载/共 N 张”和“加载更多”。 */
  paged?: boolean
}>()

const emit = defineEmits<{ close: []; loadMore: [] }>()

// 点击缩略图后在上方放大展示；切换矿物时复位
const preview = ref<string | null>(null)
watch(() => props.mineral?.name_en, () => { preview.value = null })
</script>

<template>
  <Teleport to="body">
    <!-- 直接按开关状态决定位置与透明度，不依赖过渡动画：
         动画需要逐帧推进，页面被节流或暂停时会停在屏幕外，用户点了卡片却看不到内容 -->
    <div
      class="fixed inset-0 z-50 flex justify-end overflow-hidden"
      :class="props.open ? 'opacity-100' : 'opacity-0 pointer-events-none'"
      :aria-hidden="!props.open"
    >
      <div class="absolute inset-0 bg-ink-900/70 backdrop-blur-sm" @click="emit('close')" />

      <aside
        class="relative w-full h-full bg-ink-800 border-l border-parchment/12 overflow-y-auto shadow-2xl"
        :class="[
          props.twoColumn ? 'max-w-5xl' : 'max-w-md',
          props.open ? 'translate-x-0' : 'translate-x-full',
        ]"
      >
        <div v-if="props.mineral" class="p-6 lg:p-8">
          <div class="flex justify-end mb-4">
            <button
              type="button" @click="emit('close')"
              class="w-9 h-9 flex items-center justify-center border border-parchment/12 rounded-sm text-parchment-dim hover:text-parchment hover:border-chalcopyrite/40 transition-colors"
              aria-label="关闭详情"
            >
              <X class="w-4 h-4" />
            </button>
          </div>

          <Loader2 v-if="props.loading" class="w-5 h-5 text-chalcopyrite animate-spin mb-4" />
          <p v-if="props.error" class="text-xs font-mono text-hematite mb-4">{{ props.error }}</p>

          <h2 class="font-display text-4xl text-parchment mb-1">{{ props.mineral.name_zh }}</h2>
          <p class="font-mono text-sm text-parchment-dim mb-3">{{ props.mineral.name_en }}</p>
          <p class="font-mono text-base text-chalcopyrite mb-6">{{ props.mineral.formula }}</p>

          <!-- 图鉴：左图右文；知识卡：先属性后 3 张示例图 -->
          <div class="flex gap-6" :class="props.twoColumn ? 'flex-row' : 'flex-col'">
            <div
              v-if="props.images?.length || props.imagesLoading"
              class="min-w-0"
              :class="props.twoColumn ? 'w-[46%] shrink-0 order-1' : 'order-2 mt-6'"
            >
              <div class="flex items-baseline justify-between mb-2">
                <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite">图片</h3>
                <span v-if="props.paged" class="text-[10px] font-mono text-parchment-faint">
                  已加载 {{ props.images?.length ?? 0 }} / 共 {{ props.imageTotal ?? 0 }} 张
                </span>
              </div>

              <button
                v-if="preview" type="button" class="block w-full mb-2 group"
                aria-label="收起放大图" @click="preview = null"
              >
                <img :src="preview" alt="放大预览" class="w-full rounded-sm border border-parchment/12" />
                <span class="text-[10px] font-mono text-parchment-faint group-hover:text-parchment">点击收起</span>
              </button>

              <div class="grid gap-1.5" :class="props.twoColumn ? 'grid-cols-3' : 'grid-cols-3'">
                <button
                  v-for="(image, index) in props.images" :key="image" type="button"
                  class="aspect-square overflow-hidden rounded-sm border transition-colors"
                  :class="preview === image ? 'border-chalcopyrite' : 'border-parchment/10 hover:border-chalcopyrite/50'"
                  :aria-label="`查看第 ${index + 1} 张图片`" @click="preview = image"
                >
                  <img :src="image" :alt="`${props.mineral.name_zh} 第 ${index + 1} 张`" loading="lazy" class="w-full h-full object-cover" />
                </button>
              </div>

              <p v-if="props.imagesError" class="mt-2 text-[10px] font-mono text-hematite">{{ props.imagesError }}</p>

              <!-- 分批加载提示只在图鉴出现 -->
              <template v-if="props.paged">
                <div v-if="props.imagesLoading" class="mt-2 flex items-center gap-2 text-[10px] font-mono text-parchment-faint">
                  <Loader2 class="w-3 h-3 animate-spin" /> 正在加载图片…
                </div>
                <button
                  v-else-if="(props.images?.length ?? 0) < (props.imageTotal ?? 0)" type="button"
                  class="mt-2 w-full text-[11px] font-mono py-1.5 border border-parchment/12 rounded-sm text-parchment-dim hover:text-parchment hover:border-chalcopyrite/40 transition-colors"
                  @click="emit('loadMore')"
                >
                  加载更多（还有 {{ (props.imageTotal ?? 0) - (props.images?.length ?? 0) }} 张）
                </button>
              </template>
            </div>

            <div class="min-w-0" :class="props.twoColumn ? 'flex-1 order-2' : 'order-1'">
              <dl class="grid grid-cols-2 gap-y-4 gap-x-6 mb-6 pb-6 border-b border-parchment/8">
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">矿物大类</dt>
                  <dd class="font-mono text-sm text-parchment">
                    {{ props.mineral.mineral_class }}<span v-if="props.mineral.subclass"> · {{ props.mineral.subclass }}</span>
                  </dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">晶系</dt>
                  <dd class="font-mono text-sm text-parchment">{{ displayValue(props.mineral.crystal_system) }}</dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">硬度</dt>
                  <dd class="font-mono text-sm text-parchment">
                    {{ formatRange(props.mineral.hardness_min, props.mineral.hardness_max) }}
                  </dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">比重</dt>
                  <dd class="font-mono text-sm text-parchment">
                    {{ formatRange(props.mineral.specific_gravity_min, props.mineral.specific_gravity_max) }}
                  </dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">条痕</dt>
                  <dd class="font-mono text-sm text-parchment">{{ displayValue(props.mineral.streak) }}</dd>
                </div>
                <div>
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">光泽</dt>
                  <dd class="font-mono text-sm text-parchment">{{ displayValue(props.mineral.luster) }}</dd>
                </div>
                <div v-if="props.mineral.cleavage">
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">解理</dt>
                  <dd class="font-mono text-sm text-parchment">{{ props.mineral.cleavage }}</dd>
                </div>
                <div v-if="props.mineral.fracture">
                  <dt class="text-[10px] tracking-wider-2 uppercase text-parchment-faint mb-1">断口</dt>
                  <dd class="font-mono text-sm text-parchment">{{ props.mineral.fracture }}</dd>
                </div>
              </dl>

              <div v-if="props.mineral.description_zh" class="mb-6">
                <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">描述</h3>
                <p class="text-sm text-parchment leading-relaxed">{{ props.mineral.description_zh }}</p>
              </div>

              <div v-if="props.mineral.key_identifiers.length > 0" class="mb-6">
                <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">关键鉴定特征</h3>
                <ul class="space-y-1">
                  <li v-for="(k, i) in props.mineral.key_identifiers" :key="i" class="text-sm text-parchment-dim flex gap-2">
                    <span class="text-chalcopyrite">◆</span>
                    <span>{{ k }}</span>
                  </li>
                </ul>
              </div>

              <div class="space-y-4 mb-6">
                <div v-if="props.mineral.crystal_habit.length > 0">
                  <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">晶习</h3>
                  <div class="flex flex-wrap gap-1.5">
                    <span v-for="h in props.mineral.crystal_habit" :key="h" class="text-[11px] font-mono px-1.5 py-0.5 bg-parchment/5 text-parchment-dim border border-parchment/10 rounded-sm">{{ h }}</span>
                  </div>
                </div>
                <div v-if="props.mineral.color_typical.length > 0">
                  <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">典型颜色</h3>
                  <div class="flex flex-wrap gap-1.5">
                    <span
                      v-for="(c, i) in props.mineral.color_typical"
                      :key="c + i"
                      class="inline-flex items-center gap-1.5 text-[11px] font-mono px-1.5 py-0.5 bg-parchment/5 text-parchment-dim border border-parchment/10 rounded-sm"
                    >
                      <i
                        class="inline-block w-2 h-2 rounded-full border border-parchment/20"
                        :style="{ background: props.mineral.color_swatches?.[i] || '#9A968A' }"
                      />
                      {{ c }}
                    </span>
                  </div>
                </div>
                <div v-if="props.mineral.color_varieties.length > 0">
                  <h3 class="text-[10px] tracking-wider-2 uppercase text-chalcopyrite mb-2">颜色变种</h3>
                  <div class="flex flex-wrap gap-1.5">
                    <span v-for="c in props.mineral.color_varieties" :key="c" class="text-[11px] font-mono px-1.5 py-0.5 bg-amethyst/10 text-amethyst border border-amethyst/30 rounded-sm">{{ c }}</span>
                  </div>
                </div>
              </div>

              <div v-if="props.mineral.source" class="text-[10px] font-mono text-parchment-faint pt-4 border-t border-parchment/8">
                Source · {{ props.mineral.source }}
              </div>
            </div>
          </div>
        </div>

        <div v-else class="p-8 flex flex-col items-center justify-center h-full text-center">
          <Loader2 v-if="props.loading" class="w-6 h-6 text-chalcopyrite animate-spin mb-3" />
          <p v-if="props.error" class="text-xs font-mono text-hematite">{{ props.error }}</p>
          <p v-else class="text-xs text-parchment-faint">正在加载矿物详情…</p>
          <button type="button" class="btn-mineral mt-4" @click="emit('close')">关闭</button>
        </div>
      </aside>
    </div>
  </Teleport>
</template>
