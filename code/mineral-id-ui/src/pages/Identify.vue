<script setup lang="ts">
/** 矿物问答 — 对话框 + 侧边栏 Top-3 知识卡 */
import { computed, ref } from 'vue'
import AppLayout from '@/components/AppLayout.vue'
import CrystalMotif from '@/components/CrystalMotif.vue'
import MineralDetailDrawer from '@/components/MineralDetailDrawer.vue'
import ChatPanel from '@/components/identify/ChatPanel.vue'
import KnowledgeCard from '@/components/identify/KnowledgeCard.vue'
import { useMineralDetail } from '@/composables/useMineralDetail'
import type { AskResponse } from '@/types/mineral'

const latestResult = ref<AskResponse | null>(null)
const top3Cards = computed(() => latestResult.value?.knowledge_cards ?? [])

const {
  isOpen: detailOpen,
  mineral: detailMineral,
  loading: detailLoading,
  error: detailError,
  images: detailImages,
  imageTotal: detailImageTotal,
  imagesLoading: detailImagesLoading,
  imagesError: detailImagesError,
  open: openDetail,
  close: closeDetail,
  loadMoreImages: loadMoreDetailImages,
} = useMineralDetail()
</script>

<template>
  <AppLayout>
    <div class="max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-10 py-8 lg:py-12">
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

      <div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <ChatPanel @answer="latestResult = $event" @open-detail="openDetail" />

        <aside class="mineral-card h-fit p-4 lg:sticky lg:top-24">
          <div class="flex items-center justify-between gap-2 mb-3">
            <h2 class="font-display text-lg text-parchment">知识卡</h2>
            <span class="text-[10px] font-mono tracking-wider-2 text-parchment-faint">TOP 3 · 矿物库</span>
          </div>
          <div v-if="top3Cards.length" class="space-y-2">
            <KnowledgeCard
              v-for="(card, index) in top3Cards" :key="card.name_en"
              :mineral="card" :rank="index + 1"
              @open="openDetail(card.name_en)"
            />
          </div>
          <p v-else class="text-xs leading-relaxed text-parchment-faint">
            回答后，这里会显示来自矿物库的前 3 张知识卡。
          </p>
        </aside>
      </div>
    </div>

    <MineralDetailDrawer
      :open="detailOpen" :mineral="detailMineral"
      :loading="detailLoading" :error="detailError"
      :images="detailImages" :image-total="detailImageTotal"
      :images-loading="detailImagesLoading" :images-error="detailImagesError"
      @close="closeDetail" @load-more="loadMoreDetailImages"
    />
  </AppLayout>
</template>
