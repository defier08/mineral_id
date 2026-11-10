<script setup lang="ts">
/** 识别结果 — 加载骨架、错误重试、空态引导与候选列表 */
import { AlertTriangle, RotateCcw, Search, Sparkles, Clock3 } from 'lucide-vue-next'
import type { IdentifyState } from '@/composables/useIdentify'

/**
 * @param state 识别状态，本组件只读；加载、错误、空态与结果都由它驱动。
 */
const props = defineProps<{ state: IdentifyState }>()

/** retry 事件由错误态按钮触发，实际重发逻辑在父组件的 composable 里。 */
const emit = defineEmits<{ retry: [] }>()

/** 后端维度名 → 中文标签；未收录的维度原样显示，不会显示成空白。 */
const FIELD_LABELS: Record<string, string> = {
  hardness: '硬度', streak: '条痕', luster: '光泽', specific_gravity: '比重',
  crystal_system: '晶系', color: '颜色', crystal_habit: '晶习',
  transparency: '透明度', key_identifiers: '鉴定特征', cleavage: '解理',
}

/**
 * 把后端维度名转成人能看懂的中文。
 * @param field 维度名，如 `specific_gravity`。
 * @returns 中文标签；映射表里没有时返回原字段名。
 */
function fieldLabel(field: string): string {
  return FIELD_LABELS[field] ?? field
}

/**
 * 把 0-1 的得分格式化成百分比文本。
 * @param score 加权得分。
 * @returns 保留一位小数的字符串（不含百分号，由模板拼接）。
 */
function percent(score: number): string {
  return (score * 100).toFixed(1)
}
</script>

<template>
  <section aria-label="识别结果" aria-live="polite">
    <header class="flex flex-wrap items-center justify-between gap-3 mb-5">
      <h2 class="font-display text-xl text-parchment">识别结果</h2>
      <div v-if="props.state.results.length" class="flex items-center gap-4 text-xs font-mono">
        <span class="text-parchment-dim">{{ props.state.results.length }} 个候选</span>
        <span class="text-chalcopyrite flex items-center gap-1">
          <Clock3 class="w-3 h-3" /> {{ props.state.responseTimeMs.toFixed(0) }} ms
        </span>
      </div>
    </header>

    <!-- 加载骨架 -->
    <div v-if="props.state.loading" class="space-y-3" aria-label="识别中">
      <div v-for="i in 3" :key="i" class="mineral-card p-5 animate-pulse">
        <div class="flex gap-4">
          <div class="w-10 h-10 rounded-sm bg-parchment/10" />
          <div class="flex-1 space-y-3">
            <div class="h-4 w-1/3 rounded bg-parchment/10" />
            <div class="h-3 w-2/3 rounded bg-parchment/6" />
            <div class="h-2 w-full rounded bg-parchment/6" />
          </div>
        </div>
      </div>
      <p class="text-center text-xs text-parchment-faint font-mono pt-2">
        规则匹配中，填写描述时还会调用本地大模型
      </p>
    </div>

    <!-- 错误 -->
    <div v-else-if="props.state.error" class="mineral-card p-6 border-hematite/30">
      <div class="flex items-start gap-4">
        <AlertTriangle class="w-6 h-6 text-hematite flex-shrink-0 mt-0.5" />
        <div class="flex-1">
          <h3 class="font-display text-lg text-parchment mb-1">识别失败</h3>
          <p class="text-sm text-parchment-dim mb-4">{{ props.state.error }}</p>
          <button type="button" class="btn-mineral" @click="emit('retry')">
            <RotateCcw class="w-4 h-4" /> 重试
          </button>
        </div>
      </div>
    </div>

    <!-- 结果 -->
    <template v-else-if="props.state.results.length">
      <div v-if="props.state.interpretation" class="mineral-card p-5 mb-5 border-amethyst/25">
        <h3 class="font-display text-sm text-parchment mb-2 flex items-center gap-2">
          <Sparkles class="w-4 h-4 text-amethyst" /> 结果解读
        </h3>
        <p class="text-sm leading-relaxed text-parchment-dim whitespace-pre-line">{{ props.state.interpretation }}</p>
      </div>

      <ol class="space-y-3">
        <li
          v-for="(result, index) in props.state.results" :key="result.name_en"
          class="mineral-card p-4 sm:p-5 transition-colors hover:border-chalcopyrite/25"
          :class="{ 'border-malachite/40': index === 0 }"
        >
          <div class="flex items-start gap-3 sm:gap-4">
            <span
              class="flex-shrink-0 w-9 h-9 sm:w-10 sm:h-10 flex items-center justify-center rounded-sm font-mono text-base"
              :class="index === 0 ? 'bg-malachite/20 text-malachite' : 'bg-parchment/10 text-parchment-dim'"
            >{{ index + 1 }}</span>

            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <h3 class="font-display text-lg text-parchment">{{ result.name_zh }}</h3>
                <span class="text-xs font-mono text-parchment-dim">{{ result.name_en }}</span>
                <span class="ml-auto text-xs font-mono text-chalcopyrite">{{ percent(result.score) }}%</span>
              </div>

              <div class="mt-2 h-1.5 bg-parchment/10 rounded-full overflow-hidden">
                <div
                  class="h-full rounded-full score-bar"
                  :style="{ width: `${Math.min(result.score * 100, 100)}%` }"
                />
              </div>

              <div v-if="result.matched_fields.length" class="flex flex-wrap gap-1.5 mt-3">
                <span
                  v-for="field in result.matched_fields" :key="field"
                  class="text-[10px] font-mono px-2 py-0.5 rounded-sm border border-parchment/12 text-parchment-dim"
                >{{ fieldLabel(field) }}</span>
              </div>
            </div>
          </div>
        </li>
      </ol>
    </template>

    <!-- 空态 -->
    <div v-else class="mineral-card flex flex-col items-center justify-center py-16 px-6 text-center">
      <div class="w-16 h-16 mb-5 flex items-center justify-center border border-parchment/12 rounded-full">
        <Search class="w-7 h-7 text-parchment-faint" />
      </div>
      <p class="text-parchment-dim text-sm mb-2">
        {{ props.state.hasSearched ? '没有找到符合条件的矿物' : '填写物理性质或输入一段描述后开始识别' }}
      </p>
      <p class="text-parchment-faint text-xs leading-relaxed max-w-sm">
        {{ props.state.hasSearched
          ? '可以放宽条件、减少填写项，或改用自然语言描述再试一次'
          : '规则引擎按硬度、条痕、光泽等维度打分；填写描述时由本地大模型补提取性质' }}
      </p>
    </div>
  </section>
</template>
