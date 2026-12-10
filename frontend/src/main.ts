import { createApp } from 'vue'
import { createRouter, createWebHistory } from 'vue-router'
import { handleHotUpdate, routes } from 'vue-router/auto-routes'
import { useAuth } from '@/composables/useAuth'
import App from './App.vue'
import './assets/css/main.css'

const app = createApp(App)

const router = createRouter({
  history: createWebHistory(),
  routes
})

const { isAuthenticated, user } = useAuth()

router.beforeEach((to) => {
  const isAssociationPage =
    to.path === '/associations' || to.path.startsWith('/associations/')
  if (isAssociationPage && !user.value?.is_superuser) {
    return isAuthenticated.value ? '/' : '/login'
  }
})

if (import.meta.hot) {
  handleHotUpdate(router)
}

app.use(router)

app.mount('#app')
