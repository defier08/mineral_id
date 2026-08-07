<script setup lang="ts">
/**
 * 矿物识别统一页面 — 整合"表单识别"和"对话识别"两种交互模式
 *
 * - form: 选项式精确识别（上传照片+物理性质+自然语言）
 * - chat: LLM 流式对话（矿物学问答+引导）
 * 通过顶部 Tab 互斥切换
 */
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { marked } from 'marked'
import AppLayout from '@/components/AppLayout.vue'
import CrystalMotif from '@/components/CrystalMotif.vue'
import HardnessSlider from '@/components/HardnessSlider.vue'
import TagSelector from '@/components/TagSelector.vue'
import ColorPicker from '@/components/ColorPicker.vue'
import CrystalIcon from '@/components/CrystalIcon.vue'
import { api } from '@/lib/api'
import type {
  IdentifyRequest,
  IdentifyResponse,
  Candidate,
  ChatMessage,
  ChatVisionData,
  ContextMineral,
} from '@/types/mineral'
import {
  Search, Sparkles, Loader2, AlertTriangle, FlaskConical, Camera,
  Image as ImageIcon, ChevronDown, ChevronUp, Eye, X, RefreshCw,
  Send, Square, Eraser, BookOpen, MessageCircle, Sliders,
} from 'lucide-vue-next'

type IdentifyMode = 'form' | 'chat'
const mode = ref<IdentifyMode>('form')

// ===== 表单识别模式 =====
// 用户填写物理性质 + 上传图片 + 自然语言描述，发送到 /identify/v1 级联管道
const topK = ref(10)                           // 返回 Top-K 匹配数量
const loading = ref(false)                     // 请求加载中
const error = ref<string | null>(null)         // 错误信息
const candidates = ref<Candidate[]>([])        // 候选矿物列表
const stages = ref<any[]>([])                  // 级联管道各阶段详情
const excluded = ref<{ name_zh: string; name_en: string; reason: string }[]>([])  // 被排除的矿物
const nextAction = ref<{ type: string; message: string } | null>(null)            // 下一步建议/AI 解读
const responseTime = ref(0)                    // 服务端处理耗时（毫秒）
const sessionId = ref('')                      // 会话 ID
const showPipeline = ref(true)                 // 是否显示管道过程面板
const showExcluded = ref(false)                // 是否展开"已排除"列表

// ---- 物理性质输入 ----
const hardness = ref<number | null>(null)      // 莫氏硬度（0~10）
const streak = ref<string>('')                 // 条痕颜色
const luster = ref<string>('')                 // 光泽类型
const crystalSystem = ref<string>('')          // 晶系
const specificGravity = ref<number | null>(null) // 比重
const colors = ref<string[]>([])               // 颜色（多选）
const habits = ref<string[]>([])               // 晶习（多选）
const transparencies = ref<string[]>([])       // 透明度（多选）
const nlDescription = ref('')                  // 自然语言描述
const uploadedImage = ref<string | null>(null)         // base64 图片数据（去头部）
const uploadedImagePreview = ref<string | null>(null)  // 完整 data URL（用于预览）
const fileInput = ref<HTMLInputElement | null>(null)   // 隐藏的文件输入框引用

// ---- 下拉选项列表 ----
const streakOptions = ['white', 'gray', 'black', 'greenish', 'reddish', 'brown', 'colorless', 'yellow']
const lusterOptions = ['vitreous', 'metallic', 'pearly', 'greasy', 'dull', 'resinous', 'adamantine', 'earthy', 'silky']
const crystalSystemOptions = ['isometric', 'tetragonal', 'orthorhombic', 'hexagonal', 'trigonal', 'monoclinic', 'triclinic', 'amorphous']
const colorOptions = ['white', 'colorless', 'gray', 'black', 'red', 'pink', 'brown', 'yellow', 'orange', 'green', 'blue', 'purple', 'violet']
const habitOptions = ['prismatic', 'tabular', 'equant', 'acicular', 'fibrous', 'botryoidal', 'massive', 'granular', 'crystalline', 'earthy']
const transparencyOptions = ['transparent', 'translucent', 'opaque']
/** 预设的描述示例，点击即可自动填入输入框 */
const nlExamples = [
  '暗绿色长柱状晶体，小刀能划动，条痕白色',
  '金黄色立方体，金属光泽，条痕绿黑色，硬度很高划不动玻璃',
  '透明六方柱状，紫色，玻璃光泽，硬度 7',
  '深灰色片状，一组极完全解理，指甲能划动',
  '肉红色厚板状，玻璃光泽，小刀划不动，两组解理正交',
]

/** 判断是否有足够信息触发识别（至少填了一项） */
const canIdentify = computed(() => {
  if (nlDescription.value.trim()) return true
  if (uploadedImage.value) return true
  return (
    hardness.value !== null || streak.value || luster.value || crystalSystem.value ||
    specificGravity.value !== null || colors.value.length > 0 || habits.value.length > 0 ||
    transparencies.value.length > 0
  )
})

function switchMode(m: IdentifyMode) {
  mode.value = m
}

/** 重置表单识别状态（清除结果，保留输入参数） */
function resetForm() {
  loading.value = false
  error.value = null
  candidates.value = []
  stages.value = []
  excluded.value = []
  nextAction.value = null
  responseTime.value = 0
  sessionId.value = ''
}

/**
 * 处理图片文件上传
 * 1. 校验文件类型（必须是 image/*）
 * 2. 校验文件大小（<= 5MB）
 * 3. 用 FileReader 转为 base64 并存储（preview 含 data URL 头部，value 仅含 base64 数据）
 */
function handleFileUpload(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (!file) return
  if (!file.type.startsWith('image/')) {
    error.value = '请上传图片文件（支持 jpg/png/webp 等）'
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    error.value = '图片大小不能超过 5MB'
    return
  }
  const reader = new FileReader()
  reader.onload = (e) => {
    const result = e.target?.result as string
    uploadedImagePreview.value = result              // 完整 URL（用于 <img> 预览）
    uploadedImage.value = result.split(',')[1]        // 仅 base64 数据（发给后端）
  }
  reader.onerror = () => {
    error.value = '图片读取失败，请重试'
  }
  reader.readAsDataURL(file)
}

/** 移除已上传的图片 */
function removeImage() {
  uploadedImage.value = null
  uploadedImagePreview.value = null
}

function getStageName(stage: string): string {
  const names: Record<string, string> = {
    rule_filter: '规则引擎过滤',
    spectral_verify: '光谱验证',
    vision_rank: '视觉排序',
    constraint_check: '互斥约束校验',
  }
  return names[stage] || stage
}

async function handleIdentify() {
  resetForm()
  loading.value = true
  try {
    // 如果用户输入了自然语言，走 LLM 提取路径
    if (nlDescription.value.trim() && !uploadedImage.value &&
        hardness.value === null && !streak.value && !luster.value && !crystalSystem.value &&
        specificGravity.value === null && colors.value.length === 0 && habits.value.length === 0 &&
        transparencies.value.length === 0) {
      const res = await api.identifyNL({
        description: nlDescription.value.trim(),
        top_k: topK.value,
      })
      candidates.value = res.results.map((r, i) => ({
        rank: i + 1,
        name_zh: r.name_zh,
        name_en: r.name_en,
        formula: '',
        mineral_class: '',
        confidence: r.score,
        pipeline: {},
      }))
      nextAction.value = { type: 'interpretation', message: res.interpretation }
      return
    }

    // 级联识别
    const properties: IdentifyRequest['properties'] = {}
    if (hardness.value !== null) properties.hardness = { value: hardness.value, confidence: 'measured' }
    if (streak.value) properties.streak = { value: streak.value, confidence: 'observed' }
    if (luster.value) properties.luster = { value: luster.value, confidence: 'observed' }
    if (crystalSystem.value) properties.crystal_system = { value: crystalSystem.value, confidence: 'observed' }
    if (specificGravity.value !== null) properties.specific_gravity = { value: specificGravity.value, confidence: 'estimated' }
    if (colors.value.length > 0) properties.color = { value: colors.value, confidence: 'observed' }
    if (habits.value.length > 0) properties.crystal_habit = { value: habits.value, confidence: 'observed' }
    if (transparencies.value.length > 0) properties.transparency = { value: transparencies.value, confidence: 'observed' }

    const res: IdentifyResponse = await api.identifyV1({
      image: uploadedImage.value || undefined,
      properties,
      mode: 'guided',
      top_k: topK.value,
    })
    sessionId.value = res.session_id
    candidates.value = res.candidates
    stages.value = res.stages
    excluded.value = res.excluded
    nextAction.value = res.next_action || null
    responseTime.value = res.response_time_ms
  } catch (e) {
    error.value = e instanceof Error ? e.message : '识别失败'
  } finally {
    loading.value = false
  }
}

function useExample(text: string) {
  nlDescription.value = text
}

// ===== 对话模式 =====
marked.setOptions({ gfm: true, breaks: true })
function renderMarkdown(text: string): string {
  if (!text) return ''
  return marked.parse(text) as string
}

const messages = ref<ChatMessage[]>([])
const input = ref('')
const sending = ref(false)
const errorMsg = ref<string | null>(null)
const scrollRef = ref<HTMLElement | null>(null)
const chatUploadedImage = ref<string | null>(null)
const chatUploadedImagePreview = ref<string | null>(null)
const chatImageInput = ref<HTMLInputElement | null>(null)
const contextMinerals = ref<ContextMineral[]>([])
const showContext = ref(false)
const visionResult = ref<ChatVisionData | null>(null)
const showVision = ref(false)
let abortFn: (() => void) | null = null

const suggestions = [
  '石英和方解石有什么区别？怎么在野外区分它们？',
  '我捡到一块暗绿色长柱状晶体，刀能划动，条痕白色，可能是啥？',
  '黄铁矿为什么叫"愚人金"？',
  '孔雀石有什么典型特征？',
  '硬度 7 的透明矿物可能是什么？',
]

async function scrollToBottom() {
  await nextTick()
  const el = scrollRef.value
  if (el) el.scrollTop = el.scrollHeight
}

onMounted(() => {
  messages.value.push({
    role: 'assistant',
    content: '你好，我是矿物学助手。你可以问我任何关于矿物鉴定、物理性质、晶系分类的问题——也可以描述你看到的石头特征，我会引导你做下一步测试。如果需要精确匹配，可以切换到"表单识别"。',
  })
})

onUnmounted(() => {
  abortFn?.()
})

async function sendChat(text?: string) {
  const content = (text ?? input.value).trim()
  if (!content && !chatUploadedImage.value || sending.value) return

  errorMsg.value = null
  contextMinerals.value = []
  showContext.value = false
  visionResult.value = null
  showVision.value = false

  messages.value.push({ role: 'user', content, image: chatUploadedImage.value })
  input.value = ''
  chatUploadedImage.value = null
  chatUploadedImagePreview.value = null

  await scrollToBottom()

  const assistantIdx = messages.value.length
  messages.value.push({ role: 'assistant', content: '' })
  sending.value = true

  const history: ChatMessage[] = messages.value
    .slice(0, assistantIdx)
    .map((m) => ({ role: m.role, content: m.content, image: m.image }))

  abortFn = api.streamChat(
    { messages: history },
    (token) => {
      messages.value[assistantIdx].content += token
      scrollToBottom()
    },
    (err) => {
      errorMsg.value = err
      if (!messages.value[assistantIdx].content) {
        messages.value.splice(assistantIdx, 1)
      }
      sending.value = false
      abortFn = null
    },
    () => {
      sending.value = false
      abortFn = null
      scrollToBottom()
    },
    (ctx) => {
      contextMinerals.value = ctx.minerals
      if (ctx.minerals.length > 0) showContext.value = true
    },
    (vision) => {
      visionResult.value = vision
      if (vision.success && vision.ranked.length > 0) showVision.value = true
    },
  )
}

function stopChat() {
  abortFn?.()
  abortFn = null
  sending.value = false
}

function clearChat() {
  if (sending.value) stopChat()
  messages.value = [{
    role: 'assistant',
    content: '对话已清空。准备好聊下一块石头了吗？',
  }]
  errorMsg.value = null
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    sendChat()
  }
}

async function handleChatImageUpload(event: Event) {
  const target = event.target as HTMLInputElement
  const file = target.files?.[0]
  if (!file) return
  if (!file.type.startsWith('image/')) {
    errorMsg.value = '请上传图片文件'
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    errorMsg.value = '图片大小不能超过 5MB'
    return
  }
  const reader = new FileReader()
  reader.onload = (e) => {
    const result = e.target?.result as string
    chatUploadedImagePreview.value = result
    chatUploadedImage.value = result
  }
  reader.onerror = () => {
    errorMsg.value = '图片读取失败，请重试'
  }
  reader.readAsDataURL(file)
}

function removeChatImage() {
  chatUploadedImage.value = null
  chatUploadedImagePreview.value = null
}
</script>

<template>
  <AppLayout>
    <div class="max-w-[1440px] mx-auto px-6 lg:px-10 py-10 lg:py-14">
      <!-- 页头 + Tab 切换 -->
      <div class="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6 mb-8">
        <div class="flex items-center gap-6">
          <div class="hidden md:block">
            <CrystalMotif :size="120" />
          </div>
          <div>
            <h1 class="font-display text-4xl lg:text-5xl text-parchment mb-2">
              矿物识别
            </h1>
            <p class="text-sm tracking-wider-2 uppercase text-parchment-dim font-mono">
              Mineral Identification
            </p>
            <p class="text-sm text-parchment-dim mt-2 max-w-xl">
              表单式精确识别 / 自然语言对话式识别 — 两种交互范式，殊途同归
            </p>
          </div>
        </div>

        <div class="flex items-center gap-1 p-1 bg-parchment/3 border border-parchment/10 rounded-sm">
          <button
            @click="switchMode('form')"
            class="flex items-center gap-2 px-5 py-2.5 text-xs font-mono tracking-wider-2 uppercase transition-all rounded-sm"
            :class="mode === 'form'
              ? 'bg-malachite/20 text-parchment border border-malachite/40'
              : 'text-parchment-dim hover:text-parchment border border-transparent'"
          >
            <Sliders class="w-4 h-4" />
            表单识别
          </button>
          <button
            @click="switchMode('chat')"
            class="flex items-center gap-2 px-5 py-2.5 text-xs font-mono tracking-wider-2 uppercase transition-all rounded-sm"
            :class="mode === 'chat'
              ? 'bg-amethyst/20 text-parchment border border-amethyst/40'
              : 'text-parchment-dim hover:text-parchment border border-transparent'"
          >
            <MessageCircle class="w-4 h-4" />
            对话识别
          </button>
        </div>
      </div>

      <!-- ============== 表单模式 ============== -->
      <div v-if="mode === 'form'" class="grid grid-cols-1 lg:grid-cols-5 gap-8">
        <div class="lg:col-span-2">
          <div class="mineral-card p-6 lg:p-7">
            <div class="flex items-center justify-between mb-6">
              <h2 class="font-display text-xl text-parchment">识别参数</h2>
              <div class="flex items-center gap-3">
                <label class="field-label mb-0">Top-K</label>
                <input v-model.number="topK" type="number" min="1" max="50" class="field-input w-20 text-center font-mono" />
              </div>
            </div>

            <div class="space-y-6">
              <div>
                <label class="field-label">照片上传 · Photo Upload</label>
                <div
                  v-if="!uploadedImage"
                  class="mt-2 border-2 border-dashed border-parchment/20 rounded-sm p-8 text-center cursor-pointer hover:border-malachite/40 hover:bg-malachite/5 transition-all"
                  @click="fileInput?.click()"
                >
                  <Camera class="w-10 h-10 text-parchment-faint mx-auto mb-3" />
                  <p class="text-sm text-parchment-dim">点击或拖拽上传矿物照片</p>
                  <p class="text-xs text-parchment-faint mt-1">支持 JPG、PNG 格式</p>
                  <input ref="fileInput" type="file" accept="image/*" class="hidden" @change="handleFileUpload" />
                </div>
                <div v-else class="mt-2 relative rounded-sm overflow-hidden border border-parchment/20">
                  <img :src="uploadedImagePreview" class="w-full h-48 object-contain bg-parchment/5" />
                  <button @click="removeImage" class="absolute top-2 right-2 p-1.5 bg-black/50 hover:bg-black/70 text-parchment rounded-full transition-all">
                    <X class="w-4 h-4" />
                  </button>
                </div>
              </div>

              <div class="border-t border-parchment/8 pt-6">
                <h3 class="font-display text-sm text-parchment mb-4 flex items-center gap-2">
                  <FlaskConical class="w-4 h-4 text-chalcopyrite" />
                  物理性质（可选）
                </h3>

                <div>
                  <label class="field-label">莫氏硬度 · Mohs Hardness</label>
                  <HardnessSlider v-model="hardness" />
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
                  <div>
                    <label class="field-label">条痕 · Streak</label>
                    <select v-model="streak" class="field-select">
                      <option value="">未选择</option>
                      <option v-for="opt in streakOptions" :key="opt" :value="opt">{{ opt }}</option>
                    </select>
                  </div>
                  <div>
                    <label class="field-label">光泽 · Luster</label>
                    <select v-model="luster" class="field-select">
                      <option value="">未选择</option>
                      <option v-for="opt in lusterOptions" :key="opt" :value="opt">{{ opt }}</option>
                    </select>
                  </div>
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 mt-4">
                  <div>
                    <label class="field-label">晶系 · Crystal System</label>
                    <select v-model="crystalSystem" class="field-select">
                      <option value="">未选择</option>
                      <option v-for="opt in crystalSystemOptions" :key="opt" :value="opt">{{ opt }}</option>
                    </select>
                  </div>
                  <div>
                    <label class="field-label">比重 · Specific Gravity</label>
                    <input v-model.number="specificGravity" type="number" step="0.1" placeholder="例如：2.65" class="field-input" />
                  </div>
                </div>

                <div class="mt-4">
                  <label class="field-label">颜色 · Color</label>
                  <ColorPicker v-model="colors" />
                  <div class="mt-2">
                    <TagSelector v-model="colors" :options="colorOptions" />
                  </div>
                </div>

                <div class="mt-4">
                  <label class="field-label">晶习 · Crystal Habit</label>
                  <TagSelector v-model="habits" :options="habitOptions" />
                </div>

                <div class="mt-4">
                  <label class="field-label">透明度 · Transparency</label>
                  <TagSelector v-model="transparencies" :options="transparencyOptions" />
                </div>
              </div>

              <div class="border-t border-parchment/8 pt-6">
                <h3 class="font-display text-sm text-parchment mb-4 flex items-center gap-2">
                  <Sparkles class="w-4 h-4 text-amethyst" />
                  自然语言（可选）
                </h3>
                <textarea
                  v-model="nlDescription"
                  placeholder="用自然语言描述矿物外观和性质。&#10;留空则使用级联管道；只填这一项则走 LLM 提取路径。"
                  class="field-textarea min-h-[120px]"
                />
                <div class="flex flex-wrap gap-1.5 mt-2">
                  <button
                    v-for="(ex, i) in nlExamples.slice(0, 3)"
                    :key="i"
                    type="button"
                    @click="useExample(ex)"
                    class="text-[10px] text-left px-2 py-1 rounded-sm border border-parchment/10 bg-parchment/2 text-parchment-dim hover:border-amethyst/40 hover:text-parchment transition-all"
                  >
                    {{ ex.slice(0, 20) }}…
                  </button>
                </div>
              </div>

              <div class="pt-4 border-t border-parchment/8">
                <button @click="handleIdentify" :disabled="!canIdentify || loading" class="btn-mineral btn-mineral--primary w-full">
                  <Search v-if="!loading" class="w-4 h-4" />
                  <Loader2 v-else class="w-4 h-4 animate-spin" />
                  {{ loading ? '识别中...' : '开始识别' }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <!-- 识别结果 -->
        <div class="lg:col-span-3">
          <div class="flex items-center justify-between mb-6">
            <h2 class="font-display text-xl text-parchment">识别结果</h2>
            <div v-if="candidates.length > 0" class="flex items-center gap-4">
              <span class="text-xs font-mono text-parchment-dim">共 {{ candidates.length }} 个匹配</span>
              <span v-if="responseTime" class="text-xs font-mono text-chalcopyrite">耗时 {{ responseTime.toFixed(0) }}ms</span>
            </div>
          </div>

          <div v-if="loading" class="flex flex-col items-center justify-center py-20">
            <Loader2 class="w-10 h-10 text-chalcopyrite animate-spin mb-4" />
            <p class="text-parchment-dim text-sm">正在分析...</p>
            <p class="text-parchment-faint text-xs mt-1">规则引擎 → 视觉排序 → 互斥约束</p>
          </div>

          <div v-else-if="error" class="mineral-card p-6">
            <div class="flex items-start gap-4">
              <AlertTriangle class="w-6 h-6 text-hematite flex-shrink-0 mt-0.5" />
              <div>
                <h3 class="font-display text-lg text-parchment mb-1">识别失败</h3>
                <p class="text-sm text-parchment-dim">{{ error }}</p>
              </div>
            </div>
          </div>

          <template v-else-if="candidates.length > 0">
            <div v-if="stages.length > 0 && showPipeline" class="mineral-card p-5 mb-6">
              <div class="flex items-center justify-between mb-4">
                <h3 class="font-display text-sm text-parchment flex items-center gap-2">
                  <RefreshCw class="w-4 h-4 text-chalcopyrite" />
                  级联管道推理过程
                </h3>
                <button @click="showPipeline = !showPipeline" class="text-parchment-dim hover:text-parchment">
                  <ChevronUp class="w-4 h-4" />
                </button>
              </div>
              <div class="flex flex-col gap-4">
                <div v-for="(stage, index) in stages" :key="stage.stage" class="flex items-center gap-4 p-3 bg-parchment/5 rounded-sm">
                  <div class="flex-shrink-0 w-8 h-8 flex items-center justify-center rounded-full bg-parchment/10 text-parchment-dim font-mono text-xs">
                    {{ index + 1 }}
                  </div>
                  <div class="flex-1">
                    <div class="flex items-center gap-2 mb-1">
                      <span class="text-sm font-display text-parchment">{{ getStageName(stage.stage) }}</span>
                      <span class="text-xs font-mono text-parchment-faint">{{ stage.input_count }} → {{ stage.output_count }}</span>
                    </div>
                    <div class="text-xs text-parchment-dim">
                      排除 {{ stage.excluded_count }} 种 · {{ stage.elapsed_ms.toFixed(0) }}ms
                    </div>
                    <div v-if="stage.details.error" class="mt-1 text-xs text-hematite/80">
                      ⚠ {{ stage.details.error }}
                    </div>
                  </div>
                  <div class="flex-shrink-0 w-2 h-2 rounded-full" :class="{
                    'bg-malachite': stage.excluded_count > 0 || stage.output_count < stage.input_count,
                    'bg-chalcopyrite': stage.excluded_count === 0 && stage.output_count === stage.input_count,
                  }" />
                </div>
              </div>
            </div>

            <div class="space-y-3">
              <div
                v-for="(candidate, index) in candidates"
                :key="candidate.name_en"
                class="mineral-card p-5 transition-all hover:border-chalcopyrite/20"
                :class="{ 'border-malachite/40': index === 0 }"
              >
                <div class="flex items-start gap-4">
                  <div class="flex-shrink-0 w-10 h-10 flex items-center justify-center rounded-sm font-mono text-lg" :class="{
                    'bg-malachite/20 text-malachite': index === 0,
                    'bg-parchment/10 text-parchment-dim': index > 0,
                  }">
                    {{ candidate.rank }}
                  </div>
                  <div class="flex-1">
                    <div class="flex items-center gap-3 mb-2">
                      <h3 class="font-display text-lg text-parchment">{{ candidate.name_zh }}</h3>
                      <span class="text-xs font-mono text-parchment-dim">{{ candidate.name_en }}</span>
                      <span class="text-xs font-mono text-parchment-faint">{{ candidate.formula }}</span>
                    </div>
                    <div class="flex items-center gap-4 text-xs">
                      <span class="text-parchment-dim">{{ candidate.mineral_class }}</span>
                      <span class="text-chalcopyrite">置信度: {{ (candidate.confidence * 100).toFixed(1) }}%</span>
                    </div>
                  </div>
                  <div class="flex-shrink-0">
                    <div class="w-24 h-2 bg-parchment/10 rounded-full overflow-hidden">
                      <div class="h-full rounded-full transition-all" :class="{
                        'bg-malachite': index === 0,
                        'bg-chalcopyrite': index > 0,
                      }" :style="{ width: `${candidate.confidence * 100}%` }" />
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div v-if="excluded.length > 0" class="mt-6">
              <button @click="showExcluded = !showExcluded" class="flex items-center gap-2 text-sm text-parchment-dim hover:text-parchment mb-4">
                <component :is="showExcluded ? ChevronUp : ChevronDown" class="w-4 h-4" />
                已排除 {{ excluded.length }} 种矿物
              </button>
              <div v-if="showExcluded" class="mineral-card p-4">
                <div class="space-y-2">
                  <div v-for="item in excluded" :key="item.name_en" class="flex items-center justify-between text-sm">
                    <span class="text-parchment-dim">{{ item.name_zh }} ({{ item.name_en }})</span>
                    <span class="text-hematite text-xs">{{ item.reason }}</span>
                  </div>
                </div>
              </div>
            </div>

            <div v-if="nextAction" class="mt-6 mineral-card p-5">
              <h3 class="font-display text-sm text-parchment mb-2 flex items-center gap-2">
                <Sparkles class="w-4 h-4 text-chalcopyrite" />
                {{ nextAction.type === 'suggest_test' ? '下一步建议' : 'AI 解读' }}
              </h3>
              <p class="text-sm text-parchment-dim">{{ nextAction.message }}</p>
            </div>
          </template>

          <div v-else class="flex flex-col items-center justify-center py-20 text-center">
            <div class="w-16 h-16 mb-4 flex items-center justify-center border border-parchment/12 rounded-full">
              <Search class="w-7 h-7 text-parchment-faint" />
            </div>
            <p class="text-parchment-dim text-sm mb-1">上传照片、填写物理性质或输入描述后开始识别</p>
            <p class="text-parchment-faint text-xs">表单识别会调用级联管道 + LLM 提取</p>
          </div>
        </div>
      </div>

      <!-- ============== 对话模式 ============== -->
      <div v-else class="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <!-- 视觉通道面板 -->
        <div v-if="showVision && visionResult && visionResult.success" class="lg:col-span-1 order-2 lg:order-1">
          <div class="mineral-card p-4 sticky top-6">
            <div class="flex items-center gap-2 mb-4">
              <ImageIcon class="w-4 h-4 text-amethyst" />
              <h3 class="font-display text-lg text-parchment">视觉通道</h3>
            </div>
            <p class="text-[10px] text-parchment-dim font-mono mb-3">CLIP 零样本排序 · Top-5</p>
            <div class="space-y-2">
              <div v-for="(r, i) in visionResult.ranked" :key="r.name_en" class="p-3 border border-parchment/10 rounded-sm bg-parchment/3" :class="i === 0 ? 'border-amethyst/40 bg-amethyst/8' : ''">
                <div class="flex items-center justify-between mb-1">
                  <span class="font-display text-parchment">{{ r.name_zh }}</span>
                  <span class="text-[10px] font-mono text-parchment/60">#{{ i + 1 }}</span>
                </div>
                <div class="text-[11px] text-parchment/80 font-mono mb-2">{{ r.name_en }}</div>
                <div class="relative h-1.5 bg-parchment/10 rounded-full overflow-hidden">
                  <div class="absolute top-0 left-0 h-full rounded-full transition-all" :class="r.score >= 0.3 ? 'bg-malachite' : r.score >= 0.2 ? 'bg-chalcopyrite' : 'bg-parchment/40'" :style="{ width: `${Math.min(r.score * 250, 100)}%` }" />
                </div>
                <div class="flex items-center justify-between mt-1">
                  <span class="text-[10px] font-mono text-parchment/60">相似度</span>
                  <span class="text-[10px] font-mono" :class="r.score >= 0.3 ? 'text-malachite' : r.score >= 0.2 ? 'text-chalcopyrite' : 'text-parchment-dim'">{{ r.score.toFixed(4) }}</span>
                </div>
              </div>
            </div>
            <div class="mt-4 p-2 border border-parchment/10 rounded-sm bg-parchment/3">
              <p class="text-[10px] text-parchment/75 leading-relaxed">
                <span class="text-malachite">●</span> ≥0.3 强匹配<br/>
                <span class="text-chalcopyrite">●</span> 0.2-0.3 弱匹配<br/>
                <span class="text-parchment-dim">●</span> &lt;0.2 仅供参考
              </p>
            </div>
          </div>
        </div>

        <!-- 参考矿物面板 -->
        <div v-if="showContext && contextMinerals.length > 0" class="lg:col-span-1 order-2 lg:order-1">
          <div class="mineral-card p-4 sticky top-6">
            <div class="flex items-center gap-2 mb-4">
              <CrystalIcon class="w-4 h-4 text-chalcopyrite" />
              <h3 class="font-display text-lg text-parchment">参考矿物</h3>
            </div>
            <div class="space-y-3">
              <div v-for="(m, i) in contextMinerals" :key="m.name_en" class="p-3 border border-parchment/10 rounded-sm bg-parchment/3">
                <div class="flex items-center justify-between mb-1">
                  <span class="font-display text-parchment">{{ m.name_zh }}</span>
                  <span class="text-[10px] font-mono text-parchment/60">{{ i + 1 }}</span>
                </div>
                <div class="text-[11px] text-parchment/80 font-mono mb-2">{{ m.name_en }}</div>
                <div class="text-[11px] text-parchment/75 space-y-0.5">
                  <div>化学式：{{ m.formula || '—' }}</div>
                  <div>分类：{{ m.mineral_class || '—' }}</div>
                  <div>晶系：{{ m.crystal_system || '—' }}</div>
                  <div>硬度：{{ m.hardness_min ?? '?' }}–{{ m.hardness_max ?? '?' }}</div>
                  <div>条痕：{{ m.streak || '—' }}</div>
                  <div>光泽：{{ m.luster || '—' }}</div>
                </div>
              </div>
            </div>
            <p class="text-[10px] text-parchment/60 mt-4 font-mono">数据来自本地矿物数据库</p>
          </div>
        </div>

        <!-- 聊天容器 -->
        <div class="order-1 lg:order-2" :class="(showContext && contextMinerals.length > 0) || (showVision && visionResult && visionResult.success) ? 'lg:col-span-3' : 'lg:col-span-4'">
          <div class="flex items-center justify-end gap-2 mb-3">
            <button v-if="visionResult && visionResult.success" class="btn-mineral" :class="showVision ? 'btn-mineral--primary' : ''" @click="showVision = !showVision">
              <ImageIcon class="w-4 h-4" />
              <span>视觉通道 {{ visionResult.ranked.length }}</span>
            </button>
            <button v-else-if="visionResult && !visionResult.success" class="btn-mineral !border-hematite/40 !text-hematite/80" disabled :title="visionResult.error || '视觉通道失败'">
              <ImageIcon class="w-4 h-4" />
              <span>视觉通道不可用</span>
            </button>
            <button v-if="contextMinerals.length > 0" class="btn-mineral" :class="showContext ? 'btn-mineral--primary' : ''" @click="showContext = !showContext">
              <BookOpen class="w-4 h-4" />
              <span>参考资料 {{ contextMinerals.length }}</span>
            </button>
            <button class="btn-mineral" @click="clearChat">
              <Eraser class="w-4 h-4" />
              <span>清空</span>
            </button>
          </div>

          <div class="mineral-card flex flex-col" style="height: calc(100vh - 280px); min-height: 480px;">
            <div ref="scrollRef" class="flex-1 overflow-y-auto p-5 lg:p-6 space-y-5">
              <div v-for="(msg, i) in messages" :key="i" class="flex gap-3 animate-fade-up" :class="msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'">
                <div class="w-9 h-9 flex-shrink-0 flex items-center justify-center rounded-sm border" :class="msg.role === 'user' ? 'border-malachite/50 bg-malachite/10 text-malachite' : 'border-chalcopyrite/50 bg-chalcopyrite/10 text-chalcopyrite'">
                  <span v-if="msg.role === 'user'" class="font-display text-sm">你</span>
                  <Sparkles v-else class="w-4 h-4" />
                </div>
                <div class="max-w-[78%] px-4 py-3 rounded-sm text-sm leading-relaxed break-words" :class="msg.role === 'user' ? 'bg-malachite/12 border border-malachite/25 text-parchment whitespace-pre-wrap' : 'bg-parchment/4 border border-parchment/10 text-parchment chat-markdown'">
                  <span v-if="!msg.content && msg.role === 'assistant' && sending" class="inline-flex items-center gap-1 text-parchment-dim">
                    <span class="w-1.5 h-1.5 bg-chalcopyrite rounded-full animate-pulse" />
                    <span class="w-1.5 h-1.5 bg-chalcopyrite rounded-full animate-pulse" style="animation-delay: 0.2s" />
                    <span class="w-1.5 h-1.5 bg-chalcopyrite rounded-full animate-pulse" style="animation-delay: 0.4s" />
                  </span>
                  <template v-else-if="msg.role === 'assistant'">
                    <div v-html="renderMarkdown(msg.content)" />
                  </template>
                  <template v-else>
                    <span>{{ msg.content }}</span>
                    <div v-if="msg.image" class="mt-2">
                      <img :src="msg.image" alt="上传的图片" class="max-w-full max-h-64 rounded-sm border border-parchment/20" />
                    </div>
                  </template>
                  <span v-if="msg.role === 'assistant' && sending && i === messages.length - 1 && msg.content" class="inline-block w-1.5 h-4 ml-0.5 bg-chalcopyrite align-middle animate-pulse" />
                </div>
              </div>

              <div v-if="errorMsg" class="flex items-start gap-2 text-xs text-hematite border border-hematite/40 bg-hematite/8 px-3 py-2 rounded-sm">
                <AlertTriangle class="w-4 h-4 flex-shrink-0 mt-0.5" />
                <div>
                  <p class="font-mono">{{ errorMsg }}</p>
                  <p class="text-parchment-dim mt-1">请确认 Ollama 已启动（ollama serve）并已拉取 qwen2.5:3b 模型。</p>
                </div>
              </div>
            </div>

            <div v-if="messages.filter(m => m.role === 'user').length === 0" class="px-5 lg:px-6 pb-3 flex flex-wrap gap-1.5">
              <button v-for="(s, i) in suggestions" :key="i" type="button" @click="sendChat(s)" class="text-[11px] text-left px-2.5 py-1 rounded-sm border border-parchment/12 bg-parchment/3 text-parchment-dim hover:border-amethyst/50 hover:text-parchment transition-all">
                {{ s }}
              </button>
            </div>

            <div v-if="chatUploadedImagePreview" class="border-t border-parchment/8 p-4 lg:p-5">
              <div class="flex items-center gap-4">
                <div class="relative">
                  <img :src="chatUploadedImagePreview" alt="预览" class="max-w-[200px] max-h-[150px] rounded-sm border border-parchment/20" />
                  <button class="absolute -top-2 -right-2 w-6 h-6 flex items-center justify-center bg-hematite/80 text-parchment rounded-full hover:bg-hematite transition-colors" @click="removeChatImage">
                    <X class="w-3 h-3" />
                  </button>
                </div>
                <div>
                  <p class="text-sm text-parchment">图片已上传，点击发送即可分析</p>
                  <p class="text-xs text-parchment-dim mt-1">您可以同时输入描述文字</p>
                </div>
              </div>
            </div>

            <div class="border-t border-parchment/8 p-4 lg:p-5">
              <div class="flex items-end gap-3">
                <button v-if="!sending" class="btn-mineral flex-shrink-0 h-[52px]" type="button" @click="chatImageInput?.click()">
                  <ImageIcon class="w-4 h-4" />
                </button>
                <input ref="chatImageInput" type="file" accept="image/*" class="hidden" @change="handleChatImageUpload" />
                <textarea v-model="input" @keydown="onKeydown" :disabled="sending" rows="2" placeholder="问问关于矿物的问题…（Enter 发送 / Shift+Enter 换行）" class="field-textarea flex-1 !min-h-[52px] resize-none text-sm" />
                <button v-if="!sending" class="btn-mineral btn-mineral--primary h-[52px]" :disabled="!input.trim() && !chatUploadedImage" @click="sendChat()">
                  <Send class="w-4 h-4" />
                  <span>发送</span>
                </button>
                <button v-else class="btn-mineral h-[52px] !border-hematite/50 !text-hematite hover:!border-hematite" @click="stopChat">
                  <Square class="w-4 h-4" />
                  <span>停止</span>
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </AppLayout>
</template>

<style scoped>
.chat-markdown :deep(h1),
.chat-markdown :deep(h2),
.chat-markdown :deep(h3) {
  font-family: "Cormorant Garamond Variable", serif;
  color: var(--parchment);
  margin-top: 1em;
  margin-bottom: 0.4em;
}
.chat-markdown :deep(h1) { font-size: 1.25em; }
.chat-markdown :deep(h2) { font-size: 1.15em; }
.chat-markdown :deep(h3) { font-size: 1.05em; }
.chat-markdown :deep(p) { margin: 0.4em 0; color: var(--parchment); }
.chat-markdown :deep(ul),
.chat-markdown :deep(ol) { margin: 0.4em 0; padding-left: 1.5em; }
.chat-markdown :deep(ul) { list-style-type: disc; }
.chat-markdown :deep(ol) { list-style-type: decimal; }
.chat-markdown :deep(li) { margin: 0.15em 0; color: var(--parchment); }
.chat-markdown :deep(strong) { color: var(--parchment); font-weight: 600; }
.chat-markdown :deep(em) { color: var(--parchment); font-style: italic; opacity: 0.92; }
.chat-markdown :deep(code) {
  font-family: var(--font-mono);
  font-size: 0.88em;
  background: rgba(255,255,255,0.06);
  padding: 0.1em 0.35em;
  border-radius: 3px;
}
.chat-markdown :deep(pre) {
  background: rgba(0,0,0,0.25);
  border-radius: 4px;
  padding: 0.7em 1em;
  overflow-x: auto;
  margin: 0.6em 0;
}
.chat-markdown :deep(pre code) { background: none; padding: 0; }
.chat-markdown :deep(blockquote) {
  border-left: 3px solid var(--chalcopyrite);
  margin: 0.6em 0;
  padding: 0.3em 0.8em;
  color: var(--parchment);
  opacity: 0.88;
}
.chat-markdown :deep(hr) { border: none; border-top: 1px solid rgba(255,255,255,0.1); margin: 0.8em 0; }
.chat-markdown :deep(table) { border-collapse: collapse; margin: 0.6em 0; font-size: 0.92em; }
.chat-markdown :deep(th),
.chat-markdown :deep(td) { border: 1px solid rgba(255,255,255,0.1); padding: 0.3em 0.6em; }
.chat-markdown :deep(th) { background: rgba(255,255,255,0.05); font-weight: 600; }
</style>
