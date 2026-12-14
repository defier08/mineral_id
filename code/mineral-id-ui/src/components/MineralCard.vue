<script setup lang="ts">
// ============================================================
// MineralCard — 矿物图鉴中的单个矿物信息卡片
// 展示：示例图 / 大类色条 / 中英文名 / 化学式 / 硬度/晶系/光泽 / 颜色色块 / 图片数量
// 点击触发 emit('click')，在 Atlas 页面中弹出详情对话框
// ============================================================
import { computed } from 'vue'
import type { Mineral } from '@/types/mineral'
import { formatRange } from '@/utils/format'

const props = defineProps<{
  mineral: Mineral
}>()

const emit = defineEmits<{
  click: [mineral: Mineral]
}>()

/**
 * 矿物大类对应的顶部色条颜色。
 * 后端已把分类统一成中文，且带子类后缀（如「链状硅酸盐（辉石族）」），
 * 所以按关键词包含匹配父类，不能用全等查表。
 */
const CLASS_PALETTE: Array<[string, string]> = [
  ['硅酸盐', '#3D8B6E'],
  ['碳酸盐', '#7A5A8E'],
  ['氧化物', '#B0473A'],
  ['硫化物', '#C9A24B'],
  ['硫盐', '#C9A24B'],
  ['卤化物', '#5E9EA0'],
  ['硫酸盐', '#D4824B'],
  ['自然元素', '#E8E4D8'],
  ['磷酸盐', '#7A6F5E'],
  ['硼酸盐', '#9A5A4B'],
]

/**
 * 按矿物大类取强调色，用于顶部色条与标签边框。
 * @returns 十六进制色值；未收录的大类回落到中性灰。
 */
const accentColor = computed(() => {
  const name = props.mineral.mineral_class || ''
  return CLASS_PALETTE.find(([key]) => name.includes(key))?.[1] ?? '#9A968A'
})

/** 硬度区间显示文本，规则统一由 formatRange 提供。 */
const hardnessRange = computed(() =>
  formatRange(props.mineral.hardness_min, props.mineral.hardness_max),
)

/**
 * 取最多 3 张示例图 URL。
 * @returns URL 数组；字段缺失时返回空数组，模板据此显示占位图。
 */
const samples = computed(() => (props.mineral.sample_images || []).slice(0, 3))
</script>

<template>
  <article
    class="mineral-card overflow-hidden cursor-pointer group transition-all hover:-translate-y-1 hover:border-chalcopyrite/40 hover:shadow-xl hover:shadow-chalcopyrite/10"
    @click="emit('click', mineral)"
  >
    <!-- 顶部色块条 -->
    <div class="h-1.5" :style="{ background: accentColor }" />

    <!-- 示例图 -->
    <div v-if="samples.length > 0" class="flex gap-1 px-4 pt-3">
      <div
        v-for="(url, i) in samples"
        :key="i"
        class="relative overflow-hidden rounded-sm bg-ink-900/40 border border-parchment/8 flex-1"
        :class="samples.length === 1 ? 'h-36' : samples.length === 2 ? 'h-32' : 'h-28'"
      >
        <img
          :src="url"
          :alt="`${mineral.name_zh} 示例 ${i + 1}`"
          class="w-full h-full object-cover transition-transform group-hover:scale-105"
          loading="lazy"
        />
      </div>
    </div>

    <div class="p-5">
      <div class="flex items-baseline justify-between gap-2 mb-1">
        <h3 class="font-display text-2xl text-parchment group-hover:text-chalcopyrite transition-colors">
          {{ mineral.name_zh }}
        </h3>
        <span
          class="text-[9px] tracking-wider-2 uppercase font-mono px-1.5 py-0.5 rounded-sm"
          :style="{
            color: accentColor,
            border: `1px solid ${accentColor}40`,
          }"
        >
          {{ mineral.mineral_class }}
        </span>
      </div>
      <div class="flex items-baseline justify-between gap-2 mb-3">
        <p class="font-mono text-xs text-parchment-dim">{{ mineral.name_en }}</p>
        <!-- 变种单独成卡：物性继承母体，用徽章注明来源，避免被当成独立矿物种 -->
        <span
          v-if="mineral.is_variety"
          class="text-[9px] tracking-wider-2 px-1.5 py-0.5 rounded-sm text-chalcopyrite/80 border border-chalcopyrite/30 whitespace-nowrap shrink-0"
          :title="mineral.variety_of ? `${mineral.variety_of} 的变种` : '矿物族或系列成员'"
        >
          变种
        </span>
      </div>

      <!-- 化学式 -->
      <p class="font-mono text-sm text-chalcopyrite/80 mb-4">{{ mineral.formula }}</p>

      <!-- 关键参数 -->
      <dl class="grid grid-cols-3 gap-3 text-xs">
        <div>
          <dt class="text-[9px] tracking-wider-2 uppercase text-parchment-faint mb-0.5">硬度</dt>
          <dd class="font-mono text-parchment">{{ hardnessRange }}</dd>
        </div>
        <div>
          <dt class="text-[9px] tracking-wider-2 uppercase text-parchment-faint mb-0.5">晶系</dt>
          <dd class="font-mono text-parchment truncate">{{ mineral.crystal_system || '—' }}</dd>
        </div>
        <div>
          <dt class="text-[9px] tracking-wider-2 uppercase text-parchment-faint mb-0.5">光泽</dt>
          <dd class="font-mono text-parchment truncate">{{ mineral.luster || '—' }}</dd>
        </div>
      </dl>

      <!-- 颜色色块 + 图片数量 -->
      <div class="mt-4 flex items-center gap-1.5">
        <div v-if="mineral.color_typical.length > 0" class="flex items-center gap-1.5">
          <span class="text-[9px] tracking-wider-2 uppercase text-parchment-faint mr-1">色</span>
          <span
            v-for="(c, i) in mineral.color_typical.slice(0, 5)"
            :key="c + i"
            class="inline-block w-2.5 h-2.5 rounded-full border border-parchment/20"
            :style="{ background: mineral.color_swatches?.[i] || '#9A968A' }"
            :title="c"
          />
        </div>
        <span v-if="mineral.image_count > 0" class="ml-auto text-[9px] font-mono text-parchment-faint">
          {{ mineral.image_count }} 张图
        </span>
      </div>
    </div>
  </article>
</template>
