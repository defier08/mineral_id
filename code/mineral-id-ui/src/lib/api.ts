// API 客户端 — 通过 Vite 代理转发到 FastAPI
import type {
  ContextMineral,
  ChatRequest,
  IdentifyRequest,
  IdentifyResponse,
  Mineral,
  MineralListResponse,
  MineralOptions,
} from '@/types/mineral'

const BASE = '/api'

/**
 * 从失败的 HTTP 响应里提取可读错误信息。
 * @param res fetch 返回的响应对象。
 * @returns 后端 `detail` 字段；响应体不是 JSON 时退回 `HTTP {状态码}`。
 */
async function parseErrorMessage(res: Response): Promise<string> {
  try {
    const body = await res.json()
    return body.detail || `HTTP ${res.status}`
  } catch {
    return `HTTP ${res.status}`
  }
}

/**
 * 发起一次 JSON 请求并把响应体解析成指定类型。
 * @param path `/api` 之后的路径。
 * @param init 可选的 fetch 配置，通常用来传 method 与 body。
 * @returns 解析后的响应体。
 * @throws Error 响应状态非 2xx 时，消息取自后端 detail。
 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) throw new Error(await parseErrorMessage(res))
  return res.json() as Promise<T>
}

/** 流式对话的回调集合，用命名属性代替多个位置参数，避免调用处参数错位。 */
export interface ChatHandlers {
  /** 每收到一段回复文本时调用，参数为增量 token（不是全文）。 */
  onToken: (text: string) => void
  /** 收到本轮检索到的参考矿物时调用。 */
  onContext?: (minerals: ContextMineral[]) => void
  /** 请求失败或后端发来 error 事件时调用。 */
  onError: (message: string) => void
  /** 流正常结束、后端发来 done 事件，或请求被主动中断时调用。 */
  onDone: () => void
}

/** 解析后的单个 SSE 事件。 */
interface SseEvent {
  event: string
  payload: Record<string, unknown>
}

/**
 * 解析一帧 SSE 文本。
 * @param raw 以空行分隔的单个事件块，含 `event:` 与 `data:` 行。
 * @returns 事件名与 JSON 载荷；缺少 data 行或 JSON 非法时返回 null，
 *          让调用方跳过该帧而不中断整条流。
 */
function parseSse(raw: string): SseEvent | null {
  const lines = raw.split('\n')
  const data = lines.find((line) => line.startsWith('data:'))?.slice(5).trim()
  if (!data) return null
  try {
    return {
      event: lines.find((line) => line.startsWith('event:'))?.slice(6).trim() || 'message',
      payload: JSON.parse(data),
    }
  } catch {
    return null
  }
}

export const api = {
  /** 健康检查。@returns `{ status: 'ok', service: 'mineral-id-api' }`。 */
  health: () => request<{ status: string }>('/health'),

  /**
   * 提交统一识别请求。
   * @param req 描述、物理性质与 top_k。
   * @returns 候选列表、LLM 提取性质、解读文本与服务端耗时。
   */
  identify: (req: IdentifyRequest) =>
    request<IdentifyResponse>('/identify', {
      method: 'POST',
      body: JSON.stringify(req),
    }),

  /**
   * 分页查询矿物图鉴。
   * @param params 筛选与分页参数，空值（undefined/null/空串）不会写进查询串。
   * @returns 总数与当前页条目。
   */
  listMinerals: (params: {
    crystal_system?: string
    mineral_class?: string
    q?: string
    limit?: number
    offset?: number
    min_image_count?: number
  } = {}) => {
    const search = new URLSearchParams()
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') search.set(key, String(value))
    })
    return request<MineralListResponse>(`/minerals?${search.toString()}`)
  },

  /**
   * 查询单个矿物详情。
   * @param name_en 矿物英文名，会做 URL 编码。
   * @returns 完整的 Mineral 文档。
   */
  getMineral: (name_en: string) =>
    request<Mineral>(`/minerals/${encodeURIComponent(name_en)}`),

  /** 获取筛选项。@returns 晶系与矿物大类的去重列表。 */
  getOptions: () => request<MineralOptions>('/minerals/options'),

  /**
   * 发起流式对话。请求在后台异步进行，回调随事件陆续触发。
   * @param req 多轮消息与可选 system 提示词。
   * @param handlers 增量文本、参考矿物、错误与结束四类回调。
   * @returns 一个中断函数，调用后 abort 当前 fetch；中断会触发 onDone，
   *          而不是 onError（用户主动停止不算故障）。
   */
  streamChat: (req: ChatRequest, handlers: ChatHandlers): (() => void) => {
    const controller = new AbortController()

    void (async () => {
      try {
        const res = await fetch(`${BASE}/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(req),
          signal: controller.signal,
        })
        if (!res.ok || !res.body) {
          handlers.onError(await parseErrorMessage(res))
          return
        }

        const reader = res.body.getReader()
        const decoder = new TextDecoder('utf-8')
        let buffer = ''

        while (true) {
          const { value, done } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })

          // 一个网络分片可能含多帧、也可能只含半帧；按空行切出完整帧，
          // 剩余半帧留在 buffer 里等下一个分片拼接
          let boundary: number
          while ((boundary = buffer.indexOf('\n\n')) >= 0) {
            const raw = buffer.slice(0, boundary)
            buffer = buffer.slice(boundary + 2)
            const parsed = parseSse(raw)
            if (!parsed) continue

            const { event, payload } = parsed
            if (event === 'context') {
              handlers.onContext?.((payload.minerals ?? []) as ContextMineral[])
            } else if (event === 'error') {
              handlers.onError(String(payload.message ?? '聊天失败'))
              return
            } else if (event === 'done') {
              handlers.onDone()
              return
            } else if (typeof payload.content === 'string') {
              handlers.onToken(payload.content)
            }
          }
        }
        // 流被服务端关闭但没发 done 时，仍要保证结束回调被调用
        handlers.onDone()
      } catch (error) {
        if (error instanceof Error && error.name === 'AbortError') {
          handlers.onDone()
        } else {
          handlers.onError(error instanceof Error ? error.message : '聊天失败')
        }
      }
    })()

    return () => controller.abort()
  },
}
