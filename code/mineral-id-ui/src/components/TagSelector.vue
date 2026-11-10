<script setup lang="ts">
// ============================================================
// TagSelector — 通用标签多选组件
// 通过 v-model 绑定 string[]，以标签按钮形式展示选项
// 选中态用孔雀绿高亮，未选中态半透明，hover 时变色提示
// ============================================================
import { computed } from 'vue'

const props = defineProps<{
  modelValue: string[]             // 当前选中的标签列表
  options: string[]                // 可选的标签列表
  label?: string                   // 标签组标题（可选）
  placeholder?: string             // 无可选项时的提示文字
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
}>()

/** 用 Set 加速已选中查找 */
const selected = computed(() => new Set(props.modelValue))

/**
 * 切换某个标签的选中状态。
 * @param opt 标签文本，来自 options。
 * @returns 无返回值；用 Set 去重后发出一份新数组，不修改 props.modelValue。
 */
function toggle(opt: string) {
  const next = new Set(selected.value)
  if (next.has(opt)) {
    next.delete(opt)
  } else {
    next.add(opt)
  }
  emit('update:modelValue', Array.from(next))
}
</script>

<template>
  <div>
    <div class="flex flex-wrap gap-1.5">
      <button
        v-for="opt in props.options"
        :key="opt"
        type="button"
        @click="toggle(opt)"
        class="px-2.5 py-1 text-xs font-mono tracking-wide rounded-sm border transition-all"
        :class="selected.has(opt)
          ? 'bg-malachite/20 border-malachite/60 text-parchment'
          : 'bg-parchment/3 border-parchment/12 text-parchment-dim hover:border-chalcopyrite/40 hover:text-parchment'"
      >
        {{ opt }}
      </button>
      <span v-if="props.options.length === 0" class="text-xs text-parchment-faint italic">
        {{ props.placeholder || '无可选项' }}
      </span>
    </div>
  </div>
</template>
