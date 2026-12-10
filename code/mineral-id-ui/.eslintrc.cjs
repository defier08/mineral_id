/* ESLint 8 配置：Vue 3 + TypeScript + Vite */
module.exports = {
  root: true,
  env: {
    browser: true,
    es2022: true,
    node: true,
  },
  // Vue SFC 用 vue-eslint-parser 解析模板，内部脚本交给 TS parser。
  parser: 'vue-eslint-parser',
  parserOptions: {
    parser: '@typescript-eslint/parser',
    ecmaVersion: 'latest',
    sourceType: 'module',
    extraFileExtensions: ['.vue'],
  },
  plugins: ['@typescript-eslint'],
  extends: [
    'eslint:recommended',
    'plugin:vue/vue3-essential',
    'plugin:@typescript-eslint/recommended',
  ],
  ignorePatterns: [
    'node_modules/',
    'dist/',
    '.vite/',
    'vite.config.ts.timestamp-*',
    '*.tsbuildinfo',
  ],
  rules: {
    // 项目使用 Vue 的隐式导入，组件内不需要显式引入 ref/computed 才可用
    'vue/multi-word-component-names': 'off',
    // 与现有代码风格保持一致：允许 unknown 之外的显式 any 用于第三方库返回值
    '@typescript-eslint/no-explicit-any': 'off',
  },
}
