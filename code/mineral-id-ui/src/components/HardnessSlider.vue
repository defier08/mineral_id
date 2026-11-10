<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  modelValue: number | null
  min?: number
  max?: number
}>()

const emit = defineEmits<{
  'update:modelValue': [value: number | null]
}>()

// 莫氏硬度量程固定 0-10，与后端 PhysicalProperties 的 ge/le 约束一致
const MIN = 0
const MAX = 10

/** 滑块显示值；用户清除观测后仍停在中值 5，只是不再向父组件发值。 */
const value = computed(() => props.modelValue ?? 5)

// 莫氏硬度阶梯刻度参考
const mohsMarks = [
  { v: 1, label: '滑石' },
  { v: 2, label: '石膏' },
  { v: 3, label: '方解石' },
  { v: 4, label: '萤石' },
  { v: 5, label: '磷灰石' },
  { v: 6, label: '正长石' },
  { v: 7, label: '石英' },
  { v: 8, label: '黄玉' },
  { v: 9, label: '刚玉' },
  { v: 10, label: '金刚石' },
]

/** 滑块填充比例，0-100，供模板里的渐变宽度使用。 */
const percent = computed(() => ((value.value - MIN) / (MAX - MIN)) * 100)

/**
 * 拖动滑块时把字符串值转成数字并向上同步。
 * @param e input 事件，target 是 range 输入框。
 * @returns 无返回值；发出数值型 modelValue。
 */
function onInput(e: Event) {
  const v = parseFloat((e.target as HTMLInputElement).value)
  emit('update:modelValue', v)
}

/**
 * 清除硬度观测，让该项不参与打分。
 * @returns 无返回值；发出 null，滑块本身仍停在中值 5 作为视觉占位。
 */
function clear() {
  emit('update:modelValue', null)
}

/**
 * 把硬度数值翻译成野外可操作的参照物。
 * @param v 莫氏硬度值，0-10。
 * @returns 中文提示文本；阈值依次对应指甲 2.5、铜币 3.5、
 *          小刀 5.5、玻璃 6.5 这几个常用分界点。
 */
function getReferenceText(v: number): string {
  if (v <= 2.5) return '指甲可划动'
  if (v <= 3.5) return '铜币可划动'
  if (v <= 5.5) return '小刀可划动'
  if (v <= 6.5) return '玻璃可划动'
  if (v <= 7) return '可划动玻璃'
  return '极硬 · 划动多数物体'
}
</script>

<template>
  <div class="hardness-slider">
    <div class="flex items-center justify-between mb-3">
      <span class="font-mono text-2xl text-chalcopyrite">
        {{ props.modelValue === null ? '—' : value.toFixed(1) }}
      </span>
      <span class="text-xs text-parchment-dim">{{ getReferenceText(value) }}</span>
    </div>

    <div class="relative">
      <input
        type="range"
        :min="MIN"
        :max="MAX"
        step="0.1"
        :value="value"
        @input="onInput"
        class="w-full appearance-none bg-transparent cursor-pointer"
        :style="{
          background: `linear-gradient(90deg, var(--malachite) 0%, var(--chalcopyrite) 50%, var(--hematite) ${percent}%, rgba(232,228,216,0.1) ${percent}%)`,
          height: '4px',
          borderRadius: '2px',
        }"
      />
    </div>

    <!-- 阶梯刻度 -->
    <div class="flex justify-between mt-2">
      <div
        v-for="m in mohsMarks"
        :key="m.v"
        class="flex flex-col items-center cursor-pointer group"
        @click="emit('update:modelValue', props.modelValue === m.v ? null : m.v)"
      >
        <span
          class="font-mono text-[10px] transition-colors"
          :class="Math.round(value) === m.v ? 'text-chalcopyrite' : 'text-parchment-faint group-hover:text-parchment-dim'"
        >{{ m.v }}</span>
        <span
          class="text-[9px] hidden md:block transition-colors"
          :class="Math.round(value) === m.v ? 'text-parchment' : 'text-parchment-faint group-hover:text-parchment-dim'"
        >{{ m.label }}</span>
      </div>
    </div>

    <button
      @click="clear"
      :disabled="props.modelValue === null"
      class="mt-3 text-xs tracking-wide transition-colors border rounded px-2 py-0.5"
      :class="props.modelValue === null
        ? 'text-parchment-faint/30 border-transparent cursor-not-allowed'
        : 'text-parchment-dim hover:text-parchment border-parchment-faint/20 hover:border-parchment-faint/40 cursor-pointer'"
    >
      ✕ 清除硬度
    </button>
  </div>
</template>

<style scoped>
input[type='range']::-webkit-slider-thumb {
  -webkit-appearance: none;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #E8E4D8;
  border: 2px solid #C9A24B;
  cursor: pointer;
  box-shadow: 0 0 8px rgba(201, 162, 75, 0.5);
  transition: transform 0.15s;
}
input[type='range']::-webkit-slider-thumb:hover {
  transform: scale(1.2);
}
input[type='range']::-moz-range-thumb {
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #E8E4D8;
  border: 2px solid #C9A24B;
  cursor: pointer;
}
</style>
