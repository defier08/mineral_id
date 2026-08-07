<script setup lang="ts">
// ============================================================
// AppLayout — 全局布局组件
// 提供顶部导航栏 + 主体内容区 (slot) + 页脚（莫氏硬度阶梯展示）
// 顶部导航包含三个入口：识别工作台 / 矿物图鉴 / 关于
// ============================================================
import { RouterLink, useRoute } from 'vue-router'
import { computed } from 'vue'
import { Compass, BookOpen } from 'lucide-vue-next'
import CrystalIcon from './CrystalIcon.vue'

const route = useRoute()
/** 当前路由路径，用于高亮当前激活的导航项 */
const currentPath = computed(() => route.path)

/** 导航项列表，通过 component :is 动态渲染图标 */
const navItems = [
  { path: '/', label: '识别工作台', labelEn: 'Workbench', icon: Compass },
  { path: '/atlas', label: '矿物图鉴', labelEn: 'Atlas', icon: CrystalIcon },
  { path: '/about', label: '关于', labelEn: 'About', icon: BookOpen },
]
</script>

<template>
  <div class="min-h-screen flex flex-col">
    <!-- ================================================ -->
    <!-- 顶部导航栏 — sticky 吸附，毛玻璃模糊背景效果      -->
    <!-- 包含品牌 Logo + 三个导航链接 + 激活态下划线指示器   -->
    <!-- ================================================ -->
    <header class="sticky top-0 z-50 backdrop-blur-md bg-ink-900/80 border-b border-parchment/8">
      <div class="max-w-[1440px] mx-auto px-6 lg:px-10 py-4 flex items-center justify-between">
        <!-- 品牌 Logo：晶体图标 + 项目名 + 副标题（点击返回首页） -->
        <RouterLink to="/" class="flex items-center gap-3 group">
          <div class="w-9 h-9 flex items-center justify-center border border-chalcopyrite/40 rounded-sm group-hover:border-chalcopyrite transition-colors">
            <CrystalIcon class="w-5 h-5 text-chalcopyrite" />
          </div>
          <div class="flex flex-col leading-tight">
            <span class="font-display text-xl text-parchment tracking-wide">Mineral-ID</span>
            <span class="text-[10px] tracking-wider-2 text-parchment-dim uppercase">多模态矿物识别智能体</span>
          </div>
        </RouterLink>

        <!-- 桌面端导航链接 -->
        <nav class="hidden md:flex items-center gap-1">
          <RouterLink
            v-for="item in navItems"
            :key="item.path"
            :to="item.path"
            class="relative px-4 py-2 flex items-center gap-2 text-sm transition-colors"
            :class="currentPath === item.path
              ? 'text-chalcopyrite'
              : 'text-parchment-dim hover:text-parchment'"
          >
            <!-- 动态渲染对应图标组件 -->
            <component :is="item.icon" class="w-4 h-4" />
            <span>{{ item.label }}</span>
            <!-- 当前页底部高亮指示器（黄铜色横线） -->
            <span
              v-if="currentPath === item.path"
              class="absolute left-3 right-3 -bottom-px h-px bg-chalcopyrite"
            />
          </RouterLink>
        </nav>
      </div>
    </header>

    <!-- 主体内容区 — 由子路由页面填充 -->
    <main class="flex-1">
      <slot />
    </main>

    <!-- ================================================ -->
    <!-- 页脚 — 莫氏硬度阶梯可视化 + 项目信息              -->
    <!-- 10 级阶梯，越高越硬，颜色从浅到深                   -->
    <!-- ================================================ -->
    <footer class="border-t border-parchment/8 mt-20">
      <div class="max-w-[1440px] mx-auto px-6 lg:px-10 py-10">
        <div class="flex items-center gap-3 mb-4">
          <span class="text-[10px] tracking-wider-2 uppercase text-parchment-dim">Mohs Scale · 莫氏硬度阶梯</span>
          <span class="flex-1 h-px bg-parchment/8" />
        </div>
        <!-- 10 列阶梯：paddingTop 与硬度成反比（硬矿物更高） -->
        <div class="grid grid-cols-10 gap-1 mb-6">
          <div
            v-for="(m, i) in [
              { n: 1, name: 'Talc', zh: '滑石', color: '#5E5C53' },
              { n: 2, name: 'Gypsum', zh: '石膏', color: '#7A6F5E' },
              { n: 3, name: 'Calcite', zh: '方解石', color: '#9A968A' },
              { n: 4, name: 'Fluorite', zh: '萤石', color: '#7A5A8E' },
              { n: 5, name: 'Apatite', zh: '磷灰石', color: '#3D8B6E' },
              { n: 6, name: 'Orthoclase', zh: '正长石', color: '#C9A24B' },
              { n: 7, name: 'Quartz', zh: '石英', color: '#B0473A' },
              { n: 8, name: 'Topaz', zh: '黄玉', color: '#D4824B' },
              { n: 9, name: 'Corundum', zh: '刚玉', color: '#8B3A4A' },
              { n: 10, name: 'Diamond', zh: '金刚石', color: '#E8E4D8' },
            ]"
            :key="i"
            class="group flex flex-col items-center"
            :style="{ paddingTop: `${(10 - m.n) * 4 + 6}px` }"
          >
            <div
              class="w-full h-6 rounded-sm transition-all group-hover:scale-105"
              :style="{ background: m.color, opacity: 0.3 + m.n * 0.07 }"
            />
            <span class="font-mono text-[10px] text-parchment-dim mt-1">{{ m.n }}</span>
            <span class="text-[9px] text-parchment-faint hidden md:block">{{ m.zh }}</span>
          </div>
        </div>
        <div class="text-xs text-parchment-faint">
          <span>Mineral-ID · 多模态矿物识别智能体</span>
        </div>
      </div>
    </footer>
  </div>
</template>
