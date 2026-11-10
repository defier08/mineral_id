<script setup lang="ts">
/** 参考矿物面板 — 展示本轮问答检索到的数据库条目 */
import CrystalIcon from '@/components/CrystalIcon.vue'
import type { ContextMineral } from '@/types/mineral'

/** 参考矿物列表由父组件传入，本组件只做展示，不发起请求、不持有状态。 */
defineProps<{ minerals: ContextMineral[] }>()
</script>

<template>
  <aside class="mineral-card p-4 lg:sticky lg:top-24" aria-label="参考矿物资料">
    <div class="flex items-center gap-2 mb-4">
      <CrystalIcon class="w-4 h-4 text-chalcopyrite" />
      <h3 class="font-display text-lg text-parchment">参考矿物</h3>
      <span class="ml-auto text-[10px] font-mono text-parchment-faint">{{ minerals.length }}</span>
    </div>

    <div class="space-y-3">
      <article
        v-for="mineral in minerals" :key="mineral.name_en"
        class="p-3 border border-parchment/10 rounded-sm bg-parchment/3"
      >
        <div class="flex items-baseline justify-between gap-2 mb-1">
          <span class="font-display text-parchment">{{ mineral.name_zh }}</span>
          <span class="text-[10px] font-mono text-parchment-faint truncate">{{ mineral.name_en }}</span>
        </div>
        <dl class="text-[11px] text-parchment-dim grid grid-cols-[auto_1fr] gap-x-2 gap-y-0.5">
          <dt>化学式</dt><dd>{{ mineral.formula || '—' }}</dd>
          <dt>分类</dt><dd>{{ mineral.mineral_class || '—' }}</dd>
          <dt>晶系</dt><dd>{{ mineral.crystal_system || '—' }}</dd>
          <dt>硬度</dt><dd>{{ mineral.hardness_min ?? '?' }}–{{ mineral.hardness_max ?? '?' }}</dd>
          <dt>条痕</dt><dd>{{ mineral.streak || '—' }}</dd>
          <dt>光泽</dt><dd>{{ mineral.luster || '—' }}</dd>
        </dl>
      </article>
    </div>

    <p class="text-[10px] text-parchment-faint mt-4 font-mono">数据来自本地矿物数据库</p>
  </aside>
</template>
