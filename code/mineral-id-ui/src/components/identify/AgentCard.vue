<script setup lang="ts">
/** 智能体回答卡 — 模型的文字结论、执行链路、反思提醒与结束状态 */
import { computed, markRaw, ref } from 'vue'
import {
  AlertTriangle, BookOpen, Bot, Brain, ChevronDown, FileText, GitCompare,
  Image, ListFilter, ScanLine, Search,
} from 'lucide-vue-next'
import KnowledgeCard from './KnowledgeCard.vue'
import type { AgentChatResponse } from '@/types/mineral'
import { renderMarkdown } from '@/utils/markdown'

/** @param result 一次智能体对话的完整结果。 */
const props = defineProps<{ result: AgentChatResponse }>()

/** 点击知识卡只向上抛英文名，详情由页面统一加载。 */
const emit = defineEmits<{ openDetail: [nameEn: string] }>()

/** 本轮查到的矿物里取第一张作为对话框知识卡；旧记录可能没有该字段。 */
const topCard = computed(() => props.result.minerals?.[0] ?? null)

/** 工具名到中文动作的映射，链路里每一行都以它开头。 */
const TOOL_VERBS: Record<string, string> = {
  recognize_image: '识别图片',
  match_mineral_properties: '按性质匹配候选矿物',
  search_mineral: '检索矿物库',
  get_mineral_detail: '读取矿物详情',
  compare_spectrum: '比对反射率曲线',
  parse_spectrum_file: '解析光谱文件',
}

/** 每个工具对应的步骤图标；组件对象要 markRaw，避免被响应式代理后告警。 */
const TOOL_ICONS: Record<string, unknown> = {
  recognize_image: markRaw(Image),
  match_mineral_properties: markRaw(ListFilter),
  search_mineral: markRaw(Search),
  get_mineral_detail: markRaw(BookOpen),
  compare_spectrum: markRaw(GitCompare),
  parse_spectrum_file: markRaw(FileText),
}

/** 执行链路默认展开；过程长时用户可自行收起。 */
const expanded = ref(true)

/** 参数过长会撑破卡片，截断后保留可辨识的开头。 */
function truncate(text: string, max = 32): string {
  return text.length > max ? `${text.slice(0, max)}…` : text
}

/**
 * 从入参里挑最有信息量的字段，说明这一步到底查了什么。
 * @param tool 工具名。
 * @param args 模型实际传入的参数。
 * @returns 参数摘要；没有可用参数时返回空串，链路只显示动作。
 */
function describeArgs(tool: string, args: Record<string, unknown>): string {
  const pick = (key: string) => {
    const value = args?.[key]
    return typeof value === 'string' ? value.trim() : ''
  }
  switch (tool) {
    case 'match_mineral_properties':
      return truncate(pick('question'))
    case 'search_mineral':
      return truncate(pick('query'))
    case 'get_mineral_detail':
      return truncate(pick('name_en'))
    case 'recognize_image':
      return pick('image_id')
    case 'parse_spectrum_file': {
      const path = pick('file_path')
      return path ? path.split(/[\\/]/).pop() ?? '' : ''
    }
    case 'compare_spectrum': {
      const a = Array.isArray(args?.spectrum_a) ? args.spectrum_a.length : 0
      const b = Array.isArray(args?.spectrum_b) ? args.spectrum_b.length : 0
      return a && b ? `${a} 点 vs ${b} 点` : ''
    }
    default:
      return ''
  }
}

/** 执行链路的一行：模型的一句思路，或一次工具调用。 */
interface ChainRow {
  key: string
  kind: 'thought' | 'tool'
  icon: unknown
  text: string
  ok: boolean
}

/** 执行链路：把每轮模型写的思路插到该轮工具调用之前，形成「想什么 → 查什么」。 */
const rows = computed<ChainRow[]>(() => {
  const history = props.result.tool_history ?? []
  // 旧记录可能没有 thoughts / minerals 字段，按空数组处理
  const thoughtByStep = new Map(
    (props.result.thoughts ?? []).map((item) => [item.step, item.text]),
  )
  const zhByName = new Map(
    (props.result.minerals ?? []).map((item) => [item.name_en, item.name_zh]),
  )

  const result: ChainRow[] = []
  let currentStep = Number.MIN_SAFE_INTEGER

  history.forEach((item, index) => {
    // 同一轮只在第一条工具调用前插一次思路
    if (item.step !== currentStep) {
      currentStep = item.step
      const thought = thoughtByStep.get(item.step)
      if (thought) {
        result.push({
          key: `thought-${item.trace_id}-${item.step}`,
          kind: 'thought',
          icon: markRaw(Brain),
          text: thought,
          ok: true,
        })
      }
    }

    const verb = TOOL_VERBS[item.tool] ?? item.tool
    let detail = describeArgs(item.tool, item.args ?? {})
    if (item.tool === 'get_mineral_detail' && detail) {
      detail = zhByName.get(detail) ?? detail
    }
    result.push({
      key: `${item.trace_id}-${item.step}-${item.tool}-${index}`,
      kind: 'tool',
      icon: TOOL_ICONS[item.tool] ?? markRaw(ScanLine),
      text: detail ? `${verb}：${detail}` : verb,
      ok: item.ok,
    })
  })

  return result
})

/** 工具调用的次数，用于标题里的「N 步」（思路不算一步）。 */
const toolSteps = computed(() => (props.result.tool_history ?? []).length)

/** 结束状态到中文说明的映射。 */
const STATUS_LABELS: Record<string, string> = {
  ok: '已完成',
  max_loop: '达到轮次上限，未能得出结论',
  need_confirm: '有操作等待确认',
}

const statusLabel = computed(() => STATUS_LABELS[props.result.status] ?? props.result.status)
</script>

<template>
  <div class="space-y-3">
    <!-- eslint-disable-next-line vue/no-v-html -->
    <div
      v-if="props.result.answer"
      class="chat-markdown text-sm leading-relaxed text-parchment"
      v-html="renderMarkdown(props.result.answer)"
    />
    <p v-else class="text-sm text-parchment-dim">智能体没有给出文字结论。</p>

    <!-- 本轮工具实际查到的矿物，取第一张：数据来自矿物库，不是模型复述 -->
    <div v-if="topCard" class="space-y-1.5">
      <p class="text-[10px] font-mono tracking-wider-2 text-parchment-faint">知识卡 · TOP 1 · 矿物库</p>
      <KnowledgeCard :mineral="topCard" :rank="1" highlight @open="emit('openDetail', $event)" />
    </div>

    <!-- 执行链路：模型的思路与工具调用按发生顺序竖排，可折叠 -->
    <div v-if="rows.length" class="border-t border-parchment/10 pt-3">
      <button
        type="button"
        class="flex items-center gap-1.5 text-[10px] font-mono tracking-wider-2 text-parchment-faint hover:text-parchment-dim transition-colors"
        :aria-expanded="expanded"
        @click="expanded = !expanded"
      >
        <span>执行链路 · {{ toolSteps }} 步</span>
        <ChevronDown
          class="w-3 h-3 transition-transform"
          :class="expanded ? '' : '-rotate-90'"
        />
      </button>

      <ul v-if="expanded" class="mt-2 space-y-1.5 border-l border-parchment/10 pl-3">
        <li
          v-for="item in rows" :key="item.key"
          class="flex items-start gap-2 leading-snug"
          :class="[
            item.kind === 'thought' ? 'text-[11px] italic text-parchment-faint' : 'text-[11px]',
            item.kind === 'tool' && !item.ok ? 'text-hematite' : '',
            item.kind === 'tool' && item.ok ? 'text-parchment-dim' : '',
          ]"
        >
          <component
            :is="item.icon"
            class="w-3.5 h-3.5 flex-shrink-0 mt-0.5"
            :class="{
              'text-chalcopyrite/70': item.kind === 'thought',
              'text-hematite': item.kind === 'tool' && !item.ok,
              'text-parchment-faint': item.kind === 'tool' && item.ok,
            }"
          />
          <span class="break-all">{{ item.text }}</span>
          <span v-if="item.kind === 'tool' && !item.ok" class="text-[10px] font-mono flex-shrink-0">失败</span>
        </li>
      </ul>
    </div>

    <!-- 结果校验的提醒与执行中的错误 -->
    <div
      v-if="props.result.reflect_notes?.length || props.result.errors?.length"
      class="space-y-1 border border-chalcopyrite/30 bg-chalcopyrite/8 px-3 py-2 rounded-sm"
    >
      <p
        v-for="(note, index) in props.result.reflect_notes" :key="`note-${index}`"
        class="flex items-start gap-1.5 text-xs text-parchment-dim"
      >
        <AlertTriangle class="w-3.5 h-3.5 flex-shrink-0 mt-0.5 text-chalcopyrite" /> {{ note }}
      </p>
      <p
        v-for="(item, index) in props.result.errors" :key="`error-${index}`"
        class="flex items-start gap-1.5 text-xs text-hematite"
      >
        <AlertTriangle class="w-3.5 h-3.5 flex-shrink-0 mt-0.5" /> {{ item }}
      </p>
    </div>

    <p class="flex items-center gap-1.5 text-[10px] font-mono text-parchment-faint">
      <Bot class="w-3.5 h-3.5" /> 智能体 · {{ statusLabel }} · {{ props.result.trace_id }}
    </p>
  </div>
</template>
