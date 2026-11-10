// 对话状态 — 消息、流式接收、中断、重试与参考矿物
import { nextTick, onUnmounted, ref } from 'vue'
import { api } from '@/lib/api'
import type { ChatMessage, ContextMineral } from '@/types/mineral'

const GREETING = '你好，我是矿物学助手。可以问矿物鉴定、物理性质、晶系分类，也可以描述你看到的石头特征，我会引导你做下一步测试。需要精确匹配时，切到「表单识别」。'

/** 首次进入对话时展示的示例提问，用户发过消息后不再显示。 */
export const CHAT_SUGGESTIONS = [
  '石英和方解石有什么区别？怎么在野外区分它们？',
  '暗绿色长柱状晶体，小刀能划动，条痕白色，可能是什么？',
  '黄铁矿为什么叫「愚人金」？',
  '孔雀石有什么典型特征？',
  '硬度 7 的透明矿物可能是什么？',
]

/**
 * 对话面板的状态与操作。
 * @returns 响应式状态（messages / input / sending / error / contextMinerals /
 *          showContext / scrollRef）与 send / retry / stop / clear 四个操作。
 *          组件卸载时会自动中断仍在进行的请求。
 */
export function useChat() {
  const messages = ref<ChatMessage[]>([{ role: 'assistant', content: GREETING }])
  const input = ref('')
  const sending = ref(false)
  const error = ref<string | null>(null)
  const contextMinerals = ref<ContextMineral[]>([])
  const showContext = ref(false)
  const scrollRef = ref<HTMLElement | null>(null)

  let abort: (() => void) | null = null
  // 最近一次失败的用户文本，供 retry 原样重发
  let failedText: string | null = null

  /**
   * 把消息容器滚到底部。
   * @returns 无返回值；先等 DOM 更新完成，否则新消息的高度还没生效。
   */
  async function scrollToBottom(): Promise<void> {
    await nextTick()
    if (scrollRef.value) scrollRef.value.scrollTop = scrollRef.value.scrollHeight
  }

  /**
   * 发送一条提问并接收流式回复。
   * @param text 可选文本；不传时取输入框内容。空文本或正在生成时直接返回。
   * @returns 无返回值；先把用户消息与一条空的助手消息放进列表，
   *          再由 onToken 逐段追加到那条助手消息。失败时移除空助手消息。
   */
  async function send(text?: string): Promise<void> {
    const content = (text ?? input.value).trim()
    if (!content || sending.value) return

    error.value = null
    contextMinerals.value = []
    showContext.value = false
    input.value = ''

    messages.value.push({ role: 'user', content })
    const assistantIndex = messages.value.push({ role: 'assistant', content: '' }) - 1
    sending.value = true
    await scrollToBottom()

    // 只把已完成的消息发给后端，排除刚插入的空助手占位消息
    const history = messages.value
      .slice(0, assistantIndex)
      .map(({ role, content: body }) => ({ role, content: body }))

    abort = api.streamChat({ messages: history }, {
      onToken: (token) => {
        messages.value[assistantIndex].content += token
        void scrollToBottom()
      },
      onContext: (minerals) => {
        contextMinerals.value = minerals
        showContext.value = minerals.length > 0
      },
      onError: (message) => {
        error.value = message
        failedText = content
        if (!messages.value[assistantIndex].content) {
          messages.value.splice(assistantIndex, 1)
        }
        sending.value = false
        abort = null
      },
      onDone: () => {
        sending.value = false
        abort = null
        void scrollToBottom()
      },
    })
  }

  /**
   * 重发最近一次失败的提问。
   * @returns 无返回值；若列表末尾仍是那条失败的用户消息，先移除它，
   *          避免重试后对话里出现重复的两条。没有可重发内容时什么也不做。
   */
  function retry(): void {
    if (!failedText) return
    const text = failedText
    failedText = null
    const last = messages.value[messages.value.length - 1]
    if (last?.role === 'user' && last.content === text) messages.value.pop()
    void send(text)
  }

  /**
   * 中断当前流式回复。
   * @returns 无返回值；abort 会触发 onDone，这里同步复位 sending 以免按钮状态滞后。
   */
  function stop(): void {
    abort?.()
    abort = null
    sending.value = false
  }

  /**
   * 清空对话，保留一条新的欢迎语。
   * @returns 无返回值；同时清掉错误、参考矿物与失败记录。
   */
  function clear(): void {
    if (sending.value) stop()
    messages.value = [{ role: 'assistant', content: '对话已清空。准备好聊下一块石头了吗？' }]
    error.value = null
    contextMinerals.value = []
    showContext.value = false
    failedText = null
  }

  onUnmounted(() => abort?.())

  return {
    messages, input, sending, error, contextMinerals, showContext, scrollRef,
    send, retry, stop, clear,
  }
}
