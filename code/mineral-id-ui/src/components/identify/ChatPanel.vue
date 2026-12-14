<script setup lang="ts">
/** 单一对话框 — 快速/智能体两种模式、图片导入、回答展示与按需解读 */
import { computed, ref, watch } from 'vue'
import { AlertTriangle, Eraser, ImagePlus, Send, Sparkles, Square, X } from 'lucide-vue-next'
import AgentCard from './AgentCard.vue'
import AnswerCard from './AnswerCard.vue'
import { SUGGESTIONS, useChat } from '@/composables/useChat'
import type { Reference } from '@/types/mineral'

const {
  entries, input, attachments, sending, error, scrollRef, mode,
  addImages, removeImage, send, explain, stop, clear,
} = useChat()

/** 模式切换按钮的配置，顺序即展示顺序。 */
const MODES = [
  { value: 'fast', label: '快速', title: '规则打分，毫秒级返回，可附图片' },
  { value: 'agent', label: '智能体', title: '本地模型自主调用工具，需要数秒' },
] as const

const fileInput = ref<HTMLInputElement | null>(null)
const hasAsked = computed(() => entries.value.some((entry) => entry.role === 'user'))

/** 把最新一条回答的知识卡抛给父组件，供侧边栏 Top-3 展示。 */
const emit = defineEmits<{
  cards: [cards: Reference[]]
  openDetail: [nameEn: string]
}>()

/** 最近一条带卡片的回答：旧记录没有 minerals 字段，往前找而不是留空。 */
const latestCards = computed<Reference[]>(() => {
  for (let i = entries.value.length - 1; i >= 0; i -= 1) {
    const entry = entries.value[i]
    const cards = entry.result?.knowledge_cards ?? entry.agent?.minerals ?? []
    if (cards.length) return cards
  }
  return []
})
watch(latestCards, (cards) => emit('cards', cards), { immediate: true })

/**
 * 处理文件选择。
 * @param event change 事件，target 是 file input。
 * @returns 无返回值；清空 value 以便重复选择同一个文件。
 */
function onFileChange(event: Event): void {
  const target = event.target as HTMLInputElement
  if (target.files?.length) void addImages(target.files)
  target.value = ''
}

/**
 * 支持直接粘贴图片。
 * @param event paste 事件，读取剪贴板中的文件。
 * @returns 无返回值；有图片时阻止默认粘贴行为。
 */
function onPaste(event: ClipboardEvent): void {
  const files = Array.from(event.clipboardData?.files ?? [])
  if (files.length) {
    event.preventDefault()
    void addImages(files)
  }
}

/**
 * 处理输入框回车：Enter 发送，Shift+Enter 保留换行。
 * @param event 键盘事件。
 * @returns 无返回值。
 */
function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void send()
  }
}
</script>

<template>
  <div class="mineral-card flex flex-col h-[70vh] min-h-[460px] lg:h-[calc(100vh-260px)]">
    <div class="flex flex-wrap items-center justify-between gap-2 px-4 pt-4">
      <p class="text-xs font-mono text-parchment-faint">描述性质或直接提问，无需填写任何参数</p>
      <div class="flex items-center gap-1">
        <div class="flex items-center rounded-sm border border-parchment/12" role="group" aria-label="问答模式">
          <button
            v-for="item in MODES" :key="item.value" type="button"
            class="px-3 py-1 text-xs transition-colors"
            :class="mode === item.value ? 'bg-chalcopyrite/15 text-chalcopyrite' : 'text-parchment-dim hover:text-parchment'"
            :aria-pressed="mode === item.value" :title="item.title"
            @click="mode = item.value"
          >{{ item.label }}</button>
        </div>
        <button type="button" class="btn-mineral" @click="clear">
          <Eraser class="w-4 h-4" /> 清空
        </button>
      </div>
    </div>

    <div ref="scrollRef" class="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5" aria-live="polite">
      <div v-if="!hasAsked" class="flex flex-col items-center justify-center py-10 text-center">
        <Sparkles class="w-8 h-8 text-chalcopyrite mb-4" />
        <p class="text-sm text-parchment-dim mb-1">说说你手里的矿物，或者想知道什么</p>
        <p class="text-xs text-parchment-faint mb-5">
          {{ mode === 'agent'
            ? '由本地模型自主选择工具作答，需要等待数秒；可附图片交给识别模型'
            : '回答以本地矿物库规则匹配为主，可附图片交给识别模型辅助判断' }}
        </p>
        <div class="flex flex-wrap justify-center gap-1.5 max-w-xl">
          <button
            v-for="suggestion in SUGGESTIONS" :key="suggestion" type="button"
            class="example-chip" @click="send(suggestion)"
          >{{ suggestion }}</button>
        </div>
      </div>

      <div
        v-for="(entry, index) in entries" :key="index"
        class="flex gap-3 animate-fade-up"
        :class="entry.role === 'user' ? 'flex-row-reverse' : 'flex-row'"
      >
        <div
          class="w-9 h-9 flex-shrink-0 flex items-center justify-center rounded-sm border text-sm"
          :class="entry.role === 'user'
            ? 'border-malachite/50 bg-malachite/10 text-malachite'
            : 'border-chalcopyrite/50 bg-chalcopyrite/10 text-chalcopyrite'"
        >
          <span v-if="entry.role === 'user'" class="font-display">你</span>
          <Sparkles v-else class="w-4 h-4" />
        </div>

        <div
          class="max-w-[85%] sm:max-w-[78%] px-4 py-3 rounded-sm text-sm leading-relaxed break-words"
          :class="entry.role === 'user'
            ? 'bg-malachite/12 border border-malachite/25 text-parchment'
            : 'bg-parchment/4 border border-parchment/10 text-parchment'"
        >
          <template v-if="entry.role === 'user'">
            <p class="whitespace-pre-wrap">{{ entry.content }}</p>
            <div v-if="entry.images?.length" class="flex flex-wrap gap-2 mt-2">
              <img
                v-for="image in entry.images" :key="image.data" :src="image.data" :alt="image.name"
                class="w-16 h-16 object-cover rounded-sm border border-parchment/12"
              />
            </div>
          </template>
          <template v-else>
            <AgentCard
              v-if="entry.agent" :result="entry.agent"
              @open-detail="emit('openDetail', $event)"
            />
            <AnswerCard
              v-else-if="entry.result" :result="entry.result"
              :explanation="entry.explanation" :explaining="entry.explaining"
              @explain="explain(index)" @stop="stop"
              @open-detail="emit('openDetail', $event)"
            />
            <p v-else-if="entry.content">{{ entry.content }}</p>
            <div v-else-if="sending" class="flex items-center gap-2 text-xs text-parchment-dim">
              <span class="typing-dots" :aria-label="mode === 'agent' ? '智能体思考中' : '正在匹配'"><i /><i /><i /></span>
              <template v-if="mode === 'agent'">
                智能体正在思考
                <button type="button" class="btn-mineral ml-2" @click="stop">
                  <Square class="w-3.5 h-3.5" /> 停止
                </button>
              </template>
            </div>
          </template>
        </div>
      </div>

      <div v-if="error" class="flex items-start gap-2 text-xs text-hematite border border-hematite/40 bg-hematite/8 px-3 py-2 rounded-sm">
        <AlertTriangle class="w-4 h-4 flex-shrink-0 mt-0.5" />
        <div>
          <p class="font-mono">{{ error }}</p>
          <p class="text-parchment-dim mt-1">若提示无法连接 Ollama，请确认已运行 ollama serve（规则匹配不依赖它）。</p>
        </div>
      </div>
    </div>

    <div class="border-t border-parchment/8 p-4 sm:p-5">
      <div v-if="attachments.length" class="flex flex-wrap gap-2 mb-3">
        <div v-for="(image, index) in attachments" :key="image.data" class="relative">
          <img :src="image.data" :alt="image.name" class="w-14 h-14 object-cover rounded-sm border border-parchment/12" />
          <button
            type="button" :aria-label="`移除 ${image.name}`"
            class="absolute -top-1.5 -right-1.5 w-5 h-5 flex items-center justify-center rounded-full bg-hematite text-ink-900"
            @click="removeImage(index)"
          ><X class="w-3 h-3" /></button>
        </div>
      </div>

      <div class="flex items-end gap-2">
        <input ref="fileInput" type="file" accept="image/*" multiple class="hidden" @change="onFileChange" />
        <button
          type="button" class="btn-mineral h-[52px] w-[52px] flex-shrink-0 justify-center"
          title="导入图片（也可直接粘贴）" aria-label="导入图片" @click="fileInput?.click()"
        ><ImagePlus class="w-4 h-4" /></button>
        <textarea
          v-model="input" rows="2" :disabled="sending"
          aria-label="输入矿物问题"
          placeholder="例如：硬度 7、白色条痕、玻璃光泽，可能是什么？（Enter 发送 / Shift+Enter 换行）"
          class="field-textarea flex-1 !min-h-[52px] resize-none text-sm"
          @keydown="onKeydown" @paste="onPaste"
        />
        <button
          type="button" class="btn-mineral btn-mineral--primary h-[52px] flex-shrink-0"
          :disabled="!input.trim() && !attachments.length" @click="send()"
        >
          <Send class="w-4 h-4" /> <span class="hidden sm:inline">发送</span>
        </button>
      </div>
      <p class="mt-2 text-[10px] font-mono text-parchment-faint">
        图片会交给本地识别服务（未启动时如实提示） · 光谱数据接口已预留
      </p>
    </div>
  </div>
</template>
