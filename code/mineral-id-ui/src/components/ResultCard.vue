<script setup lang="ts">
// ============================================================
// ResultCard — 识别结果卡片（物理/自然语言识别共用）
// 展示一条匹配结果，包含：
//   排名序号 / 矿物中英文名 / 得分条 / 命中字段徽章 / 匹配细节折叠面板
// 当 Top1 与 Top2 分差 > 0.2 时显示"高置信"标签
// ============================================================
import { computed } from 'vue'
import type { MatchResult } from '@/types/mineral'

const props = defineProps<{
  result: MatchResult
  rank: number              // 排名序号（1-based）
  isTop: boolean            // 是否为第一名
  gapToNext?: number | null // 与下一名的分差（仅 Top1 有效）
}>()

/** 得分条宽度百分比 — 得分越高，进度条越长，最低保底 2% */
const barWidth = computed(() => `${Math.max(2, props.result.score * 100)}%`)

/** 高低置信判断：Top1 且与 Top2 分差 > 0.2 即为高置信 */
const highConfidence = computed(() =>
  props.isTop && props.gapToNext !== null && props.gapToNext !== undefined && props.gapToNext > 0.2
)
</script>

<template>
  <article
    class="mineral-card p-4 lg:p-5 transition-all hover:border-chalcopyrite/30 hover:shadow-lg hover:shadow-chalcopyrite/5"
    :class="{ 'border-malachite/40 bg-malachite/5': isTop && highConfidence }"
  >
    <div class="flex items-start gap-4">
      <!-- 排名编号 -->
      <div class="flex-shrink-0 flex flex-col items-center pt-1">
        <span
          class="font-display text-3xl leading-none"
          :class="isTop ? 'text-chalcopyrite' : 'text-parchment-dim'"
        >{{ String(rank).padStart(2, '0') }}</span>
        <div v-if="isTop" class="w-px h-6 bg-chalcopyrite/40 mt-1" />
      </div>

      <!-- 主体 -->
      <div class="flex-1 min-w-0">
        <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1 mb-2">
          <h3 class="font-display text-xl text-parchment truncate">
            {{ result.name_zh }}
          </h3>
          <span class="font-mono text-xs text-parchment-dim truncate">
            {{ result.name_en }}
          </span>
          <span
            v-if="isTop"
            class="text-[10px] tracking-wider-2 uppercase px-1.5 py-0.5 border border-chalcopyrite/40 text-chalcopyrite rounded-sm"
          >
            Top 1
          </span>
          <span
            v-if="highConfidence"
            class="text-[10px] tracking-wider-2 uppercase px-1.5 py-0.5 border border-malachite/50 text-malachite rounded-sm"
          >
            高置信
          </span>
        </div>

        <!-- 得分条 -->
        <div class="flex items-center gap-3 mb-3">
          <div class="flex-1 h-1 bg-parchment/8 rounded-sm overflow-hidden">
            <div class="h-full score-bar transition-all duration-500" :style="{ width: barWidth }" />
          </div>
          <span class="font-mono text-sm text-parchment w-14 text-right">
            {{ result.score.toFixed(3) }}
          </span>
        </div>

        <!-- 命中字段徽章 -->
        <div v-if="result.matched_fields.length > 0" class="flex flex-wrap gap-1.5 mb-2">
          <span
            v-for="f in result.matched_fields"
            :key="f"
            class="text-[10px] font-mono tracking-wide px-1.5 py-0.5 bg-parchment/5 text-parchment-dim border border-parchment/10 rounded-sm"
          >
            {{ f }}
          </span>
        </div>

        <!-- 细节 -->
        <details v-if="Object.keys(result.details).length > 0" class="text-xs text-parchment-dim">
          <summary class="cursor-pointer hover:text-parchment select-none tracking-wider-2 uppercase text-[10px]">
            匹配细节
          </summary>
          <ul class="mt-2 space-y-1 font-mono leading-relaxed">
            <li v-for="(v, k) in result.details" :key="k" class="flex gap-2">
              <span class="text-parchment-faint shrink-0">{{ k }}:</span>
              <span class="text-parchment-dim">{{ v }}</span>
            </li>
          </ul>
        </details>
      </div>
    </div>
  </article>
</template>
