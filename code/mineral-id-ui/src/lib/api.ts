// API 客户端 — 通过 Vite 代理转发到 FastAPI (http://localhost:8000)
import type {
  ChatContextData,
  ChatRequest,
  ChatVisionData,
  IdentifyRequest,
  IdentifyResponse,
  Mineral,
  MineralListResponse,
  MineralOptions,
  NLRequest,
  NLResponse,
  PhysicalRequest,
  PhysicalResponse,
} from '@/types/mineral'

const BASE = '/api'   // API 基础路径（由 Vite 代理转发到后端）

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    let msg = `HTTP ${res.status}`      // 默认错误消息
    try {
      const body = await res.json()
      msg = body.detail || msg           // 优先使用后端返回的 detail
    } catch {
      // ignore
    }
    throw new Error(msg)
  }
  return res.json() as Promise<T>
}

export const api = {
  health: () => request<{ status: string }>('/health'),

  identifyPhysical: (req: PhysicalRequest) =>
    request<PhysicalResponse>('/identify/physical', {
      method: 'POST',
      body: JSON.stringify(req),
    }),

  identifyNL: (req: NLRequest) =>
    request<NLResponse>('/identify/nl', {
      method: 'POST',
      body: JSON.stringify(req),
    }),

  listMinerals: (params: {
    crystal_system?: string              // 按晶系筛选
    mineral_class?: string              // 按矿物大类筛选
    q?: string                           // 名称关键词
    limit?: number                       // 每页数量
    offset?: number                      // 分页偏移
    min_image_count?: number             // 最低图片数量（>=此值才返回）
  } = {}) => {
    const search = new URLSearchParams()  // URL 查询参数
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        search.set(k, String(v))
      }
    })
    return request<MineralListResponse>(`/minerals?${search.toString()}`)
  },

  getMineral: (name_en: string) =>
    request<Mineral>(`/minerals/${encodeURIComponent(name_en)}`),

  getOptions: () => request<MineralOptions>('/minerals/options'),

  /**
   * 统一识别接口 — 设计文稿 v4.0 级联管道
   * 支持: 照片 + 物理性质 + 光谱 + 坐标
   * 级联流程: 规则引擎 → 光谱验证 → 视觉排序 → 互斥约束
   */
  identifyV1: (req: IdentifyRequest) =>
    request<IdentifyResponse>('/identify/v1', {
      method: 'POST',
      body: JSON.stringify(req),
    }),

  /**
   * 流式聊天 — 调用 /api/chat，通过 fetch + ReadableStream 解析 SSE
   * onToken: 每收到一段内容就回调
   * onContext: 收到检索到的参考矿物数据时回调
   * onVision: 收到视觉通道排序结果时回调
   * onError: 出错回调
   * onDone: 完成回调
   * 返回一个 abort 函数，可中断请求
   */
  streamChat: (
    req: ChatRequest,
    onToken: (text: string) => void,
    onError: (err: string) => void,
    onDone: () => void,
    onContext?: (ctx: ChatContextData) => void,
    onVision?: (vision: ChatVisionData) => void,
  ) => {
    const controller = new AbortController()   // 用于中断请求
    ;(async () => {
      try {
        const res = await fetch(`${BASE}/chat`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(req),
          signal: controller.signal,
        })
        if (!res.ok || !res.body) {
          let msg = `HTTP ${res.status}`
          try {
            const body = await res.json()
            msg = body.detail || msg
          } catch {
            // ignore
          }
          onError(msg)
          return
        }
        const reader = res.body.getReader()      // 流式读取器
        const decoder = new TextDecoder('utf-8') // UTF-8 解码器
        let buffer = ''                          // SSE 缓冲区
        let currentEvent = 'message'             // 当前事件类型

        while (true) {
          const { value, done } = await reader.read()  // value: 本次读取的字节
          if (done) break
          buffer += decoder.decode(value, { stream: true })

          // SSE 事件以 \n\n 分隔
          let idx: number
          while ((idx = buffer.indexOf('\n\n')) >= 0) {
            const rawEvent = buffer.slice(0, idx)   // 原始事件文本
            buffer = buffer.slice(idx + 2)

            // 提取 event 类型
            const eventMatch = rawEvent.match(/^event:\s*(\w+)/m)
            if (eventMatch) {
              currentEvent = eventMatch[1]
            }

            // 提取 data
            const dataLine = rawEvent
              .split('\n')
              .find((l) => l.startsWith('data:'))
            if (!dataLine) continue
            const payload = dataLine.slice(5).trim()  // data 字段内容

            try {
              const obj = JSON.parse(payload)       // 解析 JSON 载荷

              if (currentEvent === 'context' && onContext) {
                onContext(obj as ChatContextData)
                continue
              }

              if (currentEvent === 'vision' && onVision) {
                onVision(obj as ChatVisionData)
                continue
              }

              if (currentEvent === 'error') {
                onError(obj.message || '聊天失败')
                return
              }

              if (currentEvent === 'done') {
                onDone()
                return
              }

              // message 事件
              if (obj.error) {
                onError(obj.error)
                return
              }
              if (typeof obj.content === 'string') {
                onToken(obj.content)
              }
            } catch {
              // ignore malformed line
            }
          }
        }
        onDone()
      } catch (e: unknown) {
        if ((e as Error).name === 'AbortError') {
          onDone()
          return
        }
        onError(e instanceof Error ? e.message : '聊天失败')
      }
    })()
    return () => controller.abort()   // 返回中断函数
  },
}
