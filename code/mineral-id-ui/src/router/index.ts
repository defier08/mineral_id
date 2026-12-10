// ============================================================
// Vue Router 路由配置
// 两个主页面：矿物问答(/) / 矿物图鉴(/atlas)；/about 旧路径重定向到首页
// 使用 HTML5 History 模式，无 hash 后缀
// ============================================================
import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import Identify from '@/pages/Identify.vue'
import Atlas from '@/pages/Atlas.vue'

/** 路由表；两个页面静态导入，随首屏一起打包。 */
const routes: RouteRecordRaw[] = [
  {
    path: '/',
    name: 'identify',
    component: Identify,       // 首页：单对话框矿物问答
  },
  {
    path: '/workbench',        // 历史书签兼容，避免旧版路径 404
    redirect: '/',
  },

  {
    path: '/atlas',
    name: 'atlas',
    component: Atlas,           // 矿物图鉴：浏览/筛选/搜索
  },
  {
    path: '/about',             // 已移除关于页，保留重定向以免历史链接 404
    redirect: '/',
  },
]

const router = createRouter({
  history: createWebHistory(),  // HTML5 模式，无 #
  routes,
})

export default router
