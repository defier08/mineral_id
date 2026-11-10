<script setup lang="ts">
/** 全局布局 — 顶部导航、移动端底部导航、主体插槽与莫氏硬度页脚 */
import { computed } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { BookOpen, Compass } from 'lucide-vue-next'
import CrystalIcon from './CrystalIcon.vue'

const route = useRoute()
/** 当前路由路径，用于给导航项加高亮；computed 保证路由切换时自动更新。 */
const currentPath = computed(() => route.path)

/** 顶部与移动端底部导航共用同一份配置，short 是窄屏下显示的短标签。 */
const navItems = [
  { path: '/', label: '识别工作台', short: '识别', icon: Compass },
  { path: '/atlas', label: '矿物图鉴', short: '图鉴', icon: CrystalIcon },
  { path: '/about', label: '关于', short: '关于', icon: BookOpen },
]

/** 页脚莫氏硬度 1-10 标尺，color 与各类矿物的强调色保持一致。 */
const mohsScale = [
  { n: 1, zh: '滑石', color: '#5E5C53' },
  { n: 2, zh: '石膏', color: '#7A6F5E' },
  { n: 3, zh: '方解石', color: '#9A968A' },
  { n: 4, zh: '萤石', color: '#7A5A8E' },
  { n: 5, zh: '磷灰石', color: '#3D8B6E' },
  { n: 6, zh: '正长石', color: '#C9A24B' },
  { n: 7, zh: '石英', color: '#B0473A' },
  { n: 8, zh: '黄玉', color: '#D4824B' },
  { n: 9, zh: '刚玉', color: '#8B3A4A' },
  { n: 10, zh: '金刚石', color: '#E8E4D8' },
]
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <header class="sticky top-0 z-40 backdrop-blur-md bg-ink-900/85 border-b border-parchment/8">
      <div class="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-3 sm:py-4 flex items-center justify-between">
        <RouterLink to="/" class="flex items-center gap-3 group" aria-label="返回识别工作台">
          <div class="w-9 h-9 flex items-center justify-center border border-chalcopyrite/40 rounded-sm group-hover:border-chalcopyrite transition-colors">
            <CrystalIcon class="w-5 h-5 text-chalcopyrite" />
          </div>
          <div class="flex flex-col leading-tight">
            <span class="font-display text-xl text-parchment tracking-wide">Mineral-ID</span>
            <span class="text-[10px] tracking-wider-2 text-parchment-dim uppercase">规则匹配 · 本地大模型</span>
          </div>
        </RouterLink>

        <nav class="hidden md:flex items-center gap-1" aria-label="主导航">
          <RouterLink
            v-for="item in navItems" :key="item.path" :to="item.path"
            class="relative px-4 py-2 flex items-center gap-2 text-sm transition-colors rounded-sm"
            :class="currentPath === item.path ? 'text-chalcopyrite' : 'text-parchment-dim hover:text-parchment'"
            :aria-current="currentPath === item.path ? 'page' : undefined"
          >
            <component :is="item.icon" class="w-4 h-4" />
            <span>{{ item.label }}</span>
            <span v-if="currentPath === item.path" class="absolute left-3 right-3 -bottom-px h-px bg-chalcopyrite" />
          </RouterLink>
        </nav>
      </div>
    </header>

    <main class="flex-1 pb-20 md:pb-0"><slot /></main>

    <footer class="border-t border-parchment/8 mt-16 md:mt-20">
      <div class="max-w-[1440px] mx-auto px-4 sm:px-6 lg:px-10 py-8 md:py-10">
        <div class="flex items-center gap-3 mb-4">
          <span class="text-[10px] tracking-wider-2 uppercase text-parchment-dim">Mohs Scale · 莫氏硬度阶梯</span>
          <span class="flex-1 h-px bg-parchment/8" />
        </div>
        <div class="grid grid-cols-10 gap-1 mb-6">
          <div
            v-for="mineral in mohsScale" :key="mineral.n"
            class="group flex flex-col items-center"
            :style="{ paddingTop: `${(10 - mineral.n) * 4 + 6}px` }"
          >
            <div
              class="w-full h-6 rounded-sm transition-transform group-hover:scale-105"
              :style="{ background: mineral.color, opacity: 0.3 + mineral.n * 0.07 }"
            />
            <span class="font-mono text-[10px] text-parchment-dim mt-1">{{ mineral.n }}</span>
            <span class="text-[9px] text-parchment-faint hidden lg:block">{{ mineral.zh }}</span>
          </div>
        </div>
        <p class="text-xs text-parchment-faint">Mineral-ID · 物理性质规则匹配与本地大语言模型</p>
      </div>
    </footer>

    <nav class="md:hidden fixed bottom-0 left-0 right-0 z-40 grid grid-cols-3 bg-ink-900/95 backdrop-blur-md border-t border-parchment/10" aria-label="移动端导航">
      <RouterLink
        v-for="item in navItems" :key="item.path" :to="item.path"
        class="flex flex-col items-center gap-1 py-2.5 text-[11px] transition-colors"
        :class="currentPath === item.path ? 'text-chalcopyrite' : 'text-parchment-dim'"
        :aria-current="currentPath === item.path ? 'page' : undefined"
      >
        <component :is="item.icon" class="w-5 h-5" />
        <span>{{ item.short }}</span>
      </RouterLink>
    </nav>
  </div>
</template>
