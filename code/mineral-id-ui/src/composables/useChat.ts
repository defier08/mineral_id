// 对话状态 — 单一对话框：提问、图片附件、结构化结果与按需解读
import { nextTick, onUnmounted, ref, watch } from 'vue'
import { api } from '@/lib/api'
import type { AgentChatResponse, AskResponse, ChatMessage, ImageAttachment } from '@/types/mineral'

/** 问答模式：fast 走规则打分，约 10 毫秒；agent 由模型自主调用工具，需要数秒。 */
export type ChatMode = 'fast' | 'agent'

/** 待上传的图片附件：本地预览与后端 base64 共用同一份 data。 */
export interface PendingImage extends ImageAttachment {
  data: string
}

/** 对话流中的一条记录：用户消息带附件，助手消息带结构化结果或智能体结果。 */
export interface ChatEntry {
  role: 'user' | 'assistant'
  content: string
  images?: PendingImage[]
  result?: AskResponse
  agent?: AgentChatResponse
  explanation?: string
  explaining?: boolean
}

/** 首次进入时展示的示例提问，用户发过消息后不再显示。 */
export const SUGGESTIONS = [
  '硬度 7，白色条痕，玻璃光泽，可能是什么？',
  '石英和方解石怎么区分？',
  '暗绿色长柱状晶体，小刀能划动，条痕白色',
  '比重 2.65 的透明矿物有哪些？',
]

const MAX_IMAGES = 5
const MAX_IMAGE_BYTES = 5 * 1024 * 1024
const STORAGE_KEY = 'mineral-chat-v1'
const MAX_SAVED_ENTRIES = 50

/**
 * 读取浏览器中保存的对话；图片 base64 不持久化，避免超过 localStorage 容量。
 * @returns 可恢复的对话与问答模式；没有记录或数据损坏时返回空会话。
 */
function loadSession(): { entries: ChatEntry[]; mode: ChatMode } {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}')
    const entries = Array.isArray(saved.entries)
      ? saved.entries.filter((item): item is ChatEntry =>
          item && (item.role === 'user' || item.role === 'assistant') && typeof item.content === 'string')
      : []
    return { entries, mode: saved.mode === 'agent' ? 'agent' : 'fast' }
  } catch {
    return { entries: [], mode: 'fast' }
  }
}

/**
 * 保存最近 50 条文字对话与结果；去掉图片数据和请求中的临时状态。
 * @param entries 当前完整对话。
 * @param mode 当前问答模式。
 * @returns 无返回值；浏览器禁用存储或空间不足时不影响聊天。
 */
function saveSession(entries: ChatEntry[], mode: ChatMode): void {
  const records = entries.slice(-MAX_SAVED_ENTRIES).map((item) => ({
    role: item.role,
    content: item.content,
    result: item.result,
    agent: item.agent,
    explanation: item.explanation,
  }))
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify({ entries: records, mode }))
  } catch {
    // 存储不可用时保留内存会话，不阻断问答
  }
}

/**
 * 把 File 读成 data URL，供本地预览与后端 base64 传输共用。
 * @param file 用户选择的图片文件。
 * @returns `data:image/...;base64,...` 字符串。
 */
function readAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader()
    reader.onload = () => resolve(String(reader.result))
    reader.onerror = () => reject(reader.error ?? new Error('读取图片失败'))
    reader.readAsDataURL(file)
  })
}

/**
 * 单对话框的全部状态与操作。
 * @returns 响应式状态（entries / input / attachments / sending / error /
 *          scrollRef）与 addImages / removeImage / send / explain / stop /
 *          clear 六个操作。组件卸载时自动中断仍在进行的解读。
 */
export function useChat() {
  const saved = loadSession()
  const entries = ref<ChatEntry[]>(saved.entries)
  const input = ref('')
  const attachments = ref<PendingImage[]>([])
  const sending = ref(false)
  const error = ref<string | null>(null)
  const scrollRef = ref<HTMLElement | null>(null)
  const mode = ref<ChatMode>(saved.mode)

  // 页面切换或刷新后恢复文字会话；图片附件只在当前页面预览，不写本地存储
  watch(entries, (value) => saveSession(value, mode.value), { deep: true })
  watch(mode, (value) => saveSession(entries.value, value))

  // 中断函数不需要触发视图更新，因此不用 ref
  let abort: (() => void) | null = null
  // 智能体请求的等待可以被用户主动停止
  let agentAbort: AbortController | null = null

  /**
   * 把消息容器滚到底部。
   * @returns 无返回值；先等 DOM 更新完成，否则新内容的高度还没生效。
   */
  async function scrollToBottom(): Promise<void> {
    await nextTick()
    if (scrollRef.value) scrollRef.value.scrollTop = scrollRef.value.scrollHeight
  }

  /**
   * 追加待发送的图片附件。
   * @param files 用户选中的文件列表。
   * @returns 无返回值；非图片、超过 5MB 或超过 5 张的文件被跳过并写入 error。
   */
  async function addImages(files: FileList | File[]): Promise<void> {
    for (const file of Array.from(files)) {
      if (attachments.value.length >= MAX_IMAGES) {
        error.value = `最多附加 ${MAX_IMAGES} 张图片`
        break
      }
      if (!file.type.startsWith('image/')) continue
      if (file.size > MAX_IMAGE_BYTES) {
        error.value = `${file.name} 超过 5MB，已跳过`
        continue
      }
      const data = await readAsDataUrl(file)
      attachments.value.push({ name: file.name, mime: file.type, size: file.size, data })
    }
  }

  /**
   * 移除一条待发送附件。
   * @param index 附件在列表中的位置。
   * @returns 无返回值。
   */
  function removeImage(index: number): void {
    attachments.value.splice(index, 1)
  }

  /**
   * 发送一条提问：快速模式显示规则结果，智能体模式显示模型的文字结论。
   * @param text 可选文本；不传时取输入框内容。文字和附件均为空，或正在请求时直接返回。
   * @returns 无返回值；成功写入 result 或 agent，失败把错误消息写进助手气泡。
   */
  async function send(text?: string): Promise<void> {
    const typed = (text ?? input.value).trim()
    if ((!typed && !attachments.value.length) || sending.value) return

    const images = attachments.value.map((item) => ({ ...item }))
    // 只上传图片时自动生成一句提问；快速模式保持原要求，需要用户输入性质或名称
    if (!typed && mode.value === 'fast') {
      error.value = '快速模式需要补充一句提问；只发图片时可切换到智能体模式'
      return
    }
    const question = typed || '请识别这张图片中的矿物'

    error.value = null
    entries.value.push({ role: 'user', content: question, images })
    const index = entries.value.push({ role: 'assistant', content: '' }) - 1
    sending.value = true
    input.value = ''
    attachments.value = []
    await scrollToBottom()

    try {
      if (mode.value === 'agent') {
        // 带上本轮之前的对话，模型才能理解“我刚才问过什么”“列个列表”这类指代；
        // 快速模式的结果在 result.summary 里，取它作为那一轮的助手回答
        const history: ChatMessage[] = entries.value
          .slice(0, index)
          .filter((item) => item.content || item.result?.summary || item.agent?.answer)
          .slice(-6)
          .map((item) => ({
            role: item.role,
            content: item.role === 'assistant'
              ? (item.result?.summary ?? item.agent?.answer ?? item.content)
              : item.content,
          }))
        agentAbort = new AbortController()
        entries.value[index].agent = await api.agentChat({ query: question, history, images }, agentAbort.signal)
      } else {
        entries.value[index].result = await api.ask({ question, images })
      }
    } catch (e) {
      if (e instanceof Error && e.name === 'AbortError') {
        entries.value[index].content = '已停止等待智能体'
      } else {
        const message = e instanceof Error ? e.message : '问答失败'
        entries.value[index].content = message
        error.value = message
      }
    } finally {
      agentAbort = null
      sending.value = false
      await scrollToBottom()
    }
  }

  /**
   * 为某条结果按需请求 LLM 白话解读。
   * @param index 助手消息在 entries 中的位置。
   * @returns 无返回值；解读文本逐段追加到该条记录，重复点击不会并发请求。
   */
  function explain(index: number): void {
    const entry = entries.value[index]
    if (!entry?.result || entry.explaining) return

    const question = entry.result.question
    const history: ChatMessage[] = entries.value
      .slice(0, index)
      .filter((item) => item.content)
      .slice(-6)
      .map((item) => ({ role: item.role, content: item.content }))

    entry.explaining = true
    entry.explanation = ''
    abort = api.explain({ question, history }, {
      onToken: (token) => {
        entries.value[index].explanation = (entries.value[index].explanation ?? '') + token
        void scrollToBottom()
      },
      onError: (message) => {
        error.value = message
        entries.value[index].explaining = false
        abort = null
      },
      onDone: () => {
        entries.value[index].explaining = false
        abort = null
      },
    })
  }

  /**
   * 中断当前流式解读或正在等待的智能体请求。
   * @returns 无返回值；abort 会触发 onDone，这里同步复位状态避免按钮卡住。
   */
  function stop(): void {
    abort?.()
    abort = null
    agentAbort?.abort()
    agentAbort = null
    entries.value.forEach((entry) => { entry.explaining = false })
  }

  /**
   * 清空对话与待发送附件。
   * @returns 无返回值；正在解读或等待智能体时先中断。
   */
  function clear(): void {
    if (abort || agentAbort) stop()
    entries.value = []
    input.value = ''
    attachments.value = []
    error.value = null
    try {
      localStorage.removeItem(STORAGE_KEY)
    } catch {
      // 存储不可用时内存会话已经清空
    }
  }

  onUnmounted(() => {
    abort?.()
    agentAbort?.abort()
  })

  return {
    entries, input, attachments, sending, error, scrollRef, mode,
    addImages, removeImage, send, explain, stop, clear,
  }
}
