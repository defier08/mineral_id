<script setup lang="ts">
/** 矿物问答 — 单一对话框入口，零参数 */
import AppLayout from '@/components/AppLayout.vue'
import CrystalMotif from '@/components/CrystalMotif.vue'
import ChatPanel from '@/components/identify/ChatPanel.vue'
</script>

<template>
  <AppLayout>
    <div class="max-w-[1100px] mx-auto px-4 sm:px-6 lg:px-10 py-8 lg:py-12">
      <header class="flex items-center gap-5 mb-8">
        <div class="hidden md:block flex-shrink-0"><CrystalMotif :size="96" /></div>
        <div>
          <h1 class="font-display text-3xl sm:text-4xl lg:text-5xl text-parchment mb-1">矿物问答</h1>
          <p class="text-xs sm:text-sm tracking-wider-2 uppercase text-parchment-dim font-mono">Mineral Q&amp;A</p>
          <p class="text-sm text-parchment-dim mt-3 max-w-2xl leading-relaxed">
            用一句话描述你看到的矿物，或点名两种矿物做对比。规则引擎即时给出候选与命中依据；
            需要更口语的解释时，再让本地模型补充。
          </p>
        </div>
      </header>

      <ChatPanel />
    </div>
  </AppLayout>
</template>
