// ============================================================
// 主题切换 composable — 支持亮色/暗色模式
// 优先级：localStorage 手动设置 > 系统偏好 > light 默认
// ============================================================
import { ref, watchEffect, onMounted, computed } from 'vue'

type Theme = 'light' | 'dark'

export function useTheme() {
  /** 当前主题响应式状态 */
  const theme = ref<Theme>('light')

  /**
   * 获取用户首选主题
   * 1. 优先读取 localStorage 的手动设置
   * 2. 其次检查操作系统偏好 (prefers-color-scheme)
   * 3. 默认 light
   */
  const getPreferredTheme = (): Theme => {
    const saved = localStorage.getItem('theme') as Theme | null
    if (saved === 'light' || saved === 'dark') return saved
    return window.matchMedia('(prefers-color-scheme: dark)').matches
      ? 'dark'
      : 'light'
  }

  /**
   * 应用主题到 DOM
   * 在 <html> 元素上添加/移除 'dark' 或 'light' 类名，
   * Tailwind 的 darkMode: 'class' 据此生成对应的暗色样式
   */
  const applyTheme = (t: Theme) => {
    document.documentElement.classList.remove('light', 'dark')
    document.documentElement.classList.add(t)
    localStorage.setItem('theme', t) // 持久化用户选择
  }

  /** 切换亮/暗模式 */
  const toggleTheme = () => {
    theme.value = theme.value === 'light' ? 'dark' : 'light'
  }

  // 组件挂载时读取初始主题并应用
  onMounted(() => {
    theme.value = getPreferredTheme()
    applyTheme(theme.value)
  })

  // 主题变化时自动更新 DOM 并持久化
  watchEffect(() => {
    applyTheme(theme.value)
  })

  return {
    theme,
    toggleTheme,
    isDark: computed(() => theme.value === 'dark'),
  }
}
