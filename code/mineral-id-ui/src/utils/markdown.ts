/**
 * Markdown 渲染 — 对话气泡与智能体回答共用同一份配置，避免两处各配一次 marked。
 */
import { marked } from 'marked'

// breaks: true 让单个换行也渲染成 <br>，更贴近口语分行
marked.setOptions({ gfm: true, breaks: true })

/**
 * 把模型回复的 Markdown 转成 HTML。
 * GFM 表格在窄侧边栏里会撑破气泡，这里给每个表格套一层可横向滚动的容器。
 * @param text 原始文本；空串直接返回空串。
 * @returns 供 v-html 使用的 HTML 字符串。
 */
export function renderMarkdown(text: string): string {
  if (!text) return ''
  const html = marked.parse(text) as string
  return html
    .replace(/<table>/g, '<div class="table-scroll"><table>')
    .replace(/<\/table>/g, '</table></div>')
}