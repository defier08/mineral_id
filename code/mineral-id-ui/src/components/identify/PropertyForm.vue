<script setup lang="ts">
/** 识别参数表单 — 只负责收集输入，不发起请求 */
import { computed, ref } from 'vue'
import HardnessSlider from '@/components/HardnessSlider.vue'
import TagSelector from '@/components/TagSelector.vue'
import ColorPicker from '@/components/ColorPicker.vue'
import { FlaskConical, Sparkles, Search, Loader2, RotateCcw } from 'lucide-vue-next'
import type { IdentifyRequest, PhysicalProperties } from '@/types/mineral'

/**
 * @param loading 父组件正在请求时为 true，用于禁用提交按钮。
 */
defineProps<{ loading: boolean }>()

/** submit 事件把表单数据交给父组件，本组件不直接调用 API。 */
const emit = defineEmits<{ submit: [payload: IdentifyRequest] }>()

const STREAK_OPTIONS = ['white', 'gray', 'black', 'greenish', 'reddish', 'brown', 'colorless', 'yellow']
const LUSTER_OPTIONS = ['vitreous', 'metallic', 'pearly', 'greasy', 'dull', 'resinous', 'adamantine', 'earthy', 'silky']
const CRYSTAL_SYSTEM_OPTIONS = ['isometric', 'tetragonal', 'orthorhombic', 'hexagonal', 'trigonal', 'monoclinic', 'triclinic', 'amorphous']
const COLOR_OPTIONS = ['white', 'colorless', 'gray', 'black', 'red', 'pink', 'brown', 'yellow', 'orange', 'green', 'blue', 'purple', 'violet']
const HABIT_OPTIONS = ['prismatic', 'tabular', 'equant', 'acicular', 'fibrous', 'botryoidal', 'massive', 'granular', 'crystalline', 'earthy']
const TRANSPARENCY_OPTIONS = ['transparent', 'translucent', 'opaque']
const EXAMPLES = [
  '暗绿色长柱状晶体，小刀能划动，条痕白色',
  '金黄色立方体，金属光泽，条痕绿黑色，硬度很高划不动玻璃',
  '透明六方柱状，紫色，玻璃光泽，硬度 7',
  '深灰色片状，一组极完全解理，指甲能划动',
]

const topK = ref(10)
const hardness = ref<number | null>(null)
const streak = ref('')
const luster = ref('')
const crystalSystem = ref('')
const specificGravity = ref<number | null>(null)
const colors = ref<string[]>([])
const habits = ref<string[]>([])
const transparencies = ref<string[]>([])
const description = ref('')

/** 至少填了描述或一项物理性质才允许提交，与后端 has_input 的判定保持一致。 */
const canSubmit = computed(() =>
  description.value.trim().length > 0 ||
  hardness.value !== null || streak.value !== '' || luster.value !== '' ||
  crystalSystem.value !== '' || specificGravity.value !== null ||
  colors.value.length > 0 || habits.value.length > 0 || transparencies.value.length > 0,
)

/**
 * 把表单控件值收敛成 PhysicalProperties。
 * @returns 只包含已填字段的对象：空串、空列表、null 一律不写入，
 *          避免把「未观测」当成显式值传给打分器。
 */
function buildProperties(): PhysicalProperties {
  const properties: PhysicalProperties = {}
  if (hardness.value !== null) properties.hardness = hardness.value
  if (streak.value) properties.streak = streak.value
  if (luster.value) properties.luster = luster.value
  if (crystalSystem.value) properties.crystal_system = crystalSystem.value
  if (specificGravity.value !== null) properties.specific_gravity = specificGravity.value
  if (colors.value.length) properties.color = colors.value
  if (habits.value.length) properties.crystal_habit = habits.value
  if (transparencies.value.length) properties.transparency = transparencies.value
  return properties
}

/**
 * 组装请求并交给父组件发起识别。
 * @returns 无返回值；本组件不碰 API，也不管理加载状态。
 */
function submit(): void {
  emit('submit', {
    description: description.value.trim() || undefined,
    properties: buildProperties(),
    top_k: topK.value,
  })
}

/**
 * 复位全部输入控件。
 * @returns 无返回值；topK 保留用户上次的选择，不算观测数据。
 */
function clear(): void {
  hardness.value = null
  streak.value = ''
  luster.value = ''
  crystalSystem.value = ''
  specificGravity.value = null
  colors.value = []
  habits.value = []
  transparencies.value = []
  description.value = ''
}
</script>

<template>
  <section class="mineral-card p-5 sm:p-7" aria-label="识别参数">
    <header class="flex flex-wrap items-center justify-between gap-3 mb-6">
      <h2 class="font-display text-xl text-parchment">识别参数</h2>
      <div class="flex items-center gap-3">
        <label for="top-k" class="field-label mb-0">返回条数</label>
        <input
          id="top-k" v-model.number="topK" type="number" min="1" max="50"
          class="field-input w-20 text-center font-mono" aria-label="返回候选数量"
        />
      </div>
    </header>

    <div class="space-y-7">
      <fieldset class="space-y-5">
        <legend class="font-display text-sm text-parchment mb-4 flex items-center gap-2">
          <FlaskConical class="w-4 h-4 text-chalcopyrite" />
          物理性质 <span class="text-xs font-mono text-parchment-faint">可选</span>
        </legend>

        <div>
          <label class="field-label">莫氏硬度 · Mohs Hardness</label>
          <HardnessSlider v-model="hardness" />
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label for="streak" class="field-label">条痕 · Streak</label>
            <select id="streak" v-model="streak" class="field-select">
              <option value="">未选择</option>
              <option v-for="option in STREAK_OPTIONS" :key="option" :value="option">{{ option }}</option>
            </select>
          </div>
          <div>
            <label for="luster" class="field-label">光泽 · Luster</label>
            <select id="luster" v-model="luster" class="field-select">
              <option value="">未选择</option>
              <option v-for="option in LUSTER_OPTIONS" :key="option" :value="option">{{ option }}</option>
            </select>
          </div>
          <div>
            <label for="crystal-system" class="field-label">晶系 · Crystal System</label>
            <select id="crystal-system" v-model="crystalSystem" class="field-select">
              <option value="">未选择</option>
              <option v-for="option in CRYSTAL_SYSTEM_OPTIONS" :key="option" :value="option">{{ option }}</option>
            </select>
          </div>
          <div>
            <label for="gravity" class="field-label">比重 · Specific Gravity</label>
            <input id="gravity" v-model.number="specificGravity" type="number" step="0.1" min="0" placeholder="例如 2.65" class="field-input" />
          </div>
        </div>

        <div>
          <label class="field-label">颜色 · Color</label>
          <ColorPicker v-model="colors" />
          <div class="mt-2"><TagSelector v-model="colors" :options="COLOR_OPTIONS" /></div>
        </div>

        <div>
          <label class="field-label">晶习 · Crystal Habit</label>
          <TagSelector v-model="habits" :options="HABIT_OPTIONS" />
        </div>

        <div>
          <label class="field-label">透明度 · Transparency</label>
          <TagSelector v-model="transparencies" :options="TRANSPARENCY_OPTIONS" />
        </div>
      </fieldset>

      <div class="border-t border-parchment/8 pt-6">
        <label for="description" class="font-display text-sm text-parchment mb-3 flex items-center gap-2">
          <Sparkles class="w-4 h-4 text-amethyst" />
          自然语言描述 <span class="text-xs font-mono text-parchment-faint">可选</span>
        </label>
        <textarea
          id="description" v-model="description" class="field-textarea min-h-[110px]"
          placeholder="用中文描述矿物的外观、硬度、条痕等特征。填写后由本地大模型提取性质，并与上方表单合并。"
        />
        <div class="flex flex-wrap gap-1.5 mt-3">
          <button
            v-for="example in EXAMPLES" :key="example" type="button"
            class="example-chip" :title="example" @click="description = example"
          >
            {{ example.slice(0, 16) }}…
          </button>
        </div>
      </div>

      <div class="flex flex-col sm:flex-row gap-3 pt-5 border-t border-parchment/8">
        <button
          type="button" class="btn-mineral btn-mineral--primary flex-1"
          :disabled="!canSubmit || loading" @click="submit"
        >
          <Search v-if="!loading" class="w-4 h-4" />
          <Loader2 v-else class="w-4 h-4 animate-spin" />
          {{ loading ? '识别中…' : '开始识别' }}
        </button>
        <button type="button" class="btn-mineral sm:w-28" :disabled="loading" @click="clear">
          <RotateCcw class="w-4 h-4" />
          清空
        </button>
      </div>
    </div>
  </section>
</template>
