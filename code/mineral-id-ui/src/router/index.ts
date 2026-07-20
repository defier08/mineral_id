import { createRouter, createWebHistory } from 'vue-router'
import Workbench from '@/pages/Workbench.vue'
import Atlas from '@/pages/Atlas.vue'
import Chat from '@/pages/Chat.vue'
import About from '@/pages/About.vue'

// 路由配置
const routes = [
  {
    path: '/',
    name: 'workbench',
    component: Workbench,
  },
  {
    path: '/atlas',
    name: 'atlas',
    component: Atlas,
  },
  {
    path: '/chat',
    name: 'chat',
    component: Chat,
  },
  {
    path: '/about',
    name: 'about',
    component: About,
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

export default router
