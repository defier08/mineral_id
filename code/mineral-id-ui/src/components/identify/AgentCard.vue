<script setup lang="ts">
/** 智能体回答卡 — 模型的文字结论、调用过的工具、反思提醒与结束状态 */
import { computed } from 'vue'
import { AlertTriangle, Bot } from 'lucide-vue-next'
import KnowledgeCard from './KnowledgeCard.vue'
import type { AgentChatResponse } from '@/types/mineral'
import { renderMarkdown } from '@/utils/markdown'

/** @param result 一次智能体对话的完整结果。 */
const props = defineProps<{ result: AgentChatResponse }>()

/** 点击知识卡只向上抛英文名，详情由页面统一加载。 */
const emit = defineEmits<{ openDetail: [nameEn: string] }>()

/** 本轮查到的矿物里取第一张作为对话框知识卡；旧记录可能没有该字段。 */
const topCard = computed(() => props.result.minerals?.[0] ?? null)

/** 后端工具名到中文名称的映射，用于向用户说明智能体查了什么。 */
const TOOL_LABELS: Record<string, string> = {
  recognize_image: '图片识别',
  match_mineral_properties: '性质匹配',
  search_mineral: '资料检索',
  get_mineral_detail: '矿物详情',
  compare_spectrum: '光谱比对',
}

/** 结束状态到中文说明的映射。 */
const STATUS_LABELS: Record<string, string> = {
  ok: '已完成',
  max_loop: '达到轮次上限，未能得出结论',
  need_confirm: '有操作等待确认',
}

/** 工具调用记录，附上中文名与列表内唯一的 key。 */
const steps = computed(() =>
  props.result.tool_history.map((item, index) => ({
    ...item,
    label: TOOL_LABELS[item.tool] ?? item.tool,
    key: `${item.trace_id}-${item.step}-${item.tool}-${index}`,
  })),
)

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

    <!-- 调用过的工具：让用户看到结论是基于哪些查询得出的 -->
    <div v-if="steps.length" class="space-y-1.5">
      <p class="text-[10px] font-mono tracking-wider-2 text-parchment-faint">调用过的工具</p>
      <div class="flex flex-wrap gap-1.5">
        <span
          v-for="item in steps" :key="item.key"
          class="text-[10px] font-mono px-2 py-0.5 rounded-sm border"
          :class="item.ok
            ? 'border-parchment/12 text-parchment-dim'
            : 'border-hematite/40 text-hematite'"
        >第 {{ item.step + 1 }} 轮 · {{ item.label }}{{ item.ok ? '' : '（失败）' }}</span>
      </div>
    </div>

    <!-- 结果校验的提醒与执行中的错误 -->
    <div
      v-if="props.result.reflect_notes.length || props.result.errors.length"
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
