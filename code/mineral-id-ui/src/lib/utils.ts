// ============================================================
// 工具函数
// cn(): 条件式 CSS 类名合并，先通过 clsx 拼接再用 twMerge
// 处理 Tailwind CSS 类名冲突（后面的覆盖前面的同名 utility class）
// ============================================================
import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

/**
 * 合并多个 CSS 类名参数，解决 Tailwind 类名冲突
 *
 * @example
 *   cn('px-2 py-1', isActive && 'bg-blue-500', 'px-4')
 *   // isActive=true 时 → 'py-1 bg-blue-500 px-4'（px-4 覆盖了 px-2）
 *
 * 比模板字符串拼接更安全，因为 twMerge 能正确识别并消除
 * Tailwind 中冲突的原子类（如两个不同的 padding 值）
 */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
