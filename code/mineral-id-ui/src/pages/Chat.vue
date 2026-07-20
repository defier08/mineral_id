<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref } from 'vue'
import { Send, Square, Sparkles, AlertTriangle, Eraser, BookOpen, Image, X } from 'lucide-vue-next'
import CrystalIcon from '../components/CrystalIcon.vue'
import { marked } from 'marked'
import AppLayout from '@/components/AppLayout.vue'
import { api } from '@/lib/api'
import type { ChatMessage, ChatVisionData, ContextMineral } from '@/types/mineral'

// 配置 marked：不转义 HTML，关闭 mangle
marked.setOptions({
  gfm: true,
  breaks: true,
})

/** 将 Markdown 文本转为 HTML（用于 assistant 消息渲染） */
function renderMarkdown(text: string): string {
  if (!text) return ''
  return marked.parse(text) as string
}

// 消息列表（不含 system）
const messages = ref<ChatMessage[]>([])
const input = ref('')
const sending = ref(false)
const errorMsg = ref<string | null>(null)
const scrollRef = ref<HTMLElement | null>(null)

// 图片上传
const uploadedImage = ref<string | null>(null)
const uploadedImagePreview = ref<string | null>(null)

// 参考矿物（RAG 检索结果）
const contextMinerals = ref<ContextMineral[]>([])
const showContext = ref(false)

// 视觉通道排序结果
const visionResult = ref<ChatVisionData | null>(null)
const showVision = ref(false)

// 流式回显控制
let abortFn: (() => void) | null = null

// 预设话题
const suggestions = [
  '石英和方解石有什么区别？怎么在野外区分它们？',
  '我捡到一块暗绿色长柱状晶体，刀能划动，条痕白色，可能是啥？',
  '黄铁矿为什么叫"愚人金"？',
  '孔雀石有什么典型特征？',
  '硬度 7 的透明矿物可能是什么？',
]

// 自动滚动到底部
async function scrollToBottom() {
  await nextTick()
  const el = scrollRef.value
  if (el) el.scrollTop = el.scrollHeight
}

onMounted(() => {
  // 欢迎语
  messages.value.push({
    role: 'assistant',
    content: '你好，我是矿物学助手。你可以问我任何关于矿物鉴定、物理性质、晶系分类的问题——也可以描述你看到的石头特征，我会引导你做下一步测试。需要的话推荐去工作台用物理性质模式做精确匹配。',
  })
})

onUnmounted(() => {
  abortFn?.()
})

async function send(text?: string) {
  const content = (text ?? input.value).trim()
  if (!content && !uploadedImage.value || sending.value) return

  errorMsg.value = null
  contextMinerals.value = []
  showContext.value = false
  visionResult.value = null
  showVision.value = false

  // 推入用户消息（包含图片）
  messages.value.push({ role: 'user', content, image: uploadedImage.value })
  input.value = ''

  // 清除上传的图片
  uploadedImage.value = null
  uploadedImagePreview.value = null

  await scrollToBottom()

  // 准备 assistant 占位（流式追加）
  const assistantIdx = messages.value.length
  messages.value.push({ role: 'assistant', content: '' })
  sending.value = true

  // 构造请求历史（不含空 assistant，包含图片）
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
      // 失败时移除空 assistant 占位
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
      if (ctx.minerals.length > 0) {
        showContext.value = true
      }
    },
    (vision) => {
      visionResult.value = vision
      if (vision.success && vision.ranked.length > 0) {
        showVision.value = true
      }
    },
  )
}

function stop() {
  abortFn?.()
  abortFn = null
  sending.value = false
}

function clearAll() {
  if (sending.value) stop()
  messages.value = [{
    role: 'assistant',
    content: '对话已清空。准备好聊下一块石头了吗？',
  }]
  errorMsg.value = null
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}

async function handleImageUpload(event: Event) {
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
    uploadedImagePreview.value = result
    uploadedImage.value = result
  }
  reader.onerror = () => {
    errorMsg.value = '图片读取失败，请重试'
  }
  reader.readAsDataURL(file)
}

function removeImage() {
  uploadedImage.value = null
  uploadedImagePreview.value = null
}

function triggerImageUpload() {
  const input = document.getElementById('image-upload') as HTMLInputElement
  if (input) input.click()
}
</script>

<template>
  <AppLayout>
    <div class="max-w-[1280px] mx-auto px-6 lg:px-10 py-8 lg:py-10">
      <!-- 页头 -->
      <div class="flex items-end justify-between mb-6">
        <div>
          <div class="flex items-center gap-2 mb-2">
            <span class="w-8 h-px bg-amethyst/60" />
            <span class="text-[10px] tracking-wider-2 uppercase text-amethyst">A Conversation with the Mineral Expert</span>
          </div>
          <h1 class="font-display text-4xl text-parchment">矿物学对话</h1>
          <p class="text-xs text-parchment-dim mt-1 font-mono">qwen2.5:3b · multi-turn · RAG + Vision Channel</p>
        </div>
        <div class="flex items-center gap-2">
          <button
            v-if="visionResult && visionResult.success"
            class="btn-mineral"
            :class="showVision ? 'btn-mineral--primary' : ''"
            @click="showVision = !showVision"
          >
            <Image class="w-4 h-4" />
            <span>视觉通道 {{ visionResult.ranked.length }}</span>
          </button>
          <button
            v-else-if="visionResult && !visionResult.success"
            class="btn-mineral !border-hematite/40 !text-hematite/80"
            disabled
            :title="visionResult.error || '视觉通道失败'"
          >
            <Image class="w-4 h-4" />
            <span>视觉通道不可用</span>
          </button>
          <button
            v-if="contextMinerals.length > 0"
            class="btn-mineral"
            :class="showContext ? 'btn-mineral--primary' : ''"
            @click="showContext = !showContext"
          >
            <BookOpen class="w-4 h-4" />
            <span>参考资料 {{ contextMinerals.length }}</span>
          </button>
          <button class="btn-mineral" @click="clearAll">
            <Eraser class="w-4 h-4" />
            <span>清空</span>
          </button>
        </div>
      </div>

      <div class="grid grid-cols-1 lg:grid-cols-4 gap-6">
        <!-- 视觉通道面板（桌面端右侧） -->
        <div
          v-if="showVision && visionResult && visionResult.success"
          class="lg:col-span-1 order-2 lg:order-1"
        >
          <div class="mineral-card p-4 sticky top-6">
            <div class="flex items-center gap-2 mb-4">
              <Image class="w-4 h-4 text-amethyst" />
              <h3 class="font-display text-lg text-parchment">视觉通道</h3>
            </div>
            <p class="text-[10px] text-parchment-dim font-mono mb-3">CLIP 零样本排序 · Top-5</p>
            <div class="space-y-2">
              <div
                v-for="(r, i) in visionResult.ranked"
                :key="r.name_en"
                class="p-3 border border-parchment/10 rounded-sm bg-parchment/3"
                :class="i === 0 ? 'border-amethyst/40 bg-amethyst/8' : ''"
              >
                <div class="flex items-center justify-between mb-1">
                  <span class="font-display text-parchment">{{ r.name_zh }}</span>
                  <span class="text-[10px] font-mono text-parchment/60">#{{ i + 1 }}</span>
                </div>
                <div class="text-[11px] text-parchment/80 font-mono mb-2">{{ r.name_en }}</div>
                <!-- 相似度进度条 -->
                <div class="relative h-1.5 bg-parchment/10 rounded-full overflow-hidden">
                  <div
                    class="absolute top-0 left-0 h-full rounded-full transition-all"
                    :class="r.score >= 0.3 ? 'bg-malachite' : r.score >= 0.2 ? 'bg-chalcopyrite' : 'bg-parchment/40'"
                    :style="{ width: `${Math.min(r.score * 250, 100)}%` }"
                  />
                </div>
                <div class="flex items-center justify-between mt-1">
                  <span class="text-[10px] font-mono text-parchment/60">相似度</span>
                  <span
                    class="text-[10px] font-mono"
                    :class="r.score >= 0.3 ? 'text-malachite' : r.score >= 0.2 ? 'text-chalcopyrite' : 'text-parchment-dim'"
                  >{{ r.score.toFixed(4) }}</span>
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

        <!-- 参考矿物面板（桌面端右侧） -->
        <div
          v-if="showContext && contextMinerals.length > 0"
          class="lg:col-span-1 order-2 lg:order-1"
        >
          <div class="mineral-card p-4 sticky top-6">
            <div class="flex items-center gap-2 mb-4">
              <CrystalIcon class="w-4 h-4 text-chalcopyrite" />
              <h3 class="font-display text-lg text-parchment">参考矿物</h3>
            </div>
            <div class="space-y-3">
              <div
                v-for="(m, i) in contextMinerals"
                :key="m.name_en"
                class="p-3 border border-parchment/10 rounded-sm bg-parchment/3"
              >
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
            <p class="text-[10px] text-parchment/60 mt-4 font-mono">
              数据来自本地矿物数据库
            </p>
          </div>
        </div>

        <!-- 聊天容器 -->
        <div
          class="order-1 lg:order-2"
          :class="(showContext && contextMinerals.length > 0) || (showVision && visionResult && visionResult.success) ? 'lg:col-span-3' : 'lg:col-span-4'"
        >
          <div class="mineral-card flex flex-col" style="height: calc(100vh - 280px); min-height: 480px;">
            <!-- 消息区 -->
            <div
              ref="scrollRef"
              class="flex-1 overflow-y-auto p-5 lg:p-6 space-y-5"
            >
              <div
                v-for="(msg, i) in messages"
                :key="i"
                class="flex gap-3 animate-fade-up"
                :class="msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'"
              >
                <!-- 头像 -->
                <div
                  class="w-9 h-9 flex-shrink-0 flex items-center justify-center rounded-sm border"
                  :class="msg.role === 'user'
                    ? 'border-malachite/50 bg-malachite/10 text-malachite'
                    : 'border-chalcopyrite/50 bg-chalcopyrite/10 text-chalcopyrite'"
                >
                  <span v-if="msg.role === 'user'" class="font-display text-sm">你</span>
                  <Sparkles v-else class="w-4 h-4" />
                </div>

                <!-- 气泡 -->
                <div
                  class="max-w-[78%] px-4 py-3 rounded-sm text-sm leading-relaxed break-words"
                  :class="msg.role === 'user'
                    ? 'bg-malachite/12 border border-malachite/25 text-parchment whitespace-pre-wrap'
                    : 'bg-parchment/4 border border-parchment/10 text-parchment chat-markdown'"
                >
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
                  <span
                    v-if="msg.role === 'assistant' && sending && i === messages.length - 1 && msg.content"
                    class="inline-block w-1.5 h-4 ml-0.5 bg-chalcopyrite align-middle animate-pulse"
                  />
                </div>
              </div>

              <!-- 错误 -->
              <div v-if="errorMsg" class="flex items-start gap-2 text-xs text-hematite border border-hematite/40 bg-hematite/8 px-3 py-2 rounded-sm">
                <AlertTriangle class="w-4 h-4 flex-shrink-0 mt-0.5" />
                <div>
                  <p class="font-mono">{{ errorMsg }}</p>
                  <p class="text-parchment-dim mt-1">请确认 Ollama 已启动（ollama serve）并已拉取 qwen2.5:3b 模型。</p>
                </div>
              </div>
            </div>

            <!-- 建议话题（仅首次，无用户消息时显示） -->
            <div
              v-if="messages.filter(m => m.role === 'user').length === 0"
              class="px-5 lg:px-6 pb-3 flex flex-wrap gap-1.5"
            >
              <button
                v-for="(s, i) in suggestions"
                :key="i"
                type="button"
                @click="send(s)"
                class="text-[11px] text-left px-2.5 py-1 rounded-sm border border-parchment/12 bg-parchment/3 text-parchment-dim hover:border-amethyst/50 hover:text-parchment transition-all"
              >
                {{ s }}
              </button>
            </div>

            <!-- 上传图片预览 -->
            <div v-if="uploadedImagePreview" class="border-t border-parchment/8 p-4 lg:p-5">
              <div class="flex items-center gap-4">
                <div class="relative">
                  <img :src="uploadedImagePreview" alt="预览" class="max-w-[200px] max-h-[150px] rounded-sm border border-parchment/20" />
                  <button
                    class="absolute -top-2 -right-2 w-6 h-6 flex items-center justify-center bg-hematite/80 text-parchment rounded-full hover:bg-hematite transition-colors"
                    @click="removeImage"
                  >
                    <X class="w-3 h-3" />
                  </button>
                </div>
                <div>
                  <p class="text-sm text-parchment">图片已上传，点击发送即可分析</p>
                  <p class="text-xs text-parchment-dim mt-1">您可以同时输入描述文字</p>
                </div>
              </div>
            </div>

            <!-- 输入区 -->
            <div class="border-t border-parchment/8 p-4 lg:p-5">
              <div class="flex items-end gap-3">
                <button
                  v-if="!sending"
                  class="btn-mineral flex-shrink-0 h-[52px]"
                  type="button"
                  @click="triggerImageUpload"
                >
                  <Image class="w-4 h-4" />
                </button>
                <input
                  id="image-upload"
                  type="file"
                  accept="image/*"
                  class="hidden"
                  @change="handleImageUpload"
                />
                <textarea
                  v-model="input"
                  @keydown="onKeydown"
                  :disabled="sending"
                  rows="2"
                  placeholder="问问关于矿物的问题…（Enter 发送 / Shift+Enter 换行）"
                  class="field-textarea flex-1 !min-h-[52px] resize-none text-sm"
                />
                <button
                  v-if="!sending"
                  class="btn-mineral btn-mineral--primary h-[52px]"
                  :disabled="!input.trim() && !uploadedImage"
                  @click="send()"
                >
                  <Send class="w-4 h-4" />
                  <span>发送</span>
                </button>
                <button
                  v-else
                  class="btn-mineral h-[52px] !border-hematite/50 !text-hematite hover:!border-hematite"
                  @click="stop"
                >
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
/* Markdown 渲染样式 — 仅用于 assistant 消息气泡 */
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

.chat-markdown :deep(p) {
  margin: 0.4em 0;
  color: var(--parchment);
}

.chat-markdown :deep(ul),
.chat-markdown :deep(ol) {
  margin: 0.4em 0;
  padding-left: 1.5em;
}
.chat-markdown :deep(ul) { list-style-type: disc; }
.chat-markdown :deep(ol) { list-style-type: decimal; }
.chat-markdown :deep(li) {
  margin: 0.15em 0;
  color: var(--parchment);
}

.chat-markdown :deep(strong) {
  color: var(--parchment);
  font-weight: 600;
}

.chat-markdown :deep(em) {
  color: var(--parchment);
  font-style: italic;
  opacity: 0.92;
}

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
.chat-markdown :deep(pre code) {
  background: none;
  padding: 0;
}

.chat-markdown :deep(blockquote) {
  border-left: 3px solid var(--chalcopyrite);
  margin: 0.6em 0;
  padding: 0.3em 0.8em;
  color: var(--parchment);
  opacity: 0.88;
}

.chat-markdown :deep(hr) {
  border: none;
  border-top: 1px solid rgba(255,255,255,0.1);
  margin: 0.8em 0;
}

.chat-markdown :deep(table) {
  border-collapse: collapse;
  margin: 0.6em 0;
  font-size: 0.92em;
}
.chat-markdown :deep(th),
.chat-markdown :deep(td) {
  border: 1px solid rgba(255,255,255,0.1);
  padding: 0.3em 0.6em;
}
.chat-markdown :deep(th) {
  background: rgba(255,255,255,0.05);
  font-weight: 600;
}
</style>
