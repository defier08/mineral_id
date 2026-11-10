<script setup lang="ts">
// ============================================================
// CrystalIcon — 六方柱晶体 SVG 图标
// 用于导航栏 Logo，比 Lucide Gem 图标更贴合矿物学主题
// 绘制了晶体顶面菱形 + 两个侧面 + 内部高光线
// ============================================================
/**
 * @param class 透传给 svg 根元素的 class，尺寸与颜色由调用方通过 Tailwind 控制。
 */
defineProps<{
  class?: string
}>()
</script>

<template>
  <svg
    :class="class"
    viewBox="0 0 24 24"
    fill="none"
    xmlns="http://www.w3.org/2000/svg"
    stroke="currentColor"
    stroke-width="1.4"
    stroke-linejoin="round"
    stroke-linecap="round"
  >
    <!-- 顶面菱形 -->
    <path d="M12 2.5 L19.5 7 L12 11.5 L4.5 7 Z" />
    <!-- 左侧面 -->
    <path d="M4.5 7 L4.5 15 L12 19.5 L12 11.5 Z" />
    <!-- 右侧面 -->
    <path d="M19.5 7 L19.5 15 L12 19.5 L12 11.5 Z" />
    <!-- 内部高光线 -->
    <path d="M12 11.5 L12 19.5" stroke-opacity="0.5" />
    <path d="M8 5 L8 13" stroke-opacity="0.3" stroke-width="1" />
    <path d="M16 5 L16 13" stroke-opacity="0.3" stroke-width="1" />
  </svg>
</template>
