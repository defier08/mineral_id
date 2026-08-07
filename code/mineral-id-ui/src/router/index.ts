// ============================================================
// Vue Router 路由配置
// 三个主页面：识别工作台(/) / 矿物图鉴(/atlas) / 关于(/about)
// 使用 HTML5 History 模式，无 hash 后缀
// ============================================================
import { createRouter, createWebHistory } from 'vue-router'
import Identify from '@/pages/Identify.vue'
import Atlas from '@/pages/Atlas.vue'
import About from '@/pages/About.vue'

const routes = [
  {
    path: '/',
    name: 'identify',
    component: Identify,       // 首页：矿物识别工作台
  },
  {
    path: '/workbench',        // 兼容旧版路径，重定向到首页
    redirect: '/',
  },

  {
    path: '/atlas',
    name: 'atlas',
    component: Atlas,           // 矿物图鉴：浏览/筛选/搜索
  },
  {
    path: '/about',
    name: 'about',
    component: About,           // 关于页面：项目说明
  },
]

const router = createRouter({
  history: createWebHistory(),  // HTML5 模式，无 #
  routes,
})

export default router
