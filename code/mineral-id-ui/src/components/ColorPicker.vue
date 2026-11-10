<script setup lang="ts">
// ============================================================
// ColorPicker — 矿物颜色多选组件
// 通过 v-model 绑定 string[]，用户点击色块来添加/移除颜色
// 包含 13 种常见矿物颜色，每色有对应的 CSS 色值和中文名
// ============================================================
import { computed } from 'vue'

const props = defineProps<{
  modelValue: string[]  // 当前选中的颜色列表（双向绑定）
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
}>()

/** 用 Set 加速查找已选中的颜色 */
const selected = computed(() => new Set(props.modelValue))

/** 颜色名 → CSS 色值映射表 */
const colorMap: Record<string, string> = {
  white:     '#F0F0E8',
  colorless: '#D4D4CC',
  gray:      '#808080',
  black:     '#1A1A1A',
  red:       '#D64545',
  pink:      '#E8A0BF',
  brown:     '#A0724A',
  yellow:    '#E8CF4D',
  orange:    '#E8953C',
  green:     '#5A9E6F',
  blue:      '#4A7DB5',
  purple:    '#8B5CF6',
  violet:    '#7C3AED',
}

/** 颜色名 → 中文显示名映射 */
const displayName: Record<string, string> = {
  white: '白', colorless: '无色', gray: '灰', black: '黑',
  red: '红', pink: '粉', brown: '棕', yellow: '黄',
  orange: '橙', green: '绿', blue: '蓝', purple: '紫', violet: '紫罗兰',
}

/** 固定颜色枚举顺序，避免对象键顺序变化导致色块位置跳动。 */
const colorKeys = Object.keys(colorMap)

/**
 * 切换某个颜色的选中状态。
 * @param color 颜色英文名（colorMap 的键）。
 * @returns 无返回值；通过 update:modelValue 发出一份新数组，
 *          不修改 props.modelValue，符合 v-model 单向数据流。
 */
function toggle(color: string) {
  const next = new Set(selected.value)
  if (next.has(color)) {
    next.delete(color)
  } else {
    next.add(color)
  }
  emit('update:modelValue', Array.from(next))
}
</script>

<template>
  <div class="flex flex-wrap gap-2">
    <button
      v-for="c in colorKeys"
      :key="c"
      type="button"
      @click="toggle(c)"
      class="color-swatch group"
      :class="{ selected: selected.has(c) }"
      :title="c"
    >
      <span class="swatch-circle" :style="{ background: colorMap[c] }">
        <span v-if="selected.has(c)" class="swatch-check">
          <svg width="10" height="10" viewBox="0 0 10 10" fill="none"><path d="M1.5 5.5L4 8L8.5 2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </span>
      </span>
      <span class="swatch-label">{{ displayName[c] }}</span>
    </button>
  </div>
</template>

<style scoped>
.color-swatch {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.3rem;
  padding: 0.35rem 0.3rem;
  border-radius: 4px;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
  min-width: 2.5rem;
}
.color-swatch:hover {
  background: rgba(232, 228, 216, 0.05);
  border-color: rgba(232, 228, 216, 0.1);
}
.color-swatch.selected {
  background: rgba(61, 139, 110, 0.12);
  border-color: rgba(61, 139, 110, 0.4);
}
.swatch-circle {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 1.5rem;
  height: 1.5rem;
  border-radius: 50%;
  border: 1.5px solid rgba(232, 228, 216, 0.25);
  box-shadow: inset 0 1px 3px rgba(0,0,0,0.2), 0 1px 2px rgba(255,255,255,0.04);
  transition: transform 0.15s ease, box-shadow 0.15s ease;
}
.color-swatch.selected .swatch-circle {
  border-color: var(--malachite);
  box-shadow: inset 0 1px 3px rgba(0,0,0,0.2), 0 0 0 2px rgba(61, 139, 110, 0.3);
  transform: scale(1.12);
}
.swatch-check {
  color: #fff;
  text-shadow: 0 1px 2px rgba(0,0,0,0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
  margin-top: -1px;
}
/* 浅色色块用深色勾 */
.color-swatch[title="white"] .swatch-check,
.color-swatch[title="colorless"] .swatch-check,
.color-swatch[title="yellow"] .swatch-check {
  color: #333;
  text-shadow: 0 1px 2px rgba(255,255,255,0.4);
}
.swatch-label {
  font-size: 0.65rem;
  font-family: var(--font-mono);
  color: var(--parchment-dim);
  text-transform: uppercase;
  letter-spacing: 0.05em;
}
.color-swatch.selected .swatch-label {
  color: var(--parchment);
}
</style>
