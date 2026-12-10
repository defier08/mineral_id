<script setup lang="ts">
/** 矿物详情抽屉 — 图鉴页与知识卡共用，Teleport 到 body 避免层级隔离 */
import { Loader2, X } from 'lucide-vue-next'
import type { Mineral } from '@/types/mineral'
import { displayValue, formatRange } from '@/utils/format'

const props = defineProps<{
  open: boolean
  mineral: Mineral | null
  loading?: boolean
  error?: string | null
}>()

const emit = defineEmits<{ close: [] }>()
</script>

<template>
  <Teleport to="body">
    <transition name="drawer">
      <div v-if="props.open" class="fixed inset-0 z-50 flex justify-end">
        <div class="absolute inset-0 bg-ink-900/70 backdrop-blur-sm" @click="emit('close')" />

        <aside class="relative w-full max-w-md h-full bg-ink-800 border-l border-parchment/12 overflow-y-auto shadow-2xl">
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
                  <span v-for="c in props.mineral.color_typical" :key="c" class="text-[11px] font-mono px-1.5 py-0.5 bg-parchment/5 text-parchment-dim border border-parchment/10 rounded-sm">{{ c }}</span>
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

          <div v-else class="p-8 flex flex-col items-center justify-center h-full text-center">
            <Loader2 v-if="props.loading" class="w-6 h-6 text-chalcopyrite animate-spin mb-3" />
            <p v-if="props.error" class="text-xs font-mono text-hematite">{{ props.error }}</p>
            <p v-else class="text-xs text-parchment-faint">正在加载矿物详情…</p>
            <button type="button" class="btn-mineral mt-4" @click="emit('close')">关闭</button>
          </div>
        </aside>
      </div>
    </transition>
  </Teleport>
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
