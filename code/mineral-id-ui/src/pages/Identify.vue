<script setup lang="ts">
/** 识别工作台 — 只负责模式切换与组件编排 */
import { ref } from 'vue'
import { MessageCircle, Sliders } from 'lucide-vue-next'
import AppLayout from '@/components/AppLayout.vue'
import CrystalMotif from '@/components/CrystalMotif.vue'
import PropertyForm from '@/components/identify/PropertyForm.vue'
import ResultPanel from '@/components/identify/ResultPanel.vue'
import ChatPanel from '@/components/identify/ChatPanel.vue'
import { useIdentify } from '@/composables/useIdentify'
import type { IdentifyRequest } from '@/types/mineral'

/** 工作台两种模式：表单精确匹配 / 对话式问答。 */
type Mode = 'form' | 'chat'

const mode = ref<Mode>('form')
const { state, identify, retry } = useIdentify()

/**
 * 接收表单提交，转交给识别 composable。
 * @param payload 表单收集到的描述、物理性质与 top_k。
 * @returns 无返回值；请求状态由 state 反应到结果面板。
 */
function onSubmit(payload: IdentifyRequest): void {
  void identify(payload)
}

/**
 * 转发结果面板的重试事件，用上一次的请求参数重发。
 * @returns 无返回值；从未提交过时 composable 的 retry 什么也不做。
 */
function onRetry(): void {
  void retry()
}
</script>

<template>
  <AppLayout>
    <div class="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-8 lg:py-12">
      <header class="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 mb-8">
        <div class="flex items-center gap-5">
          <div class="hidden md:block flex-shrink-0"><CrystalMotif :size="110" /></div>
          <div>
            <h1 class="font-display text-3xl sm:text-4xl lg:text-5xl text-parchment mb-1">矿物识别</h1>
            <p class="text-xs sm:text-sm tracking-wider-2 uppercase text-parchment-dim font-mono">Mineral Identification</p>
            <p class="text-sm text-parchment-dim mt-3 max-w-xl leading-relaxed">
              按物理性质做规则匹配，或用自然语言与本地大模型对话 — 两种方式随你选
            </p>
          </div>
        </div>

        <div class="flex items-center gap-1 p-1 bg-parchment/4 border border-parchment/10 rounded-sm" role="tablist" aria-label="识别方式">
          <button
            type="button" role="tab" :aria-selected="mode === 'form'" :aria-pressed="mode === 'form'"
            class="mode-tab" :class="mode === 'form' ? 'mode-tab--form' : 'text-parchment-dim'"
            @click="mode = 'form'"
          >
            <Sliders class="w-4 h-4" /> 表单识别
          </button>
          <button
            type="button" role="tab" :aria-selected="mode === 'chat'" :aria-pressed="mode === 'chat'"
            class="mode-tab" :class="mode === 'chat' ? 'mode-tab--chat' : 'text-parchment-dim'"
            @click="mode = 'chat'"
          >
            <MessageCircle class="w-4 h-4" /> 对话问答
          </button>
        </div>
      </header>

      <div v-if="mode === 'form'" class="grid grid-cols-1 lg:grid-cols-5 gap-6 lg:gap-8 items-start">
        <div class="lg:col-span-2">
          <PropertyForm :loading="state.loading" @submit="onSubmit" />
        </div>
        <div class="lg:col-span-3">
          <ResultPanel :state="state" @retry="onRetry" />
        </div>
      </div>

      <ChatPanel v-else />
    </div>
  </AppLayout>
</template>
