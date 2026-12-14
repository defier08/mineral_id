// API 客户端 — 通过 Vite 代理转发到 FastAPI
import type {
  AgentChatRequest,
  AgentChatResponse,
  AskRequest,
  AskResponse,
  ExplainRequest,
  Mineral,
  MineralListResponse,
  MineralImages,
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

/** 流式解读的回调集合。 */
export interface ExplainHandlers {
  /** 每收到一段回复文本时调用，参数为增量 token（不是全文）。 */
  onToken: (text: string) => void
  /** 请求失败或后端发来 error 事件时调用。 */
  onError: (message: string) => void
  /** 流正常结束、收到 done 事件，或请求被主动中断时调用。 */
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
 * @returns 事件名与 JSON 载荷；缺少 data 行或 JSON 非法时返回 null。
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
  /**
   * 一次快速问答：本地规则匹配，不调用 LLM。
   * @param req 一句提问与可选图片/光谱附件。
   * @returns 候选矿物、命中依据、模板化结论与服务端耗时。
   */
  ask: (req: AskRequest) =>
    request<AskResponse>('/ask', {
      method: 'POST',
      body: JSON.stringify(req),
    }),

  /**
   * 智能体对话：由本地模型决定调用哪些工具，需要数秒到十几秒。
   * @param req 一句提问。
   * @param signal 可选的中断信号，用于停止等待。
   * @returns 模型的文字答案与工具调用记录。
   */
  agentChat: (req: AgentChatRequest, signal?: AbortSignal) =>
    request<AgentChatResponse>('/agent/chat', {
      method: 'POST',
      body: JSON.stringify(req),
      signal,
    }),

  /**
   * 按需请求本地 LLM 的白话解读，流式返回。
   * @param req 本轮提问与最近对话历史。
   * @param handlers 增量文本、错误与结束三类回调。
   * @returns 中断函数；调用后 abort 当前 fetch，并触发 onDone。
   */
  explain: (req: ExplainRequest, handlers: ExplainHandlers): (() => void) => {
    const controller = new AbortController()

    void (async () => {
      try {
        const res = await fetch(`${BASE}/explain`, {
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

        for (;;) {
          const { value, done } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })

          // 一个分片可能含多帧或半帧；按空行切完整帧，剩余半帧留到下次拼接
          let boundary: number
          while ((boundary = buffer.indexOf('\n\n')) >= 0) {
            const raw = buffer.slice(0, boundary)
            buffer = buffer.slice(boundary + 2)
            const parsed = parseSse(raw)
            if (!parsed) continue

            const { event, payload } = parsed
            if (event === 'error') {
              handlers.onError(String(payload.message ?? '解读失败'))
              return
            } else if (event === 'done') {
              handlers.onDone()
              return
            } else if (typeof payload.content === 'string') {
              handlers.onToken(payload.content)
            }
          }
        }
        // 服务端关闭流但没发 done 时，仍要保证结束回调被调用
        handlers.onDone()
      } catch (error) {
        if (error instanceof Error && error.name === 'AbortError') {
          handlers.onDone()
        } else {
          handlers.onError(error instanceof Error ? error.message : '解读失败')
        }
      }
    })()

    return () => controller.abort()
  },

  /**
   * 分页查询矿物图鉴。
   * @param params 筛选与分页参数，空值不会写进查询串。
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

  /**
   * 分页获取某个矿物的全部图片。
   * @param name_en 矿物英文名，会做 URL 编码。
   * @param offset 起始序号；limit 每批数量。
   * @returns 图片总数、本批 URL 与是否还有下一批。
   */
  getMineralImages: (name_en: string, offset = 0, limit = 48) =>
    request<MineralImages>(
      `/minerals/${encodeURIComponent(name_en)}/images?offset=${offset}&limit=${limit}`,
    ),

  /** 获取筛选项。@returns 晶系与矿物大类的去重列表。 */
  getOptions: () => request<MineralOptions>('/minerals/options'),
}
