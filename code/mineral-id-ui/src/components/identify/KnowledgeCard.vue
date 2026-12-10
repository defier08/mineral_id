<script setup lang="ts">
/** 知识卡 — 直接展示矿物库文档，用于对话框 Top-1 与侧边栏 Top-3 */
import type { Reference } from '@/types/mineral'
import { displayValue, formatRange } from '@/utils/format'

const props = withDefaults(defineProps<{
  mineral: Reference
  rank?: number | null
  highlight?: boolean
}>(), {
  rank: null,
  highlight: false,
})

/** 点击知识卡只向上抛英文名，详情由页面统一加载。 */
const emit = defineEmits<{ open: [nameEn: string] }>()
</script>

<template>
  <article
    class="mineral-card p-3 cursor-pointer transition-colors hover:border-chalcopyrite/50"
    :class="props.highlight ? 'border-chalcopyrite/50 bg-chalcopyrite/5' : ''"
    role="button" tabindex="0"
    @click="emit('open', props.mineral.name_en)"
    @keydown.enter="emit('open', props.mineral.name_en)"
    @keydown.space.prevent="emit('open', props.mineral.name_en)"
  >
    <div class="flex flex-wrap items-baseline gap-2">
      <span v-if="props.rank != null" class="font-mono text-[10px] text-parchment-faint">TOP {{ props.rank }}</span>
      <h4 class="font-display text-base text-parchment">{{ props.mineral.name_zh }}</h4>
      <span class="text-xs font-mono text-parchment-dim">{{ props.mineral.name_en }}</span>
      <span
        v-if="props.highlight" class="ml-auto text-[10px] font-mono px-1.5 py-0.5 rounded-sm border border-chalcopyrite/40 text-chalcopyrite"
      >首选</span>
    </div>

    <p class="font-mono text-xs text-chalcopyrite/80 mt-1">{{ displayValue(props.mineral.formula) }}</p>

    <dl class="grid grid-cols-2 gap-x-3 gap-y-1.5 mt-2 text-xs">
      <div>
        <dt class="text-[9px] tracking-wider-2 uppercase text-parchment-faint">硬度</dt>
        <dd class="font-mono text-parchment">{{ formatRange(props.mineral.hardness_min, props.mineral.hardness_max) }}</dd>
      </div>
      <div>
        <dt class="text-[9px] tracking-wider-2 uppercase text-parchment-faint">晶系</dt>
        <dd class="font-mono text-parchment truncate">{{ displayValue(props.mineral.crystal_system) }}</dd>
      </div>
      <div>
        <dt class="text-[9px] tracking-wider-2 uppercase text-parchment-faint">条痕</dt>
        <dd class="font-mono text-parchment truncate">{{ displayValue(props.mineral.streak) }}</dd>
      </div>
      <div>
        <dt class="text-[9px] tracking-wider-2 uppercase text-parchment-faint">光泽</dt>
        <dd class="font-mono text-parchment truncate">{{ displayValue(props.mineral.luster) }}</dd>
      </div>
    </dl>

    <p v-if="props.mineral.mineral_class" class="mt-2 text-[10px] font-mono text-parchment-faint">
      {{ props.mineral.mineral_class }}
    </p>
  </article>
</template>
