<script setup lang="ts">
/** 对话面板 — 多轮问答、流式回复、参考矿物与中断/重试 */
import { computed } from 'vue'
import { marked } from 'marked'
import {
  AlertTriangle, BookOpen, Eraser, Send, Sparkles, Square, RotateCcw,
} from 'lucide-vue-next'
import ContextPanel from './ContextPanel.vue'
import { CHAT_SUGGESTIONS, useChat } from '@/composables/useChat'

// breaks: true 让模型输出里的单个换行也渲染成 <br>，对话排版更贴近口语分行
marked.setOptions({ gfm: true, breaks: true })

const {
  messages, input, sending, error, contextMinerals, showContext, scrollRef,
  send, retry, stop, clear,
} = useChat()

/** 是否已有用户提问，用于决定示例短语是否还显示。 */
const hasUserMessage = computed(() => messages.value.some((message) => message.role === 'user'))

/**
 * 把模型回复的 Markdown 转成 HTML。
 * @param text 原始文本；空串直接返回空串，避免解析出空的段落。
 * @returns 供 v-html 使用的 HTML 字符串。内容来自本地 Ollama 回复，
 *          不是用户提交的可信来源之外的第三方输入。
 */
function renderMarkdown(text: string): string {
  return text ? marked.parse(text) as string : ''
}

/**
 * 处理输入框回车：Enter 发送，Shift+Enter 保留换行。
 * @param event 键盘事件。
 * @returns 无返回值；命中 Enter 时阻止默认换行并调用 send。
 */
function onKeydown(event: KeyboardEvent): void {
  if (event.key === 'Enter' && !event.shiftKey) {
    event.preventDefault()
    void send()
  }
}
</script>

<template>
  <div class="grid grid-cols-1 lg:grid-cols-4 gap-5">
    <ContextPanel v-if="showContext && contextMinerals.length" :minerals="contextMinerals" class="lg:col-span-1 order-2 lg:order-1" />

    <section class="order-1 lg:order-2" :class="showContext && contextMinerals.length ? 'lg:col-span-3' : 'lg:col-span-4'" aria-label="矿物学对话">
      <div class="flex flex-wrap items-center justify-end gap-2 mb-3">
        <button
          v-if="contextMinerals.length" type="button" class="btn-mineral"
          :class="{ 'btn-mineral--primary': showContext }"
          :aria-pressed="showContext" @click="showContext = !showContext"
        >
          <BookOpen class="w-4 h-4" /> 参考资料 {{ contextMinerals.length }}
        </button>
        <button type="button" class="btn-mineral" @click="clear">
          <Eraser class="w-4 h-4" /> 清空
        </button>
      </div>

      <div class="mineral-card flex flex-col h-[70vh] min-h-[420px] lg:h-[calc(100vh-300px)]">
        <div ref="scrollRef" class="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5" aria-live="polite">
          <div
            v-for="(message, index) in messages" :key="index"
            class="flex gap-3 animate-fade-up" :class="message.role === 'user' ? 'flex-row-reverse' : 'flex-row'"
          >
            <div
              class="w-9 h-9 flex-shrink-0 flex items-center justify-center rounded-sm border text-sm"
              :class="message.role === 'user'
                ? 'border-malachite/50 bg-malachite/10 text-malachite'
                : 'border-chalcopyrite/50 bg-chalcopyrite/10 text-chalcopyrite'"
            >
              <span v-if="message.role === 'user'" class="font-display">你</span>
              <Sparkles v-else class="w-4 h-4" />
            </div>

            <div
              class="max-w-[85%] sm:max-w-[78%] px-4 py-3 rounded-sm text-sm leading-relaxed break-words"
              :class="message.role === 'user'
                ? 'bg-malachite/12 border border-malachite/25 text-parchment whitespace-pre-wrap'
                : 'bg-parchment/4 border border-parchment/10 text-parchment chat-markdown'"
            >
              <span v-if="!message.content && message.role === 'assistant' && sending" class="typing-dots" aria-label="正在回复">
                <i /><i /><i />
              </span>
              <!-- eslint-disable-next-line vue/no-v-html -->
              <div v-else-if="message.role === 'assistant'" v-html="renderMarkdown(message.content)" />
              <span v-else>{{ message.content }}</span>
              <span
                v-if="message.role === 'assistant' && sending && index === messages.length - 1 && message.content"
                class="inline-block w-1.5 h-4 ml-0.5 bg-chalcopyrite align-middle animate-pulse"
              />
            </div>
          </div>

          <div v-if="error" class="flex items-start gap-2 text-xs text-hematite border border-hematite/40 bg-hematite/8 px-3 py-2 rounded-sm">
            <AlertTriangle class="w-4 h-4 flex-shrink-0 mt-0.5" />
            <div>
              <p class="font-mono">{{ error }}</p>
              <p class="text-parchment-dim mt-1">请确认 Ollama 已启动（ollama serve）并已拉取 qwen2.5:3b 模型。</p>
              <button type="button" class="btn-mineral mt-2" @click="retry">
                <RotateCcw class="w-4 h-4" /> 重试
              </button>
            </div>
          </div>
        </div>

        <div v-if="!hasUserMessage" class="px-4 sm:px-6 pb-3 flex flex-wrap gap-1.5">
          <button
            v-for="suggestion in CHAT_SUGGESTIONS" :key="suggestion" type="button"
            class="example-chip" @click="send(suggestion)"
          >{{ suggestion }}</button>
        </div>

        <div class="border-t border-parchment/8 p-4 sm:p-5">
          <div class="flex items-end gap-3">
            <textarea
              v-model="input" rows="2" :disabled="sending"
              aria-label="输入矿物学问题"
              placeholder="问问关于矿物的问题…（Enter 发送 / Shift+Enter 换行）"
              class="field-textarea flex-1 !min-h-[52px] resize-none text-sm"
              @keydown="onKeydown"
            />
            <button
              v-if="!sending" type="button" class="btn-mineral btn-mineral--primary h-[52px] flex-shrink-0"
              :disabled="!input.trim()" @click="send()"
            >
              <Send class="w-4 h-4" /> <span class="hidden sm:inline">发送</span>
            </button>
            <button v-else type="button" class="btn-mineral h-[52px] flex-shrink-0 !border-hematite/50 !text-hematite" @click="stop">
              <Square class="w-4 h-4" /> <span class="hidden sm:inline">停止</span>
            </button>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>
