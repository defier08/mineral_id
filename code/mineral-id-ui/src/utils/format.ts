/** 展示层通用格式化函数：集中处理空值与区间显示，避免各组件各写一套。 */

/** 空值显示为空破折号；0 保持原值。 */
export function displayValue(value: string | null | undefined, fallback = '—'): string {
  return value || fallback
}

/** 把起止值格式化为 `—` / 单值 / `lo – hi`。 */
export function formatRange(
  min: number | null | undefined,
  max: number | null | undefined,
): string {
  if (min == null && max == null) return '—'
  if (min == null) return `— – ${max}`
  if (max == null) return `${min} – —`
  if (min === max) return `${min}`
  return `${min} – ${max}`
}

/** 把未知异常转成可展示的中文提示。 */
export function toErrorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback
}
