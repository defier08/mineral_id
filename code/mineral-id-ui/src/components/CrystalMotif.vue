<script setup lang="ts">
// ============================================================
// CrystalMotif — 3D 视差晶体装饰动画
// 双图层构造：外层八面体线框 + 内层小六边形（反向旋转）
// 鼠标移动时产生 3D 透视视差效果（rotateX/rotateY）
// 用于 About 页面作为品牌视觉元素
// ============================================================
import { ref, onMounted, onUnmounted } from 'vue'

const props = withDefaults(defineProps<{
  size?: number
  className?: string
}>(), {
  size: 200,
  className: '',
})

// 鼠标视差偏移量（基于屏幕中心计算，范围约 ±8°）
const tiltX = ref(0)
const tiltY = ref(0)

/**
 * 按光标相对屏幕中心的偏移计算视差角度。
 * @param e mousemove 事件，使用 clientX / clientY。
 * @returns 无返回值；写入 tiltX / tiltY 两个响应式角度（约 ±8°），
 *          由模板的 rotateX / rotateY 消费。
 */
function onMouseMove(e: MouseEvent) {
  const cx = window.innerWidth / 2
  const cy = window.innerHeight / 2
  tiltX.value = (e.clientX - cx) / cx * 8   // 水平偏移 → Y 轴旋转
  tiltY.value = (e.clientY - cy) / cy * 8   // 垂直偏移 → X 轴旋转
}

// 监听挂在 window 上，卸载时必须成对移除，否则切换页面后会残留回调
onMounted(() => window.addEventListener('mousemove', onMouseMove))
onUnmounted(() => window.removeEventListener('mousemove', onMouseMove))
</script>

<template>
  <div
    class="relative inline-block"
    :class="props.className"
    :style="{ width: `${size}px`, height: `${size}px` }"
  >
    <!-- 外层八面体（旋转 + 视差） -->
    <svg
      class="absolute inset-0 animate-spin-slow"
      :style="{ transform: `perspective(600px) rotateY(${tiltX}deg) rotateX(${-tiltY}deg)` }"
      viewBox="0 0 200 200"
      fill="none"
    >
      <defs>
        <linearGradient id="crystalStroke" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stop-color="#C9A24B" stop-opacity="0.9" />
          <stop offset="100%" stop-color="#3D8B6E" stop-opacity="0.5" />
        </linearGradient>
      </defs>

      <!-- 八面体线框 -->
      <g stroke="url(#crystalStroke)" stroke-width="0.8" fill="none">
        <!-- 上下顶点 -->
        <line x1="100" y1="20" x2="100" y2="180" />
        <!-- 中部四边形 -->
        <path d="M 100 20 L 30 100 L 100 180 L 170 100 Z" />
        <!-- 内部对角线 -->
        <line x1="30" y1="100" x2="170" y2="100" />
        <!-- 三维提示线 -->
        <line x1="100" y1="20" x2="100" y2="100" stroke-dasharray="2 3" stroke-opacity="0.4" />
        <line x1="100" y1="100" x2="100" y2="180" stroke-dasharray="2 3" stroke-opacity="0.4" />
      </g>

      <!-- 顶点光斑 -->
      <circle cx="100" cy="20" r="2.5" fill="#C9A24B" />
      <circle cx="100" cy="180" r="2.5" fill="#3D8B6E" />
      <circle cx="30" cy="100" r="1.8" fill="#E8E4D8" fill-opacity="0.6" />
      <circle cx="170" cy="100" r="1.8" fill="#E8E4D8" fill-opacity="0.6" />
    </svg>

    <!-- 内层小六边形（反向旋转） -->
    <svg
      class="absolute inset-0"
      :style="{ animation: 'spin-slow 90s linear infinite reverse' }"
      viewBox="0 0 200 200"
      fill="none"
    >
      <g stroke="#7A5A8E" stroke-width="0.5" stroke-opacity="0.4" fill="none">
        <polygon points="100,60 134.6,80 134.6,120 100,140 65.4,120 65.4,80" />
      </g>
    </svg>
  </div>
</template>
