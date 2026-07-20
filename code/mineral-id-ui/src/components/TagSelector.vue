<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{
  modelValue: string[]
  options: string[]
  label?: string
  placeholder?: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string[]]
}>()

const selected = computed(() => new Set(props.modelValue))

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
