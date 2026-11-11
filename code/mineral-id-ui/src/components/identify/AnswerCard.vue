<script setup lang="ts">
/** 结构化回答卡 — 候选矿物、命中依据、资料摘要与按需解读 */
import { computed } from 'vue'
import { marked } from 'marked'
import { Activity, ImageOff, Loader2, Sparkles, Square } from 'lucide-vue-next'
import type { AskResponse } from '@/types/mineral'

/**
 * @param result 一次快速问答的完整结果。
 * @param explanation 按需生成的 LLM 解读文本，可为空。
 * @param explaining 是否正在流式生成解读。
 */
const props = defineProps<{
  result: AskResponse
  explanation?: string
  explaining?: boolean
}>()

/** explain 触发白话解读；stop 中断正在进行的解读。 */
const emit = defineEmits<{ explain: []; stop: [] }>()

// breaks: true 让单个换行也渲染成 <br>，更贴近口语分行
marked.setOptions({ gfm: true, breaks: true })

const FIELD_LABELS: Record<string, string> = {
  hardness: '硬度', hardness_range: '硬度区间', streak: '条痕', luster: '光泽',
  specific_gravity: '比重', crystal_system: '晶系', color: '颜色',
  crystal_habit: '晶习', transparency: '透明度', key_identifiers: '鉴定特征',
  cleavage: '解理',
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
 * @returns 保留一位小数的字符串（不含百分号）。
 */
function percent(score: number): string {
  return (score * 100).toFixed(1)
}

/**
 * 格式化硬度区间。
 * @param lo 下限，可为 null。
 * @param hi 上限，可为 null。
 * @returns `—` / 单个数字 / `lo – hi`。
 */
function hardness(lo: number | null, hi: number | null): string {
  if (lo == null && hi == null) return '—'
  if (lo === hi) return `${lo}`
  return `${lo} – ${hi}`
}

/**
 * 把模型回复的 Markdown 转成 HTML。
 * @param text 原始文本；空串直接返回空串。
 * @returns 供 v-html 使用的 HTML 字符串，内容来自本地 Ollama 回复。
 */
function renderMarkdown(text: string): string {
  return text ? marked.parse(text) as string : ''
}

/** 抽取到的性质，压成一行便于用户核对抽取是否准确。 */
const extractedText = computed(() =>
  Object.entries(props.result.extracted)
    .map(([key, value]) => `${fieldLabel(key)}: ${Array.isArray(value) ? value.join('/') : value}`)
    .join(' · '),
)
</script>

<template>
  <div class="space-y-3">
    <p class="text-sm leading-relaxed text-parchment">{{ props.result.summary }}</p>

    <!-- 规则匹配候选 -->
    <ol v-if="props.result.candidates.length" class="space-y-2">
      <li
        v-for="(candidate, index) in props.result.candidates" :key="candidate.name_en"
        class="mineral-card p-3" :class="{ 'border-malachite/40': index === 0 }"
      >
        <div class="flex flex-wrap items-baseline gap-2">
          <span class="font-mono text-xs text-parchment-faint">{{ index + 1 }}</span>
          <h4 class="font-display text-base text-parchment">{{ candidate.name_zh }}</h4>
          <span class="text-xs font-mono text-parchment-dim">{{ candidate.name_en }}</span>
          <span class="ml-auto text-xs font-mono text-chalcopyrite">{{ percent(candidate.score) }}%</span>
        </div>
        <div class="mt-2 h-1 bg-parchment/10 rounded-full overflow-hidden">
          <div class="h-full rounded-full score-bar" :style="{ width: `${Math.min(candidate.score * 100, 100)}%` }" />
        </div>
        <div v-if="candidate.matched_fields.length" class="flex flex-wrap gap-1 mt-2">
          <span
            v-for="field in candidate.matched_fields" :key="field"
            class="text-[10px] font-mono px-2 py-0.5 rounded-sm border border-parchment/12 text-parchment-dim"
          >{{ fieldLabel(field) }}</span>
        </div>
      </li>
    </ol>

    <!-- 对比型提问检索到的资料 -->
    <div v-else-if="props.result.references.length" class="space-y-2">
      <div v-for="item in props.result.references" :key="item.name_en" class="mineral-card p-3">
        <div class="flex flex-wrap items-baseline gap-2">
          <h4 class="font-display text-base text-parchment">{{ item.name_zh }}</h4>
          <span class="text-xs font-mono text-parchment-dim">{{ item.name_en }}</span>
          <span class="ml-auto text-xs font-mono text-chalcopyrite">{{ item.formula }}</span>
        </div>
        <p class="mt-1.5 text-xs text-parchment-dim">
          硬度 {{ hardness(item.hardness_min, item.hardness_max) }} · 条痕 {{ item.streak || '—' }} ·
          光泽 {{ item.luster || '—' }} · 晶系 {{ item.crystal_system || '—' }}
        </p>
      </div>
    </div>

    <!-- 附件状态：图片占位与光谱契约都如实展示，不伪造识别结果 -->
    <p v-if="props.result.images.attached" class="flex items-center gap-1.5 text-xs text-parchment-faint">
      <ImageOff class="w-3.5 h-3.5" />
      已附加 {{ props.result.images.attached }} 张图片 · {{ props.result.images.message }}
    </p>
    <p v-if="props.result.spectrum_received" class="flex items-center gap-1.5 text-xs text-parchment-faint">
      <Activity class="w-3.5 h-3.5" /> 光谱数据已接收（预留接口，暂不参与匹配）
    </p>

    <details v-if="extractedText" class="text-xs text-parchment-faint">
      <summary class="cursor-pointer font-mono">识别到的性质</summary>
      <p class="mt-1.5 leading-relaxed">{{ extractedText }}</p>
    </details>

    <!-- 按需解读 -->
    <!-- eslint-disable-next-line vue/no-v-html -->
    <div v-if="props.explanation" class="chat-markdown text-sm leading-relaxed text-parchment-dim" v-html="renderMarkdown(props.explanation)" />
    <button v-if="!props.explaining && !props.explanation" type="button" class="btn-mineral" @click="emit('explain')">
      <Sparkles class="w-4 h-4" /> 让模型详细说说
    </button>
    <div v-if="props.explaining" class="flex items-center gap-2 text-xs text-parchment-dim">
      <Loader2 class="w-3.5 h-3.5 animate-spin" /> 正在生成解读…
      <button type="button" class="btn-mineral ml-auto" @click="emit('stop')">
        <Square class="w-3.5 h-3.5" /> 停止
      </button>
    </div>

    <p class="text-[10px] font-mono text-parchment-faint">
      {{ props.result.response_time_ms.toFixed(0) }} ms ·
      {{ props.result.source === 'rules' ? '规则匹配' : '资料检索' }}
    </p>
  </div>
</template>
