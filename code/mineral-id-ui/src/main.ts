/**
 * 应用入口：装配路由与全局样式后挂载到 #app。
 * 页面状态由各页面的 composable 持有，这里不引入全局 store。
 */
import { createApp } from 'vue'
import './style.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)

app.use(router)

app.mount('#app')
