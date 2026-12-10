# Mineral-ID 前端

Vue 3 + TypeScript + Vite 5 + Tailwind CSS 单页应用。

## 启动

```bash
npm run dev -- --host 127.0.0.1 --port 5600
```

开发服务器把 `/api` 代理到后端 `http://localhost:8001`，前端请求保持同源。

## 目录说明

- `src/pages/Identify.vue`：问答页，左侧对话框 + 右侧 Top-3 矿物知识卡。
- `src/pages/Atlas.vue`：矿物图鉴，负责筛选和列表；详情交给共享 composable。
- `src/components/identify/`：问答气泡、回答卡、知识卡。
- `src/components/MineralDetailDrawer.vue`：图鉴卡片与知识卡共用的详情抽屉。
- `src/composables/`：对话状态、图鉴列表状态、矿物详情加载状态。
- `src/lib/api.ts`：同源 `/api` 请求封装，含 SSE 流式解读。
- `src/utils/format.ts`：空值、区间、错误文案的统一格式化。
- `src/types/mineral.ts`：与后端 Pydantic 模型对齐的 TypeScript 类型。

## 校验

```bash
npm run build
```
